# US7 — Titres lieu et date

En tant qu'utilisateur, un titre « lieu · date » s'affiche au début de chaque séquence, avec le placement de mon choix.

## Critères d'acceptation
- **Given** une vidéo avec date de tournage et position GPS dans ses métadonnées, **When** je l'importe, **Then** la date et les coordonnées sont lues (ffprobe) et enregistrées dans le projet.
- **Given** un lieu saisi et une date, **When** j'exporte avec titres, **Then** le titre est incrusté au début de la séquence pendant la durée choisie (puis disparaît) et seulement sur le premier plan de chaque séquence.
- **Given** un placement (bas gauche/centre/droite, haut…) et un mode une ou deux lignes, **When** j'exporte, **Then** le titre apparaît dans la zone choisie.
- **Given** un lieu contenant apostrophe, deux-points ou « % », **When** j'exporte, **Then** l'export réussit et le texte est affiché tel quel.
- **Given** un clip sans lieu ni date, **When** j'exporte avec titres, **Then** aucun titre n'est ajouté.
- **Given** des coordonnées GPS, **When** je demande la recherche des lieux (action explicite, avertissement : les coordonnées sont envoyées à OpenStreetMap), **Then** le nom (ville, pays) est renseigné ; sans demande, aucun appel réseau.
- Le choix des titres, le lieu et la date sont enregistrés avec le projet.
- UI : *Montage > Titres…* (activer, placement, une/deux lignes, durée, lieu de chaque clip) et *Montage > Chercher les lieux (Internet)…*.

Modules : `videia.core.titles`, `videia.core.media`, `videia.core.render`. Police : police système (ou `VIDEIA_FONT`), aucune police embarquée.
