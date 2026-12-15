# videia

Montage vidéo basique assisté par IA (Windows + Ubuntu). Licence GPLv3 — voir `CLAUDE.md` et `docs/`.

## Lancer en local / changer de branche

Prérequis : Python ≥ 3.10, git, ffmpeg dans le PATH (Windows : `winget install Gyan.FFmpeg` ; Ubuntu : `sudo apt install ffmpeg`).

```
scripts\lancer.cmd              # Windows : menu des branches
./scripts/lancer.sh             # Ubuntu
python scripts/lancer.py dev    # branche donnée
python scripts/lancer.py 8      # PR n°8 (branche locale pr-8)
```

Options : `--liste` (lister les branches), `--stash` (mettre de côté les modifications locales ; sans cela le script refuse de changer de branche), `--sans-lancer`, `--repo CHEMIN`.

Le script fait `git fetch`, le checkout (mise à jour fast-forward), crée/met à jour `.venv` (réinstalle seulement si `pyproject.toml` a changé), vérifie ffmpeg puis lance l'appli.

Astuce : copier `scripts/lancer.py` hors du dépôt (ex. `C:\Users\perso\Documents\GitHub\`) et lancer `python lancer.py --repo videia dev`, sinon le script disparaît sur une branche qui ne le contient pas.
