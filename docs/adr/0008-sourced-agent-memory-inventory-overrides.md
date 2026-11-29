---
status: accepted
---

# Mémoire sourcée de l'agent en base, Inventaire en écarts

> Acceptée par Arnaud le 2026-11-29 (grilling #21 et critique impeccable du formulaire E4).
> Remplace partiellement l'ADR 0007.

L'ADR 0007 faisait du YAML de l'Inventaire « la source de vérité des besoins » : chaque plante
recopie les exigences et les descriptifs de son espèce, dérivés à la main des fiches de
`docs/knowledge/`. La vision « agent expert » actée le 2026-11-29 (PRD, principe n°2) change qui
détient ce savoir : Arnaud ajoute une plante par une simple photo, et l'agent reconnaît l'espèce,
réunit lui-même ses caractéristiques **sourcées** et en tient la mémoire. Décision : la
connaissance par espèce devient la **mémoire sourcée de l'agent**, une base SQLite versionnée en
ajout seul ; l'Inventaire YAML reste la vérité des **plantes suivies**, mais ne porte plus que
leur identité et leurs **écarts** à la fiche de leur espèce.

Pourquoi : un agent qui apprend en continu doit pouvoir écrire sa mémoire sans développeur ni
redéploiement — Hermes l'enrichit par un tool MCP, la fiche est visible immédiatement, les
écritures concurrentes sont transactionnelles. Une fiche corrigée profite à toutes les plantes de
l'espèce, là où des copies par plante divergeraient (deux Pothos, deux vérités). L'exigence de
l'ADR 0007 — ne jamais conseiller sur une connaissance d'espèce invérifiable — est conservée et
déplacée : une fiche n'existe que **sourcée**.

## Règles

- **Fiche espèce** : une révision par ligne (`connaissances_especes`), jamais modifiée ni
  supprimée ; la dernière révision fait foi. Une révision porte l'espèce (nom latin, synonymes),
  les champs d'entretien (lumière, groupe, arrosage, saisonnalité, seuils), ses **sources en
  URL** — aucune révision sans source —, son auteur (amorce, Hermes, Arnaud) et sa date.
- **Inventaire** (YAML, volume en écriture, ADR 0007 inchangé sur ce point) : par plante `id`,
  `nom`, `espece`, `piece`, les champs propres à la plante (pot, emplacement, acquisition, note
  personnelle) et, seulement s'ils diffèrent de la fiche, les écarts (seuils, descriptifs).
- **Résolution** : besoin effectif = écart de la plante > fiche de l'espèce > pièce > défaut,
  clé par clé (même précédence que l'acté M1, #6, avec la fiche en plus).
- **Ébauche** : une plante dont l'espèce n'a pas de fiche peut être enregistrée (nom, espèce,
  pièce, `a_documenter: true`). Tant que la fiche manque, ses États se calculent sur les seuils
  de la pièce et le Conseil dit que l'espèce n'est pas documentée ; aucun conseil d'espèce n'est
  formulé. Hermes rédige la fiche sourcée (#65).
- **Ne jamais inventer** : un Conseil ne peut reposer que sur la fiche sourcée de l'espèce ou sur
  les écarts déclarés dans l'Inventaire, jamais sur la mémoire du modèle. Cette règle remplace la
  conséquence « Un Conseil ne peut jamais reposer sur une connaissance d'espèce qui n'est pas
  dans l'Inventaire » de l'ADR 0007.

## Options écartées

- **Statu quo ADR 0007** (copies dans le YAML) : le formulaire d'ajout reste un formulaire de
  schéma de 18 champs que l'utilisateur ne sait pas remplir, et les copies divergent.
- **Fiches YAML dans le repo, commitées par Hermes** : versionnées et relisibles en diff, mais
  visibles par l'app seulement après redéploiement, et exposées aux conflits git.

## Conséquences

- Le volume `data/` du KNAS porte désormais une connaissance précieuse : sa sauvegarde devient un
  sujet ops à traiter (non vérifiée au 2026-11-29).
- La relecture humaine passe par un export ou un écran plutôt que par un diff git ; le contrôle des
  sources écrites par un modèle gratuit est à trancher au grilling de #65.
- Les 25 fiches de `docs/knowledge/` amorcent la base, puis restent en archive narrative
  (divergences, zones fragiles) ; la règle d'enrichissement du README est réécrite (#65).
- Migration des 6 plantes existantes : l'amorce reprend leurs valeurs, elles n'ont donc aucun écart
  au départ ; `PlantInput` cesse d'exiger les descriptifs d'entretien.
- Glossaire à amender à l'acceptation : définition d'**Inventaire** (identité + écarts), nouveaux
  termes **Fiche espèce** et **Ébauche**.
- Les fenêtres du calendrier par espèce (`config/calendar.yaml`) sont candidates à rejoindre la
  fiche (#65).
