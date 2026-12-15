# Cahier des charges (v0.1, à valider)

## 1. Objectif
Application de bureau Windows 10+ et Ubuntu 22.04+ qui transforme des rushes en montage basique : analyse des scènes, découpe automatique, timeline, transitions, titres selon lieu/date, musique.

## 2. Périmètre
**Inclus (MVP)**
- Import de vidéos (MP4/MOV/MKV, **dont AV1**) et dossiers.
- **Proxy d'édition** : à l'import, conversion proposée en proxy 720p DNxHR LB (intra-image, décodage CPU léger, utile pour les rushs GoPro H.265 non décodables en matériel) ; l'export final utilise toujours les originaux.
- Détection de scènes et découpe en clips.
- Timeline multi-pistes (1 vidéo, 1 titre, 1 musique) : déplacer, couper, supprimer, réordonner.
- Transitions entre clips (fondu, fondu enchaîné, glissé).
- Titres automatiques : date (métadonnées) et lieu (GPS → géocodage inverse). Placements au choix : bas, bas droite, deux lignes, etc.
- Musique : bibliothèque **Pixabay** **ou** génération IA via **Suno** (clé API saisie dans l'interface) ; ajustement à la durée, fondu, ducking basique.
- Mixage de la piste audio d'origine de la vidéo avec la piste musique (niveaux réglables).
- Export H.264 **ou AV1** avec profils prédéfinis (ex. partage WhatsApp, HD pour archivage), notamment sur le bitrate.
- Sauvegarde/chargement de projet (JSON).

**Exclu (hors MVP)**
- Étalonnage, effets avancés, keyframes, sous-titres, multi-caméra, montage 4K temps réel, mobile/macOS.

## 3. Exigences fonctionnelles (user stories, priorité MoSCoW)
| ID | En tant qu'utilisateur… | Prio |
|----|--------------------------|------|
| US1 | j'importe des vidéos pour les analyser | Must |
| US2 | l'appli détecte les scènes et propose un découpage | Must |
| US3 | je vois les clips placés automatiquement sur la timeline | Must |
| US4 | j'ajuste la timeline à la main (couper, déplacer, supprimer) | Must |
| US5 | j'exporte le résultat en MP4 | Must |
| US6 | des transitions sont ajoutées entre clips | Should |
| US7 | un titre avec lieu et date est généré par clip/séquence, avec choix du placement (bas, bas droite, deux lignes…) | Should |
| US8 | j'ajoute de la musique d'une bibliothèque en ligne | Should |
| US9 | je génère une musique par IA (Suno, clé API saisie dans l'interface) | Could |
| US10 | je sauvegarde et rouvre mon projet | Must |
| US12 | je règle le mixage entre l'audio de la vidéo et la musique | Should |
| US13 | j'importe de l'AV1 et j'exporte en AV1/H.264 avec un profil prédéfini (WhatsApp, archivage HD…) | Must |
| US14 | l'appli me propose à l'import de convertir mes rushs en proxy 720p DNxHR LB pour un montage fluide, l'export utilisant les originaux | Should |
| US11 | l'appli sélectionne automatiquement les meilleurs plans (netteté, mouvement) | Could |

Chaque US aura des critères d'acceptation Given/When/Then dans `docs/stories/`.

## 4. Exigences non fonctionnelles
- Multiplateforme : même comportement Windows/Ubuntu (CI sur les deux).
- Analyse : accélération matérielle par ordre de priorité **NPU → iGPU → CPU** (ex. OpenVINO), repli CPU garanti ; ≥ 1x temps réel sur CPU seul.
- AV1 : décodage/encodage via FFmpeg (SVT-AV1/libaom, ou encodeur matériel si dispo).
- La clé API Suno est stockée localement (trousseau de l'OS), jamais dans le dépôt.
- Confidentialité : traitement local par défaut ; envoi réseau (géocodage, musique) explicite et désactivable.
- Les clés API ne sont jamais dans le dépôt.
- Licences : musique libre de droits uniquement, licence affichée ; dépendances compatibles (FFmpeg LGPL, Qt LGPL).
- Couverture de tests du cœur ≥ 80 %.

## 5. Décisions ouvertes (à trancher par Hugo)
1. ~~Bibliothèque musique~~ : Pixabay (décidé). ~~Génération IA~~ : Suno, clé API dans l'interface (décidé ; à vérifier : Suno n'a pas d'API publique officielle, voir licences et conditions d'usage).
2. Géocodage : Nominatim (gratuit, quotas stricts) ou service payant ?
3. Langue de l'interface : FR seul ou FR/EN ?
4. Distribution : installeur Windows + .deb/AppImage ?

## 6. Jalons
- M0 : squelette, CI Windows+Ubuntu, pipeline FFmpeg minimal.
- M1 : import → scènes → timeline → export (US1-5, US10).
- M2 : transitions, titres lieu/date (US6-7).
- M3 : musique (US8, puis US9).
- M4 : packaging et stabilisation.

## 7. Licence
- Projet sous **GPLv3** (fichier `LICENSE`) : toute réutilisation, y compris commerciale, de code distribué doit rester ouverte sous les mêmes termes.
- Hugo conserve tous les droits via un **CLA** signé par chaque contributeur (`CLA.md`) : il peut ainsi proposer une double licence ou fermer le projet pour vendre un produit. Sans CLA, le code d'un tiers ne pourrait pas être relicencié.
- Dépendances : permissives (MIT/BSD/Apache) ou LGPL uniquement. **Interdit** : code GPL/AGPL tiers intégré ou lié, car cela bloquerait une version fermée.
- Proxy : encodeur `dnxhd` natif de FFmpeg (LGPL), conteneur MOV.
- FFmpeg : build LGPL (sans composants GPL comme x264/x265) ; AV1 via SVT-AV1/libaom (BSD) ou encodeur matériel.
- PySide6 : LGPL, OK en liaison dynamique.

## 8. Évaluation en cours : OpenMontage
[OpenMontage](https://github.com/openmontageinc/openmontage) (AGPLv3) est évalué par une autre session comme base possible, voire comme remplacement du projet. Étant AGPLv3, son code ne peut pas être intégré sans soumettre videia à l'AGPLv3 et perdre la double licence : seule une inspiration sans copie de code est compatible avec l'option « produit fermé ». Périmètre et stack restent provisoires.
