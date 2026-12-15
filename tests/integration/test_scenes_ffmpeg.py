# SPDX-License-Identifier: GPL-3.0-or-later
import shutil
import subprocess
from pathlib import Path

import pytest

from videia.core.scenes import detect_scenes

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe absents",
)


def _clip(path: Path, source: str) -> None:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )


def test_detect_scenes_finds_the_cut(tmp_path: Path) -> None:
    a, b, joined = tmp_path / "a.mp4", tmp_path / "b.mp4", tmp_path / "ab.mp4"
    _clip(a, "color=c=red:size=160x120:rate=10:duration=2")
    _clip(b, "color=c=blue:size=160x120:rate=10:duration=2")
    lst = tmp_path / "l.txt"
    lst.write_text(f"file '{a}'\nfile '{b}'\n")
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(lst),
            "-c",
            "copy",
            str(joined),
        ],
        check=True,
    )
    scenes = detect_scenes(joined)
    assert len(scenes) == 2
    assert scenes[0].end == pytest.approx(2.0, abs=0.2)
    assert scenes[1].end == pytest.approx(4.0, abs=0.2)
