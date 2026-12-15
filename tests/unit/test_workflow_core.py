# SPDX-License-Identifier: GPL-3.0-or-later
"""Logique sans Qt utilisée par l'UI : plan de proxies, conversion projet, export d'un fichier."""

from pathlib import Path

import pytest

from videia.core.export import ExportError, NoEncoderError, export_file, get_profile
from videia.core.media import VideoInfo
from videia.core.project import Project, project_from_videos, videos_from_project
from videia.core.proxy import ProxyCache, format_bytes, plan_proxies


def _info(path: Path, duration: float = 10.0) -> VideoInfo:
    return VideoInfo(path, "hevc", 3840, 2160, 30.0, duration, True)


def test_format_bytes() -> None:
    assert format_bytes(512) == "512 o"
    assert format_bytes(1536) == "1.5 Ko"
    assert format_bytes(5 * 1024**3) == "5.0 Go"


def test_plan_skips_videos_with_existing_proxy(tmp_path: Path) -> None:
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    cache = ProxyCache(tmp_path / "cache")
    cache.directory.mkdir()
    cache.proxy_path(a).write_bytes(b"p")
    plan = plan_proxies(cache, [_info(a), _info(b)])
    assert [v.path for v in plan.todo] == [b]
    assert plan.existing == {a: cache.proxy_path(a)}
    assert plan.needed_bytes > 0
    assert plan.free_bytes > 0


def test_project_roundtrip_conversion(tmp_path: Path) -> None:
    a = tmp_path / "a.mp4"
    proxy = tmp_path / "a.mov"
    project = project_from_videos("p", [_info(a)], {a: proxy})
    assert isinstance(project, Project)
    assert project.clips[0].edit_path == proxy
    assert project.clips[0].export_path == a
    videos, proxies = videos_from_project(project)
    assert videos == [_info(a)]
    assert proxies == {a: proxy}


def test_export_file_runs_ffmpeg_with_chosen_encoder(tmp_path: Path) -> None:
    calls: list[list[str]] = []
    profile = get_profile("archivage-av1")
    export_file(
        profile,
        tmp_path / "in.mp4",
        tmp_path / "out.mp4",
        encoders={"libsvtav1"},
        works=lambda _e: True,
        run=calls.append,
    )
    assert "libsvtav1" in calls[0]
    assert str(tmp_path / "in.mp4") in calls[0]


def test_export_file_without_encoder(tmp_path: Path) -> None:
    with pytest.raises(NoEncoderError):
        export_file(
            get_profile("whatsapp"),
            tmp_path / "in.mp4",
            tmp_path / "out.mp4",
            encoders=set(),
            works=lambda _e: True,
            run=lambda _c: None,
        )


def test_export_file_ffmpeg_failure(tmp_path: Path) -> None:
    def boom(_cmd: list[str]) -> None:
        raise OSError("nope")

    with pytest.raises(ExportError):
        export_file(
            get_profile("archivage-av1"),
            tmp_path / "in.mp4",
            tmp_path / "out.mp4",
            encoders={"libsvtav1"},
            works=lambda _e: True,
            run=boom,
        )
