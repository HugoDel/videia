# US9 — Musique générée par IA

En tant qu'utilisateur, je décris la musique souhaitée et l'application la génère par IA (Suno ou autre service), avec une clé d'API saisie dans l'interface.

## Critères d'acceptation
- **Given** un projet, **When** j'ouvre *Montage > Musique…*, **Then** une description est proposée (lieux, durée du film) et reste modifiable.
- **Given** une description, une durée et une clé, **When** je clique « Générer par IA », **Then** la musique est produite en tâche de fond, enregistrée dans le cache, attachée au projet avec la mention « généré par IA » et utilisée à l'export.
- **Given** une description vide ou trop longue, **Then** une erreur est affichée sans appel au service.
- **Given** une panne du service, un audio vide ou un format inconnu, **Then** une erreur claire est affichée, aucun fichier partiel n'est laissé, le projet est inchangé.
- **Given** la clé, **Then** elle n'est jamais écrite dans le dépôt, le projet ou le cache.

**État** : le flux complet est livré et testé avec un faux fournisseur. Aucun service réel n'est branché : le fournisseur (Suno n'a, à ma connaissance, pas d'API publique officielle ; ElevenLabs Music a une API officielle, voir US15) et la clé doivent être choisis par Hugo ; il suffira d'implémenter `MusicGenerator` (`name`, `generate`) dans `videia.core.music_ai`.
