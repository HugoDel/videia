# SPDX-License-Identifier: GPL-3.0-or-later
"""Musique générée par IA (US9) : flux indépendant du fournisseur.

Un fournisseur implémente `MusicGenerator` (soumission, attente, récupération de l'audio).
Aucun fournisseur réel n'est branché tant que l'utilisateur n'a pas choisi le service et fourni
sa clé d'API : la clé est saisie dans l'interface, jamais stockée dans le dépôt ni le projet.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from videia.core.music import AUDIO_EXTENSIONS, DEFAULT_VOLUME, Music, MusicError
from videia.core.project import Project
from videia.core.timeline import total_duration

MAX_PROMPT_CHARS = 500


@dataclass(frozen=True)
class GenerationRequest:
    prompt: str
    duration: float  # durée souhaitée (s)
    instrumental: bool = True

    def __post_init__(self) -> None:
        if not self.prompt.strip():
            raise MusicError("décrivez la musique souhaitée")
        if len(self.prompt) > MAX_PROMPT_CHARS:
            raise MusicError(f"description trop longue (max {MAX_PROMPT_CHARS} caractères)")
        if self.duration <= 0:
            raise MusicError("durée invalide")


@dataclass(frozen=True)
class GeneratedAudio:
    data: bytes
    extension: str = ".mp3"
    title: str = "Musique générée par IA"


class MusicGenerator(Protocol):
    name: str

    def generate(
        self, request: GenerationRequest, progress: Callable[[int, int], None] | None = None
    ) -> GeneratedAudio: ...


def suggest_prompt(project: Project) -> GenerationRequest:
    """Proposition de description à partir du projet (lieux, durée) ; modifiable."""
    places = list(dict.fromkeys(c.place for c in project.clips if c.place))
    where = f" ({', '.join(places[:3])})" if places else ""
    seconds = total_duration(project.timeline)
    prompt = f"Musique instrumentale agréable pour un film de vacances{where}"
    return GenerationRequest(prompt, max(seconds, 10.0))


def generate_music(
    generator: MusicGenerator,
    request: GenerationRequest,
    cache_dir: Path,
    progress: Callable[[int, int], None] | None = None,
) -> Music:
    """Génère la musique, l'écrit dans le cache (atomique) et renvoie la `Music` du projet."""
    try:
        audio = generator.generate(request, progress)
    except MusicError:
        raise
    except Exception as exc:  # noqa: BLE001 - toute panne du fournisseur devient une MusicError
        raise MusicError(f"génération impossible : {exc}") from exc
    if not audio.data:
        raise MusicError("le service n'a renvoyé aucun audio")
    ext = audio.extension.lower()
    if ext not in AUDIO_EXTENSIONS:
        raise MusicError(f"format audio non géré : {audio.extension}")
    cache_dir.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(audio.data).hexdigest()[:16]
    dest = cache_dir / f"ia-{digest}{ext}"
    tmp = dest.with_name(dest.name + ".part")
    try:
        tmp.write_bytes(audio.data)
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
    return Music(dest, DEFAULT_VOLUME, audio.title, "", "", f"généré par IA ({generator.name})")


def not_configured(_api_key: str) -> MusicGenerator:
    """Fournisseur par défaut : tant qu'aucun service n'est choisi, explique quoi faire."""
    raise MusicError(
        "aucun service de génération n'est encore branché : le fournisseur (ex. Suno) et sa clé "
        "d'API doivent d'abord être choisis"
    )
