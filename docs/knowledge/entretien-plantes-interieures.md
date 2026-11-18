# Connaissance de domaine — entretien des plantes d'intérieur

> **Home de la connaissance de domaine** : ce dossier `docs/knowledge/` regroupe les documents de
> connaissance horticole du projet. Il complète `CONTEXT.md` (glossaire) et `docs/adr/` (décisions
> d'architecture) ; il n'a pas vocation à les remplacer.

- **Objet** : base de valeurs horticoles (seuils d'États climatiques, fenêtres saisonnières
  d'actions) pour les ~20 espèces de plantes d'intérieur les plus répandues en France, plus
  *Dieffenbachia* (présente chez le propriétaire). Matière première des règles déterministes de la
  Boucle (analyse → Conseil) et du remplissage de l'**Inventaire** YAML (ADR 0007).
- **Date** : 17 novembre 2026.
- **Révision 2026-11-18** : trois espèces de la liste réelle d'Arnaud ajoutées (*Phlebodium
  aureum*, *Codiaeum variegatum*, *Kalanchoe blossfeldiana*) — premier exercice du mécanisme
  d'enrichissement (voir `README.md`).
- **Méthode** : compilation de sources primaires ou de référence (RHS, NC State Extension /
  Clemson Cooperative Extension, magazines horticoles de référence francophones), citées bloc par
  bloc. Les valeurs divergentes entre sources sont données sous forme de plage, avec la divergence
  notée (§ 1.3) ; pas de fausse précision.
- **Avertissement** : toutes les valeurs ci-dessous sont **indicatives et révisables**. Elles
  alimenteront les exigences de l'Inventaire (données YAML versionnée), **jamais de la logique
  codée en dur**. Elles doivent être confrontées à l'observation réelle (Sources Home Assistant,
  Déclarations d'Arnaud) pendant le PoC et corrigées au fil des contradictions relevées. Les
  zones jugées fragiles sont listées en § 3.3.
- **Échelle** : intérieur chauffé en France métropolitaine, hémisphère nord.

---

## 1. Fiches par espèce

### 1.1 Récapitulatif transposable en YAML (une ligne par espèce)

Conventions : températures en °C, humidité en % HR, lumière en niveau (faible / moyen / fort /
plein soleil). Les fréquences d'arrosage sont des ordres de grandeur indicatifs — le signal
(sensoriel) prime toujours sur le calendrier.

| espèce | nom_francais | groupe | t_confort | t_min_toleree | hr_confort | lumiere | orientation_typique | signal_arrosage | freq_croissance | freq_repos | rempotage | fertilisation |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| *Monstera deliciosa* | Monstera, plante fromage suisse | A | 18-27 | 12 (10 bref) | 40-60 | moyen/fort indirect | est, ouest | sec sur 2-3 cm ou 1/4 de pot | ~1×/sem | juste humide | mars-mai | mensuel avr-sept |
| *Epipremnum aureum* | Pothos, lierre du diable | A | 18-24 | 12-15 | 40-60 | moyen (faible toléré) | est, ouest, nord lumineux | sec sur 2-3 cm | ~1×/sem | 1×/2-3 sem | mars-mai (2-3 ans) | 1×/2 mois mai-sept |
| *Ficus benjamina* | Ficus pleureur | A | 18-24 | 13-15 | 40-60 | fort indirect | ouest, sud voilé | léger séchage de surface | ~1×/sem | espacé | mars-mai | léger, au redémarrage + fin d'été |
| *Ficus lyrata* | Ficus lyre | A | 18-27 | 13-16 | 40-60 | fort indirect | ouest, sud voilé | sec sur 2-3 cm | ~1×/sem | espacé | mars-mai (2-3 ans) | mensuel dilué mai-sept |
| *Dracaena trifasciata* | Sansevieria, langue de belle-mère | C | 15-27 | 10 | air sec | faible à fort | toute, même nord | sec profond 3-5 cm | 1×/2 sem | 1×/1-2 mois | mars-mai (rare) | dilué 1×/2 mois mai-sept |
| *Zamioculcas zamiifolia* | Zamioculcas, ZZ | C | 18-26 | 12 (fragile) | air sec | faible à fort indirect | toute | sec complet | 2×/mois max | 1×/mois | mars-mai (2-3 ans) | 1-2×/an (avr-juin) |
| *Goeppertia* (ex-*Calathea*) | Calathéa, plante prière | B | 18-24 | 16 constant | 50-70 | moyen filtré | est, nord lumineux | jamais totalement sec | ~1×/sem | juste humide | mars-mai | mensuel dilué avr-sept |
| *Phalaenopsis* (hybrides) | Orchidée papillon | D | 19-30 j / 16-19 n | 16 (voir divergence) | 50-70 | fort indirect | est, ouest | substrat partiellement sec | ~1×/sem | légèrement réduit | tous les ~2 ans, après floraison | engrais orchidée dilué en croissance |
| *Chlorophytum comosum* | Plante araignée, phalangère | A | 15-24 | 7 | 40-60 | moyen (faible toléré) | est, ouest | sec sur 1-2 cm | 1-2×/sem | réduit | tous les 2-3 ans, printemps | dilué mai-sept (excès = moins de rejets) |
| *Hedera helix* | Lierre commun | E | 10-18 (frais) | n.c. (rustique) | 40-60 | moyen | est, nord lumineux | sec sur 1-2 cm | 1-2×/sem | réduit | mars-mai | léger avr-août |
| *Dracaena marginata* | Dracéna marginata | A | 18-24 | 12-15 | 40-60 | moyen/fort indirect | ouest, est | sec sur 2-3 cm | ~1×/sem | 1×/2-3 sem | mars-mai (2-3 ans) | faible avr-sept |
| *Yucca gigantea* | Yucca, faux yucca éléphant | C | 15-27 | 7 (hiver nocturne) | air sec | fort à plein soleil | sud | sec sur 3-5 cm | généreux ~1×/sem | parcimonieux | mars-mai | bimensuel avr-sept |
| *Aloe vera* | Aloe véra | C | 18-26 | 5-10 (fragile) | air sec | fort à plein soleil | sud | sec complet | 1×/2 sem | 1×/mois ou moins | mars-mai | faible 1-2×/an |
| *Crassula ovata* | Arbre de Jade | C | 15-24 | 7-10 | air sec | fort | sud, ouest | sec complet | 1×/2 sem | fortement réduit automne-fin hiver | mars-mai (2-3 ans) | dilué mensuel mai-sept |
| *Philodendron hederaceum* | Philodendron grimpant | A | 18-27 | 12-13 | 40-60 | moyen (faible toléré) | est, ouest, nord lumineux | légèrement sec en surface | ~1×/sem | ralenti | au besoin (idéal printemps) | dilué mai-sept |
| *Aglaonema* spp. | Aglaonème | A | 18-27 | 15-16 (fragile) | 40-60 (préfère élevée) | faible à moyen | nord lumineux, est | terreau frais, sec en surface | ~1×/sem | réduit | mars-mai | dilué mai-sept |
| *Anthurium andraeanum* | Anthurium | B/D | 18-27 | 16 | 60-80 | moyen/fort filtré | est, ouest | sec sur 2 cm | ~1×/sem | espacé | tous les 2-3 ans, printemps | dilué fréquent en croissance (divergence § 1.3) |
| *Pilea peperomioides* | Plante à monnaie chinoise | A | 16-24 | 10-12 (fragile) | 40-60 | moyen/fort indirect | est, ouest | sec sur 1-2 cm | ~1×/sem | espacé | mars-mai | dilué mai-août |
| *Nephrolepis exaltata* | Fougère de Boston | B | 16-21 | 12-13 (fragile) | 50-70 | moyen indirect | est, nord lumineux, salle de bain | jamais totalement sec | 1-2×/sem | réduit | mars-mai | très dilué mai-août |
| *Howea forsteriana* | Kentia | B | 18-24 | 10-13 (fragile) | 40-60 | faible à moyen | nord lumineux, est | terreau frais, ne pas laisser sécher | ~1×/sem | réduit | mars-mai (lent) | faible, slow-release idéal |
| *Dypsis lutescens* | Palmier Areca, palmier bambou | B | 18-24 | 13-15 (fragile) | 50-70 | moyen/fort indirect | ouest, est | frais mais pas gorgé d'eau | ~1×/sem | réduit | tous les 2-3 ans, printemps | dilué mai-sept |
| *Dieffenbachia seguine* | Dieffenbachia, canne aux muets | B | 18-24 | 15-16 (fragile) | 40-60 (préfère élevée) | moyen indirect | est, ouest | sec complet sur 2-3 cm | ~1×/sem | espacé | mars-mai | dilué mai-sept |
| *Phlebodium aureum* | Polypode doré, fougère patte de lapin | B | 18-24 (consensus) | 12 (fragile) | moyenne-élevée (NC) | tamisé/ombre légère | est, nord lumineux | frais, jamais détrempé | ~1×/sem | réduit | printemps, au besoin | faible, dilué mai-août |
| *Codiaeum variegatum* | Croton | A | 18-27 (consensus) | 10 (NC, 50 °F) | 40-60 (divergence NC interne) | fort, soleil partiel | sud, ouest | généreux avr-sept, sec en surface | ~1×/sem | parcimonieux (hiver) | mars-mai | dilué mensuel mai-sept |
| *Kalanchoe blossfeldiana* | Kalanchoé de Blossfeld | C | 15-22 (NC, 60-70 °F) | 7 (NC, 45 °F ; alerte 10) | air sec | fort indirect, ombre partielle | sud, est | sec complet | 1×/2 sem | 1×/mois ou moins | rare (croissance lente) | faible, dilué mai-août |

### 1.2 Fiches détaillées

Format : une table par espèce ; les plages signalent les divergences entre sources (détail § 1.3).
Terminologie : les niveaux de lumière renvoient aux classes de Clemson HGIC 1450
(faible ≈ 100 ft-c min., moyen ≈ 100-150 ft-c min., fort ≈ 150-1000 ft-c min. ; 1 ft-c ≈ 10,8 lux).

#### Monstera — *Monstera deliciosa* (Araceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-27 °C ; min toléré ~12 °C, chute brève à 10 °C supportée (plage RHS H1B : 10-15 °C) ; max ~30 °C |
| Humidité de l'air | 40-60 % ; tolère l'air sec d'intérieur modéré, préfère humide (RHS : « moderate to high humidity ») |
| Lumière | Moyen à fort indirect (est, ouest) ; supporte la faible lumière (classe 100 ft-c Clemson) mais les feuilles ne se percent plus en dessous (Clemson HGIC 1509) ; pas de soleil direct |
| Arrosage | Signal : terreau sec sur 2-3 cm ou quart supérieur du pot (NC : « top quarter to one-third ») ; croissance ~1×/sem ; repos : garder à peine humide (RHS : « keep just moist in winter ») |
| Rempotage | Mars-mai, quand la plante en a besoin (NC : « prune or re-pot if needed in the spring ») ; fin de fenêtre : croissance pleinement lancée (juin) |
| Taille | Printemps (NC ; RHS groupe de taille 11) ; ciseaux propres, couper au-dessus d'un nœud |
| Bouturage | Avril-juin : fragments de tige porteurs d'un nœud, eau ou terreau (RHS : « stem cuttings » ; NC : marcotage ou boutures de tige) |
| Fertilisation | Engrais liquide équilibré mensuel en croissance (RHS), avril-septembre ; fin de fenêtre : arrêt à l'entrée en repos (Clemson HGIC 1450) |
| Particularités | Racines aériennes à guider vers un tuteur ; toxique (cristaux d'oxalate) ; perforations = indicateur de lumière suffisante |
| Sources | [RHS — *M. deliciosa*](https://www.rhs.org.uk/plants/11192/monstera-deliciosa-f/details) · [NC Extension](https://plants.ces.ncsu.edu/plants/monstera-deliciosa/) · [Clemson HGIC 1509](https://hgic.clemson.edu/factsheet/philodendron-pothos-monstera/) |

#### Pothos — *Epipremnum aureum* (Araceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-24 °C ; min toléré 12-15 °C (divergence : NC ne donne pas de valeur, Clemson HGIC 1509 indique des besoins supérieurs au philodendron) ; max ~30 °C |
| Humidité de l'air | 40-60 % ; tolère bien l'air sec d'intérieur chauffé |
| Lumière | Moyen, faible toléré longtemps (classe 100 ft-c Clemson) ; les formes panachées exigent plus de lumière, sinon perte du panachage (NC) ; pas de soleil direct |
| Arrosage | Signal : terreau sec sur 2-3 cm (NC : laisser sécher entre les arrosages) ; croissance ~1×/sem ; repos 1×/2-3 sem (NC : engrais suspendu pendant la dormance hivernale) |
| Rempotage | Mars-mai, tous les 2-3 ans ou quand les racines sortent |
| Taille | Pincement et raccourcissement des tiges au printemps-été pour garder un port buissonnant (NC) |
| Bouturage | Boutures qui s'enracinent dans l'eau toute l'année (NC) ; meilleur rendement avril-juin |
| Fertilisation | Dilué 1×/2 mois en croissance (NC : « every other month »), suspendu en hiver |
| Particularités | Très tolérant ; pourriture racinaire par excès d'eau (NC) ; feuilles âgées jaunissent et tombent (NC) ; toxique |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/epipremnum-aureum/) · [Clemson HGIC 1509](https://hgic.clemson.edu/factsheet/philodendron-pothos-monstera/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Ficus pleureur — *Ficus benjamina* (Moraceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-24 °C ; min toléré 13-15 °C (« intolérant au froid », NC) ; max ~30 °C ; redoute les courants d'air froids |
| Humidité de l'air | 40-60 % ; supporte l'air sec mais préfère une hygrométrie moyenne (brumisation appréciée — consensus pratique) |
| Lumière | Fort indirect (classe moyen Clemson 1450 ; prose Clemson classe le ficus parmi les « high light » — divergence interne documentée § 1.3) ; survive en ombre mais dépérit progressivement |
| Arrosage | Signal : séchage léger de surface (NC : « just often enough to keep the soil from completely drying out ») ; croissance ~1×/sem ; repos espacé |
| Rempotage | Mars-mai, tous les 2-3 ans |
| Taille | Taille légère possible fin d'automne-hiver (NC), taille structurante en fin d'hiver ; redoute les déplacements (chute des feuilles, NC) |
| Bouturage | Avril-juin, boutures de tige avec hormone (consensus pratique) |
| Fertilisation | Légère, après le démarrage des nouvelles pousses puis en fin d'été (NC) |
| Particularités | Chute massive de feuilles après changement de place ou de luminosité (NC) ; latex (allergie) ; variétés naines pour bonsaï |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/ficus-benjamina/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Ficus lyre — *Ficus lyrata* (Moraceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-27 °C ; min toléré 13-16 °C (NC : « temperature greater than 55 °F » = 13 °C ; consensus usuel 15 °C — divergence § 1.3) ; max ~30 °C |
| Humidité de l'air | 40-60 % (« medium relative humidity », NC) |
| Lumière | Fort indirect ; protection contre le soleil direct de l'après-midi (NC) ; ouest ou sud voilé |
| Arrosage | Signal : terreau sec sur 2-3 cm ; sensible à l'excès d'eau (NC : « sensitive to overwatering ») ; croissance ~1×/sem ; repos espacé |
| Rempotage | Mars-mai, tous les 2-3 ans |
| Taille | Au besoin, toute l'année, modérément (NC : « may be pruned as needed ») |
| Bouturage | Avril-juin (boutures de tête, consensus pratique) |
| Fertilisation | Dilué mensuel mai-septembre (consensus pratique) |
| Particularités | Sève laiteuse irritante (NC) ; grandes feuilles à dépoussiérer ; feuilles brunes = excès d'eau ou courant froid |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/ficus-lyrata/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Sansevieria — *Dracaena trifasciata* (Asparagaceae, ex-*Sansevieria*)

| Champ | Valeur |
|---|---|
| Température | Confort 15-27 °C ; min toléré ~10 °C (« cool temperatures around 50 degrees », NC) ; max peu contraignant (~35 °C) |
| Humidité de l'air | Indifférente : tolère l'air sec (NC : « tolerates low humidity ») |
| Lumière | Faible à fort, soleil partiel (2-6 h) toléré (NC) ; classe faible Clemson 1450 |
| Arrosage | Signal : séchage profond (3-5 cm, pot presque entirely sec) ; printemps-automne : laisser sécher entre deux arrosages (NC) ; **hiver : 1×/1-2 mois** (NC) |
| Rempotage | Mars-mai, rarement (porte-pot étroit accepté) |
| Taille | Sans objet (feuilles entières) ; éliminer les feuilles mortes |
| Bouturage | Division au printemps ; boutures de feuilles printemps-été (NC) — les cultivars panachés (ex. 'Laurentii') reprennent le type sauvage par bouture de feuille |
| Fertilisation | Dilué 1×/2 mois mai-septembre, faible besoin |
| Particularités | Pourriture racinaire par excès d'eau (photo d'avertissement Clemson HGIC 1459) ; floraison rare en intérieur (NC) ; classement succulent par NC |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/dracaena-trifasciata/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) · [Clemson HGIC 1459](https://hgic.clemson.edu/factsheet/indoor-plants-watering/) |

#### Zamioculcas — *Zamioculcas zamiifolia* (Araceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-26 °C ; min toléré ~12 °C (consensus, **non sourcé institutionnellement — fragile**) ; max ~30 °C |
| Humidité de l'air | Indifférente : air sec accepté |
| Lumière | Faible à fort indirect (supporte l'éclairage de pièce seul, NC) ; le fort indirect est l'optimum ; soleil direct = brûlures (NC) |
| Arrosage | Signal : **séchage complet du terreau** (NC : « allowed to dry out between waterings », « wet feet are not tolerated ») ; été : 2×/mois seulement si sec complet (NC) ; **hiver : 1×/mois** quand la croissance est arrêtée (NC) |
| Rempotage | Mars-mai, tous les 2-3 ans (rhizomes sortent du pot) |
| Taille | Sans objet ; tiges vieilles à couper à la base |
| Bouturage | Division printemps ; boutures de folioles printemps-été (lentes, NC) |
| Fertilisation | 1-2×/an au printemps-début été, liquide équilibré (NC — bien plus faible que la norme des plantes vertes) |
| Particularités | Se cultive « comme un cactus » (NC) ; tubercules de réserve ; très lent ; toxique |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/zamioculcas-zamiifolia/) |

#### Calathéa — *Goeppertia* spp. (Marantaceae, ex-*Calathea*)

| Champ | Valeur |
|---|---|
| Température | Confort 18-24 °C (NC : 65-75 °F) ; **min 16 °C constant** (RHS : « constant temperature of at least 16 °C ») ; max ~28 °C ; jamais de courant d'air ni de changement brutal (NC, RHS) |
| Humidité de l'air | Élevée : 50-70 % ou plus (NC : « high humidity », coupelle de galets ou pièce humifiée) ; **mal tolère l'air sec d'intérieur chauffé** |
| Lumière | Moyen filtré à fort indirect (RHS : « bright indirect or filtered light ») ; jamais de soleil direct (NC) |
| Arrosage | Signal : terreau jamais totalement sec ; croissance : arroser régulièrement pour garder frais mais pas gorgé d'eau (NC) ; **repos : juste humide** (RHS) ; eau à température ambiante, de préférence douce (consensus pratique, § 3.3) |
| Rempotage | Mars-mai |
| Taille | Sans objet ; couper les feuilles abîmées à la base |
| Bouturage | Sans bouture : **division fin de printemps** (RHS : « division in late spring ») |
| Fertilisation | Mensuel dilué avril-septembre (RHS : « balanced liquid fertiliser monthly » ; NC : mensuel printemps-été) ; réduire l'engrais en hiver (NC) ; sensibilité aux sels signalée par la pratique — diluer davantage (§ 3.3) |
| Particularités | Nyctinastie (feuilles relevées la nuit) ; bords secs = air sec ou eau calcaire ; pointe de sensibilité aux courants d'air (NC) |
| Sources | [RHS — *G. insignis*](https://www.rhs.org.uk/plants/386634/goeppertia-insignis/details) · [NC Extension](https://plants.ces.ncsu.edu/plants/goeppertia-insignis/) |

#### Orchidée papillon — *Phalaenopsis* (hybrides) (Orchidaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 19-30 °C le jour, 16-19 °C la nuit (RHS) ; **min 16 °C** (RHS : « keep above 16 °C ») ; redoute les variations (RHS : « dislike fluctuating temperatures ») ; divergence : l'initiation des hampes des grands hybrids blancs exige ~13 °C nocturnes pendant une semaine à l'automne (NC) — voir § 1.3 |
| Humidité de l'air | 50-70 % ; apprécie une brumisation légère l'été (RHS) ; l'air des pièces chauffées convient si pas de radiateur proche |
| Lumière | Fort indirect ; rebord est ou ouest idéal (RHS positionnement hiver : lumière vive pour fleurir) ; pas de soleil direct d'été (RHS) |
| Arrosage | Signal : substrat partiellement sec (racines argentées) ; croissance : ~1×/sem (RHS, NC), plus souvent en chaleur d'été (NC) ; repos : légèrement réduit (RHS) ; eau tiède, de préférence eau de pluie (RHS) ; **jamais d'eau dans le cœur de la plante** (RHS) ; ne jamais laisser les racines se dessécher complètement ni tremper (RHS) |
| Rempotage | Tous les ~2 ans, **après la floraison** (NC : « after blooms have faded » ; substrat écorce, jamais reprendre une sphaigne trop tassée — NC) |
| Taille | Sans taille de plante ; hampe fanée coupée au-dessus du 2e nœud sous les fleurs → possibilité de ramification florale (NC) |
| Bouturage | Sans objet pour l'amateur (keikis éventuels séparés quand racinés) |
| Fertilisation | Engrais spécial orchidée dilué, régulier en croissance (RHS : « feed lightly but regularly ») ; NC : équilibré 2×/mois à demi-dose ou 1×/sem au quart ; risque d'accumulation de sels si engrais à chaque arrosage (RHS) |
| Particularités | Racines photosynthétiques → pot transparent (NC) ; écorce grossière, jamais de terreau classique ; fleurit toute l'année selon les hybrides (RHS) |
| Sources | [RHS — guide de culture *Phalaenopsis*](https://www.rhs.org.uk/plants/phalaenopsis/growing-guide) · [RHS — *Phalaenopsis*](https://www.rhs.org.uk/plants/12596/phalaenopsis/details) · [NC Extension](https://plants.ces.ncsu.edu/plants/phalaenopsis/) |

#### Plante araignée — *Chlorophytum comosum* (Asparagaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 15-24 °C ; min toléré ~7 °C (« keep temperatures above 45 °F », NC) ; max ~30 °C |
| Humidité de l'air | 40-60 %, tolérante (NC : « medium air humidity », supporte la sécheresse du sol comme de l'air) |
| Lumière | Moyen, faible toléré (RHS : « bright or low light ») ; jamais de soleil direct (NC) |
| Arrosage | Signal : sec sur 1-2 cm (RHS : arroser régulièrement sans laisser tremper) ; croissance 1-2×/sem ; repos réduit (NC : « reduce watering during winter ») ; eau du robinet déconseillée — chlore/fluorure → pointes brûlées (NC) |
| Rempotage | Tous les 2-3 ans au printemps, terreau universel (RHS) |
| Taille | Sans objet ; nettoyer les feuilles mortes |
| Bouturage | Rejets (plantlets) enracinés dans l'eau ou la terre toute l'année ; division printemps (NC) |
| Fertilisation | Dilué mai-septembre ; **ne pas surdoser : l'excès d'engrais réduit la formation de rejets** (NC) |
| Particularités | La formation des rejets est pilotée par la photopériode : jours < 12 h pendant ≥ 3 semaines (NC) — signal saisonnier d'automne ; pointes brunes = eau calcaire/chlorée (NC) |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/chlorophytum-comosum/) · [RHS — guide spider plants](https://www.rhs.org.uk/plants/spider-plants/growing-guide) |

#### Lierre — *Hedera helix* (Araliaceae)

| Champ | Valeur |
|---|---|
| Température | **Préfère le frais : 10-18 °C** ; supporte la pièce chauffée à condition d'hygrométrie (consensus pratique, source institutionnelle intérieure absente — fragile § 3.3) ; extérieur : rustique |
| Humidité de l'air | 40-60 % ; aime l'air frais et légèrement humide ; brumisation appréciée en pièce chauffée (consensus pratique) |
| Lumière | Moyen (table Clemson 1450) ; tolère la faible lumière ; la prose Clemson HGIC 1450 le classe parmi les « high light » — divergence interne documentée § 1.3 |
| Arrosage | Signal : sec sur 1-2 cm ; croissance 1-2×/sem ; repos réduit |
| Rempotage | Mars-mai, tous les 2-3 ans ; les cultivars miniatures et 'Pittsburgh' s'adaptent bien au pot (RHS) |
| Taille | **Mi-printemps** (RHS : « trim back any excess growth in mid-spring ») ; supprimer les rameaux qui reviennent au type vert (RHS) |
| Bouturage | **Fin d'été : boutures semi-aoûtées de pousses grimpantes** (RHS : « semi-ripe cuttings of climbing shoots in late summer ») ; sinon boutures de tête printemps-été |
| Fertilisation | Léger, avril-août (consensus pratique) |
| Particularités | Irritant cutané : gants (RHS) ; redoute la chaleur sèche des radiateurs (consensus) ; excellente plante de pièce fraîche |
| Sources | [RHS — guide Hedera/ivy](https://www.rhs.org.uk/plants/ivy/growing-guide) · [RHS — *H. helix*](https://www.rhs.org.uk/plants/43091/hedera-helix/details) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Dracéna marginata — *Dracaena marginata* (Asparagaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-24 °C ; min toléré 12-15 °C (consensus, NC ne donne pas de chiffre — fragile) ; max ~30 °C |
| Humidité de l'air | 40-60 % ; tolère modérément l'air sec ; pointes brunes si air trop sec |
| Lumière | Moyen à fort indirect (NC : « bright, indirect light is ideal ») ; pas de soleil direct |
| Arrosage | Signal : sec sur 2-3 cm (NC : « allow the plants to dry between waterings but not severely ») ; croissance ~1×/sem ; repos 1×/2-3 sem |
| Rempotage | Mars-mai, tous les 2-3 ans |
| Taille | Étêtage printemps → chaque tronc émet 2+ branches (NC) |
| Bouturage | Avril-juin : tronçons de tige (cane cuttings) ou boutures de tête |
| Fertilisation | Besoin faible : avr-sept, formule à libération contrôlée ou dilué 1×/mois (NC : « low fertilizer requirement ») |
| Particularités | **Sensible au fluorure de l'eau du robinet** (décoloration des feuilles, NC) → eau de pluie ou filtrée ; croissance lente ; floraison rare en intérieur (NC) |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/dracaena-marginata/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Yucca — *Yucca gigantea* (Asparagaceae, syn. *Y. elephantipes*)

| Champ | Valeur |
|---|---|
| Température | Confort 15-27 °C ; **hiver : min nocturne 7 °C supporté** (RHS : « minimum night temperature of 7 °C ») avec jour quelques degrés au-dessus ; max ~32 °C avec aération (RHS) |
| Humidité de l'air | Indifférente : air sec accepté |
| Lumière | Fort à plein soleil ; fenêtre sud idéale en hiver, est/ouest en été avec ombre légère du soleil direct et bonne ventilation (RHS) |
| Arrosage | Signal : sec sur 3-5 cm ; **croissance : arrosage généreux avril-septembre** (RHS : « water freely during the growing season from April to September ») ; **hiver : parcimonieux, laisser sécher 5 cm puis arroser à fond** (RHS) |
| Rempotage | Mars-mai, quand nécessaire ; substrat drainant + 20-30 % de gravier (RHS) |
| Taille | Étêtage printemps si trop haut (consensus pratique) ; feuilles sèches à retirer |
| Bouturage | Avril-juin : tronçons de tronc ou rejets (NC : propagation par boutures — NC page) |
| Fertilisation | Liquide équilibré **bimensuel avril-septembre** (RHS) ; **pas d'engrais en hiver** (RHS) |
| Particularités | Tronc-réserve d'eau ; excès d'eau = risque principal (NC) ; peut sortir dehors fin mai-août à l'abri du vent (RHS) ; bord de feuille coupant par frottement |
| Sources | [RHS — guide yucca](https://www.rhs.org.uk/plants/yucca/growing-guide) · [NC Extension](https://plants.ces.ncsu.edu/plants/yucca-gigantea/) |

#### Aloe véra — *Aloe vera* (Asphodelaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-26 °C ; min toléré 5-10 °C (consensus, NC ne donne pas de chiffre — fragile) ; max peu contraignant |
| Humidité de l'air | Indifférente : air sec accepté |
| Lumière | Fort à plein soleil (NC : « full sun to partial shade ») ; classe fort Clemson 1450 ; fenêtre sud |
| Arrosage | Signal : **séchage complet** du substrat (NC : « allow the soil to completely dry between waterings ») ; croissance 1×/2 sem ; **hiver : moins fréquent** (NC) |
| Rempotage | Mars-mai, tous les 2-3 ans ; substrat pour succulentes très drainant, pot en terre cuite avec trous (NC : « clay is best ») |
| Taille | Sans objet ; feuilles entières à la base |
| Bouturage | Rejets (offsets) séparés au printemps-été (NC : propagation par division) |
| Fertilisation | Faible : 1-2×/an ou dilué 1×/mois mai-août (consensus pratique) |
| Particularités | Peut passer l'été dehors à l'ombre légère (NC) ; gel mortel ; AGM RHS (NC) |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/aloe-vera/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Arbre de Jade — *Crassula ovata* (Crassulaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 15-24 °C ; **« average to cool indoor temperatures »** essentielles (NC) ; min toléré 7-10 °C (consensus) ; max ~30 °C |
| Humidité de l'air | Indifférente : air sec accepté |
| Lumière | Fort ; emplacement lumineux avec un peu d'ombre l'après-midi (NC) ; classe fort Clemson 1450 ; sud/ouest |
| Arrosage | Signal : **séchage complet**, arroser avec modération (NC : « water in moderation when the soil is dry ») ; croissance 1×/2 sem ; **fortement réduit de l'automne à la fin de l'hiver** (NC : « reduce watering from fall to late winter ») |
| Rempotage | Mars-mai, tous les 2-3 ans ; terreau drainant riche en loam (NC) |
| Taille | Taille de formation au printemps ; branches cassantes à manipuler avec soin |
| Bouturage | Feuille ou fragment de tige, très facile, printemps-été (NC : « easily achieved by leaf cutting ») |
| Fertilisation | Dilué mensuel mai-septembre (consensus pratique ; faible besoin) |
| Particularités | Repos frais + sec de l'hiver favorise la floraison (NC : fleurit rarement en intérieur) ; la pratique « cactus » s'applique |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/crassula-ovata/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Philodendron grimpant — *Philodendron hederaceum* (Araceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-27 °C (Clemson HGIC 1509 : idéal 21-29 °C jour, 18-21 °C nuit) ; min toléré 12-13 °C (consensus) ; max ~30 °C |
| Humidité de l'air | 40-60 % ; tolère l'air sec des logements, préfère une hygrométrie moyenne et la brumisation (NC) |
| Lumière | Moyen, **très faible toléré longtemps** (NC : « survive for long periods in extremely low light ») ; classe moyen Clemson 1450 |
| Arrosage | Signal : légèrement sec en surface (NC : « keep soil slightly moist ») ; croissance ~1×/sem ; **repos : ralentir l'arrosage en hiver** (NC) |
| Rempotage | Au besoin, toute saison acceptable (Clemson HGIC 1509 : « repot overcrowded plants at any season ») ; idéal mars-mai |
| Taille | Pincement printemps-été pour densifier |
| Bouturage | Boutures de tige possibles **toute l'année** (Clemson HGIC 1509) ; meilleur rendement avril-juin |
| Fertilisation | Dilué mensuel mai-septembre (Clemson HGIC 1509 : dilué régulier ou slow-release) |
| Particularités | Yellowing des feuilles basses = manque de lumière ou excès d'eau (Clemson HGIC 1509) ; toxique (oxalates) |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/philodendron-hederaceum/) · [Clemson HGIC 1509](https://hgic.clemson.edu/factsheet/philodendron-pothos-monstera/) |

#### Aglaonème — *Aglaonema* spp. (Araceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-27 °C (NC : « daytime temperature in the 70 to 80-degree F range ») ; **min toléré 15-16 °C** (« intolerant of cold », NC ; chiffre exact fragile) ; max ~30 °C |
| Humidité de l'air | Préfère élevée mais **tolère l'air plus sec** (NC) ; 40-60 % |
| Lumière | Faible à moyen ; **excellente plante de faible lumière** (NC ; classe faible Clemson 1450) ; lumière diffuse ; jamais de soleil direct |
| Arrosage | Signal : terreau frais, sec en surface ; **printemps-automne : garder frais** (NC : « keep the potting mix moist from spring to fall ») ; **hiver : réduire** sans vraie dormance (NC : « does not require a winter dormancy period but prefers a reduction in watering ») |
| Rempotage | Mars-mai |
| Taille | Supprimer fleurs et fruits pour favoriser le feuillage (NC) ; tiges vieilles à couper |
| Bouturage | Division printemps ; boutures de tige printemps-été (consensus pratique) |
| Fertilisation | Dilué mensuel mai-septembre (consensus pratique) |
| Particularités | Une des plus faciles (NC) ; devient étiolée avec l'âge (NC) ; toxique |
| Sources | [NC Extension — genre *Aglaonema*](https://plants.ces.ncsu.edu/plants/aglaonema/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Anthurium — *Anthurium andraeanum* (Araceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-27 °C (NC : 65-80 °F) ; min toléré ~16 °C ; jamais de courants d'air froids ni de changement brutal (NC) |
| Humidité de l'air | **Élevée : 60-80 %** (NC — valeur chiffrée rare dans les sources institutionnelles) |
| Lumière | Moyen/fort filtré (NC : « bright, indirect sunlight ») ; jamais de soleil direct (NC) |
| Arrosage | Signal : sec sur ~2 cm (NC : « top inch of the soil feels dry ») ; croissance ~1×/sem ; repos espacé ; substrat léger et drainant |
| Rempotage | Tous les 2-3 ans, **au printemps** (NC : « repotting is recommended during the spring ») ou quand racines débordent |
| Taille | Supprimer fleurs fanées et feuilles vieilles |
| Bouturage | Division ou boutures de tige au printemps (NC) |
| Fertilisation | NC : liquide **hebdomadaire** dilué en croissance — divergent de la norme mensuelle des autres sources ; retenir « dilué 1×/2-4 sem » et observer (§ 1.3) |
| Particularités | Fleurs longuement durables ; exigeante en humidité ; toxique (oxalates) |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/anthurium-andraeanum/) |

#### Pilea — *Pilea peperomioides* (Urticaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 16-24 °C ; min toléré 10-12 °C (consensus, NC dit seulement d'éviter les courants froids — fragile) ; max ~28 °C |
| Humidité de l'air | 40-60 % ; moyenne à élevée préférée, **tolère l'hygrométrie normale d'un logement** (NC) |
| Lumière | Moyen/fort indirect (NC) ; jamais de soleil direct ; tourner le pot régulièrement pour l'aplomb (consensus pratique) |
| Arrosage | Signal : sec sur 1-2 cm, substrat drainant frais (NC : « moist, well-drained ») ; croissance ~1×/sem ; repos espacé |
| Rempotage | Mars-mai |
| Taille | Sans objet ; architecte : ne pas tailler le méristème sauf pour densifier |
| Bouturage | **Rejets (pups) et boutures de tige, au printemps-début d'été** en pleine croissance (NC : « best done in the spring or early summer ») |
| Fertilisation | Dilué mensuel mai-août (consensus pratique) |
| Particularités | Éviter courants d'air et sources de chaleur (NC) ; non toxique (NC) ; peu de littérature institutionnelle hors NC — zone fragile |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/pilea-peperomioides/) |

#### Fougère de Boston — *Nephrolepis exaltata* (Polypodiaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 16-21 °C (NC : 60-70 °F) ; min toléré 12-13 °C (consensus fragile) ; max ~25 °C |
| Humidité de l'air | **Élevée : 50-70 % ou plus** (NC : « needs high humidity » ; salle de bain, cuisine, coupelle de galets) ; **mal tolère l'air sec** — frondes qui brunissent |
| Lumière | Moyen indirect (NC : « bright, indirect light ») ; jamais de soleil direct |
| Arrosage | Signal : **jamais laisser sécher complètement** (NC : « moist soil that should never be allowed to dry out ») ; croissance 1-2×/sem ; **hiver : réduire, la plante est en repos et l'excès d'eau pourrit** (NC) |
| Rempotage | Mars-mai, tous les 2 ans (suspension ou pot large) |
| Taille | Supprimer les frondes sèches à la base, toute l'année |
| Bouturage | Sans objet : division du pied au printemps (spores hors de portée amateur) |
| Fertilisation | Très dilué, mensuel mai-août (sensible aux sels — consensus pratique fragile) |
| Particularités | Points noirs au dos des frondes = spores, pas une maladie (NC) ; redoutent les courants d'air chauds et secs |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/nephrolepis-exaltata/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Palmier Kentia — *Howea forsteriana* (Arecaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-24 °C (« temperatures that are comfortable for people », NC) ; min toléré 10-13 °C (consensus fragile) ; max ~28 °C |
| Humidité de l'air | 40-60 % ; le plus tolérant des palmiers d'intérieur à l'air sec (consensus ; NC reste prudent) |
| Lumière | Faible à moyen (NC : « requires little light ») ; adapté aux pièces peu lumineuses ; pas de soleil direct |
| Arrosage | Signal : terreau riche qui **ne doit pas sécher totalement** (NC : « does not dry out ») ; croissance ~1×/sem ; repos réduit (consensus) |
| Rempotage | Mars-mai, tous les 3-4 ans seulement (racines fragiles) |
| Taille | Sans objet ; couper les palmes entièrement sèches |
| Bouturage | Sans objet (monocotylédone, pas de division possible chez *Howea* solitaire) |
| Fertilisation | Faible et rare : slow-release idéal (NC : « fertilize infrequently ») |
| Particularités | Croissance lente ; acclimatation longue après achat ; pointes brunes = air sec ou excès de sels |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/howea-forsteriana/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Palmier Areca — *Dypsis lutescens* (Arecaceae)

| Champ | Valeur |
|---|---|
| Température | Confort 18-24 °C ; min toléré 13-15 °C (consensus fragile) ; max ~30 °C |
| Humidité de l'air | Élevée préférée : 50-70 % (NC : « high humidity ») ; pointes brunes si air sec |
| Lumière | Moyen/fort indirect (NC : « bright indirect light ») ; jamais de soleil direct derrière vitre |
| Arrosage | Signal : terreau frais mais jamais gorgé d'eau (NC : « keep moist but not soggy during the growing season ») ; croissance ~1×/sem ; repos réduit |
| Rempotage | Tous les 2-3 ans (NC : « repot every 2 or 3 years »), mars-mai |
| Taille | Sans objet ; couper les palmes sèches |
| Bouturage | Sans objet ; division des rejets au printemps possible sur touffes denses (consensus pratique) |
| Fertilisation | Dilué mensuel mai-septembre (consensus pratique) |
| Particularités | Plus exigeant que le kentia (lumière + humidité) ; stipes annelés type bambou |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/dypsis-lutescens/) |

#### Dieffenbachia — *Dieffenbachia seguine* (Araceae ; syn. *D. amoena*, *D. maculata*, *D. picta*)

| Champ | Valeur |
|---|---|
| Température | Confort 18-24 °C (« moderate temperatures », NC) ; min toléré 15-16 °C (consensus fragile, NC ne chiffre pas) ; max ~30 °C ; redoute les courants d'air froids (NC) |
| Humidité de l'air | Préfère élevée (NC : « high humidity »), tolère 40-60 % ; brumisation appréciée en hiver chauffé (consensus pratique) |
| Lumière | Moyen indirect (NC : « indirect light ») ; jamais de soleil direct (NC) ; panachage plus marqué en lumière moyenne |
| Arrosage | Signal : **séchage complet sur 2-3 cm** (NC : « allow the top 1-inch surface of the soil to dry completely before watering again ») — prévient la pourriture racinaire ; croissance ~1×/sem ; repos espacé |
| Rempotage | Mars-mai, tous les 1-2 ans ; substrat riche, aéré (NC : « loose, fertile, high organic soil ») |
| Taille | Étêtage printemps quand la tige se dénude → reprise de la touffe au pied |
| Bouturage | Division printemps ; tronçons de tige printemps-été (NC : « division or stem/root cuttings ») |
| Fertilisation | Dilué mensuel mai-septembre (consensus pratique) |
| Particularités | **Sève très irritante et toxique** (« dumbcane » : effet anesthésiant/paralysant sur la voix, NC ; poison severity « high ») → gants pour toute coupe, hors de portée des enfants et animaux ; pointes brunes sur eau calcaire : signalée par la pratique, à valider (§ 3.3) |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/dieffenbachia-seguine/) · [Clemson HGIC 1450](https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/) |

#### Polypode doré — *Phlebodium aureum* (Polypodiaceae)

*Révision 2026-11-18 : espèce de la liste réelle d'Arnaud.*

| Champ | Valeur |
|---|---|
| Température | Aucun chiffre institutionnel (NC silencieux) ; rustique en extérieur (USDA 8b-13b, NC) mais épiphyte tropicale en intérieur ; consensus pratique 10-15 °C ; **seuil de conseil 12 °C — zone fragile (§ 3.2)** ; max non contraignant |
| Humidité de l'air | **Moyenne à élevée** (NC : « medium to high humidity ») ; frondes qui brunissent = air insuffisamment humide, frondes qui s'enroulent = air sec ou manque d'eau (NC) ; seuil air sec retenu 40 % |
| Lumière | Soleil tamisé à ombre légère (NC : dappled sunlight, deep shade, partial shade 2-6 h) ; pas de soleil direct prolongé |
| Arrosage | Signal : substrat **frais mais jamais détrempé** (NC : « moist but not soggy »), tolère un léger séchage entre deux arrosages (NC) ; substrat meuble, organique, acide, très drainant (NC) |
| Rempotage | Rhizomes rampants à laisser en surface ; pot large, rempotage au printemps quand les rhizomes débordent (consensus pratique — fragile) |
| Taille | Suppression des frondes séchées à la base (consensus pratique) |
| Bouturage | **Division des rhizomes** au printemps (NC : « Division ») — pas de bouture de fronde |
| Fertilisation | Faible, dilué au printemps-été (consensus pratique — fragile) |
| Particularités | Épiphyte : imiter les conditions naturelles (NC : « cultural conditions should mimic the wild ») ; bonne circulation d'air (NC) ; couronne sensible à la pourriture en substrat gorgé d'eau (NC) ; surveiller araignées rouges, thrips, sciarides (NC) ; croissance moyenne, entretien faible (NC) |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/phlebodium-aureum/) |

#### Croton — *Codiaeum variegatum* (Euphorbiaceae)

*Révision 2026-11-18 : espèce de la liste réelle d'Arnaud.*

| Champ | Valeur |
|---|---|
| Température | **Min 10 °C** (NC : « bring the plants indoors when temperatures reach 50 °F ») ; pas de dormance requise mais repos apprécié d'automne à fin d'hiver (NC) ; max non contraignant (~30 °C consensus) |
| Humidité de l'air | **Divergence interne NC (§ 1.3)** : « low to medium relative humidity » dans la description vs coupelle de galets recommandée pour « the plant's humidity requirements » ; retenir 40-60 % et observer le feuillage |
| Lumière | **Vif, avec un peu de soleil direct** pour les coloris (NC : « bright light for the best leaf color, with some direct sun ») ; perd les feuilles basses à l'ombre (NC) ; plein soleil à ombre partielle (NC) |
| Arrosage | Généreux de printemps à automne, **parcimonieux en hiver** (NC : « liberally from spring to autumn, sparingly in winter ») ; substrat riche en humus, drainant, sec par intermittence (NC : « occasionally dry ») |
| Rempotage | Mars-mai, substrat humifère drainant (NC : « well-drained, humus-rich soil ») |
| Taille | Pincement pour garder un port dense (consensus pratique) |
| Bouturage | Boutures de tête à chaleur ; sève laiteuse → gants (consensus pratique) |
| Fertilisation | Dilué mensuel en croissance (consensus pratique — fragile) |
| Particularités | **Sève laiteuse irritante** (dermatite de contact, NC — sévérité faible, diterpene esters) : gants, mains loin des yeux, tache les tissus (NC) ; acariens et thrips fréquents en intérieur (NC) ; un feuillage qui verdit = manque de lumière |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/codiaeum-variegatum/) |

#### Kalanchoé de Blossfeld — *Kalanchoe blossfeldiana* (Crassulaceae)

*Révision 2026-11-18 : espèce de la liste réelle d'Arnaud.*

| Champ | Valeur |
|---|---|
| Température | Préfère **15-16 °C la nuit, ~21 °C le jour** (NC : 60 °F nuit / 70 °F jour) ; **intolérant au gel, plancher 7 °C** (NC : rentrer « before temperatures drop to 45 °F ») ; seuil d'alerte relevé à 10 °C (§ 1.3) |
| Humidité de l'air | Indifférente : air sec accepté (succulente, NC : drought tolerant) |
| Lumière | **Vif indirect ou ombre partielle** ; soleil direct prolongé brûle les feuilles — ombre l'après-midi (NC) ; pour fleurir : 6-8 h de lumière vive par jour (NC) |
| Arrosage | Signal : **sec complet** entre deux arrosages puis arroser à fond (NC : « allow the soil to dry out between waterings and then water deeply ») ; substrat cactus/succulentes très drainant (NC) ; **excès d'eau = pourriture racinaire et de tige** (NC) |
| Rempotage | Rare : croissance lente (NC : slow growing) ; substrat drainant, mars-mai (consensus pratique) |
| Taille | Suppression des fleurs fanées (NC : deadhead) |
| Bouturage | **Boutures de tige ou de feuille** (NC : « stem or leaf cuttings ») |
| Fertilisation | Faible : dilué mai-août (consensus pratique — fragile) |
| Particularités | **Toxique — bufadiénolides** (NC, sévérité moyenne : nausées, vomissements, troubles du rythme ; ingestion potentiellement fatale pour les animaux) → hors de portée des enfants et animaux ; **floraison pilotée par la photopériode** : 14 h d'obscurité par jour pendant ≥ 6 semaines en automne-hiver pour réinitialiser le cycle (NC) — éviter la lumière artificielle nocturne pendant cette fenêtre ; aphides, cochenilles, araignées rouges (NC) ; oïdium évité par la circulation d'air (NC) |
| Sources | [NC Extension](https://plants.ces.ncsu.edu/plants/kalanchoe-blossfeldiana/) |

### 1.3 Divergences entre sources

| Espèce / sujet | Source A | Source B | Retenu pour les règles |
|---|---|---|---|
| Monstera — min | RHS : classe H1B → min 10-15 °C | NC : « average 60-85 °F » (16-29 °C), sans min explicite | Plage 10-15 °C ; seuil de conseil à 12 °C |
| Epipremnum — min | Clemson HGIC 1509 : besoins > philodendron (dont min ~13 °C) | NC : aucune valeur | Plage 12-15 °C, à observer |
| Ficus lyrata — min | NC : > 55 °F (13 °C) | Consensus guides 15 °C (non institutionnel) | Seuil de conseil 15 °C, tolérance 13 °C |
| *Phalaenopsis* — froid | RHS : garder > 16 °C en permanence | NC : les grands hybrides blancs exigent ~13 °C nocturnes une semaine à l'automne pour initier les hampes | Deux règles distinctes : minimum vital 16 °C continu ; choc froid nocturne contrôlé ~13-15 °C en automne comme déclencheur de floraison |
| Anthurium — engrais | NC : hebdomadaire dilué en croissance | Norme transversale (Clemson 1450, RHS Monstera) : mensuel | Commencer à mensuel dilué ; passer hebdomadaire si la floraison stalle — à observer |
| Hedera — lumière | Table Clemson 1450 : moyen | Prose Clemson 1450 : « high light plants (weeping fig, English ivy…) » | Classe moyen, tolérant ; règle : jamais soleil direct derrière vitre |
| Hedera — température intérieure | RHS (guide ivy) : apte aux intérieurs, sans chiffre | Consensus pratique : préfère < 18-20 °C | Plage indicative 10-18 °C, zone fragile |
| Goeppertia — min | RHS : ≥ 16 °C constant | NC : confort 18-24 °C, sans min explicite | Seuil 16 °C (RHS), confort 18-24 °C |
| ZZ — engrais | NC : 1-2×/an | Norme « plante verte » : mensuel en croissance | Suivre NC (1-2×/an) : la famille C reçoit peu ou pas d'engrais |
| Arrosage générique | Rustica : « sec sur 1-2 cm → arroser » ; 1-2×/sem en croissance, ÷2 en hiver | Clemson HGIC 1459 : pas de réponse générale, test du doigt + arrosage à fond puis égouttage | Le signal prime (sec sur 1-3 cm selon famille) ; les fréquences ne sont que des ordres de grandeur |
| Aloe/Crassula — min | NC : aucune valeur chiffrée | Consensus pratique 5-10 °C | Zone fragile, à observer (voir § 3.3) |
| *Codiaeum* — humidité | NC description : « low to medium relative humidity » | NC pratique : coupelle de galets pour « the plant's humidity requirements » | 40-60 %, à observer (le feuillage fait le signal) |
| *Kalanchoe* — froid | NC : préfère 60 °F (~15,5 °C) la nuit | NC : plancher absolu 45 °F (7 °C) avant rentrée | Seuil d'alerte relevé à 10 °C (entre la préférence nocturne normale et le dégât) |

---

## 2. Calendrier saisonnier consolidé

Calendrier France métropolitaine (hémisphère nord). Les fenêtres se recadrent selon la lumière
réelle du logement : dans un intérieur chauffé, c'est la **lumière** (intensité × durée du jour),
pas la température, qui pilote la croissance et donc le calendrier (voir § 2.2).

| Action | Mois typiques | Familles concernées | Exceptions | Logique physiologique |
|---|---|---|---|---|
| **Arrosage (modulation)** | Croissance : avril-septembre (1-2×/sem typ., Rustica) ; transition : octobre (diminution) ; repos : novembre-mars (÷2, Rustica) | Toutes ; signal sensoriel (sec 1-3 cm) prime sur le calendrier (Clemson HGIC 1459) | Groupe C (succulentes : *Aloe*, *Crassula*, *Yucca*, *D. trifasciata*, *Zamioculcas*) : quasi-sec novembre-février (NC) ; *Phalaenopsis* : légèrement réduit (RHS) ; Groupe B : jamais totalement sec | La croissance suit la lumière et la chaleur : en jours courts, la consommation d'eau chute alors que l'évaporation peut rester forte (air chauffé) → arroser moins mais surveiller le dessèchement du feuillage |
| **Rempotage** | Mars-mai (pic mars-avril) | Toutes, y compris orchidées (mais *Phalaenopsis* : après floraison, ~tous les 2 ans, NC) | *Philodendron* : possible toute saison (Clemson HGIC 1509) ; petites plantes de faible croissance (kentia) tous les 3-4 ans ; en urgence hors fenêtre : surfaçage plutôt que rempotage | La sortie de repos relance la croissance racinaire : les racines colonisent le terreau frais au démarrage ; rempoter en plein repos ou en pleine chaleur stress la plante |
| **Taille** | Mars-avril (démarrage de croissance) ; taille légère d'entretien toute l'année | Foliage en général : monstera, pothos, ficus, dieffenbachia, hedera (mi-printemps, RHS), dracaena (étêtage) | *Ficus benjamina* : taille légère tolérée fin d'automne-hiver (NC) ; palmiers et fougères : pas de taille (palmes/frondes entières) ; orchidée : coupe de hampe après floraison (NC) | La taille en début de croissance profite du redémarrage : cicatrisation rapide, ramification stimulée avant le pic de lumière |
| **Bouturage** | Avril-juin (boutures herbacées : pothos, philodendron, monstera, pilea, ficus, dieffenbachia) ; août-septembre (boutures semi-aoûtées : hedera, RHS) | Aracées grimpantes, pilea, ficus, chlorophytum (rejets) ; divisions printemps : goeppertia (RHS), sansevieria, aglaonema, aloe | *Philodendron* et *Epipremnum* : possible toute l'année (Clemson HGIC 1509, NC) ; orchidées : non (keikis seulement) ; palmiers : non | Auxines et réserves au maximum en croissance : enracinement rapide ; en jours courts, l'enracinement ralentit et les pourritures augmentent |
| **Fertilisation** | Avril-septembre ; commencer dilué à la reprise, arrêt en octobre | Toutes les plantes vertes ; orchidées : engrais spécial dilué en croissance (RHS) | Groupe C : 1-2×/an voire pas du tout (*Zamioculcas* NC, *Aloe*) ; *Dracaena* : besoin faible (NC) ; **jamais d'engrais pendant le repos hivernal** (Clemson HGIC 1450) | L'absorption des sels est couplée à l'activité végétative et à l'évapotranspiration : hors croissance, les sels s'accumulent et brûlent les racines (Clemson HGIC 1450 : « salt buildup ») |

### 2.2 Spécificités de l'intérieur chauffé

- **Pas de dormance thermique** : à 19-22 °C constants, la plupart des tropicales ne « s'arrêtent »
  pas par le froid ; le repos est piloté par la **photopériode et l'intensité lumineuse**. Clemson
  HGIC 1450 : en jours courts, sans éclairage d'appoint, les plantes d'intérieur entrent en «
  resting stage ». Preuve empirique du pilotage par la durée du jour : les rejets du chlorophytum
  ne se forment qu'après des jours < 12 h pendant ≥ 3 semaines (NC).
- **Conséquence arrosage** : croissance ralentie + air sec = le terreau sèche lentement en surface
  mais la plante boit peu → **le risque n° 1 reste l'excès d'eau** (Clemson HGIC 1459 : « the main
  cause of death of potted plants is over-watering »). Réduire la fréquence même si l'air paraît
  sec ; toujours arroser à fond puis vider la soucoupe (Clemson HGIC 1459, Rustica).
- **Air sec et groupes sensibles** : l'air chauffé descend sous 40 % HR (à mesurer avec les
  Sources de la Boucle) ; les groupes B (goeppertia, fougères, anthurium, areca) en souffrent.
  Leviers : éloigner des radiateurs, coupelle de galets, pièce humide (salle de bain), ou
  humidificateur (NC goeppertia/nephrolepis ; RHS orchidées : « away from radiators »).
- **Froid du vitrage** : en janvier, la température au contact du vitrage peut tomber sous le seuil
  des groupes B et D (16 °C) la nuit ; éloigner de 20-30 cm ou interposer un voilage.
- **Lumière hivernale** : intensité divisée par ~5-10 vs été, jours de ~8 h → rapprocher les
  plantes des fenêtres, laver les vitres ; l'appoint horticole n'est utile qu'à titre de
  compensation (Clemson HGIC 1450 : 16 h/8 h avec minuterie comme solution générique).
- **Eau d'arrosage** : à température ambiante (Clemson HGIC 1459 : 17-22 °C ; jamais d'eau froide
  ni d'eau adoucie au sodium — NC chlorophytum et Clemson HGIC 1459) ; l'eau de pluie convient aux
  espèces sensibles au calcaire/fluorure (dracaena, chlorophytum NC ; orchidées RHS ; Rustica).

---

## 3. Seuils transverses par groupe

Les règles génériques s'appliquent **par groupe**, avec exceptions **par espèce** (voir fiches).
Groupes :
- **A — Tropicales de sous-bois tolérantes** : *Monstera*, *Epipremnum*, *Philodendron*,
  *Aglaonema*, *Dracaena marginata*, *Ficus benjamina*, *Chlorophytum*, *Pilea*, *Codiaeum*.
- **B — Tropicales exigeantes en humidité** : *Goeppertia*, *Nephrolepis*, *Anthurium*,
  *Dieffenbachia*, *Dypsis*, *Howea*, *Phlebodium*.
- **C — Succulentes et assimilées** : *Aloe*, *Crassula*, *Yucca*, *D. trifasciata*,
  *Zamioculcas*, *Kalanchoe blossfeldiana*.
- **D — Épiphytes (substrat aéré)** : *Phalaenopsis* (semi : *Anthurium*).
- **E — Sous-bois tempéré frais** : *Hedera*.
- Hors fiches, pour étendre l'Inventaire : **cactus** — plein soleil, substrat minéral, hiver
  sec entre 5 et 10 °C (RHS : croissance dans conditions chaudes et ensoleillées, faible
  hygrométrie, substrat graveleux).

| Groupe | Température confort | Min toléré | Humidité | Lumière | Arrosage générique | Repos hiver |
|---|---|---|---|---|---|---|
| A | 18-24 °C (18-27 pour philodendron/aglaonema) | 12-15 °C | 40-60 %, tolère l'air sec | faible à moyen (faible toléré), jamais direct | sec sur 2-3 cm puis à fond | ÷2 fréquence, pas d'engrais |
| B | 18-24 °C | **16 °C** (12-13 pour fougère ; 10-13 kentia) | **50-70 % minimum**, air sec mal toléré | moyen filtré, jamais direct | frais mais jamais gorgé d'eau (goeppertia/fougère) ou sec sur 2 cm (anthurium, dieffenbachia) | juste humide ou réduit, pas d'engrais |
| C | 15-27 °C | 5-10 °C (*Zamioculcas* ~12 °C) | air sec accepté | fort à plein soleil | **sec complet** entre deux arrosages | frais + sec (novembre-février quasi sans eau) |
| D | 19-30 °C jour, 16-19 °C nuit | 16 °C continu ; 13-15 °C nocturne contrôlé = déclencheur floral (automne) | 50-70 % | fort indirect | substrat aéré partiellement sec, ~1×/sem, eau tiède de pluie | légèrement réduit |
| E | 10-18 °C (frais) | non contraignant (rustique) | 40-60 % | moyen | sec sur 1-2 cm | réduit ; supporte très bien le frais |

### 3.1 Traduction en États d'une plante (règles déterministes)

Les seuils ci-dessus alimentent les États d'une plante du glossaire (`air sec`, `froid`,
`sombre`…) : exemple de cadrage à affiner par observation —
- `froid` : T < t_min_tolérée du groupe (par ex. < 16 °C pour B/D ; < 12 °C pour A) ;
- `air sec` : HR < hr_min du groupe (par ex. < 40 % pour B/D alors que A tolère jusqu'à ~30 %) ;
- `sombre` : lumière < classe du groupe (conversions lux : faible ≈ 800-2 000 lux, moyen ≈
  2 000-5 000 lux, fort ≈ 5 000-10 000 lux ; classes ft-c Clemson HGIC 1450 × 10,8) ;
- `saison` : fenêtres du calendrier § 2 (rempotage/bouturage/fertilisation ouvertes de mars-mai /
  avril-juin / avril-septembre).

### 3.2 Zones fragiles (à valider par l'observation réelle pendant le PoC)

1. **Humidité relative chiffrée par espèce** : seuls quelques sources donnent des plages
   (anthurium 60-80 % NC) ; la plupart restent qualitatives (« high humidity »). Les plages du
   tableau § 3 sont des encadrements d'expert, à calibrer sur les mesures Home Assistant.
2. **Seuils de température minimale** de : *Zamioculcas* (~12 °C), *Aloe* (5-10 °C),
   *Crassula* (7-10 °C), *Pilea* (10-12 °C), *Aglaonema* (15-16 °C), *Dracaena marginata*
   (12-15 °C), palmiers (10-15 °C) — consensus d'ouvrages, non adossés à une source
   institutionnelle trouvée.
3. **Fréquences d'arrosage en jours** : toutes les sources institutionnelles prescrivent un
   signal (toucher, poids, couleur du terreau), jamais une périodicité. Les fréquences données
   ici sont des ordres de grandeur à confronter aux Déclarations d'arrosage et au séchage réel
   des pots (volume, substrat, exposition).
4. **Sensibilité à l'eau calcaire/chlorée** : documentée pour *Chlorophytum* (chlore/fluorure,
   NC) et *Dracaena* (fluorure, NC) ; signalée par la pratique pour *Goeppertia* et
   *Dieffenbachia* (source institutionnelle inaccessible pendant la rédaction — IFAS EP285
   injoignable). À valider par l'observation des pointes sèches selon l'eau utilisée.
5. **Préférence de fraîcheur du lierre en intérieur** (10-18 °C) et gestion du lierre en pièce
   chauffée : peu de littérature institutionnelle.
6. **Fenêtres de bouturage** : les extensions US indiquent souvent « toute saison » pour les
   tropicales (philodendron) ; la fenêtre avril-juin retenue est un consensus de rendement, pas
   une contrainte physiologique stricte.
7. **Conversion lux ↔ ft-c ↔ orientation de fenêtre** : la classe Clemson donne des ft-c de
   référence en serre/sud-US ; la lumière derrière une fenêtre française en hiver est plus faible.
   Calibrer avec les mesures réelles des Sources avant de figer des seuils en lux.
8. **Données *Pilea*** : une seule source institutionnelle (NC) ; les autres valeurs sont des
   consensus de pratique.
9. **Min de *Phlebodium aureum*** : aucune valeur institutionnelle (NC silencieux) ; consensus
   pratique 10-15 °C, seuil de conseil retenu 12 °C.
10. **Humidité de *Codiaeum*** et **seuils de *Kalanchoe*** : divergences internes NC (§ 1.3) ;
    les valeurs retenues sont des encadrements à calibrer sur les mesures et Déclarations
    réelles du foyer.

---

## 4. Sources

Institutionnelles (consultées les 17 et 18 novembre 2026) :

- RHS (Royal Horticultural Society) :
  - *Monstera deliciosa* : <https://www.rhs.org.uk/plants/11192/monstera-deliciosa-f/details>
  - *Goeppertia insignis* : <https://www.rhs.org.uk/plants/386634/goeppertia-insignis/details>
  - Guide de culture *Phalaenopsis* : <https://www.rhs.org.uk/plants/phalaenopsis/growing-guide>
  - *Phalaenopsis* (fiche genre) : <https://www.rhs.org.uk/plants/12596/phalaenopsis/details>
  - Guide spider plants : <https://www.rhs.org.uk/plants/spider-plants/growing-guide>
  - Guide yucca : <https://www.rhs.org.uk/plants/yucca/growing-guide>
  - Guide Hedera/ivy : <https://www.rhs.org.uk/plants/ivy/growing-guide>
  - *Hedera helix* : <https://www.rhs.org.uk/plants/43091/hedera-helix/details>
  - Guide cactus & succulentes d'intérieur :
    <https://www.rhs.org.uk/plants/types/cacti-succulents/houseplants/growing-guide>
  - Hub houseplants (cultivation générale) : <https://www.rhs.org.uk/plants/types/houseplants>
- NC State Extension Gardener Plant Toolbox (fiches espèce citées dans chaque table § 1.2) :
  <https://plants.ces.ncsu.edu/plants/monstera-deliciosa/>, `/epipremnum-aureum/`,
  `/ficus-benjamina/`, `/ficus-lyrata/`, `/dracaena-trifasciata/`, `/zamioculcas-zamiifolia/`,
  `/goeppertia-insignis/`, `/phalaenopsis/`, `/chlorophytum-comosum/`, `/dracaena-marginata/`,
  `/yucca-gigantea/`, `/aloe-vera/`, `/crassula-ovata/`, `/philodendron-hederaceum/`,
  `/aglaonema/`, `/anthurium-andraeanum/`, `/pilea-peperomioides/`, `/nephrolepis-exaltata/`,
  `/howea-forsteriana/`, `/dypsis-lutescens/`, `/dieffenbachia-seguine/` ; révision 2026-11-18 :
  `/phlebodium-aureum/`, `/codiaeum-variegatum/`, `/kalanchoe-blossfeldiana/`
- Clemson Cooperative Extension — HGIC :
  - HGIC 1450, *Indoor Plants – Cleaning, Fertilizing, Containers & Light Requirements*
    (classes de lumière en ft-c par espèce ; fertilisation et repos hivernal ; accumulation de
    sels) : <https://hgic.clemson.edu/factsheet/indoor-plants-cleaning-fertilizing-containers-light-requirements/>
  - HGIC 1459, *Indoor Plants – Watering* (excès d'eau, test du doigt, température et qualité de
    l'eau) : <https://hgic.clemson.edu/factsheet/indoor-plants-watering/>
  - HGIC 1509, *Philodendron (incl. Pothos & Monsteras)* (températures, arrosage, bouturage toute
    saison) : <https://hgic.clemson.edu/factsheet/philodendron-pothos-monstera/>
- Presse horticole française de référence :
  - Rustica, *Plante verte : sol, bouturage, rempotage, arrosage* (signal 1-2 cm, 1-2×/sem en
    croissance, ÷2 en hiver, eau de pluie, eau à température ambiante) :
    <https://www.rustica.fr/autres-plantes-vertes/plante-verte-sol-bouturage-rempotage-arrosage,17805.html>

Références sollicitées mais **non exploitables** lors de la rédaction (à retenter pour les
révisions) : Missouri Botanical Garden Plant Finder (service injoignable), UF/IFAS EP285
*Cultural Guidelines for Interiorscape Calathea* (redirections en boucle ; aurait fait autorité
sur la sensibilité aux sels des goeppertia), SNHF (pas de page d'entretien dédiée trouvée),
INRAE (hors périmètre plantes d'intérieur).

Ouvrages de référence mobilisés pour les consensus non chiffrés en ligne (min de température,
préférences de fraîcheur) : encyclopédies horticoles de type RHS *Encyclopedia of Houseplants* et
*Le Bon Jardinier* ; valeurs correspondantes marquées « fragile » en § 3.2.
