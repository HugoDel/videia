# SPDX-License-Identifier: GPL-3.0-or-later
"""Import vidéo (US1) : découverte des fichiers et lecture des métadonnées via ffprobe."""

from __future__ import annotations

import json
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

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


def parse_probe(path: Path, ffprobe_json: str) -> VideoInfo:
    try:
        data = json.loads(ffprobe_json)
    except json.JSONDecodeError as exc:
        raise MediaProbeError(f"sortie ffprobe invalide pour {path}") from exc
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise MediaProbeError(f"aucun flux vidéo dans {path}")
    return VideoInfo(
        path=path,
        codec=video.get("codec_name", "unknown"),
        width=int(video.get("width", 0)),
        height=int(video.get("height", 0)),
        fps=_fps(video.get("avg_frame_rate", "0/1")),
        duration=float(data.get("format", {}).get("duration", 0.0)),
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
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
