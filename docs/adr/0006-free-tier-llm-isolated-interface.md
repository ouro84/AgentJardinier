# LLM free-tier avec interface isolée, repli plateforme z.ai

Politique maison : gratuit d'abord (Hermes tourne en modèles `:free`, Atrium en cascade gratuite,
leçon documentée « un repli mort est pire que pas de repli »). Décision (grilling du 2026-11-16) :
primaire **OpenRouter free-tier**, repli **plateforme API z.ai** en modèles flash gratuits
(precedent de la cascade glm-4.7-flash → glm-4.5-flash d'Atrium), interface LLM isolée pour changer
de moteur en une ligne de config.

Pourquoi : le volume est négligeable (quelques générations par jour au plus), et la qualité variable
des modèles gratuits est bornée par le rôle réduit du LLM (ADR 0002) — il formule, il ne calcule
pas. La clé *coding plan* z.ai est exclue : son endpoint compatible Anthropic est réservé aux outils
de code, l'usage produit serait fragile et hors usage prévu.

## Conséquences

- Monter en gamme (API payante) est un changement de config, pas un refactoring.
- Un repli qui meurt doit être détecté : la chaîne suit la leçon Hermes (sonde légère, pas de
  modèle mort en fin de chaîne).
