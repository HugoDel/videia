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


def test_moved_project_keeps_proxy_link_and_export_on_original(tmp_path: Path) -> None:
    f = tmp_path / "p.videia.json"
    save_project(_project(tmp_path), f)
    moved = tmp_path / "ailleurs" / "p.videia.json"
    moved.parent.mkdir()
    f.rename(moved)
    clip = load_project(moved).clips[0]
    assert clip.proxy_path == tmp_path / "ailleurs" / "proxies" / "a.mov"
    assert clip.edit_path == clip.proxy_path
    assert clip.export_path == tmp_path / "ailleurs" / "rushs" / "a.mp4"


def test_roundtrip_several_clips_and_timeline_order(tmp_path: Path) -> None:
    def clip(name: str, proxy: bool) -> Clip:
        return Clip(
            tmp_path / name, "av1", 1920, 1080, 25.0, 10.0, False,
            tmp_path / f"{name}.proxy.mov" if proxy else None,
        )  # fmt: skip

    p = Project(
        "multi",
        [clip("a.mkv", True), clip("b.mkv", False)],
        [TimelineItem(1, 0.0, 2.0), TimelineItem(0, 3.0, 5.5), TimelineItem(1, 4.0, 9.0)],
    )
    f = tmp_path / "p.json"
    save_project(p, f)
    assert load_project(f) == p


def test_save_overwrites_and_is_valid_utf8_json(tmp_path: Path) -> None:
    f = tmp_path / "p.json"
    p = _project(tmp_path)
    p.name = "Été à la mer"
    save_project(p, f)
    save_project(p, f)
    assert load_project(f).name == "Été à la mer"


@pytest.mark.parametrize("start,end", [(2.0, 1.0), (1.0, 1.0), (-1.0, 2.0), (0.0, 99.0)])
def test_invalid_timeline_range_rejected(tmp_path: Path, start: float, end: float) -> None:
    p = _project(tmp_path)  # durée du clip : 12.5 s
    p.timeline = [TimelineItem(0, start, end)]
    f = tmp_path / "p.json"
    save_project(p, f)
    with pytest.raises(ProjectError):
        load_project(f)


@pytest.mark.parametrize("clips", ["null", "{}", "[1]", '["x"]'])
def test_malformed_clips_raise_project_error(tmp_path: Path, clips: str) -> None:
    f = tmp_path / "p.json"
    f.write_text(f'{{"version": 1, "name": "x", "clips": {clips}, "timeline": []}}')
    with pytest.raises(ProjectError):
        load_project(f)


def test_directory_instead_of_file(tmp_path: Path) -> None:
    with pytest.raises(ProjectError):
        load_project(tmp_path)


def test_transition_roundtrip_and_legacy_default(tmp_path: Path) -> None:
    import json

    from videia.core.transitions import Transition

    project = _project(tmp_path)
    project.transition = Transition("fadeblack", 1.2)
    file = tmp_path / "p.json"
    save_project(project, file)
    assert load_project(file).transition == Transition("fadeblack", 1.2)
    data = json.loads(file.read_text(encoding="utf-8"))
    del data["transition"]
    file.write_text(json.dumps(data), encoding="utf-8")
    assert load_project(file).transition == Transition("none")
    data["transition"] = {"kind": "spirale"}
    file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(file)


def test_titles_and_clip_metadata_roundtrip(tmp_path: Path) -> None:
    import json

    from videia.core.titles import TitleStyle

    project = _project(tmp_path)
    c = project.clips[0]
    c.shot_at, c.lat, c.lon, c.place = "2026-07-14T10:00:00Z", 45.7, 4.8, "Lyon"
    project.titles = TitleStyle("top-left", True, 2.5)
    file = tmp_path / "p.json"
    save_project(project, file)
    assert load_project(file) == project
    data = json.loads(file.read_text(encoding="utf-8"))
    del data["titles"]
    for k in ("shot_at", "lat", "lon", "place"):
        del data["clips"][0][k]
    file.write_text(json.dumps(data), encoding="utf-8")
    old = load_project(file)
    assert old.titles is None and old.clips[0].place is None
    data["titles"] = {"position": "nulle-part"}
    file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(file)


def test_music_roundtrip_relative_path_and_legacy(tmp_path: Path) -> None:
    import json

    from videia.core.music import Music

    project = _project(tmp_path)
    (tmp_path / "musique").mkdir()
    song = tmp_path / "musique" / "s.mp3"
    song.write_bytes(b"x")
    project.music = Music(song, 0.2, "Titre", "Artiste", "https://cc/by", "Jamendo")
    file = tmp_path / "p.json"
    save_project(project, file)
    data = json.loads(file.read_text(encoding="utf-8"))
    assert data["music"]["path"] == "musique/s.mp3"
    assert load_project(file).music == project.music
    data["music"] = None
    file.write_text(json.dumps(data), encoding="utf-8")
    assert load_project(file).music is None
    data["music"] = {"path": "musique/s.mp3", "volume": 9}
    file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(file)


def test_mix_roundtrip_and_legacy_default(tmp_path: Path) -> None:
    import json

    from videia.core.music import AudioMix

    project = _project(tmp_path)
    project.mix = AudioMix(0.4, True)
    file = tmp_path / "p.json"
    save_project(project, file)
    assert load_project(file).mix == AudioMix(0.4, True)
    data = json.loads(file.read_text(encoding="utf-8"))
    del data["mix"]
    file.write_text(json.dumps(data), encoding="utf-8")
    assert load_project(file).mix == AudioMix()
    data["mix"] = {"video_volume": 7}
    file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(file)
