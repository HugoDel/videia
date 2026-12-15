# SPDX-License-Identifier: GPL-3.0-or-later
"""Analyse des vidéos importées (US2 + US3 + US14) : proxy facultatif, scènes, timeline."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from videia.core.media import VideoInfo
from videia.core.project import Clip, Project
from videia.core.proxy import ProxyCache
from videia.core.scenes import Scene, detect_scenes
from videia.core.timeline import auto_timeline


def analyze_videos(
    name: str,
    videos: Sequence[VideoInfo],
    *,
    proxy_cache: ProxyCache | None = None,
    detect: Callable[[Path], list[Scene]] = detect_scenes,
    progress: Callable[[int, int], None] | None = None,
) -> Project:
    """Projet dont la timeline contient un plan par scène détectée.

    Si `proxy_cache` est fourni, un proxy est généré (ou réutilisé) et les scènes sont
    détectées sur lui ; l'export utilisera toujours l'original.
    """
    clips: list[Clip] = []
    scenes: dict[int, list[Scene]] = {}
    for index, info in enumerate(videos):
        proxy = proxy_cache.generate(info).proxy if proxy_cache else None
        clips.append(
            Clip(
                path=info.path,
                codec=info.codec,
                width=info.width,
                height=info.height,
                fps=info.fps,
                duration=info.duration,
                has_audio=info.has_audio,
                proxy_path=proxy,
            )
        )
        scenes[index] = detect(proxy or info.path)
        if progress:
            progress(index + 1, len(videos))
    return Project(name=name, clips=clips, timeline=auto_timeline(clips, scenes))
