# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path

import pytest

from videia.core.project import Clip, Project, TimelineItem
from videia.core.quality import (
    FRAME_H,
    FRAME_W,
    PlanScore,
    QualityError,
    motion,
    score_items,
    select_best,
    sharpness,
)

FLAT = bytes([100]) * (FRAME_W * FRAME_H)
CHECKER = bytes((255 if (x + y) % 2 else 0) for y in range(FRAME_H) for x in range(FRAME_W))


def test_sharpness_flat_is_zero_and_checker_is_high() -> None:
    assert sharpness(FLAT) == 0
    assert sharpness(CHECKER) > 500
    assert sharpness(b"") == 0  # image tronquée


def test_motion_zero_for_identical_frames_and_positive_for_changes() -> None:
    assert motion([FLAT, FLAT, FLAT]) == 0
    assert motion([FLAT]) == 0
    assert motion([FLAT, CHECKER]) > 50


def _project() -> Project:
    clip = Clip(Path("a.mp4"), "h264", 320, 240, 25.0, 30.0, True, Path("a.proxy.mov"))
    tl = [TimelineItem(0, 0, 2), TimelineItem(0, 2, 4), TimelineItem(0, 4, 8)]
    return Project("p", [clip], tl)


def test_score_items_uses_proxy_and_normalises_between_items() -> None:
    seen: list[tuple[str, float, float]] = []
    frames = {0.0: [CHECKER, FLAT, CHECKER], 2.0: [FLAT, FLAT], 4.0: [CHECKER, CHECKER]}

    def sampler(path: str, start: float, end: float) -> list[bytes]:
        seen.append((path, start, end))
        return frames[start]

    scores = score_items(_project(), sampler)
    assert all(s[0] == "a.proxy.mov" for s in seen)  # proxy, pas l'original
    assert scores[1].score == 0  # plat et figé
    assert scores[0].score > scores[2].score > 0  # net et en mouvement > net mais figé
    assert max(s.score for s in scores) <= 1.0


def test_select_best_respects_budget_order_and_keeps_at_least_one() -> None:
    tl = _project().timeline  # durées 2, 2, 4 (total 8)
    scores = [PlanScore(0, 0, 0.5), PlanScore(0, 0, 0.1), PlanScore(0, 0, 0.9)]
    assert select_best(tl, scores, 0.5) == [tl[2]]  # 4 s max : le meilleur (4 s)
    kept = select_best(tl, scores, 0.75)  # 6 s : le meilleur (4) + le suivant (2)
    assert kept == [tl[0], tl[2]]  # ordre d'origine conservé
    assert select_best(tl, scores, 0.01) == [tl[2]]  # jamais vide
    assert select_best(tl, scores, 1.0) == tl


def test_select_best_validation_and_empty() -> None:
    assert select_best([], [], 0.5) == []
    with pytest.raises(QualityError):
        select_best(_project().timeline, [PlanScore(0, 0, 0)], 0.5)
    for bad in (0, -1, 1.5):
        with pytest.raises(QualityError):
            select_best(_project().timeline, [PlanScore(0, 0, 0)] * 3, bad)
