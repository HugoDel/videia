# US5 — Exporter le résultat en MP4

En tant qu'utilisateur, j'exporte la timeline en MP4 avec un profil (US13).

## Critères d'acceptation
- **Given** une timeline, **When** j'exporte, **Then** le MP4 contient les plans dans l'ordre, sa durée est la somme des plans et il a une piste audio (silence pour un clip sans audio).
- **Given** des clips avec proxy, **When** j'exporte, **Then** les sources sont les originaux (jamais les proxies).
- **Given** des clips de tailles différentes, **When** j'exporte, **Then** tous les plans sont mis à la taille de sortie (sans déformation, bandes noires si besoin) et sans agrandir au-delà de la source.
- **Given** une timeline vide ou un échec ffmpeg, **When** j'exporte, **Then** `ExportError` est levée et aucun fichier partiel n'est laissé.
- **Given** un export en cours, **When** j'utilise l'interface, **Then** elle reste réactive (tâche de fond) et affiche le résultat.
- UI : *Fichier > Exporter…* (profil AV1 par défaut, fichier) exporte la timeline si elle existe, sinon la vidéo sélectionnée ; tâche de fond.

Module : `videia.core.render` (sans Qt), encodeurs et profils de `videia.core.export`.
