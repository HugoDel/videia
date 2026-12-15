# US3 — Clips placés automatiquement sur la timeline

En tant qu'utilisateur, je vois les clips placés automatiquement sur la timeline.

## Critères d'acceptation
- **Given** des vidéos importées dont les scènes sont détectées, **When** je demande la timeline automatique, **Then** chaque scène devient un plan, dans l'ordre des vidéos puis des scènes, sans trou ni chevauchement.
- **Given** un clip dont la dernière scène dépasse de quelques millisecondes sa durée (proxy vs original), **When** la timeline est construite, **Then** les plans sont ramenés dans la durée du clip.
- **Given** une timeline, **When** je la consulte, **Then** chaque plan a sa position de début sur la timeline et la durée totale est la somme des plans.
- **Given** la timeline affichée, **When** je clique sur un plan, **Then** il est sélectionné (UI).

## État
Cœur : `videia.core.timeline` (`auto_timeline`, `offsets`, `total_duration`). UI : `videia.ui.timeline_view` (frise) et bouton « Analyser et créer la timeline » dans la fenêtre principale (analyse en tâche de fond, scènes détectées sur le proxy s'il existe).
