# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from videia.core.export import PROFILES, ExportError
from videia.core.project import Clip, Project, TimelineItem
from videia.core.render import build_render_command


def _clip(name: str, w: int, h: int, audio: bool = True, proxy: str | None = None) -> Clip:
    return Clip(Path(name), "h264", w, h, 25.0, 10.0, audio, Path(proxy) if proxy else None)


def _project() -> Project:
    clips = [_clip("a.mp4", 1920, 1080, proxy="a.proxy.mov"), _clip("b.mp4", 640, 480, False)]
    tl = [TimelineItem(0, 1.0, 3.0), TimelineItem(1, 0.0, 2.5), TimelineItem(0, 5.0, 6.0)]
    return Project("p", clips, tl)


def _cmd() -> list[str]:
    return build_render_command(_project(), PROFILES["archivage-av1"], "libsvtav1", Path("o.mp4"))


def test_inputs_are_originals_trimmed_in_timeline_order() -> None:
    cmd = _cmd()
    inputs = [cmd[i + 1] for i, a in enumerate(cmd) if a == "-i"]
    assert inputs[0] == "a.mp4" and inputs[1] == "b.mp4"
    assert inputs[2].startswith("anullsrc") and inputs[3] == "a.mp4"
    assert not any("proxy" in a for a in cmd)
    assert cmd.count("-ss") == 3 and cmd.count("-t") >= 3
    assert cmd[cmd.index("-ss") + 1] == "1.000000"


def test_clip_without_audio_gets_silence_source() -> None:
    cmd = _cmd()
    assert any(a.startswith("anullsrc") for a in cmd)


def test_graph_concatenates_all_items_and_maps_outputs() -> None:
    cmd = _cmd()
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "concat=n=3:v=1:a=1" in graph
    assert cmd[cmd.index("-map") + 1] == "[v]"
    assert "[a]" in cmd


def test_output_size_is_capped_by_profile_and_even() -> None:
    cmd = build_render_command(_project(), PROFILES["whatsapp"], "libopenh264", Path("o.mp4"))
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "scale=1280:720" in graph  # 720p max, ratio de la première source (16:9)


def test_output_is_never_upscaled() -> None:
    project = Project("p", [_clip("s.mp4", 320, 240)], [TimelineItem(0, 0.0, 2.0)])
    cmd = build_render_command(project, PROFILES["archivage-av1"], "libsvtav1", Path("o.mp4"))
    assert "scale=320:240" in cmd[cmd.index("-filter_complex") + 1]


def test_empty_timeline_raises() -> None:
    with pytest.raises(ExportError):
        build_render_command(
            Project("p", [_clip("a.mp4", 10, 10)], []),
            PROFILES["archivage-av1"],
            "libsvtav1",
            Path("o.mp4"),
        )
