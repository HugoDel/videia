# SPDX-License-Identifier: GPL-3.0-or-later
"""Proxy d'édition (US14) : DNxHR LB 720p, cache et lien proxy ↔ original."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from videia.core.media import VideoInfo

PROXY_HEIGHT = 720
# Mesuré sur DNxHR LB 720p : ~82 Ko par image ; marge de 5 %. Audio PCM 16 bits stéréo 48 kHz.
_VIDEO_BYTES_PER_FRAME = 86_000
_AUDIO_BYTES_PER_SECOND = 192_000
_DISK_MARGIN = 1.1


class ProxyError(Exception):
    """Échec de génération d'un proxy."""


class InsufficientDiskSpaceError(ProxyError):
    """Espace disque insuffisant pour générer les proxies."""


@dataclass(frozen=True)
class ProxyLink:
    """Lien entre un média original et son proxy. L'export utilise toujours `original`."""

    original: Path
    proxy: Path


def build_proxy_command(info: VideoInfo, dst: Path, ffmpeg: str = "ffmpeg") -> list[str]:
    cmd = [
        ffmpeg,
        "-v",
        "error",
        "-y",
        "-i",
        str(info.path),
        "-map",
        "0:v:0",
        "-vf",
        f"scale=-2:{PROXY_HEIGHT},format=yuv422p",
        "-c:v",
        "dnxhd",
        "-profile:v",
        "dnxhr_lb",
    ]
    if info.has_audio:
        cmd += ["-map", "0:a:0", "-c:a", "pcm_s16le"]
    else:
        cmd += ["-an"]
    return [*cmd, "-f", "mov", str(dst)]


def estimate_proxy_bytes(duration: float, fps: float) -> int:
    """Taille estimée (octets) du proxy d'un média."""
    frames = duration * fps
    return int(frames * _VIDEO_BYTES_PER_FRAME + duration * _AUDIO_BYTES_PER_SECOND)


def check_disk_space(directory: Path, needed_bytes: int) -> None:
    """Lève InsufficientDiskSpaceError si `directory` n'a pas la place (marge incluse)."""
    probe = directory
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    free = shutil.disk_usage(probe).free
    if free < needed_bytes * _DISK_MARGIN:
        raise InsufficientDiskSpaceError(
            f"espace disque insuffisant : {needed_bytes} octets requis, {free} disponibles"
        )


def _run_ffmpeg(cmd: list[str]) -> None:
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ProxyError("ffmpeg a échoué lors de la génération du proxy") from exc


class ProxyCache:
    """Cache de proxies, clé = chemin absolu + taille + date de modification de l'original."""

    def __init__(self, directory: Path, ffmpeg: str = "ffmpeg") -> None:
        self.directory = directory
        self.ffmpeg = ffmpeg

    def proxy_path(self, original: Path) -> Path:
        st = original.stat()
        key = f"{original.resolve()}|{st.st_size}|{st.st_mtime_ns}"
        digest = hashlib.sha256(key.encode()).hexdigest()[:16]
        return self.directory / f"{original.stem}-{digest}.mov"

    def existing(self, original: Path) -> ProxyLink | None:
        proxy = self.proxy_path(original)
        return ProxyLink(original, proxy) if proxy.is_file() else None

    def generate(
        self, info: VideoInfo, run: Callable[[list[str]], object] = _run_ffmpeg
    ) -> ProxyLink:
        """Génère le proxy s'il n'existe pas déjà ; écriture atomique (fichier temporaire)."""
        link = self.existing(info.path)
        if link is not None:
            return link
        proxy = self.proxy_path(info.path)
        check_disk_space(self.directory, estimate_proxy_bytes(info.duration, info.fps))
        self.directory.mkdir(parents=True, exist_ok=True)
        tmp = proxy.with_name(proxy.stem + ".part.mov")
        try:
            run(build_proxy_command(info, tmp, self.ffmpeg))
            os.replace(tmp, proxy)
        finally:
            tmp.unlink(missing_ok=True)
        return ProxyLink(info.path, proxy)


def format_bytes(n: int) -> str:
    """Taille lisible (unités binaires, libellés français)."""
    if n < 1024:
        return f"{n} o"
    value = float(n)
    for unit in ("Ko", "Mo", "Go", "To"):
        value /= 1024
        if value < 1024 or unit == "To":
            return f"{value:.1f} {unit}"
    raise AssertionError("inatteignable")  # pragma: no cover


@dataclass(frozen=True)
class ProxyPlan:
    """Ce qu'il reste à convertir à l'import, et la place que cela demande."""

    todo: list[VideoInfo]
    existing: dict[Path, Path]  # original -> proxy déjà présent (non régénéré)
    needed_bytes: int
    free_bytes: int

    @property
    def enough_space(self) -> bool:
        return self.free_bytes >= self.needed_bytes * _DISK_MARGIN


def plan_proxies(cache: ProxyCache, videos: list[VideoInfo]) -> ProxyPlan:
    todo: list[VideoInfo] = []
    existing: dict[Path, Path] = {}
    for info in videos:
        link = cache.existing(info.path)
        if link is not None:
            existing[info.path] = link.proxy
        else:
            todo.append(info)
    probe = cache.directory
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    needed = sum(estimate_proxy_bytes(v.duration, v.fps) for v in todo)
    return ProxyPlan(todo, existing, needed, shutil.disk_usage(probe).free)
