# Recette manuelle de l'interface (proxy, scènes, projet, export)

Lancer : `.\.venv\Scripts\python.exe -m videia`. Prévoir 2 ou 3 vidéos (dont une GoPro H.265 si possible).

1. **Import + proxy (US14)** : *Ajouter des fichiers…* → choisir les vidéos. Une fenêtre propose les proxies 720p avec l'espace requis et disponible. Cliquer *Plus tard* : colonne « Proxy » = non. *Montage > Créer les proxies…* → *Créer les proxies* : barre de progression, puis colonne « Proxy » = oui.
2. **Pas de régénération** : réimporter les mêmes vidéos : aucune proposition, colonne « Proxy » = oui directement.
3. **Scènes (US2)** : sélectionner une ligne → *Montage > Détecter les scènes*. Le panneau « Scènes » (à droite) liste début/fin/durée. Sans sélection : message d'erreur.
4. **Projet (US10)** : *Fichier > Enregistrer sous…* (`.json`), fermer l'appli, relancer, *Fichier > Ouvrir un projet…* : liste, colonne « Proxy » et titre de fenêtre retrouvés. Un fichier non JSON affiche une erreur sans perdre la liste en cours.
5. **Export (US13)** : sélectionner une ligne → *Fichier > Exporter…* : le profil « Archivage HD (1080p, AV1) » est présélectionné ; choisir un `.mp4`. Vérifier que le fichier se lit et que sa qualité vient de l'original (pas du proxy). Si aucun encodeur n'est utilisable, un message l'indique.
