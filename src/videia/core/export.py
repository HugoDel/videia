# SPDX-License-Identifier: GPL-3.0-or-later
"""Export (US13) : profils prédéfinis AV1 / H.264 et construction de la commande ffmpeg.

FFmpeg est supposé en build LGPL : pas de libx264. H.264 passe par un encodeur matériel
ou OpenH264 ; AV1 par SVT-AV1/libaom ou un encodeur matériel.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# Ordre de préférence par codec (le premier disponible est retenu).
ENCODER_PREFERENCE: dict[str, tuple[str, ...]] = {
    "av1": ("libsvtav1", "av1_qsv", "av1_nvenc", "av1_amf", "libaom-av1"),
    "h264": ("h264_qsv", "h264_nvenc", "h264_amf", "libopenh264"),
}

# Profil proposé par défaut : AV1 (libre, meilleur rapport qualité/poids).
DEFAULT_PROFILE = "archivage-av1"

# Arguments propres à chaque encodeur (en plus du débit).
ENCODER_EXTRA_ARGS: dict[str, tuple[str, ...]] = {
    "libsvtav1": ("-preset", "6"),
    "libaom-av1": ("-cpu-used", "6", "-row-mt", "1"),
}


class NoEncoderError(Exception):
    """Aucun encodeur compatible dans ce build de ffmpeg."""


class ExportError(Exception):
    """ffmpeg a échoué pendant l'export."""


@dataclass(frozen=True)
class ExportProfile:
    key: str
    label: str
    codec: str  # "h264" | "av1"
    max_height: int
    video_kbps: int
    audio_kbps: int


PROFILES: dict[str, ExportProfile] = {
    p.key: p
    for p in (
        ExportProfile("whatsapp", "Partage WhatsApp (720p)", "h264", 720, 1800, 96),
        ExportProfile("partage-hd", "Partage HD (1080p)", "h264", 1080, 8000, 160),
        ExportProfile("archivage-hd", "Archivage HD (1080p, H.264)", "h264", 1080, 16000, 256),
        ExportProfile("archivage-av1", "Archivage HD (1080p, AV1)", "av1", 1080, 6000, 192),
    )
}


def get_profile(key: str) -> ExportProfile:
    return PROFILES[key]


def parse_encoders(ffmpeg_encoders_output: str) -> set[str]:
    """Noms d'encodeurs listés par `ffmpeg -encoders`."""
    names: set[str] = set()
    for line in ffmpeg_encoders_output.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 6 and parts[0][0] in "VAS" and parts[1] != "=":
            names.add(parts[1])
    return names


def list_encoders(ffmpeg: str = "ffmpeg") -> set[str]:
    out = subprocess.run(
        [ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True, check=True
    ).stdout
    return parse_encoders(out)


def encoder_works(encoder: str, ffmpeg: str = "ffmpeg") -> bool:
    """Vrai si l'encodeur s'ouvre réellement (un encodeur matériel peut être listé sans carte)."""
    cmd = [
        ffmpeg,
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        "color=c=black:s=256x144:r=10:d=0.5",
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        encoder,
        "-f",
        "null",
        "-",
    ]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def pick_encoder(
    codec: str, available: set[str], works: Callable[[str], bool] | None = None
) -> str:
    """Premier encodeur préféré listé par ffmpeg et, si `works`, réellement utilisable."""
    for name in ENCODER_PREFERENCE[codec]:
        if name in available and (works is None or works(name)):
            return name
    raise NoEncoderError(f"aucun encodeur {codec} utilisable dans ce build de ffmpeg")


def encoding_args(profile: ExportProfile, encoder: str) -> list[str]:
    """Arguments d'encodage (vidéo, audio, conteneur) communs à tous les exports."""
    if encoder not in ENCODER_PREFERENCE[profile.codec]:
        raise ValueError(f"encodeur {encoder} incompatible avec le codec {profile.codec}")
    vbitrate = f"{profile.video_kbps}k"
    # SVT-AV1 refuse maxrate == bitrate (« Max Bitrate must be greater than Target Bitrate »).
    rate_limits = (
        ()
        if encoder == "libsvtav1"
        else ("-maxrate", vbitrate, "-bufsize", f"{profile.video_kbps * 2}k")
    )
    return [
        "-c:v",
        encoder,
        "-b:v",
        vbitrate,
        *rate_limits,
        *ENCODER_EXTRA_ARGS.get(encoder, ()),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-b:a",
        f"{profile.audio_kbps}k",
        "-movflags",
        "+faststart",
    ]


def build_command(
    profile: ExportProfile,
    source: Path,
    output: Path,
    encoder: str,
    ffmpeg: str = "ffmpeg",
) -> list[str]:
    return [
        ffmpeg,
        "-hide_banner",
        "-y",
        "-i",
        str(source),
        "-vf",
        f"scale=-2:'min({profile.max_height},ih)'",
        *encoding_args(profile, encoder),
        str(output),
    ]


def _run_export(cmd: list[str]) -> None:
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ExportError("ffmpeg a échoué lors de l'export") from exc


def export_file(
    profile: ExportProfile,
    source: Path,
    output: Path,
    *,
    encoders: set[str] | None = None,
    works: Callable[[str], bool] | None = None,
    run: Callable[[list[str]], object] = _run_export,
    ffmpeg: str = "ffmpeg",
) -> str:
    """Exporte `source` (l'original) selon `profile` ; retourne l'encodeur utilisé."""
    available = list_encoders(ffmpeg) if encoders is None else encoders
    check = (lambda name: encoder_works(name, ffmpeg)) if works is None else works
    encoder = pick_encoder(profile.codec, available, check)
    try:
        run(build_command(profile, source, output, encoder, ffmpeg))
    except OSError as exc:
        raise ExportError("ffmpeg a échoué lors de l'export") from exc
    return encoder
