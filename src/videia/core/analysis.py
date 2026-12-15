# SPDX-License-Identifier: GPL-3.0-or-later
"""Analyse des vidéos importées (US2 + US3 + US14) : scènes, puis timeline automatique."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from videia.core.media import VideoInfo
from videia.core.project import Project, TimelineItem, project_from_videos
from videia.core.proxy import ProxyCache
from videia.core.scenes import Scene, detect_scenes
from videia.core.timeline import auto_timeline


def detect_all(
    videos: Sequence[VideoInfo],
    proxies: Mapping[Path, Path],
    known: Mapping[Path, list[Scene]],
    detect: Callable[[Path], list[Scene]] = detect_scenes,
    progress: Callable[[int, int], None] | None = None,
) -> dict[Path, list[Scene]]:
    """Scènes de chaque vidéo : celles déjà connues sont reprises, les autres détectées
    sur le proxy s'il existe, sinon sur l'original."""
    result: dict[Path, list[Scene]] = {}
    for i, info in enumerate(videos):
        if progress:
            progress(i, len(videos))
        result[info.path] = (
            known[info.path] if info.path in known else detect(proxies.get(info.path, info.path))
        )
    if progress:
        progress(len(videos), len(videos))
    return result


def timeline_from_scenes(
    project: Project, scenes: Mapping[Path, Sequence[Scene]]
) -> list[TimelineItem]:
    """Timeline automatique d'un projet à partir des scènes indexées par chemin d'original."""
    by_index = {i: scenes[c.path] for i, c in enumerate(project.clips) if c.path in scenes}
    return auto_timeline(project.clips, by_index)


def analyze_videos(
    name: str,
    videos: Sequence[VideoInfo],
    *,
    proxy_cache: ProxyCache | None = None,
    detect: Callable[[Path], list[Scene]] = detect_scenes,
) -> Project:
    """Projet complet : proxies facultatifs, scènes, timeline (l'export utilise les originaux)."""
    proxies = {v.path: proxy_cache.generate(v).proxy for v in videos} if proxy_cache else {}
    project = project_from_videos(name, list(videos), proxies)
    project.timeline = timeline_from_scenes(project, detect_all(videos, proxies, {}, detect))
    return project
