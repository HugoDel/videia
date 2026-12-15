# SPDX-License-Identifier: GPL-3.0-or-later
"""Génération de petits médias réels avec ffmpeg, partagée par les tests d'acceptation."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

# En CI, un ffmpeg absent doit faire échouer les tests, pas les ignorer silencieusement.
requires_ffmpeg = pytest.mark.skipif(
    (shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None)
    and not os.environ.get("CI"),
    reason="ffmpeg/ffprobe absents",
)

# Trois contenus visuellement très différents -> coupures de scène franches.
SCENE_SOURCES = (
    "testsrc2=d={d}:s={s}:r={r}",
    "mandelbrot=s={s}:r={r}:end_scale=0.01,trim=duration={d}",
    "color=c=green:s={s}:r={r}:d={d}",
)


def run_ffmpeg(*args: str) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True, capture_output=True)


def make_clip(
    path: Path,
    source: str = "testsrc2=d=2:s=320x240:r=25",
    *,
    audio: bool = True,
    vcodec: str | None = None,
) -> Path:
    args = ["-f", "lavfi", "-i", source]
    if audio:
        args += ["-f", "lavfi", "-i", "sine=d=30"]
    if vcodec:
        args += ["-c:v", vcodec]
    if vcodec == "libaom-av1":
        args += ["-cpu-used", "8"]
    run_ffmpeg(*args, "-pix_fmt", "yuv420p", "-shortest", str(path))
    return path


def make_three_scene_video(
    path: Path, *, size: str = "320x180", fps: int = 25, seconds: int = 2
) -> Path:
    """Vidéo de 3 scènes de `seconds` s chacune, avec audio. Coupures à seconds et 2*seconds."""
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, tpl in enumerate(SCENE_SOURCES):
            p = Path(tmp) / f"part{i}.mp4"
            make_clip(p, tpl.format(d=seconds, s=size, r=fps), audio=False, vcodec="libx264")
            parts.append(p)
        lst = Path(tmp) / "list.txt"
        lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts))
        run_ffmpeg(
            "-f", "concat", "-safe", "0", "-i", str(lst),
            "-f", "lavfi", "-i", f"sine=d={seconds * 3}",
            "-c:v", "copy", "-c:a", "aac", "-shortest", str(path),
        )  # fmt: skip
    return path
