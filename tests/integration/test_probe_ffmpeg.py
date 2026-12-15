# SPDX-License-Identifier: GPL-3.0-or-later
import shutil
import subprocess
from pathlib import Path

import pytest

from videia.core.media import probe_video

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe absents",
)


def test_probe_real_file(tmp_path: Path) -> None:
    out = tmp_path / "t.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1:size=320x240:rate=10",
            "-f",
            "lavfi",
            "-i",
            "sine=duration=1",
            "-shortest",
            str(out),
        ],
        check=True,
    )
    info = probe_video(out)
    assert (info.width, info.height) == (320, 240)
    assert info.has_audio
    assert info.duration == pytest.approx(1.0, abs=0.2)
