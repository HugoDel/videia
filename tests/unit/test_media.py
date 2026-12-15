# SPDX-License-Identifier: GPL-3.0-or-later
import json
from pathlib import Path

import pytest

from videia.core.media import (
    MediaProbeError,
    VideoInfo,
    find_videos,
    parse_probe,
)

FFPROBE_AV1 = json.dumps(
    {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "av1",
                "width": 1920,
                "height": 1080,
                "avg_frame_rate": "30000/1001",
            },
            {"codec_type": "audio", "codec_name": "opus"},
        ],
        "format": {"duration": "12.5", "format_name": "matroska,webm"},
    }
)


def test_parse_probe_extracts_video_info() -> None:
    info = parse_probe(Path("a.mkv"), FFPROBE_AV1)
    assert info == VideoInfo(
        path=Path("a.mkv"),
        codec="av1",
        width=1920,
        height=1080,
        fps=pytest.approx(29.97, abs=0.01),
        duration=12.5,
        has_audio=True,
    )


def test_parse_probe_without_video_stream_raises() -> None:
    data = json.dumps({"streams": [{"codec_type": "audio"}], "format": {"duration": "1"}})
    with pytest.raises(MediaProbeError):
        parse_probe(Path("a.mp3"), data)


def test_parse_probe_invalid_json_raises() -> None:
    with pytest.raises(MediaProbeError):
        parse_probe(Path("a.mp4"), "not json")


def test_find_videos_filters_extensions_and_recurses(tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    for name in ["a.mp4", "b.MOV", "sub/c.mkv", "notes.txt", "sub/d.jpg"]:
        (tmp_path / name).write_bytes(b"")
    found = find_videos([tmp_path])
    assert [p.name for p in found] == ["a.mp4", "b.MOV", "c.mkv"]


def test_find_videos_accepts_files_and_dedupes(tmp_path: Path) -> None:
    f = tmp_path / "a.mp4"
    f.write_bytes(b"")
    assert find_videos([f, tmp_path]) == [f]


def test_find_videos_dedupes_relative_absolute_and_symlink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    f = tmp_path / "a.mp4"
    f.write_bytes(b"")
    link = tmp_path / "lien.mp4"
    try:
        link.symlink_to(f)
    except (OSError, NotImplementedError):
        link = None  # type: ignore[assignment]  # symlinks indisponibles (Windows sans droit)
    monkeypatch.chdir(tmp_path)
    sources = [Path("a.mp4"), f, tmp_path / "." / "a.mp4"] + ([link] if link else [])
    assert len(find_videos(sources)) == 1
