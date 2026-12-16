# SPDX-License-Identifier: GPL-3.0-or-later
"""Projet (US10) : modèle et sauvegarde/chargement JSON.

Chaque clip garde le lien vers l'original et, s'il existe, vers son proxy (US14) :
le montage utilise `edit_path`, l'export utilise `export_path` (toujours l'original).
Les chemins sont stockés relatifs au fichier projet quand c'est possible (POSIX).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any

from videia.core.media import VideoInfo
from videia.core.music import AudioMix, Music, MusicError
from videia.core.titles import TitleError, TitleStyle
from videia.core.transitions import Transition, TransitionError

FORMAT_VERSION = 1


class ProjectError(Exception):
    """Fichier projet absent, illisible, invalide ou d'une version non gérée."""


@dataclass
class Clip:
    path: Path
    codec: str
    width: int
    height: int
    fps: float
    duration: float
    has_audio: bool
    proxy_path: Path | None = None
    shot_at: str | None = None  # US7 : date de prise de vue (ISO 8601)
    lat: float | None = None
    lon: float | None = None
    place: str | None = None  # US7 : nom du lieu (saisi ou trouvé par géocodage)

    @property
    def edit_path(self) -> Path:
        """Fichier utilisé pour le montage : proxy s'il existe, sinon original."""
        return self.proxy_path or self.path

    @property
    def export_path(self) -> Path:
        """Fichier utilisé pour l'export : toujours l'original."""
        return self.path


@dataclass
class TimelineItem:
    clip: int  # index dans Project.clips
    start: float  # secondes, dans le clip source
    end: float


@dataclass
class Project:
    name: str
    clips: list[Clip] = field(default_factory=list)
    timeline: list[TimelineItem] = field(default_factory=list)
    transition: Transition = field(default_factory=Transition)
    titles: TitleStyle | None = None  # US7 : None = pas de titres
    music: Music | None = None  # US8 : musique de fond
    mix: AudioMix = field(default_factory=AudioMix)  # US12


def _to_str(path: Path, base: Path) -> str:
    try:
        return PurePosixPath(Path(os.path.relpath(path, base))).as_posix()
    except ValueError:  # autre lecteur sous Windows
        return path.as_posix()


def _from_str(value: str, base: Path) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (base / p).resolve()


def save_project(project: Project, file: Path) -> None:
    base = file.resolve().parent
    data: dict[str, Any] = {
        "version": FORMAT_VERSION,
        "name": project.name,
        "clips": [
            {
                "path": _to_str(c.path.resolve(), base),
                "proxy_path": _to_str(c.proxy_path.resolve(), base) if c.proxy_path else None,
                "codec": c.codec,
                "width": c.width,
                "height": c.height,
                "fps": c.fps,
                "duration": c.duration,
                "has_audio": c.has_audio,
                "shot_at": c.shot_at,
                "lat": c.lat,
                "lon": c.lon,
                "place": c.place,
            }
            for c in project.clips
        ],
        "timeline": [{"clip": t.clip, "start": t.start, "end": t.end} for t in project.timeline],
        "transition": {"kind": project.transition.kind, "duration": project.transition.duration},
        "mix": {"video_volume": project.mix.video_volume, "ducking": project.mix.ducking},
        "music": (
            None
            if project.music is None
            else {
                "path": _to_str(project.music.path.resolve(), base),
                "volume": project.music.volume,
                "title": project.music.title,
                "artist": project.music.artist,
                "license_url": project.music.license_url,
                "source": project.music.source,
            }
        ),
        "titles": (
            None
            if project.titles is None
            else {
                "position": project.titles.position,
                "two_lines": project.titles.two_lines,
                "duration": project.titles.duration,
            }
        ),
    }
    file.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_project(file: Path) -> Project:
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ProjectError(f"Projet illisible : {file} ({e})") from e
    if not isinstance(data, dict) or data.get("version") != FORMAT_VERSION:
        raise ProjectError(f"Projet : version non gérée ({file})")
    base = file.resolve().parent
    if not isinstance(data.get("clips"), list) or not isinstance(data.get("timeline"), list):
        raise ProjectError(f"Projet invalide : clips/timeline attendus en liste ({file})")
    try:
        clips = [
            Clip(
                path=_from_str(c["path"], base),
                proxy_path=_from_str(c["proxy_path"], base) if c.get("proxy_path") else None,
                codec=c["codec"],
                width=int(c["width"]),
                height=int(c["height"]),
                fps=float(c["fps"]),
                duration=float(c["duration"]),
                has_audio=bool(c["has_audio"]),
                shot_at=c.get("shot_at"),
                lat=None if c.get("lat") is None else float(c["lat"]),
                lon=None if c.get("lon") is None else float(c["lon"]),
                place=c.get("place"),
            )
            for c in data["clips"]
        ]
        timeline = [
            TimelineItem(int(t["clip"]), float(t["start"]), float(t["end"]))
            for t in data["timeline"]
        ]
        name = str(data["name"])
        raw = data.get("transition") or {}
        transition = Transition(
            str(raw.get("kind", "none")), float(raw.get("duration", Transition().duration))
        )
        raw_mix = data.get("mix") or {}
        mix = AudioMix(float(raw_mix.get("video_volume", 1.0)), bool(raw_mix.get("ducking", False)))
        raw_music = data.get("music")
        music = (
            None
            if not raw_music
            else Music(
                _from_str(raw_music["path"], base),
                float(raw_music.get("volume", 0.35)),
                str(raw_music.get("title", "")),
                str(raw_music.get("artist", "")),
                str(raw_music.get("license_url", "")),
                str(raw_music.get("source", "")),
            )
        )
        raw_titles = data.get("titles")
        titles = (
            None
            if not raw_titles
            else TitleStyle(
                str(raw_titles.get("position", "bottom-left")),
                bool(raw_titles.get("two_lines", False)),
                float(raw_titles.get("duration", 3.0)),
            )
        )
    except (
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        TransitionError,
        TitleError,
        MusicError,
    ) as e:
        raise ProjectError(f"Projet invalide : {file} ({e!r})") from e
    if any(not 0 <= t.clip < len(clips) for t in timeline):
        raise ProjectError(f"Projet invalide : plan référençant un clip inexistant ({file})")
    for t in timeline:
        if not 0 <= t.start < t.end <= clips[t.clip].duration + 0.01:
            raise ProjectError(f"Projet invalide : plage {t.start}-{t.end} hors du clip ({file})")
    return Project(
        name=name,
        clips=clips,
        timeline=timeline,
        transition=transition,
        titles=titles,
        music=music,
        mix=mix,
    )


def project_from_videos(
    name: str, videos: list[VideoInfo], proxies: dict[Path, Path] | None = None
) -> Project:
    proxies = proxies or {}
    return Project(
        name=name,
        clips=[
            Clip(
                v.path,
                v.codec,
                v.width,
                v.height,
                v.fps,
                v.duration,
                v.has_audio,
                proxies.get(v.path),
                v.shot_at,
                v.lat,
                v.lon,
            )
            for v in videos
        ],
    )


def videos_from_project(project: Project) -> tuple[list[VideoInfo], dict[Path, Path]]:
    videos = [
        VideoInfo(
            c.path,
            c.codec,
            c.width,
            c.height,
            c.fps,
            c.duration,
            c.has_audio,
            c.shot_at,
            c.lat,
            c.lon,
        )  # fmt: skip
        for c in project.clips
    ]
    return videos, {c.path: c.proxy_path for c in project.clips if c.proxy_path}
