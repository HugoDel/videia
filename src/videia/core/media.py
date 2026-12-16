# SPDX-License-Identifier: GPL-3.0-or-later
"""Import vidéo (US1) : découverte des fichiers et lecture des métadonnées via ffprobe."""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

VIDEO_EXTENSIONS = frozenset({".mp4", ".mov", ".mkv"})


class MediaProbeError(Exception):
    """Fichier illisible ou sans flux vidéo."""


@dataclass(frozen=True)
class VideoInfo:
    path: Path
    codec: str
    width: int
    height: int
    fps: float
    duration: float
    has_audio: bool
    shot_at: str | None = None  # date de prise de vue, ISO 8601 (tag creation_time)
    lat: float | None = None  # position GPS si la caméra l'a enregistrée
    lon: float | None = None


def find_videos(sources: Iterable[Path]) -> list[Path]:
    """Fichiers vidéo (MP4/MOV/MKV) des fichiers et dossiers donnés, sans doublon, triés."""
    found: dict[Path, Path] = {}  # chemin résolu -> premier chemin rencontré
    for src in sources:
        candidates = sorted(src.rglob("*")) if src.is_dir() else [src]
        for p in candidates:
            if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS:
                found.setdefault(p.resolve(), p)
    return sorted(found.values(), key=lambda p: (str(p.parent), p.name.lower()))


def _fps(rate: str) -> float:
    try:
        return float(Fraction(rate))
    except (ValueError, ZeroDivisionError):
        return 0.0


_ISO6709 = re.compile(r"^([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)")


def parse_location(value: str) -> tuple[float, float] | None:
    """Position ISO 6709 (« +48.8584+002.2945/ ») -> (latitude, longitude)."""
    m = _ISO6709.match(value.strip())
    if not m:
        return None
    lat, lon = float(m.group(1)), float(m.group(2))
    return (lat, lon) if -90 <= lat <= 90 and -180 <= lon <= 180 else None


def _tags(data: dict[str, Any], video: dict[str, Any]) -> dict[str, str]:
    tags: dict[str, str] = {}
    for source in (data.get("format", {}), video):
        for key, value in (source.get("tags") or {}).items():
            tags.setdefault(key.lower(), str(value))
    return tags


def parse_probe(path: Path, ffprobe_json: str) -> VideoInfo:
    try:
        data = json.loads(ffprobe_json)
    except json.JSONDecodeError as exc:
        raise MediaProbeError(f"sortie ffprobe invalide pour {path}") from exc
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise MediaProbeError(f"aucun flux vidéo dans {path}")
    tags = _tags(data, video)
    position = next(
        (
            pos
            for key in ("location", "com.apple.quicktime.location.iso6709")
            if key in tags and (pos := parse_location(tags[key]))
        ),
        None,
    )
    return VideoInfo(
        path=path,
        codec=video.get("codec_name", "unknown"),
        width=int(video.get("width", 0)),
        height=int(video.get("height", 0)),
        fps=_fps(video.get("avg_frame_rate", "0/1")),
        duration=float(data.get("format", {}).get("duration", 0.0)),
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
        shot_at=tags.get("creation_time") or None,
        lat=position[0] if position else None,
        lon=position[1] if position else None,
    )


def probe_video(path: Path, ffprobe: str = "ffprobe") -> VideoInfo:
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    try:
        out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise MediaProbeError(f"ffprobe a échoué sur {path}") from exc
    return parse_probe(path, out)
