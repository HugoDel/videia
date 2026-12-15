# US6 — Transitions entre plans

En tant qu'utilisateur, je choisis une transition (fondu enchaîné, fondu au noir, balayage, glissement) appliquée entre tous les plans de la timeline.

## Critères d'acceptation
- **Given** une timeline de plusieurs plans, **When** je choisis un fondu et j'exporte, **Then** la vidéo dure la somme des plans moins un chevauchement par jonction, et garde une piste audio (fondu enchaîné du son).
- **Given** une transition « Aucune », **When** j'exporte, **Then** le résultat est identique à l'export sans transition (coupe franche, durée = somme des plans).
- **Given** un plan plus court que deux fois la durée de transition, **When** j'exporte, **Then** le chevauchement est réduit à la moitié de ce plan (il ne disparaît pas).
- **Given** des clips avec ou sans audio et de tailles différentes, **When** j'exporte avec transition, **Then** l'export réussit.
- **Given** un projet enregistré avec une transition, **When** je le rouvre, **Then** le type et la durée sont retrouvés ; un projet ancien sans transition s'ouvre en « Aucune ».
- UI : *Montage > Transition* (type, durée) ; le choix est enregistré avec le projet et utilisé par *Fichier > Exporter…*.

Modules : `videia.core.transitions`, `videia.core.render`, `videia.core.project`.
