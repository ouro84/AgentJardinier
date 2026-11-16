# Hermes comme canal : l'agent expose un MCP, Hermes possède l'horloge

L'interface devait choisir entre CLI, notifications HA, bot Telegram dédié, réutilisation d'Hermes
(déjà passerelle WhatsApp/Telegram sur le NAS avec toolset HA) ou dashboard web. Décision (grilling
du 2026-11-16) : AgentJardinier tourne en **service autonome et expose un MCP** que Hermes consomme
comme toolset — precedent exact du MCP Chronodrive de webapp-repas exécuté par Hermes. Hermes
possède aussi l'horloge : les jobs planifiés (récap hebdomadaire, polling des alertes) appellent les
outils MCP, sur le modèle du brief matinal déjà rodé.

Pourquoi : le cœur existe indépendamment d'Hermes (testable sur fixtures, jugeable seul), et on
réutilise un canal déjà en production sans dupliquer un pont de messagerie. Un skill/toolset pur
Hermes aurait été plus rapide mais le PoC n'aurait pas existé hors Hermes ; un bot Telegram dédié
aurait dupliqué ce qui tourne déjà.

## Conséquences

- La boucle proactive dépend de la disponibilité d'Hermes : un arrêt d'Hermes suspend l'envoi des
  Conseils, pas leur calcul.
- Si un jour le cœur doit survivre à Hermes, l'alternative (cron interne + pont vers Hermes) est
  documentée dans le grilling et reste un changement borné.
