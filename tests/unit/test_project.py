# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from videia.core.project import (
    Clip,
    Project,
    ProjectError,
    TimelineItem,
    load_project,
    save_project,
)


def _project(tmp_path: Path) -> Project:
    clip = Clip(
        path=tmp_path / "rushs" / "a.mp4",
        codec="hevc",
        width=3840,
        height=2160,
        fps=29.97,
        duration=12.5,
        has_audio=True,
        proxy_path=tmp_path / "proxies" / "a.mov",
    )
    return Project(name="Vacances", clips=[clip], timeline=[TimelineItem(0, 1.0, 4.5)])


def test_roundtrip(tmp_path: Path) -> None:
    f = tmp_path / "p.videia.json"
    p = _project(tmp_path)
    save_project(p, f)
    assert load_project(f) == p


def test_paths_relative_when_possible(tmp_path: Path) -> None:
    f = tmp_path / "p.videia.json"
    save_project(_project(tmp_path), f)
    text = f.read_text(encoding="utf-8")
    assert '"rushs/a.mp4"' in text
    assert str(tmp_path) not in text


def test_project_moved_keeps_links(tmp_path: Path) -> None:
    f = tmp_path / "p.videia.json"
    save_project(_project(tmp_path), f)
    moved = tmp_path / "ailleurs" / "p.videia.json"
    moved.parent.mkdir()
    f.rename(moved)
    loaded = load_project(moved)
    assert loaded.clips[0].path == tmp_path / "ailleurs" / "rushs" / "a.mp4"


def test_proxy_optional(tmp_path: Path) -> None:
    p = _project(tmp_path)
    p.clips[0].proxy_path = None
    f = tmp_path / "p.json"
    save_project(p, f)
    assert load_project(f).clips[0].proxy_path is None


def test_edit_and_export_paths(tmp_path: Path) -> None:
    c = _project(tmp_path).clips[0]
    assert c.edit_path == c.proxy_path
    assert c.export_path == c.path
    c.proxy_path = None
    assert c.edit_path == c.path


def test_invalid_json(tmp_path: Path) -> None:
    f = tmp_path / "p.json"
    f.write_text("{pas du json", encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(f)


def test_missing_file(tmp_path: Path) -> None:
    with pytest.raises(ProjectError):
        load_project(tmp_path / "absent.json")


def test_unsupported_version(tmp_path: Path) -> None:
    f = tmp_path / "p.json"
    f.write_text('{"version": 99, "name": "x", "clips": [], "timeline": []}', encoding="utf-8")
    with pytest.raises(ProjectError, match="version"):
        load_project(f)


def test_missing_field(tmp_path: Path) -> None:
    f = tmp_path / "p.json"
    f.write_text('{"version": 1, "name": "x", "clips": [{}], "timeline": []}', encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(f)


def test_timeline_index_out_of_range(tmp_path: Path) -> None:
    f = tmp_path / "p.json"
    f.write_text(
        '{"version": 1, "name": "x", "clips": [], "timeline": [{"clip": 0, "start": 0, "end": 1}]}',
        encoding="utf-8",
    )
    with pytest.raises(ProjectError):
        load_project(f)
