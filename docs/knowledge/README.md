# docs/knowledge/ — Connaissance de domaine

> **Archive narrative depuis le 2026-11-29 (ADR 0008, issue #21).** La connaissance par espèce vit
> désormais dans la **mémoire sourcée de l'agent** : une Fiche espèce par espèce, en base, révisée
> sans jamais effacer une version passée. Les 25 fiches de ce dossier en sont l'**amorce**
> (`migrations/seeds/especes_v1.yaml`, générée par `scripts/build_species_seed.py`, chargée par la
> migration 0006). Ce dossier garde le récit : divergences entre sources, zones fragiles, méthode.
> Le test de couverture compare l'Inventaire à la mémoire, plus au markdown.

Contenu :

- `entretien-plantes-interieures.md` : l'archive des 25 fiches d'amorce, du calendrier saisonnier
  et des seuils par groupe, avec leurs sources. Il n'est plus enrichi.
- `methode-fiche.md` : la méthode de rédaction d'une Fiche espèce, servie à Hermes avec les
  espèces à documenter. C'est le seul fichier de ce dossier que l'app déploie et lit.

## Règle d'enrichissement (ADR 0009, grilling de l'issue #65 du 2026-11-30)

Objectif inchangé depuis #9 : une espèce ajoutée à l'Inventaire est documentée **sans geste
d'Arnaud**. Ce qui change : c'est **Hermes** qui rédige, **directement dans la mémoire** de
l'agent. Plus aucune session de développement n'écrit de fiche, ni dans ce dossier ni dans le
seed ; plus de commit direct sur main.

1. **Ébauche** — une plante dont l'espèce n'a pas de Fiche espèce est enregistrée comme Ébauche
   (`a_documenter: true`) : seuils de la pièce, aucun conseil propre à l'espèce.
2. **Réveil** — l'app réveille Hermes par webhook (création d'Ébauche, correction d'espèce,
   refus). Un job Hermes quotidien sert de filet si un réveil se perd.
3. **Lacunes** — le job lit par MCP les espèces à documenter, cette méthode et le schéma attendu.
   Un nom qui n'est pas un binôme est servi « nom à préciser » : Hermes demande le nom latin à
   Arnaud au lieu de rédiger.
4. **Rédaction** — Hermes cherche sur le web selon `methode-fiche.md` et écrit une révision par
   MCP, auteur `hermes`.
5. **Vérification** — l'app ouvre chaque source citée : au moins deux domaines distincts et au
   moins deux sources vérifiées, sinon la révision est refusée et rien n'est écrit.
6. **Effet immédiat** — la fiche fait foi dès l'écriture ; l'Ébauche est levée à chaud.
7. **Relecture après coup** — Hermes notifie Arnaud (résumé, sources, vérification). Arnaud peut
   refuser depuis Hermes ou depuis l'app, avec un motif : la version précédente revient (ou
   l'Ébauche), Hermes retente une fois avec le motif, puis seulement sur demande.

Pour corriger une fiche existante, Arnaud le demande à Hermes : la révision suit le même chemin
(étapes 4 à 7).
