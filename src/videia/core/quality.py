# SPDX-License-Identifier: GPL-3.0-or-later
"""Sélection automatique des meilleurs plans (US11) : netteté et mouvement.

Chaque plan est échantillonné par ffmpeg en petites images en niveaux de gris ; la netteté est
la moyenne de la valeur absolue du laplacien, le mouvement la différence moyenne entre images
successives. Aucune dépendance supplémentaire (calcul en Python pur sur des images 160x90).
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from videia.core.project import Project, TimelineItem

FRAME_W, FRAME_H = 160, 90
SAMPLE_FPS = 4
MAX_SAMPLES = 24  # images analysées par plan au maximum
SHARPNESS_WEIGHT = 0.7
MOTION_WEIGHT = 0.3


class QualityError(Exception):
    """Analyse impossible (ffmpeg absent, fichier illisible, paramètre invalide)."""


@dataclass(frozen=True)
class PlanScore:
    sharpness: float
    motion: float
    score: float = 0.0  # 0..1 après normalisation entre plans


def sharpness(frame: bytes, width: int = FRAME_W, height: int = FRAME_H) -> float:
    """Moyenne de |laplacien| (image 8 bits en niveaux de gris, ligne par ligne)."""
    if len(frame) < width * height or width < 3 or height < 3:
        return 0.0
    total = 0
    for y in range(1, height - 1):
        row = y * width
        for x in range(1, width - 1):
            i = row + x
            total += abs(
                4 * frame[i] - frame[i - 1] - frame[i + 1] - frame[i - width] - frame[i + width]
            )
    return total / ((width - 2) * (height - 2))


def motion(frames: Sequence[bytes]) -> float:
    """Différence absolue moyenne entre images successives (0 si moins de 2 images)."""
    if len(frames) < 2:
        return 0.0
    diffs = []
    for a, b in zip(frames, frames[1:], strict=False):
        n = min(len(a), len(b))
        step = 3  # un pixel sur trois suffit pour une moyenne
        diffs.append(
            sum(abs(a[i] - b[i]) for i in range(0, n, step)) / max(1, len(range(0, n, step)))
        )
    return sum(diffs) / len(diffs)


def sample_frames(path: str, start: float, end: float, ffmpeg: str = "ffmpeg") -> list[bytes]:
    """Images en niveaux de gris 160x90 de la plage [start, end] d'un fichier."""
    duration = max(end - start, 0.04)
    fps = min(SAMPLE_FPS, MAX_SAMPLES / duration)
    cmd = [
        ffmpeg, "-v", "error", "-nostdin", "-ss", f"{start:.3f}", "-t", f"{duration:.3f}",
        "-i", path, "-an", "-vf", f"fps={fps:g},scale={FRAME_W}:{FRAME_H},format=gray",
        "-f", "rawvideo", "-",
    ]  # fmt: skip
    try:
        raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise QualityError(f"analyse impossible : {path}") from exc
    size = FRAME_W * FRAME_H
    return [raw[i : i + size] for i in range(0, len(raw) - size + 1, size)]


def score_items(
    project: Project,
    sampler: Callable[[str, float, float], list[bytes]] | None = None,
    progress: Callable[[int, int], None] | None = None,
) -> list[PlanScore]:
    """Note de chaque plan de la timeline (analyse sur le proxy s'il existe)."""
    sample = sampler or sample_frames
    raw: list[tuple[float, float]] = []
    for i, item in enumerate(project.timeline):
        if progress:
            progress(i, len(project.timeline))
        frames = sample(str(project.clips[item.clip].edit_path), item.start, item.end)
        sharp = sum(sharpness(f) for f in frames) / len(frames) if frames else 0.0
        raw.append((sharp, motion(frames)))
    if progress:
        progress(len(project.timeline), len(project.timeline))
    max_sharp = max((s for s, _ in raw), default=0.0) or 1.0
    max_motion = max((m for _, m in raw), default=0.0) or 1.0
    return [
        PlanScore(s, m, SHARPNESS_WEIGHT * s / max_sharp + MOTION_WEIGHT * m / max_motion)
        for s, m in raw
    ]


def select_best(
    timeline: Sequence[TimelineItem], scores: Sequence[PlanScore], keep_ratio: float
) -> list[TimelineItem]:
    """Garde les meilleurs plans jusqu'à `keep_ratio` de la durée totale (au moins un plan),
    dans l'ordre d'origine. Un plan est gardé en entier ou pas du tout."""
    if not 0 < keep_ratio <= 1:
        raise QualityError(f"proportion invalide : {keep_ratio}")
    if len(timeline) != len(scores):
        raise QualityError("autant de notes que de plans attendues")
    if not timeline:
        return []
    budget = keep_ratio * sum(t.end - t.start for t in timeline)
    kept: set[int] = set()
    used = 0.0
    for index in sorted(range(len(timeline)), key=lambda i: (-scores[i].score, i)):
        duration = timeline[index].end - timeline[index].start
        if not kept or used + duration <= budget + 1e-9:
            kept.add(index)
            used += duration
    return [t for i, t in enumerate(timeline) if i in kept]
