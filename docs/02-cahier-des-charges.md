# Cahier des charges (v0.1, à valider)

## 1. Objectif
Application de bureau Windows 10+ et Ubuntu 22.04+ qui transforme des rushes en montage basique : analyse des scènes, découpe automatique, timeline, transitions, titres selon lieu/date, musique.

## 2. Périmètre
**Inclus (MVP)**
- Import de vidéos (MP4/MOV/MKV) et dossiers.
- Détection de scènes et découpe en clips.
- Timeline multi-pistes (1 vidéo, 1 titre, 1 musique) : déplacer, couper, supprimer, réordonner.
- Transitions entre clips (fondu, fondu enchaîné, glissé).
- Titres automatiques : date (métadonnées) et lieu (GPS → géocodage inverse).
- Musique : bibliothèque en ligne libre de droits **ou** génération IA ; ajustement à la durée, fondu, ducking basique.
- Export MP4 H.264 (720p/1080p).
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
| US7 | un titre avec lieu et date est généré par clip/séquence | Should |
| US8 | j'ajoute de la musique d'une bibliothèque en ligne | Should |
| US9 | je génère une musique par IA | Could |
| US10 | je sauvegarde et rouvre mon projet | Must |
| US11 | l'appli sélectionne automatiquement les meilleurs plans (netteté, mouvement) | Could |

Chaque US aura des critères d'acceptation Given/When/Then dans `docs/stories/`.

## 4. Exigences non fonctionnelles
- Multiplateforme : même comportement Windows/Ubuntu (CI sur les deux).
- Analyse : ≥ 1x temps réel sur CPU courant, sans GPU obligatoire.
- Confidentialité : traitement local par défaut ; envoi réseau (géocodage, musique) explicite et désactivable.
- Les clés API ne sont jamais dans le dépôt.
- Licences : musique libre de droits uniquement, licence affichée ; dépendances compatibles (FFmpeg LGPL, Qt LGPL).
- Couverture de tests du cœur ≥ 80 %.

## 5. Décisions ouvertes (à trancher par Hugo)
1. Bibliothèque musique : Pixabay, Free Music Archive, Jamendo, autre ?
2. Génération musique IA : quel service/API (coût, licence d'usage) ?
3. Géocodage : Nominatim (gratuit, quotas stricts) ou service payant ?
4. Langue de l'interface : FR seul ou FR/EN ?
5. Distribution : installeur Windows + .deb/AppImage ?

## 6. Jalons
- M0 : squelette, CI Windows+Ubuntu, pipeline FFmpeg minimal.
- M1 : import → scènes → timeline → export (US1-5, US10).
- M2 : transitions, titres lieu/date (US6-7).
- M3 : musique (US8, puis US9).
- M4 : packaging et stabilisation.
