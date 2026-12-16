# SPDX-License-Identifier: GPL-3.0-or-later
"""Export de la timeline (US5) : un seul appel ffmpeg, plans découpés dans les originaux."""

from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from videia.core.export import (
    PROFILES,
    ExportError,
    ExportProfile,
    NoEncoderError,
    encoder_works,
    encoding_args,
    list_encoders,
    pick_encoder,
)
from videia.core.project import Project
from videia.core.timeline import item_duration
from videia.core.titles import TitleError, drawtext_filters, find_font, title_items, title_lines
from videia.core.transitions import output_duration, overlaps

AUDIO_RATE = 48_000
DEFAULT_FPS = 25.0


def _even(value: float) -> int:
    return max(2, int(round(value / 2)) * 2)


def _output_size(project: Project, max_height: int) -> tuple[int, int]:
    used = [project.clips[t.clip] for t in project.timeline]
    ref = used[0]
    height = _even(min(max_height, max(c.height for c in used)))
    return _even(height * ref.width / ref.height), height


def _title_filters(project: Project) -> dict[int, str]:
    """Filtres drawtext par indice de plan (US7) ; vide si les titres sont désactivés."""
    if project.titles is None:
        return {}
    result: dict[int, str] = {}
    for i in title_items(project.timeline):
        item = project.timeline[i]
        lines = title_lines(project.clips[item.clip], project.titles)
        if lines:
            try:
                font = find_font()
            except TitleError as exc:
                raise ExportError(str(exc)) from exc
            result[i] = drawtext_filters(lines, project.titles, item_duration(item), font)
    return result


def _transition_chain(project: Project) -> list[str]:
    """Enchaîne les plans avec xfade (image) et acrossfade (son), un chevauchement par jonction."""
    timeline = project.timeline
    kind = project.transition.xfade
    chains: list[str] = []
    accumulated = item_duration(timeline[0])
    last = len(timeline) - 1
    for i, d in enumerate(overlaps(timeline, project.transition), start=1):
        v_in = "v0" if i == 1 else f"xv{i - 1}"
        a_in = "a0" if i == 1 else f"xa{i - 1}"
        v_out, a_out = ("v", "a") if i == last else (f"xv{i}", f"xa{i}")
        chains.append(
            f"[{v_in}][v{i}]xfade=transition={kind}:duration={d:.6f}:offset={accumulated - d:.6f}"
            f"[{v_out}]"
        )
        chains.append(f"[{a_in}][a{i}]acrossfade=d={d:.6f}[{a_out}]")
        accumulated += item_duration(timeline[i]) - d
    return chains


def _mix_chain(project: Project) -> list[str]:
    """Mixage son des vidéos + musique (US12) : gain des vidéos, ducking facultatif."""
    mix = project.mix
    gain = f"volume={mix.video_volume:g}"
    if not mix.ducking:
        return [
            f"[a]{gain}[av]",
            "[av][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]",
        ]
    # la musique est comprimée quand le son des vidéos dépasse le seuil (sidechain)
    return [
        f"[a]{gain},asplit=2[av][ak]",
        "[m][ak]sidechaincompress=threshold=0.02:ratio=10:attack=30:release=600[md]",
        "[av][md]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]",
    ]


def _music_chain(project: Project, index: int) -> list[str]:
    """Musique de fond : bouclée, coupée à la durée de la vidéo, estompée, mixée au son (US8)."""
    music = project.music
    assert music is not None
    total = output_duration(project.timeline, project.transition)
    fade = min(2.0, total / 4)
    return [
        f"[{index}:a:0]aresample={AUDIO_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"atrim=duration={total:.6f},asetpts=PTS-STARTPTS,volume={music.volume:g},"
        f"afade=t=in:d={min(0.5, fade):.3f},afade=t=out:st={total - fade:.6f}:d={fade:.6f}[m]",
        *_mix_chain(project),
    ]


