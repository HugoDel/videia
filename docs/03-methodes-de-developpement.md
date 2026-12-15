# Méthodes de développement

## Principes
- **User stories** : une story = une unité de livraison, avec critères d'acceptation Given/When/Then, dans `docs/stories/US<N>.md`.
- **TDD** : rouge → vert → refactor. Aucun code de production sans test qui échoue d'abord. Cœur (`core/`) testé en unitaire ; FFmpeg testé sur de courts fichiers fixtures (quelques secondes) ; UI testée avec `pytest-qt` sur les parcours clés.
- **Tests d'acceptation et d'intégration (obligatoires)** : chaque critère Given/When/Then d'une US a un test dans `tests/acceptance/`, exécuté sur de vrais médias générés par ffmpeg (pas de mock de ffmpeg). Le parcours bout en bout `tests/integration/test_pipeline_e2e.py` (import → proxy → scènes → projet → rechargement → export) est étendu à chaque US. Ils tournent en CI sur Ubuntu et Windows ; en CI, un ffmpeg absent fait échouer au lieu d'ignorer. Les tests unitaires restent le premier niveau (TDD) mais ne valident pas une US seuls.
- **Intégration continue** : GitHub Actions sur Windows et Ubuntu à chaque PR : lint (ruff), types (mypy), tests, build. PR rouge = non fusionnable.
- **Trunk-based léger** : branche `main` protégée (les PR non encore validées s'intègrent d'abord dans la branche `dev`), branches courtes `feat/US<N>-…`, PR petites (< 400 lignes), squash merge. Conventional Commits.
- **Licences** : toute nouvelle dépendance est vérifiée (permissive/LGPL uniquement) et listée dans `docs/dependances.md` ; en-tête SPDX `GPL-3.0-or-later` dans chaque fichier source ; les PR externes exigent le CLA.
- **Définition de « fini »** : tests verts, critères d'acceptation vérifiés, doc mise à jour, revue passée, CI verte sur les 2 OS.

## Cycle d'amélioration continue
1. Sprint court (1 semaine) : 1 à 3 stories.
2. Démo/revue en fin de sprint, sur build réel.
3. Rétrospective : une ligne « garder / arrêter / essayer » dans `docs/retro.md`.
4. Les erreurs récurrentes des agents deviennent des règles dans `CLAUDE.md` (la mémoire du projet s'améliore ainsi à chaque cycle).
5. Dette technique suivie en issues étiquetées `debt`, 20 % de capacité par sprint.

## Travail avec des agents
- **Hugo** : product owner (priorités, validation des décisions ouvertes, acceptation).
- **Agent architecte** (thread) : découpe les stories en tâches, écrit les tests d'acceptation.
- **Agents développeurs** : un agent = une tâche = un worktree = une branche = une PR.
- **Agent relecteur** : indépendant de l'auteur, vérifie tests, critères d'acceptation, sécurité (`/code-review`).
- **Règles de délégation** : tâche autonome avec entrée/sortie claires, périmètre de fichiers explicite, pas de dépendance cachée entre tâches parallèles. Les tâches qui touchent aux mêmes fichiers sont séquencées.
- **Garde-fous** : un agent ne pousse que sur sa branche, ne fusionne jamais, n'a accès à aucun secret ; tout changement de périmètre repasse par Hugo.

## Worktrees
```
git worktree add ../videia-US2 -b feat/US2-scene-detection origin/main
```
Un worktree par agent actif pour éviter les conflits d'état ; suppression après fusion (`git worktree remove`). Rebase sur `main` avant PR.

## Structure du dépôt prévue
```
src/videia/core/  logique métier (scènes, timeline, export, titres, musique), sans UI
src/videia/ui/    interface Qt
tests/     unit/, integration/, fixtures/
docs/      stacks, cahier des charges, stories, ADR
```
Les choix techniques notables sont consignés en ADR courts dans `docs/adr/`.
