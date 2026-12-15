# Comparatif des stacks

Contraintes : Windows + Ubuntu, montage basique, IA (scènes, géolocalisation, musique), projet mené avec des agents Claude.

## 1. Python + PySide6 (Qt) + FFmpeg

**Avantages**
- Écosystème IA natif : PySceneDetect, OpenCV, Whisper, CLIP, clients API (musique, géocodage). Pas de pont entre langages.
- FFmpeg pilotable directement (analyse, découpe, transitions `xfade`, rendu final).
- Qt : widgets matures (timeline custom via `QGraphicsView`), lecteur `QtMultimedia`, un seul code pour Windows/Linux.
- Itération rapide et tests simples (pytest) : bien adapté au TDD et aux agents.

**Inconvénients**
- Aperçu temps réel limité (pas de moteur de composition) : on joue des proxies basse résolution.
- Packaging (PyInstaller/Briefcase) volumineux, FFmpeg à embarquer.
- Performance Python sur les traitements lourds (à déléguer à FFmpeg/OpenCV).
- Licence Qt LGPL : OK en dynamique, à respecter.

## 2. Tauri (ou Electron) + FFmpeg + sidecar Python

**Avantages**
- UI web moderne, timeline riche en JS/TS (beaucoup de composants).
- Tauri : binaire léger ; Electron : écosystème plus large.

**Inconvénients**
- Deux, voire trois langages (TS, Rust, Python) : plus de frontières à tester et à maintenir.
- Lecture vidéo dans une webview : formats/codecs inégaux selon l'OS (WebView2 vs WebKitGTK sous Linux), donc risque réel de bugs spécifiques Ubuntu.
- Sidecar Python à empaqueter et superviser.
- Electron : lourd en mémoire et en taille.

## 3. C++/Qt + MLT (moteur de Kdenlive)

**Avantages**
- Vrai moteur de montage : timeline, transitions, effets, aperçu temps réel fiables.
- Performances maximales.

**Inconvénients**
- Développement beaucoup plus long et coûteux ; intégration IA via bindings ou processus externe.
- Compilation et packaging multi-OS pénibles (MLT sous Windows).
- Mauvais ratio effort/valeur pour un montage « basique ».

## Recommandation : option 1

Raisons :
1. Le cœur de la valeur est l'IA, et elle vit en Python : on évite toute couche de traduction.
2. Un seul langage et un seul processus : tests plus simples, TDD fluide, tâches facilement déléguables à des agents.
3. FFmpeg couvre découpe, transitions, titres (`drawtext`), mixage audio : pas besoin de moteur de composition pour un montage basique.
4. Qt offre un rendu identique Windows/Ubuntu, contrairement aux webviews.
5. Point faible assumé : l'aperçu. Mitigation : proxies basse résolution, rendu complet à l'export.

Architecture : cœur métier sans UI (`core/`) + UI Qt fine (`ui/`). Cela permet de changer d'UI plus tard sans réécrire la logique.

## Note
OpenMontage (AGPLv3) est en cours d'évaluation comme référence ou remplacement du projet. **Son code ne peut pas être intégré** (voir licence ci-dessous) : on peut s'en inspirer (idées, architecture) sans copier de code. S'il remplace le projet, videia s'arrête. Exigence matérielle : NPU → iGPU → CPU.
