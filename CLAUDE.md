# videia — règles pour les agents

- Lire `docs/02-cahier-des-charges.md` et `docs/03-methodes-de-developpement.md` avant toute tâche.
- Stack : Python + PySide6 + FFmpeg. Logique dans `src/videia/core/` (sans import Qt), UI dans `src/videia/ui/`.
- TDD obligatoire : test en échec d'abord. Windows et Ubuntu doivent passer.
- Une tâche = une branche `feat/US<N>-…` = une PR petite. Ne jamais fusionner ni pousser sur `main`.
- Aucun secret ni clé API dans le dépôt.
- Hugo préfère : réponses courtes, factuelles, en français ; demander le format de sortie si besoin.
- Licence : GPLv3 + CLA (Hugo garde tous les droits). Dépendances permissives ou LGPL uniquement ; **ne jamais copier ni intégrer de code GPL/AGPL tiers (dont OpenMontage)**. En-tête `SPDX-License-Identifier: GPL-3.0-or-later` dans chaque fichier source.
- Dev : `python -m venv .venv && pip install -e ".[dev]"` ; avant PR : `ruff check . && ruff format --check . && mypy && pytest --cov`. Tests Qt : `QT_QPA_PLATFORM=offscreen`.
