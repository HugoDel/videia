# Glisser-déposer des plans — manque signalé à la recette timeline

En tant qu'utilisateur, je réordonne les plans en les faisant glisser dans la frise.

## Critères d'acceptation
- **Given** une timeline, **When** je glisse un plan sur une autre position et je relâche, **Then** il prend cette place, la durée totale est inchangée et la sélection suit.
- **Given** un glisser-déposer, **When** je clique sur Annuler, **Then** l'ordre précédent est rétabli.
- **Given** un simple clic (ou un mouvement sous 5 px, ou un dépôt sur le même plan), **When** je relâche, **Then** rien n'est déplacé (sélection et tête de lecture seulement).
- **Given** un plan déposé au-delà des bords, **Then** il va en première ou dernière position.
- **Given** une vraie analyse de scènes réordonnée, **When** j'exporte, **Then** la vidéo suit le nouvel ordre.
