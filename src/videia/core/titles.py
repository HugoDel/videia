# SPDX-License-Identifier: GPL-3.0-or-later
"""Titres lieu + date (US7) : texte, placement et filtres ffmpeg `drawtext`.

Un titre s'affiche au début de chaque séquence (premier plan, ou plan dont le clip diffère
du précédent). Le lieu vient d'une saisie ou, si l'utilisateur le demande, d'un géocodage
inverse des coordonnées GPS (service externe, jamais appelé sans action explicite).
"""

from __future__ import annotations

import json
import os
import urllib.parse
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from videia.core.project import Clip, TimelineItem

MONTHS_FR = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre"
).split()

# clé -> (libellé, abscisse horizontale, ordonnée verticale)
POSITIONS: dict[str, tuple[str, str, str]] = {
    "bottom-left": ("Bas à gauche", "left", "bottom"),
    "bottom-center": ("Bas au centre", "center", "bottom"),
    "bottom-right": ("Bas à droite", "right", "bottom"),
    "top-left": ("Haut à gauche", "left", "top"),
    "top-center": ("Haut au centre", "center", "top"),
    "top-right": ("Haut à droite", "right", "top"),
}
MAX_TITLE_DURATION = 10.0


class TitleError(Exception):
    """Titre impossible à produire (police introuvable, réglage invalide…)."""


@dataclass(frozen=True)
class TitleStyle:
    position: str = "bottom-left"
    two_lines: bool = False  # lieu / date sur deux lignes au lieu de « lieu · date »
    duration: float = 3.0

    def __post_init__(self) -> None:
        if self.position not in POSITIONS:
            raise TitleError(f"position de titre inconnue : {self.position!r}")
        if not 0 < self.duration <= MAX_TITLE_DURATION:
            raise TitleError(f"durée de titre invalide : {self.duration}")


def format_date(shot_at: str | None) -> str | None:
    """« 2026-07-14T10:22:11Z » -> « 14 juillet 2026 »."""
    if not shot_at:
        return None
    try:
        d = datetime.fromisoformat(shot_at.replace("Z", "+00:00"))
    except ValueError:
        return None
    return f"{d.day if d.day > 1 else '1er'} {MONTHS_FR[d.month - 1]} {d.year}"


def title_lines(clip: Clip, style: TitleStyle) -> list[str]:
    """Lignes du titre d'un clip (vide si ni lieu ni date)."""
    parts = [p for p in ((clip.place or "").strip(), format_date(clip.shot_at)) if p]
    if not parts:
        return []
    return parts if style.two_lines else [" · ".join(parts)]


def title_items(timeline: Sequence[TimelineItem]) -> list[int]:
    """Indices des plans qui ouvrent une séquence (donc qui portent un titre)."""
    return [i for i, t in enumerate(timeline) if i == 0 or t.clip != timeline[i - 1].clip]


# --- police -----------------------------------------------------------------------

_FONT_CANDIDATES = (
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
)


def find_font() -> Path:
    """Police système (aucune police n'est embarquée dans le dépôt)."""
    override = os.environ.get("VIDEIA_FONT")
    for candidate in ([override] if override else []) + list(_FONT_CANDIDATES):
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    raise TitleError("aucune police système trouvée (définir VIDEIA_FONT=chemin/vers/police.ttf)")


# --- filtres ----------------------------------------------------------------------


def escape_drawtext(text: str) -> str:
    """Échappe un texte pour `drawtext=text='…'` (apostrophes, deux-points, %, \\)."""
    text = text.replace("\\", "\\\\").replace("%", "\\\\%").replace(":", "\\:")
    return text.replace("'", "'\\\\\\''")


def drawtext_filters(
    lines: Sequence[str], style: TitleStyle, item_duration: float, font: Path
) -> str:
    """Chaîne de filtres `drawtext` (une par ligne) pour le début d'un plan."""
    shown = min(style.duration, item_duration)
    fade = min(0.4, shown / 4)
    alpha = f"if(lt(t,{fade:g}),t/{fade:g},if(gt(t,{shown - fade:g}),({shown:g}-t)/{fade:g},1))"
    _label, horizontal, vertical = POSITIONS[style.position]
    x = {"left": "w*0.04", "center": "(w-text_w)/2", "right": "w-text_w-w*0.04"}[horizontal]
    size = "h*0.05"
    line_h = "h*0.065"
    filters = []
    count = len(lines)
    for i, line in enumerate(lines):
        if vertical == "top":
            y = f"h*0.06+{i}*{line_h}"
        else:
            y = f"h-h*0.08-{count - 1 - i}*{line_h}-text_h"
        font_path = font.as_posix().replace(":", "\\:")
        filters.append(
            f"drawtext=fontfile='{font_path}':text='{escape_drawtext(line)}':fontsize={size}:"
            f"fontcolor=white:box=1:boxcolor=black@0.45:boxborderw=12:x={x}:y={y}:"
            f"alpha='{alpha}':enable='between(t,0,{shown:g})'"
        )
    return ",".join(filters)


# --- géocodage --------------------------------------------------------------------


class Geocoder(Protocol):
    def reverse(self, lat: float, lon: float) -> str | None: ...


def place_name_from_address(address: dict[str, str]) -> str | None:
    """Ville (ou village…) puis pays à partir d'une adresse OpenStreetMap."""
    local = next(
        (
            address[k]
            for k in ("city", "town", "village", "municipality", "hamlet", "county", "state")
            if address.get(k)
        ),
        None,
    )
    country = address.get("country")
    parts = [p for p in (local, country) if p]
    return ", ".join(parts) or None


class NominatimGeocoder:
    """Géocodage inverse OpenStreetMap Nominatim. Envoie les coordonnées à un service externe :
    à n'utiliser qu'avec l'accord explicite de l'utilisateur. Limite : 1 requête/s."""

    URL = "https://nominatim.openstreetmap.org/reverse"

    def __init__(self, fetch: Callable[[str], bytes] | None = None) -> None:
        self._fetch = fetch or self._http

    @staticmethod
    def _http(url: str) -> bytes:
        req = urllib.request.Request(url, headers={"User-Agent": "videia/0.1 (montage video)"})
        with urllib.request.urlopen(req, timeout=10) as resp:  # noqa: S310 - URL fixe https
            return bytes(resp.read())

    def reverse(self, lat: float, lon: float) -> str | None:
        query = urllib.parse.urlencode(
            {
                "format": "jsonv2",
                "lat": f"{lat:.5f}",
                "lon": f"{lon:.5f}",
                "zoom": 10,
                "accept-language": "fr",
            }  # fmt: skip
        )
        try:
            data = json.loads(self._fetch(f"{self.URL}?{query}"))
        except (OSError, ValueError):
            return None
        address = data.get("address") if isinstance(data, dict) else None
        return place_name_from_address(address) if isinstance(address, dict) else None
