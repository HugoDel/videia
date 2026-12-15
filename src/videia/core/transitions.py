# SPDX-License-Identifier: GPL-3.0-or-later
"""Transitions entre plans (US6) : une transition unique appliquée à chaque jonction.

Une transition fait chevaucher la fin d'un plan et le début du suivant : la durée totale
diminue de la somme des chevauchements. Le chevauchement est borné à la moitié du plus court
des deux plans voisins pour qu'un plan court ne disparaisse pas.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from videia.core.project import TimelineItem

# clé interne -> (libellé, nom du filtre xfade ; "" = coupe franche)
KINDS: dict[str, tuple[str, str]] = {
    "none": ("Aucune (coupe franche)", ""),
    "fade": ("Fondu enchaîné", "fade"),
    "fadeblack": ("Fondu au noir", "fadeblack"),
    "wipe": ("Balayage", "wipeleft"),
    "slide": ("Glissement", "slideleft"),
}
DEFAULT_DURATION = 0.5
MAX_DURATION = 3.0


class TransitionError(ValueError):
    """Type ou durée de transition invalide."""


@dataclass(frozen=True)
class Transition:
    kind: str = "none"
    duration: float = DEFAULT_DURATION

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise TransitionError(f"transition inconnue : {self.kind!r}")
        if not 0 < self.duration <= MAX_DURATION:
            raise TransitionError(f"durée de transition invalide : {self.duration}")

    @property
    def xfade(self) -> str:
        return KINDS[self.kind][1]

    @property
    def active(self) -> bool:
        return bool(self.xfade)


def overlaps(timeline: Sequence[TimelineItem], transition: Transition) -> list[float]:
    """Chevauchement (s) à chaque jonction : `len(timeline) - 1` valeurs (0 si coupe franche)."""
    if not transition.active or len(timeline) < 2:
        return [0.0] * max(0, len(timeline) - 1)
    durations = [t.end - t.start for t in timeline]
    # moitié du plus court des deux voisins : entrée + sortie d'un plan <= sa durée
    return [
        min(transition.duration, durations[i - 1] / 2, durations[i] / 2)
        for i in range(1, len(durations))
    ]


def output_duration(timeline: Sequence[TimelineItem], transition: Transition) -> float:
    """Durée de la vidéo exportée, transitions comprises."""
    return sum(t.end - t.start for t in timeline) - sum(overlaps(timeline, transition))
