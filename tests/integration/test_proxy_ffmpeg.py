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


def _make(path: Path, size: str, fps: int, audio: bool, codec: str = "libx264") -> None:
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=d=2:s={size}:r={fps}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", "sine=d=2"]
    subprocess.run([*cmd, "-c:v", codec, "-pix_fmt", "yuv420p", "-shortest", str(path)], check=True)


@pytest.mark.parametrize(
    ("name", "size", "fps", "audio"),
    [
        ("sans audio.mp4", "1920x1080", 30, False),
        ("portrait.mov", "1080x1920", 25, True),
        ("deja-petit.mkv", "640x360", 24, True),
    ],
)
def test_proxy_variants(tmp_path: Path, name: str, size: str, fps: int, audio: bool) -> None:
    src = tmp_path / name
    _make(src, size, fps, audio)
    info = probe_video(src)
    link = ProxyCache(tmp_path / "cache").generate(info)
    out = probe_video(link.proxy)
    assert (out.codec, out.height) == ("dnxhd", 720)
    assert out.has_audio is audio
    assert abs(out.duration - info.duration) <= 1 / info.fps + 0.05
    assert link.original == src
    assert probe_video(src) == info  # l'original n'est pas modifié


def test_proxy_regenerated_when_source_changes(tmp_path: Path) -> None:
    src = tmp_path / "a.mp4"
    _make(src, "640x360", 25, False)
    cache = ProxyCache(tmp_path / "cache")
    first = cache.generate(probe_video(src)).proxy
    _make(src, "320x180", 25, False)  # source remplacée
    second = cache.generate(probe_video(src)).proxy
    assert second != first
    assert second.is_file()
