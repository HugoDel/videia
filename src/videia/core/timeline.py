# SPDX-License-Identifier: GPL-3.0-or-later
"""Timeline (US3) : placement automatique des scènes et calculs de positions.

La timeline est la liste ordonnée des `TimelineItem` du projet ; les plans se suivent
sans trou ni chevauchement, la position d'un plan est donc la somme des durées précédentes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from videia.core.project import Clip, TimelineItem
from videia.core.scenes import Scene

MIN_ITEM_DURATION = 0.04  # un plan plus court qu'une image est ignoré


def item_duration(item: TimelineItem) -> float:
    return item.end - item.start


def offsets(timeline: Sequence[TimelineItem]) -> list[float]:
    """Position de début (s) de chaque plan sur la timeline."""
    result: list[float] = []
    position = 0.0
    for item in timeline:
        result.append(position)
        position += item_duration(item)
    return result


def total_duration(timeline: Sequence[TimelineItem]) -> float:
    return sum(item_duration(t) for t in timeline)


def auto_timeline(
    clips: Sequence[Clip], scenes: Mapping[int, Sequence[Scene]]
) -> list[TimelineItem]:
    """Un plan par scène, clips dans l'ordre puis scènes dans l'ordre.

    Un clip sans scène détectée devient un plan unique. Les bornes sont ramenées dans
    la durée du clip (le proxy peut différer de l'original d'une image).
    """
    items: list[TimelineItem] = []
    for index, clip in enumerate(clips):
        clip_scenes = scenes.get(index) or [Scene(0, 0.0, clip.duration)]
        for scene in clip_scenes:
            start = max(0.0, scene.start)
            end = min(scene.end, clip.duration)
            if end - start >= MIN_ITEM_DURATION:
                items.append(TimelineItem(index, start, end))
    return items


class TimelineError(Exception):
    """Opération d'édition impossible (position ou indice invalide)."""


def _check_index(timeline: Sequence[TimelineItem], index: int) -> None:
    if not 0 <= index < len(timeline):
        raise TimelineError(f"plan {index} inexistant (timeline de {len(timeline)} plans)")


def split_at(timeline: Sequence[TimelineItem], position: float) -> list[TimelineItem]:
    """Coupe le plan qui contient `position` (s, sur la timeline) en deux plans contigus."""
    for index, (item, start) in enumerate(zip(timeline, offsets(timeline), strict=True)):
        inside = position - start
        if 0 < inside < item_duration(item):
            if inside < MIN_ITEM_DURATION or item_duration(item) - inside < MIN_ITEM_DURATION:
                raise TimelineError("coupe trop près d'une extrémité du plan")
            cut = item.start + inside
            return [
                *timeline[:index],
                TimelineItem(item.clip, item.start, cut),
                TimelineItem(item.clip, cut, item.end),
                *timeline[index + 1 :],
            ]
    raise TimelineError(f"aucun plan à couper à {position:.2f} s")


def move_item(timeline: Sequence[TimelineItem], index: int, new_index: int) -> list[TimelineItem]:
    """Déplace le plan `index` pour qu'il occupe la position `new_index`."""
    _check_index(timeline, index)
    _check_index(timeline, new_index)
    items = list(timeline)
    items.insert(new_index, items.pop(index))
    return items


def delete_item(timeline: Sequence[TimelineItem], index: int) -> list[TimelineItem]:
    _check_index(timeline, index)
    return [*timeline[:index], *timeline[index + 1 :]]


def locate(timeline: Sequence[TimelineItem], seconds: float) -> tuple[int, float] | None:
    """Plan joué à l'instant `seconds` de la timeline et position correspondante (s) dans
    son clip source ; None hors de la timeline. La fin exacte appartient au dernier plan."""
    total = total_duration(timeline)
    if not timeline or seconds < 0 or seconds > total:
        return None
    for index, (item, start) in enumerate(zip(timeline, offsets(timeline), strict=True)):
        end = start + item_duration(item)
        if seconds < end or index == len(timeline) - 1:
            return index, item.start + min(seconds - start, item_duration(item))
    return None