def build_render_command(
    project: Project,
    profile: ExportProfile,
    encoder: str,
    output: Path,
    ffmpeg: str = "ffmpeg",
) -> list[str]:
    if not project.timeline:
        raise ExportError("la timeline est vide")
    width, height = _output_size(project, profile.max_height)
    fps = project.clips[project.timeline[0].clip].fps or DEFAULT_FPS

    titled = _title_filters(project)

    def title_filter(index: int) -> str:
        return ("," + titled[index]) if index in titled else ""

    inputs: list[str] = []
    chains: list[str] = []
    n_inputs = 0
    for i, item in enumerate(project.timeline):
        clip = project.clips[item.clip]
        dur = item_duration(item)
        inputs += ["-ss", f"{item.start:.6f}", "-t", f"{dur:.6f}", "-i", str(clip.export_path)]
        video_index = n_inputs
        n_inputs += 1
        chains.append(
            f"[{video_index}:v:0]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps:g},format=yuv420p,"
            f"setpts=PTS-STARTPTS{title_filter(i)}[v{i}]"
        )
        fmt = f"aresample={AUDIO_RATE},aformat=sample_fmts=fltp:channel_layouts=stereo"
        if clip.has_audio:
            chains.append(
                f"[{video_index}:a:0]{fmt},apad,atrim=duration={dur:.6f},asetpts=PTS-STARTPTS[a{i}]"
            )
        else:
            inputs += [
                "-f",
                "lavfi",
                "-t",
                f"{dur:.6f}",
                "-i",
                f"anullsrc=r={AUDIO_RATE}:cl=stereo",
            ]
            chains.append(f"[{n_inputs}:a]{fmt},asetpts=PTS-STARTPTS[a{i}]")
            n_inputs += 1
    n_items = len(project.timeline)
    if project.transition.active and n_items > 1:
        chains += _transition_chain(project)
    else:
        pairs = "".join(f"[v{i}][a{i}]" for i in range(n_items))
        chains.append(f"{pairs}concat=n={n_items}:v=1:a=1[v][a]")
    audio_out = "a"
    if project.music is not None:
        inputs += ["-stream_loop", "-1", "-i", str(project.music.path)]
        chains += _music_chain(project, n_inputs)
        audio_out = "aout"
    elif project.mix.video_volume != 1.0:
        chains.append(f"[a]volume={project.mix.video_volume:g}[aout]")
        audio_out = "aout"
    return [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(chains),
        "-map",
        "[v]",
        "-map",
        f"[{audio_out}]",
        *encoding_args(profile, encoder),
        str(output),
    ]


ProgressFn = Callable[[int, int], None]
PROGRESS_STEPS = 1000


def _run_with_progress(cmd: list[str], total: float, progress: ProgressFn) -> None:
    """Lance ffmpeg et rapporte l'avancement (0..PROGRESS_STEPS) d'après `-progress pipe:1`."""
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as err:
        proc = subprocess.Popen(  # noqa: S603 - commande construite par l'appli
            cmd, stdout=subprocess.PIPE, stderr=err, text=True, encoding="utf-8", errors="replace"
        )
        assert proc.stdout is not None
        progress(0, PROGRESS_STEPS)
        for line in proc.stdout:
            key, _, value = line.strip().partition("=")
            if key == "out_time_us" and value.isdigit() and total > 0:
                done = min(PROGRESS_STEPS - 1, int(int(value) / 1e6 / total * PROGRESS_STEPS))
                progress(done, PROGRESS_STEPS)
        code = proc.wait()
        if code != 0:
            err.seek(0)
            raise subprocess.CalledProcessError(code, cmd, stderr=err.read())
        progress(PROGRESS_STEPS, PROGRESS_STEPS)


def render_project(
    project: Project,
    profile_key: str,
    output: Path,
    *,
    ffmpeg: str = "ffmpeg",
    run: Callable[[list[str]], subprocess.CompletedProcess[str]] | None = None,
    progress: ProgressFn | None = None,
) -> Path:
    """Exporte la timeline dans `output` (écriture atomique) et renvoie son chemin."""
    if not project.timeline:
        raise ExportError("la timeline est vide")
    profile = PROFILES[profile_key]
    try:
        encoder = pick_encoder(
            profile.codec, list_encoders(ffmpeg), works=lambda e: encoder_works(e, ffmpeg)
        )
    except (NoEncoderError, OSError, subprocess.CalledProcessError) as exc:
        raise ExportError(str(exc) or "ffmpeg introuvable") from exc
    tmp = output.with_name(output.stem + ".part.mp4")
    cmd = build_render_command(project, profile, encoder, tmp, ffmpeg)
    try:
        if run is not None:
            run(cmd)
        elif progress is not None:
            cmd = [*cmd[:4], "-progress", "pipe:1", "-nostats", *cmd[4:]]
            total = output_duration(project.timeline, project.transition)
            _run_with_progress(cmd, total, progress)
        else:
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        os.replace(tmp, output)
    except subprocess.CalledProcessError as exc:
        tail = (exc.stderr or "").strip().splitlines()[-3:]
        raise ExportError("ffmpeg a échoué : " + " | ".join(tail)) from exc
    except OSError as exc:
        raise ExportError(f"export impossible : {exc}") from exc
    finally:
        tmp.unlink(missing_ok=True)
    return output
