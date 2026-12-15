# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests du script scripts/lancer.py (dépôts git temporaires)."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "lancer", Path(__file__).resolve().parents[2] / "scripts" / "lancer.py"
)
assert SPEC and SPEC.loader
lancer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lancer)


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repos(tmp_path: Path) -> tuple[Path, Path]:
    origin = tmp_path / "origin"
    origin.mkdir()
    _git(origin, "init", "-b", "main")
    (origin / "pyproject.toml").write_text("[project]\nname='x'\n")
    _git(origin, "add", ".")
    _git(origin, "commit", "-m", "init")
    _git(origin, "branch", "dev")
    _git(origin, "branch", "feat/a")
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(origin), str(clone)], check=True)
    return origin, clone


def test_liste_main_et_dev_en_premier(repos: tuple[Path, Path]) -> None:
    _, clone = repos
    assert lancer.list_branches(clone) == ["main", "dev", "feat/a"]


def test_checkout_refuse_si_modifications(repos: tuple[Path, Path]) -> None:
    _, clone = repos
    (clone / "pyproject.toml").write_text("modifié")
    with pytest.raises(SystemExit):
        lancer.checkout(clone, "dev", stash=False)
    assert lancer.git(clone, "branch", "--show-current") == "main"


def test_checkout_avec_stash(repos: tuple[Path, Path]) -> None:
    _, clone = repos
    (clone / "pyproject.toml").write_text("modifié")
    lancer.checkout(clone, "dev", stash=True)
    assert lancer.git(clone, "branch", "--show-current") == "dev"
    assert lancer.git(clone, "stash", "list")


def test_resolve_branche_et_pr_inexistante(repos: tuple[Path, Path]) -> None:
    _, clone = repos
    assert lancer.resolve(clone, "origin/dev") == "dev"
    with pytest.raises(SystemExit):
        lancer.resolve(clone, "999")
