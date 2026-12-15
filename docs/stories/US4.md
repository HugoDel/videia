# US4 — Ajuster la timeline à la main

En tant qu'utilisateur, j'ajuste la timeline à la main : couper, déplacer, supprimer.

## Critères d'acceptation
- **Given** un plan, **When** je coupe à une position intérieure, **Then** il devient deux plans contigus (même clip, durée totale inchangée).
- **Given** une position qui tombe sur une jonction ou laisserait un plan de moins d'une image, **When** je coupe, **Then** `TimelineError` est levée et la timeline n'est pas modifiée.
- **Given** un plan, **When** je le déplace, **Then** l'ordre change et les positions de début sont recalculées sans trou.
- **Given** un plan, **When** je le supprime, **Then** les suivants remontent (pas de trou) et la durée totale diminue d'autant.
- **Given** une modification, **When** j'annule, **Then** la timeline revient à l'état précédent.
- **Given** une timeline modifiée, **When** je sauvegarde puis recharge le projet, **Then** elle est identique.
- UI : boutons Couper (à la tête de lecture), ◀ ▶ Déplacer, Supprimer (touche Suppr), Annuler (Ctrl+Z) agissant sur le plan sélectionné.
