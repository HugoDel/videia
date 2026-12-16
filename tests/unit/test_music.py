# SPDX-License-Identifier: GPL-3.0-or-later
import json
from pathlib import Path

import pytest

from videia.core.export import PROFILES
from videia.core.music import (
    JamendoProvider,
    Music,
    MusicError,
    MusicTrack,
    download_track,
    local_music,
)
from videia.core.project import Clip, Project, TimelineItem
from videia.core.render import build_render_command

RESULTS = {
    "headers": {"status": "success"},
    "results": [
        {"id": "1", "name": "Calme", "artist_name": "A", "duration": 120,
         "audiodownload": "https://x/1.mp3", "audiodownload_allowed": True,
         "license_ccurl": "https://creativecommons.org/licenses/by/3.0/"},
        {"id": "2", "name": "Interdit", "artist_name": "B", "duration": 90,
         "audiodownload": "https://x/2.mp3", "audiodownload_allowed": False},
        {"id": "3", "name": "Sans url", "artist_name": "C", "duration": 10},
        {"id": "4", "name": "Flux", "artist_name": "D", "duration": "30", "audio": "https://x/4.mp3"},
    ],
}  # fmt: skip


def test_jamendo_search_parses_filters_and_sends_query() -> None:
    seen: list[str] = []

    def fetch(url: str) -> bytes:
        seen.append(url)
        return json.dumps(RESULTS).encode()

    tracks = JamendoProvider("cid123", fetch).search("calme piano", limit=5)
    assert [t.id for t in tracks] == ["1", "4"]  # non téléchargeable et sans url écartés
    assert tracks[0] == MusicTrack(
        "1", "Calme", "A", 120.0, "https://x/1.mp3",
        "https://creativecommons.org/licenses/by/3.0/", "Jamendo",
    )  # fmt: skip
    assert (
        "client_id=cid123" in seen[0] and "search=calme+piano" in seen[0] and "limit=5" in seen[0]
    )


def test_jamendo_requires_client_id_and_reports_errors() -> None:
    with pytest.raises(MusicError):
        JamendoProvider("  ")
    bad = json.dumps({"headers": {"status": "failed", "error_message": "client_id invalide"}})
    with pytest.raises(MusicError, match="client_id invalide"):
        JamendoProvider("x", lambda u: bad.encode()).search("a")

    def offline(url: str) -> bytes:
        raise OSError("hors ligne")

    with pytest.raises(MusicError):
        JamendoProvider("x", offline).search("a")
    with pytest.raises(MusicError):
        JamendoProvider("x", lambda u: b"pas json").search("a")


def test_download_is_cached_atomic_and_carries_credit(tmp_path: Path) -> None:
    calls: list[str] = []

    def fetch(url: str) -> bytes:
        calls.append(url)
        return b"ID3data"

    track = MusicTrack(
        "1", "Mon titre / spécial", "A", 10, "https://x/1.mp3", "https://cc/by", "Jamendo"
    )
    m1 = download_track(track, tmp_path / "cache", fetch)
    m2 = download_track(track, tmp_path / "cache", fetch)
    assert m1.path == m2.path and m1.path.read_bytes() == b"ID3data" and len(calls) == 1
    assert m1.path.parent == tmp_path / "cache" and "/" not in m1.path.name
    assert not list((tmp_path / "cache").glob("*.part"))
    assert "Mon titre" in m1.credit() and "A" in m1.credit() and "https://cc/by" in m1.credit()


def test_download_failures_leave_nothing(tmp_path: Path) -> None:
    track = MusicTrack("1", "t", "a", 1, "https://x/1.mp3", source="S")

    def boom(url: str) -> bytes:
        raise OSError("coupé")

    with pytest.raises(MusicError):
        download_track(track, tmp_path, boom)
    with pytest.raises(MusicError):
        download_track(track, tmp_path, lambda u: b"")
    assert list(tmp_path.iterdir()) == []
    http = MusicTrack("1", "t", "a", 1, "http://x/1.mp3")
    with pytest.raises(MusicError, match="https"):
        download_track(http, tmp_path)


def test_local_music_validation_and_volume_bounds(tmp_path: Path) -> None:
    ok = tmp_path / "a.mp3"
    ok.write_bytes(b"x")
    assert local_music(ok).credit() == ""
    with pytest.raises(MusicError):
        local_music(tmp_path / "absent.mp3")
    (tmp_path / "a.txt").write_text("x")
    with pytest.raises(MusicError):
        local_music(tmp_path / "a.txt")
    with pytest.raises(MusicError):
        Music(ok, volume=5)


def test_render_graph_loops_trims_fades_and_mixes_without_normalisation() -> None:
    clip = Clip(Path("a.mp4"), "h264", 320, 240, 25.0, 10.0, True)
    project = Project("p", [clip], [TimelineItem(0, 0, 4), TimelineItem(0, 5, 9)])
    project.music = Music(Path("song.mp3"), 0.5)
    cmd = build_render_command(project, PROFILES["archivage-av1"], "libsvtav1", Path("o.mp4"))
    assert cmd[cmd.index("-stream_loop") + 1] == "-1"
    assert cmd[cmd.index("-stream_loop") + 3] == "song.mp3"
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "atrim=duration=8.000000" in graph and "volume=0.5" in graph
    assert "afade=t=out:st=6.000000:d=2.000000" in graph
    assert "amix=inputs=2:duration=first" in graph and "normalize=0" in graph
    assert cmd[cmd.index("-map", cmd.index("-map") + 1) + 1] == "[aout]"


def test_audio_mix_validation_and_neutral() -> None:
    from videia.core.music import AudioMix

    assert AudioMix().neutral and not AudioMix(0.5).neutral and not AudioMix(1.0, True).neutral
    with pytest.raises(MusicError):
        AudioMix(-0.1)
    with pytest.raises(MusicError):
        AudioMix(3)


def _mix_graph(video_volume: float, ducking: bool, with_music: bool = True) -> str:
    from videia.core.music import AudioMix

    clip = Clip(Path("a.mp4"), "h264", 320, 240, 25.0, 10.0, True)
    project = Project("p", [clip], [TimelineItem(0, 0, 4)], mix=AudioMix(video_volume, ducking))
    if with_music:
        project.music = Music(Path("s.mp3"))
    cmd = build_render_command(project, PROFILES["archivage-av1"], "libsvtav1", Path("o.mp4"))
    return cmd[cmd.index("-filter_complex") + 1]


def test_mix_graph_gain_ducking_and_no_music_volume() -> None:
    plain = _mix_graph(0.5, False)
    assert "[a]volume=0.5[av]" in plain and "sidechaincompress" not in plain
    duck = _mix_graph(1.0, True)
    assert "asplit=2[av][ak]" in duck and "[m][ak]sidechaincompress" in duck
    assert "[av][md]amix" in duck
    no_music = _mix_graph(0.0, False, with_music=False)
    assert "[a]volume=0[aout]" in no_music
    assert "volume" not in _mix_graph(1.0, False, with_music=False).replace("asetpts", "")
