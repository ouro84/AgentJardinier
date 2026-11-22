---
version: 1
slug: "ui"
primary_target: "ui"
related_targets: []
---

---
version: 1
slug: "ui"
primary_target: "ui"
related_targets: []
---

# Surface brief — AgentJardinier app M3 (ui/) — refonte DA v2

## Scope & mode

Toute l'UI (E1-E7) : Next.js *static export* servi par FastAPI, mobile-first 390px
derrière tailnet, auth PIN. Mode **Operate** — la tâche d'Arnaud : voir les États d'un
coup d'œil, gérer l'Inventaire, déclarer en un geste devant la plante. Un seul monde
visuel pour toutes les surfaces : **Le Folio Botanique** (remplace La Ligne claire,
partie au musée au commit). Light **et** dark livrés.

## Audience & job

Arnaud, unique utilisateur. Debout devant la plante, téléphone en main (déclaration
express), ou au bureau (observatoire, édition). Les libellés parlent le glossaire
(Boucle, Source, Déclaration, État d'une plante, Conseil, Inventaire, Sollicitation,
Mode dégradé), jamais de jargon de dev. Contraintes actées : pas de photo de plante
(placeholder neutre, photos M4) ; l'UI reflète et saisit, ne pousse jamais — Hermes
seul canal d'initiative ; badges = les 4 États (air sec, air humide, froid, chaud) +
gel/canicule + retards ; 5 types de Déclaration ; nav = 2 onglets (Inventaire,
Boucle) à toutes les largeurs ; desktop ≥1024 = vis-à-vis Inventaire × Boucle.
Champs Inventaire actés (amendement minimal additif) : emplacement, pot_matiere,
date_acquisition, substrat, humidite_cible (héritée espèce > plante, ne calcule rien) ;
fréquence d'arrosage affichée en dérivé du calendrier par groupe.

## Direction choisie

**Le Folio Botanique** (folio de planches botaniques à échelle fixe) — challenger
« competitive » du re-roll 1 (registre bolder), verrouillé par Arnaud le 22/11/2026,
avec une fusion épinglée par lui : **le tampon daté** du Carnet du Jardin (monde
éliminé, élément traduit — le tampon d'accession est natif aux planches d'herbier).
Le monde : crème chaud, filets sépia 1px, plaques à échelle fixe alignées sur une
même baseline, noms d'espèces en italique, mesures et tampons en mono, deux écritures
de voix (graphite = l'agent ; encre tamponnée = Arnaud). Sketch de référence :
`.impeccable/mocks/decision/folio-botanique.html` (390×844, corrigé au build).

## Moment mémorable

**Le tampon daté** : la Déclaration d'Arnaud tombe comme un cachet d'accession sur
la planche — boîte contour datée légèrement inclinée, encre selon le type de geste ;
l'agent répond à la **graphite** en marge (annotation italique du dernier Conseil,
visible sans navigation sur E2/E3). Deux voix, une planche.

## Décisions non résolues (à caler au build / au finish)

- Desktop ≥1024 : composition exacte du vis-à-vis Inventaire × Boucle au folio.
- Dark « le folio sous lampe » : traduction luminance des couleurs d'État (audit
  contraste ≥ 4,5:1 au finish, les deux modes).
- E7 : composition folio du registre des Sollicitations notées (notation un-tap +
  refetch, table ratings inchangée).
- Le tampon : inclinaison (−2°) réservée aux gestes d'Arnaud ; jamais sur les
  annotations de l'agent.

## Direction contract

THESIS: L'app est un folio botanique suivi à échelle fixe — chaque plante une planche
alignée sur la même baseline, chaque geste d'Arnaud un tampon daté encré, la voix de
l'agent une annotation graphite en marge ; elle refuse le look « app de plantes », le
tableau de bord générique et tout retour de la Ligne claire (pas de trait noir épais,
pas d'aplat de case, pas de phylactère).

OWN-WORLD: Light = crème chaud #F7F3E9, planches #FBF8F1, filets sépia 1px #D8CBB4 ;
dark = « le folio sous lampe », charbon sépia chaud #1E1B17, planches #26231D, filets
#4A443A. États : vert botanique #3E6B4F (ok), ocre #C9A227 (hors zone), rouge-fruit
#A63A2E (retard, destructive) ; gel/canicule en étiquettes teintées. Graphite #6B6862
= annotations de l'agent ; encre #2B2B2B = entrées d'Arnaud. Commissioner (italique
pour les espèces) + Source Code Pro (mesures, tampons, jetons). Rayon ≤ 2px, zéro
ombre, zéro pilule ; miniatures SVG recolorées par État dans plaques 44×44 ; tampon =
contour 1,5px daté, incliné −2°.

STORY: Arnaud feuillette le folio : les plaques alignées disent l'État au coup d'œil ;
devant la plante il déclare et son geste tombe en tampon daté dans l'historique ;
l'agent annotate à la graphite (dernier Conseil sans navigation) ; l'observatoire et
le journal se lisent comme les autres cahiers du folio. L'UI reflète et saisit —
elle ne pousse pas.

FIRST VIEWPORT: 390×844 selon l'esquisse `.impeccable/mocks/decision/folio-botanique.html`
corrigée : ligne de tête mono « AGENTJARDINIER · FOLIO / HIVER » ; titre Inventaire +
compteur « 6 plantes · 4 hors zone · Salon 38 % · 19,8 °C » ; « + » vert plein ; chips
filtres ; six plaques 44×44 alignées (miniature recolorée par État, nom, espèce
italique, étiquette d'État mono caps, « arrosé il y a N j », relevé de saison dérivé
du calendrier du groupe — jamais de stade de cycle de vie inventé) ; annotation
graphite sous la première plante hors zone ; tampon compact sur la dernière
Déclaration de chaque plante ; bottom nav 2 onglets. Interaction signature : la
Déclaration confirmée tombe en tampon daté (step net, pas de fade).

FORM: Chosen form = challenger card « Le Folio Botanique » (catalogId
editorial-sequence-montage-botanical-folio-season), re-roll 1 registre bolder, choix
d'Arnaud sur le canal question structurée (page fermée sans réponse) ; fusion épinglée
par Arnaud : le tampon daté du Carnet du Jardin (monde éliminé, élément traduit).
SEED REFERENCE: seed:6a5684d3b1fe0371

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish
review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.
