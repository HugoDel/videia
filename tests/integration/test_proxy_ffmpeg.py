# SPDX-License-Identifier: GPL-3.0-or-later
import shutil
import subprocess
from pathlib import Path

import pytest

from videia.core.media import probe_video
from videia.core.proxy import ProxyCache

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe absents",
)


def test_generate_real_proxy(tmp_path: Path) -> None:
    src = tmp_path / "src.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=duration=2:size=1920x1080:rate=25",
         "-f", "lavfi", "-i", "sine=duration=2", "-shortest", str(src)],
        check=True,
    )  # fmt: skip
    info = probe_video(src)
    cache = ProxyCache(tmp_path / "cache")
    link = cache.generate(info)
    out = probe_video(link.proxy)
    assert out.codec == "dnxhd"
    assert out.height == 720
    assert out.has_audio
    assert abs(out.duration - info.duration) <= 1 / info.fps + 0.05
    mtime = link.proxy.stat().st_mtime_ns
    assert cache.generate(info).proxy.stat().st_mtime_ns == mtime  # non régénéré
