# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from videia.core.export import (
    PROFILES,
    NoEncoderError,
    build_command,
    get_profile,
    parse_encoders,
    pick_encoder,
)

ENCODERS_OUT = """Encoders:
 V..... = Video
 ------
 V....D libsvtav1            SVT-AV1(Scalable Video Technology for AV1) (codec av1)
 V....D av1_qsv              AV1 (Intel Quick Sync Video acceleration) (codec av1)
 V....D h264_qsv             H.264 / AVC (Intel Quick Sync Video acceleration) (codec h264)
 A....D aac                  AAC (Advanced Audio Coding)
"""


def test_parse_encoders():
    assert parse_encoders(ENCODERS_OUT) == {"libsvtav1", "av1_qsv", "h264_qsv", "aac"}


def test_profiles_expected():
    assert {"whatsapp", "partage-hd", "archivage-hd", "archivage-av1"} <= set(PROFILES)
    assert PROFILES["whatsapp"].codec == "h264"
    assert PROFILES["archivage-av1"].codec == "av1"
    assert PROFILES["whatsapp"].max_height == 720
    assert all(p.video_kbps > 0 and p.audio_kbps > 0 for p in PROFILES.values())


def test_get_profile_unknown():
    with pytest.raises(KeyError):
        get_profile("inconnu")


def test_pick_encoder_av1_prefers_software_svt():
    assert pick_encoder("av1", {"libsvtav1", "av1_qsv"}) == "libsvtav1"


def test_pick_encoder_h264_hardware_only_in_lgpl_build():
    assert pick_encoder("h264", {"h264_qsv", "aac"}) == "h264_qsv"


def test_pick_encoder_never_libx264():
    with pytest.raises(NoEncoderError):
        pick_encoder("h264", {"libx264", "aac"})


def test_pick_encoder_none_for_av1():
    with pytest.raises(NoEncoderError):
        pick_encoder("av1", {"h264_qsv"})


def test_build_command_whatsapp():
    cmd = build_command(get_profile("whatsapp"), Path("in.mov"), Path("out.mp4"), "h264_qsv")
    assert cmd[0] == "ffmpeg"
    assert cmd[cmd.index("-i") + 1] == "in.mov"
    assert cmd[-1] == "out.mp4"
    assert cmd[cmd.index("-c:v") + 1] == "h264_qsv"
    assert cmd[cmd.index("-b:v") + 1] == "1800k"
    assert cmd[cmd.index("-c:a") + 1] == "aac"
    assert cmd[cmd.index("-b:a") + 1] == "96k"
    assert cmd[cmd.index("-pix_fmt") + 1] == "yuv420p"
    assert cmd[cmd.index("-movflags") + 1] == "+faststart"
    assert "min(720,ih)" in cmd[cmd.index("-vf") + 1]


def test_build_command_svtav1_extra_args_and_ffmpeg_path():
    cmd = build_command(
        get_profile("archivage-av1"), Path("a.mkv"), Path("b.mp4"), "libsvtav1", ffmpeg="/x/ffmpeg"
    )
    assert cmd[0] == "/x/ffmpeg"
    assert cmd[cmd.index("-preset") + 1] == "6"


def test_build_command_rejects_wrong_encoder():
    with pytest.raises(ValueError):
        build_command(get_profile("whatsapp"), Path("a"), Path("b"), "libsvtav1")


def test_build_command_svtav1_has_no_maxrate():
    # Régression : SVT-AV1 échoue si maxrate == bitrate.
    cmd = build_command(get_profile("archivage-av1"), Path("a"), Path("b"), "libsvtav1")
    assert "-maxrate" not in cmd
    assert "-bufsize" not in cmd


def test_build_command_other_encoders_cap_bitrate():
    cmd = build_command(get_profile("whatsapp"), Path("a"), Path("b"), "h264_qsv")
    assert cmd[cmd.index("-maxrate") + 1] == "1800k"


def test_pick_encoder_skips_listed_but_unusable_encoder():
    # Régression : h264_qsv/nvenc sont listés par ffmpeg même sans carte compatible.
    avail = {"h264_qsv", "h264_nvenc", "libopenh264"}
    assert pick_encoder("h264", avail, works=lambda n: n == "libopenh264") == "libopenh264"


def test_pick_encoder_none_usable_raises():
    with pytest.raises(NoEncoderError):
        pick_encoder("h264", {"h264_qsv"}, works=lambda n: False)


def test_h264_prefers_working_hardware_then_falls_back_to_openh264():
    avail = {"h264_qsv", "libopenh264"}
    assert pick_encoder("h264", avail, works=lambda n: True) == "h264_qsv"
    assert pick_encoder("h264", avail, works=lambda n: n == "libopenh264") == "libopenh264"


def test_default_profile_is_av1():
    from videia.core.export import DEFAULT_PROFILE

    assert PROFILES[DEFAULT_PROFILE].codec == "av1"
