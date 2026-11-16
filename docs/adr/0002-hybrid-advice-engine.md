# Moteur de conseil hybride : les règles calculent les États, le LLM formule

Trois voies étaient possibles : règles de seuils pures, LLM pur sur données brutes, ou hybride.
Décision (grilling du 2026-11-16) : **hybride**. Des règles déterministes transforment les Sources en
États discrets (air sec, froid, sombre…) unit-testables ; le LLM reçoit les États, l'Inventaire et
l'historique, et rédige le Conseil en français. Son rôle est borné à la formulation, jamais au calcul.

Pourquoi : les règles pures ne sont pas un agent et ne démontrent pas le delta du projet (conseil
multi-facteurs qu'une automatisation HA ne capture pas) ; le LLM pur est intestable, coûteux et peut
halluciner des seuils. L'hybride garde la partie factuelle vérifiable et rend le delta démontrable :
c'est précisément le critère de viabilité du PoC.

## Conséquences

- La sortie des règles est un contrat : changer un État = changer des tests, pas un prompt.
- Les tests portent sur les règles (pures) et sur l'interface LLM (fixtures) ; le texte du LLM n'est
  pas testé au sens unitaire.
