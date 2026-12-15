# SPDX-License-Identifier: GPL-3.0-or-later
"""Détection de scènes (US2) via le filtre `scene` de ffmpeg."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from videia.core.media import probe_video

DEFAULT_THRESHOLD = 0.3
DEFAULT_MIN_DURATION = 1.0

_PTS_TIME = re.compile(r"showinfo.*pts_time:\s*([0-9.]+)")


class SceneDetectionError(Exception):
    """ffmpeg a échoué pendant la détection."""


@dataclass(frozen=True)
class Scene:
    index: int
    start: float
    end: float

    @property
    def duration(self) -> float:
        return self.end - self.start


def parse_showinfo(stderr: str) -> list[float]:
    """Instants de coupure (s) lus dans la sortie du filtre showinfo."""
    return [float(m.group(1)) for m in _PTS_TIME.finditer(stderr)]


def build_scenes(
    cuts: list[float], duration: float, min_duration: float = DEFAULT_MIN_DURATION
) -> list[Scene]:
    """Scènes contiguës sur [0, duration] ; ignore les coupures créant une scène trop courte."""
    bounds = [0.0]
    for cut in sorted(cuts):
        if cut - bounds[-1] >= min_duration and duration - cut >= min_duration:
            bounds.append(cut)
    bounds.append(duration)
    return [Scene(i, s, e) for i, (s, e) in enumerate(zip(bounds, bounds[1:], strict=False))]


def detect_scenes(
    path: Path,
    threshold: float = DEFAULT_THRESHOLD,
    min_duration: float = DEFAULT_MIN_DURATION,
    ffmpeg: str = "ffmpeg",
    ffprobe: str = "ffprobe",
) -> list[Scene]:
    info = probe_video(path, ffprobe)
    cmd = [
        ffmpeg,
        "-nostdin",
        "-i",
        str(path),
        "-an",
        "-vf",
        f"select='gt(scene,{threshold})',showinfo",
        "-f",
        "null",
        "-",
    ]
    try:
        res = subprocess.run(cmd, check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SceneDetectionError(f"ffmpeg a échoué sur {path}") from exc
    return build_scenes(parse_showinfo(res.stderr), info.duration, min_duration)
