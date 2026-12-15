# US1 — Import de vidéos

En tant qu'utilisateur, j'importe des vidéos pour les analyser.

## Critères d'acceptation
- **Given** un dossier contenant des .mp4/.mov/.mkv et d'autres fichiers, **When** je l'importe, **Then** seuls les fichiers vidéo (récursif, sans doublon) sont retenus.
- **Given** un fichier vidéo (dont AV1), **When** il est analysé, **Then** codec, résolution, fps, durée et présence d'audio sont connus.
- **Given** un fichier sans flux vidéo ou illisible, **When** il est analysé, **Then** une erreur `MediaProbeError` explicite est levée.

## État
Cœur (`videia.core.media`) fait. Reste : UI d'import (sélecteur fichiers/dossiers, liste).
