# SPDX-License-Identifier: GPL-3.0-or-later
"""Lance videia en local en changeant facilement de branche (Windows et Ubuntu).

Usage : python scripts/lancer.py [branche | PR#] [--liste] [--stash] [--sans-lancer] [--repo CHEMIN]
Sans argument : menu interactif.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path


def run(args: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=cwd, text=True, capture_output=True, check=check)


def git(repo: Path, *args: str, check: bool = True) -> str:
    return run(["git", *args], repo, check).stdout.strip()


def find_repo(arg: str | None) -> Path:
    candidates = [Path(arg)] if arg else [Path(__file__).resolve().parent, Path.cwd()]
    candidates += [Path.cwd() / "videia"] if not arg else []
    for c in candidates:
        r = (
            subprocess.run(
                ["git", "rev-parse", "--show-toplevel"], cwd=c, text=True, capture_output=True
            )
            if c.is_dir()
            else None
        )
        if r and r.returncode == 0 and (Path(r.stdout.strip()) / "pyproject.toml").exists():
            return Path(r.stdout.strip())
    sys.exit("Dépôt videia introuvable : utiliser --repo CHEMIN.")


def list_branches(repo: Path) -> list[str]:
    out = git(repo, "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin")
    names = [n.removeprefix("origin/") for n in out.splitlines() if n != "origin/HEAD"]
    names = [n for n in names if n != "origin"]
    first = [n for n in ("main", "dev") if n in names]
    return first + sorted(n for n in names if n not in first)


def resolve(repo: Path, target: str) -> str:
    """Retourne le nom de branche locale à utiliser (crée pr-N pour une PR)."""
    t = target.lstrip("#")
    if t.isdigit():
        local = f"pr-{t}"
        try:
            git(repo, "fetch", "origin", f"+pull/{t}/head:refs/heads/{local}")
        except subprocess.CalledProcessError as e:
            sys.exit(f"PR {t} introuvable : {e.stderr.strip()}")
        return local
    return t.removeprefix("origin/")


def checkout(repo: Path, branch: str, stash: bool) -> None:
    if git(repo, "status", "--porcelain"):
        if not stash:
            sys.exit("Modifications locales : les commiter, ou relancer avec --stash.")
        git(repo, "stash", "push", "-u", "-m", f"lancer.py avant {branch}")
        print("Modifications mises de côté (git stash list / git stash pop).")
    if not branch.startswith("pr-"):
        git(repo, "fetch", "origin", branch)
    exists = (
        run(["git", "rev-parse", "--verify", f"refs/heads/{branch}"], repo, False).returncode == 0
    )
    if exists:
        git(repo, "checkout", branch)
        if not branch.startswith("pr-"):
            git(repo, "merge", "--ff-only", f"origin/{branch}")
    else:
        git(repo, "checkout", "-b", branch, f"origin/{branch}")
    print(f"Branche : {branch} ({git(repo, 'rev-parse', '--short', 'HEAD')})")


def venv_python(repo: Path) -> Path:
    sub = "Scripts/python.exe" if sys.platform == "win32" else "bin/python"
    return repo / ".venv" / sub


def update_env(repo: Path) -> Path:
    py = venv_python(repo)
    if not py.exists():
        print("Création de .venv…")
        subprocess.run([sys.executable, "-m", "venv", str(repo / ".venv")], check=True)
    stamp = repo / ".venv" / ".videia-deps"
    digest = hashlib.sha256((repo / "pyproject.toml").read_bytes()).hexdigest()
    if not stamp.exists() or stamp.read_text() != digest:
        print("Installation des dépendances…")
        subprocess.run(
            [str(py), "-m", "pip", "install", "-q", "-e", ".[dev]"], cwd=repo, check=True
        )
        stamp.write_text(digest)
    return py


def check_ffmpeg() -> None:
    missing = [t for t in ("ffmpeg", "ffprobe") if not shutil.which(t)]
    if missing:
        hint = (
            "winget install Gyan.FFmpeg" if sys.platform == "win32" else "sudo apt install ffmpeg"
        )
        print(f"ATTENTION : {', '.join(missing)} absent du PATH ({hint}). L'import vidéo échouera.")


def choose(branches: list[str], current: str) -> str:
    for i, b in enumerate(branches, 1):
        print(f"{i:2}. {b}{'  <- actuelle' if b == current else ''}")
    ans = input("Numéro, nom de branche ou n° de PR : ").strip()
    return branches[int(ans) - 1] if ans.isdigit() and 0 < int(ans) <= len(branches) else ans


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("cible", nargs="?", help="branche ou numéro de PR")
    p.add_argument("--liste", action="store_true", help="lister les branches et quitter")
    p.add_argument("--stash", action="store_true", help="mettre de côté les modifications locales")
    p.add_argument("--sans-lancer", action="store_true", help="préparer sans lancer l'appli")
    p.add_argument("--repo", help="chemin du dépôt (défaut : celui du script, ou ./videia)")
    a = p.parse_args()

    repo = find_repo(a.repo)
    git(repo, "fetch", "--prune", "origin")
    branches = list_branches(repo)
    if a.liste:
        print("\n".join(branches))
        return 0
    current = git(repo, "branch", "--show-current")
    target = a.cible or choose(branches, current)
    checkout(repo, resolve(repo, target), a.stash)
    py = update_env(repo)
    check_ffmpeg()
    if a.sans_lancer:
        return 0
    return subprocess.call([str(py), "-m", "videia"], cwd=repo)


if __name__ == "__main__":
    raise SystemExit(main())
