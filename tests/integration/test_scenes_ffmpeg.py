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


def _concat(parts: list[Path], out: Path, with_audio: bool = False) -> None:
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst)]
    if with_audio:
        cmd += ["-f", "lavfi", "-i", "sine=d=6", "-c:a", "aac", "-shortest"]
    subprocess.run([*cmd, "-c:v", "copy", str(out)], check=True)


def test_detect_three_distinct_scenes_in_mkv_with_audio(tmp_path: Path) -> None:
    sources = [
        "testsrc2=d=2:s=160x120:r=10",
        "mandelbrot=s=160x120:r=10:end_scale=0.01,trim=duration=2",
        "color=c=green:s=160x120:r=10:d=2",
    ]
    parts = []
    for i, src in enumerate(sources):
        p = tmp_path / f"p{i}.mp4"
        _clip(p, src)
        parts.append(p)
    joined = tmp_path / "abc.mkv"
    _concat(parts, joined, with_audio=True)
    scenes = detect_scenes(joined)
    assert len(scenes) == 3
    assert [s.index for s in scenes] == [0, 1, 2]
    assert scenes[0].start == 0.0
    assert all(a.end == b.start for a, b in zip(scenes, scenes[1:], strict=False))


def test_no_false_cut_on_continuous_motion(tmp_path: Path) -> None:
    clip = tmp_path / "motion.mp4"
    _clip(clip, "testsrc2=d=6:s=160x120:r=10")
    assert len(detect_scenes(clip)) == 1


def test_min_duration_filters_short_scene(tmp_path: Path) -> None:
    a, b, c, joined = (tmp_path / n for n in ("a.mp4", "b.mp4", "c.mp4", "j.mp4"))
    _clip(a, "color=c=red:size=160x120:rate=10:duration=2")
    _clip(b, "color=c=blue:size=160x120:rate=10:duration=0.5")
    _clip(c, "color=c=green:size=160x120:rate=10:duration=2")
    _concat([a, b, c], joined)
    assert len(detect_scenes(joined, min_duration=1.0)) == 2
    assert len(detect_scenes(joined, min_duration=0.2)) == 3


def test_unreadable_file_raises_explicit_error(tmp_path: Path) -> None:
    from videia.core.media import MediaProbeError

    bad = tmp_path / "bad.mp4"
    bad.write_text("pas une vidéo")
    with pytest.raises(MediaProbeError):
        detect_scenes(bad)


def test_missing_ffmpeg_raises_scene_detection_error(tmp_path: Path) -> None:
    from videia.core.scenes import SceneDetectionError

    clip = tmp_path / "a.mp4"
    _clip(clip, "color=c=red:size=160x120:rate=10:duration=1")
    with pytest.raises(SceneDetectionError):
        detect_scenes(clip, ffmpeg="ffmpeg-inexistant")
