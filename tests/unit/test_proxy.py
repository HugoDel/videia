# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from videia.core.media import VideoInfo
from videia.core.proxy import (
    InsufficientDiskSpaceError,
    ProxyCache,
    build_proxy_command,
    check_disk_space,
    estimate_proxy_bytes,
)


def _info(path: Path, duration: float = 10.0, fps: float = 25.0, audio: bool = True) -> VideoInfo:
    return VideoInfo(path, "hevc", 3840, 2160, fps, duration, audio)


def test_command_is_dnxhr_lb_720p(tmp_path: Path) -> None:
    cmd = build_proxy_command(_info(tmp_path / "a.mp4"), tmp_path / "out.mov")
    joined = " ".join(cmd)
    assert cmd[0] == "ffmpeg"
    assert "scale=-2:720" in joined
    assert "-c:v dnxhd" in joined
    assert "-profile:v dnxhr_lb" in joined
    assert "format=yuv422p" in joined
    assert "-c:a pcm_s16le" in joined
    assert cmd[-1] == str(tmp_path / "out.mov")


def test_command_without_audio_drops_audio(tmp_path: Path) -> None:
    cmd = build_proxy_command(_info(tmp_path / "a.mp4", audio=False), tmp_path / "o.mov")
    assert "-an" in cmd
    assert "pcm_s16le" not in cmd


def test_estimate_scales_with_duration_and_fps() -> None:
    base = estimate_proxy_bytes(10.0, 25.0)
    assert base > 0
    assert estimate_proxy_bytes(20.0, 25.0) > 1.9 * base
    assert estimate_proxy_bytes(10.0, 50.0) > estimate_proxy_bytes(10.0, 25.0)


def test_check_disk_space(tmp_path: Path) -> None:
    check_disk_space(tmp_path, 1)
    with pytest.raises(InsufficientDiskSpaceError):
        check_disk_space(tmp_path, 10**18)


def test_cache_path_stable_and_distinct(tmp_path: Path) -> None:
    src_a = tmp_path / "a.mp4"
    src_b = tmp_path / "b.mp4"
    src_a.write_bytes(b"aaa")
    src_b.write_bytes(b"bbb")
    cache = ProxyCache(tmp_path / "cache")
    assert cache.proxy_path(src_a) == cache.proxy_path(src_a)
    assert cache.proxy_path(src_a) != cache.proxy_path(src_b)
    assert cache.proxy_path(src_a).suffix == ".mov"


def test_cache_invalidated_when_source_changes(tmp_path: Path) -> None:
    src = tmp_path / "a.mp4"
    src.write_bytes(b"aaa")
    cache = ProxyCache(tmp_path / "cache")
    before = cache.proxy_path(src)
    src.write_bytes(b"aaaa-modified")
    assert cache.proxy_path(src) != before


def test_existing_returns_link_only_when_proxy_exists(tmp_path: Path) -> None:
    src = tmp_path / "a.mp4"
    src.write_bytes(b"aaa")
    cache = ProxyCache(tmp_path / "cache")
    assert cache.existing(src) is None
    proxy = cache.proxy_path(src)
    proxy.parent.mkdir(parents=True)
    proxy.write_bytes(b"x")
    link = cache.existing(src)
    assert link is not None
    assert link.original == src
    assert link.proxy == proxy


def test_generate_skips_when_cached(tmp_path: Path) -> None:
    src = tmp_path / "a.mp4"
    src.write_bytes(b"aaa")
    cache = ProxyCache(tmp_path / "cache")
    proxy = cache.proxy_path(src)
    proxy.parent.mkdir(parents=True)
    proxy.write_bytes(b"x")
    calls: list[list[str]] = []
    link = cache.generate(_info(src), run=lambda c: calls.append(c))
    assert calls == []
    assert link.proxy == proxy


def test_generate_runs_ffmpeg_and_publishes_atomically(tmp_path: Path) -> None:
    src = tmp_path / "a.mp4"
    src.write_bytes(b"aaa")
    cache = ProxyCache(tmp_path / "cache")
    seen: list[list[str]] = []

    def fake_run(cmd: list[str]) -> None:
        seen.append(cmd)
        Path(cmd[-1]).write_bytes(b"proxy")

    link = cache.generate(_info(src), run=fake_run)
    assert len(seen) == 1
    assert Path(seen[0][-1]) != link.proxy  # écrit dans un fichier temporaire
    assert link.proxy.read_bytes() == b"proxy"
    assert link.original == src


def test_failed_ffmpeg_publishes_nothing_and_cleans_temp(tmp_path: Path) -> None:
    from videia.core.proxy import ProxyError

    src = tmp_path / "a.mp4"
    src.write_bytes(b"aaa")
    cache = ProxyCache(tmp_path / "cache")

    def failing_run(cmd: list[str]) -> None:
        Path(cmd[-1]).write_bytes(b"partiel")
        raise ProxyError("boom")

    with pytest.raises(ProxyError):
        cache.generate(_info(src), run=failing_run)
    assert cache.existing(src) is None
    assert list((tmp_path / "cache").iterdir()) == []


def test_generate_refuses_when_disk_too_small(tmp_path: Path, monkeypatch) -> None:
    import videia.core.proxy as proxy_mod

    src = tmp_path / "a.mp4"
    src.write_bytes(b"aaa")
    monkeypatch.setattr(proxy_mod, "_DISK_MARGIN", 10**18)
    calls: list[list[str]] = []
    with pytest.raises(InsufficientDiskSpaceError):
        ProxyCache(tmp_path / "cache").generate(_info(src), run=calls.append)
    assert calls == []
