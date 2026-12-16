# Aperçu (lecteur) — manque signalé à la recette timeline

En tant qu'utilisateur, je lis la timeline dans l'application avant d'exporter.

## Critères d'acceptation
- **Given** une timeline, **When** je clique sur la frise, **Then** l'aperçu se place sur le plan et l'instant correspondants.
- **Given** une timeline, **When** je lance la lecture, **Then** les plans se lisent à la suite (saut au plan suivant quand les plans ne sont pas contigus) et la tête de lecture suit.
- **Given** des clips avec proxy, **When** je lis, **Then** le proxy est lu (pas l'original) ; sans proxy, l'original.
- **Given** une édition (couper, supprimer, déplacer), **When** je lis, **Then** l'aperçu suit la timeline éditée.
- **Given** un fichier illisible, **When** je lis, **Then** une erreur est affichée sans fermer l'application.
- Limite assumée : transitions, titres et musique ne sont rendus qu'à l'export.

Module : `videia.ui.preview_panel` ; logique de position : `videia.core.timeline.locate`.
