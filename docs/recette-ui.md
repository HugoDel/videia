# Recette manuelle de l'interface (proxy, scènes, projet, export)

Lancer : `.\.venv\Scripts\python.exe -m videia`. Prévoir 2 ou 3 vidéos (dont une GoPro H.265 si possible).

1. **Import + proxy (US14)** : *Ajouter des fichiers…* → choisir les vidéos. Une fenêtre propose les proxies 720p avec l'espace requis et disponible. Cliquer *Plus tard* : colonne « Proxy » = non. *Montage > Créer les proxies…* → *Créer les proxies* : barre de progression, puis colonne « Proxy » = oui.
2. **Pas de régénération** : réimporter les mêmes vidéos : aucune proposition, colonne « Proxy » = oui directement.
3. **Scènes (US2)** : sélectionner une ligne → *Montage > Détecter les scènes*. Le panneau « Scènes » (à droite) liste début/fin/durée. Sans sélection : message d'erreur.
4. **Projet (US10)** : *Fichier > Enregistrer sous…* (`.json`), fermer l'appli, relancer, *Fichier > Ouvrir un projet…* : liste, colonne « Proxy » et titre de fenêtre retrouvés. Un fichier non JSON affiche une erreur sans perdre la liste en cours.
5. **Export (US13)** : sélectionner une ligne → *Fichier > Exporter…* : le profil « Archivage HD (1080p, AV1) » est présélectionné ; choisir un `.mp4`. Vérifier que le fichier se lit et que sa qualité vient de l'original (pas du proxy). Si aucun encodeur n'est utilisable, un message l'indique.

## Transitions (US6)
Prérequis : une timeline avec au moins 2 plans (*Montage > Créer la timeline automatique*).
1. *Montage > Transition…* → type « Fondu enchaîné », durée 0,5 s → OK : la barre d'état l'indique.
2. *Fichier > Exporter…* puis lire le MP4 : fondu visible entre chaque plan, son enchaîné, durée = somme des plans − 0,5 s par jonction.
3. Choisir « Aucune » : export en coupe franche, durée = somme des plans.
4. Enregistrer le projet, relancer, rouvrir : *Montage > Transition…* affiche le choix précédent.

## Titres lieu et date (US7)
Prérequis : une timeline (de préférence avec une vidéo de téléphone/GoPro qui contient la date et le GPS).
1. *Montage > Titres lieu/date…* : le tableau montre la date de chaque clip. Saisir un lieu (« Annecy »), cocher « Afficher un titre… », choisir le placement et une ou deux lignes → OK.
2. *Fichier > Exporter…* puis lire le MP4 : le titre « lieu · date » apparaît au début de chaque séquence pendant la durée choisie, avec un fondu.
3. Avec un clip géolocalisé : *Montage > Chercher les lieux (Internet)…* → message d'avertissement (les coordonnées partent vers OpenStreetMap) → le lieu se remplit dans la fenêtre Titres.
4. Enregistrer, relancer, rouvrir : titres, placement et lieux sont retrouvés.

## Musique (US8)
Prérequis : une timeline ; pour la recherche en ligne, un identifiant d'API Jamendo gratuit (developer.jamendo.com), à saisir dans la fenêtre (ou variable `VIDEIA_JAMENDO_CLIENT_ID`).
1. *Montage > Musique…* → *Fichier local…* : choisir un MP3. Régler le volume (0,35 par défaut) → Fermer.
2. *Fichier > Exporter…* : la musique est audible sous le son des vidéos, boucle si elle est plus courte, s'estompe à la fin.
3. Même fenêtre : saisir l'identifiant, un mot-clé (« calme ») → *Rechercher* → choisir une piste → *Utiliser la piste choisie* : la ligne de crédit (titre, artiste, licence) s'affiche, à copier dans la description de la vidéo.
4. *Retirer la musique* puis exporter : plus de musique. Enregistrer/rouvrir le projet : la musique et son volume sont conservés.

## Mixage audio (US12)
Prérequis : une timeline avec des vidéos qui ont du son + une musique (voir US8).
1. *Montage > Mixage audio…* : volume des vidéos 0,5, volume de la musique 0,5 → OK. Exporter : le son des vidéos est plus bas.
2. Cocher « Baisser la musique quand les vidéos font du bruit » : à l'export, la musique s'efface sous la voix/les bruits et remonte dans les silences.
3. Volume des vidéos à 0 : seule la musique reste. Sans musique, seul le volume des vidéos est réglable.

## Progression de l'export
*Fichier > Exporter…* sur une timeline de plusieurs plans : la barre en bas à droite avance de 0 à 100 % pendant l'export (au lieu de rester vide), puis le message « Export terminé » s'affiche.

## Aperçu (lecteur)
Prérequis : une timeline (proxies recommandés : lecture plus fluide).
1. Le panneau « Aperçu » (à droite) affiche la vidéo ; cliquer sur la frise place l'image à cet endroit.
2. *▶ Lecture* : les plans se lisent à la suite, la tête rouge de la frise suit ; *⏸ Pause* arrête. Après une coupe/suppression/déplacement, l'aperçu suit la timeline éditée.
3. Limite connue : transitions, titres et musique ne sont visibles/audibles qu'à l'export.

## Glisser-déposer des plans
Dans la frise : maintenir le clic sur un plan, le glisser à gauche ou à droite (un trait jaune montre la destination), relâcher : le plan prend sa nouvelle place. *Annuler* (Ctrl+Z) rétablit l'ordre ; un simple clic sélectionne toujours le plan et déplace la tête de lecture.

## Meilleurs plans (US11)
Prérequis : une timeline automatique de plusieurs plans.
1. *Montage > Garder les meilleurs plans…* → 50 % → OK : barre de progression, puis les plans flous ou figés disparaissent de la frise (message « N plan(s) gardé(s) »).
2. *Annuler* (Ctrl+Z ou bouton) : la timeline d'avant revient.
3. Exporter : seuls les plans gardés sont dans la vidéo.

## Musique par IA (US9)
Le flux est prêt mais **aucun service n'est encore branché** : *Montage > Musique…* → « Générer par IA » affiche « aucun service de génération n'est encore branché ». À valider : choix du fournisseur (Suno n'a pas d'API publique officielle à ma connaissance) et clé d'API.
