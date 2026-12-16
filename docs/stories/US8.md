# US8 — Musique d'une bibliothèque en ligne

En tant qu'utilisateur, j'ajoute une musique de fond : chercher dans une bibliothèque en ligne (Jamendo, licences Creative Commons) ou choisir un fichier audio de mon disque.

## Critères d'acceptation
- **Given** un identifiant d'API saisi, **When** je cherche « calme », **Then** la liste affiche titre, artiste, durée et licence ; sans identifiant, un message demande de le saisir et aucun appel réseau n'est fait.
- **Given** une piste choisie, **When** je la sélectionne, **Then** elle est téléchargée dans le cache local (une seule fois) et attachée au projet avec son crédit (titre, artiste, source, licence).
- **Given** une musique plus longue que la vidéo, **When** j'exporte, **Then** la durée reste celle de la vidéo ; **Given** une musique plus courte, **Then** elle boucle jusqu'à la fin.
- **Given** une vidéo sans audio, **When** j'exporte avec musique, **Then** la piste audio contient la musique.
- **Given** une musique, **When** j'exporte, **Then** elle est estompée en fin de vidéo et son volume suit le réglage (0 = silence).
- **Given** un fichier audio invalide ou un téléchargement en échec, **When** j'ajoute la musique, **Then** une erreur claire est affichée, le projet reste inchangé.
- La musique (chemin, volume, crédit) est enregistrée avec le projet.
- UI : *Montage > Musique…* (recherche en ligne, fichier local, volume, retrait) ; la ligne de crédit est affichable et copiable.

L'identifiant d'API (`client_id`) n'est jamais écrit dans le dépôt ni dans le projet ; il est saisi dans l'interface (ou `VIDEIA_JAMENDO_CLIENT_ID`).
Modules : `videia.core.music`, `videia.core.render`.
