# SPDX-License-Identifier: GPL-3.0-or-later
"""Musique de fond (US8) : bibliothèque en ligne, fichier local, crédit de licence.

La piste choisie est téléchargée dans un cache local puis référencée par le projet ; l'export
la boucle si besoin, la coupe à la durée de la vidéo et l'estompe à la fin. Le fournisseur
en ligne (Jamendo, musique sous licences Creative Commons) demande un `client_id` saisi par
l'utilisateur ; il n'est jamais stocké dans le dépôt ni dans le projet.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

AUDIO_EXTENSIONS = frozenset({".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac", ".opus"})
DEFAULT_VOLUME = 0.35
MAX_VOLUME = 2.0


class MusicError(Exception):
    """Recherche, téléchargement ou réglage de musique impossible."""


@dataclass(frozen=True)
class MusicTrack:
    """Résultat de recherche dans une bibliothèque en ligne."""

    id: str
    title: str
    artist: str
    duration: float
    audio_url: str
    license_url: str = ""
    source: str = ""


@dataclass
class Music:
    """Musique du projet : fichier local + informations de crédit."""

    path: Path
    volume: float = DEFAULT_VOLUME
    title: str = ""
    artist: str = ""
    license_url: str = ""
    source: str = ""

    def __post_init__(self) -> None:
        if not 0 <= self.volume <= MAX_VOLUME:
            raise MusicError(f"volume invalide : {self.volume}")

    def credit(self) -> str:
        """Ligne de crédit à mettre dans la description de la vidéo (vide pour un fichier perso)."""
        if not (self.title or self.artist):
            return ""
        parts = [f"Musique : « {self.title} »" if self.title else "Musique"]
        if self.artist:
            parts.append(f"par {self.artist}")
        if self.source:
            parts.append(f"({self.source})")
        if self.license_url:
            parts.append(f"— licence {self.license_url}")
        return " ".join(parts)


class MusicProvider(Protocol):
    def search(self, query: str, limit: int = 20) -> list[MusicTrack]: ...


Fetch = Callable[[str], bytes]


def _http_get(url: str) -> bytes:
    if not url.startswith("https://"):
        raise MusicError("seules les adresses https sont acceptées")
    req = urllib.request.Request(url, headers={"User-Agent": "videia/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - https vérifié
        return bytes(resp.read())


class JamendoProvider:
    """Bibliothèque Jamendo (API v3.0, `client_id` gratuit à créer sur developer.jamendo.com)."""

    URL = "https://api.jamendo.com/v3.0/tracks/"

    def __init__(self, client_id: str, fetch: Fetch | None = None) -> None:
        if not client_id.strip():
            raise MusicError("identifiant d'API Jamendo manquant")
        self._client_id = client_id.strip()
        self._fetch = fetch or _http_get

    def search(self, query: str, limit: int = 20) -> list[MusicTrack]:
        params = urllib.parse.urlencode(
            {
                "client_id": self._client_id,
                "format": "json",
                "limit": limit,
                "search": query,
                "audioformat": "mp32",
                "include": "licenses",
            }  # fmt: skip
        )
        try:
            data = json.loads(self._fetch(f"{self.URL}?{params}"))
        except (OSError, ValueError) as exc:
            raise MusicError(f"recherche de musique impossible : {exc}") from exc
        headers = data.get("headers", {}) if isinstance(data, dict) else {}
        if headers.get("status") not in (None, "success"):
            raise MusicError(f"Jamendo : {headers.get('error_message') or headers.get('status')}")
        tracks: list[MusicTrack] = []
        for r in data.get("results", []) if isinstance(data, dict) else []:
            url = r.get("audiodownload") or r.get("audio")
            if not url or r.get("audiodownload_allowed") is False:
                continue
            tracks.append(
                MusicTrack(
                    id=str(r.get("id", "")),
                    title=str(r.get("name", "")),
                    artist=str(r.get("artist_name", "")),
                    duration=float(r.get("duration") or 0),
                    audio_url=str(url),
                    license_url=str(r.get("license_ccurl", "")),
                    source="Jamendo",
                )
            )
        return tracks


def _safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_")[:60] or "piste"


def download_track(track: MusicTrack, cache_dir: Path, fetch: Fetch | None = None) -> Music:
    """Télécharge la piste dans le cache (écriture atomique, réutilisée si déjà présente)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = (
        cache_dir
        / f"{_safe_name(track.source)}-{_safe_name(track.id)}-{_safe_name(track.title)}.mp3"
    )
    if not dest.is_file() or dest.stat().st_size == 0:
        try:
            data = (fetch or _http_get)(track.audio_url)
        except (OSError, MusicError) as exc:
            raise MusicError(f"téléchargement impossible : {exc}") from exc
        if not data:
            raise MusicError("fichier audio vide")
        tmp = dest.with_name(dest.name + ".part")
        tmp.write_bytes(data)
        tmp.replace(dest)
    return Music(dest, DEFAULT_VOLUME, track.title, track.artist, track.license_url, track.source)


def local_music(path: Path) -> Music:
    """Musique perso (fichier audio du disque), sans crédit."""
    if path.suffix.lower() not in AUDIO_EXTENSIONS or not path.is_file():
        raise MusicError(f"fichier audio non reconnu : {path}")
    return Music(path)


@dataclass(frozen=True)
class AudioMix:
    """Mixage (US12) : volume du son des vidéos et baisse automatique de la musique
    quand les vidéos font du bruit (« ducking »). Le volume de la musique est celui de `Music`."""

    video_volume: float = 1.0
    ducking: bool = False

    def __post_init__(self) -> None:
        if not 0 <= self.video_volume <= MAX_VOLUME:
            raise MusicError(f"volume des vidéos invalide : {self.video_volume}")

    @property
    def neutral(self) -> bool:
        return self.video_volume == 1.0 and not self.ducking
