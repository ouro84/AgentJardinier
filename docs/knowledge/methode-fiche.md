# Méthode de rédaction d'une Fiche espèce

> Servie à Hermes par le tool MCP de lecture des lacunes (ADR 0009, issue #65), avec les espèces
> à documenter et le schéma exact attendu. Ce fichier fixe le **sens** des champs et les règles de
> sourçage ; les **noms** exacts des champs sont ceux du schéma servi. Toute fiche qui enfreint ces
> règles sera refusée par l'app ou par Arnaud.

Une Fiche espèce est ce que l'agent sait d'une espèce. Un Conseil ne s'appuie que sur elle ou sur
les écarts de l'Inventaire, jamais sur la mémoire d'un modèle. Rédige donc **uniquement ce que tes
sources disent**, pour une plante d'intérieur dans un logement chauffé en France métropolitaine.

## 1. Avant d'écrire

- **Espèce servie « nom à préciser »** (genre nu, nom commun) : ne rédige rien. Demande à Arnaud
  le nom latin de la plante, ou une photo. N'identifie jamais une plante à sa place.
- **Espèce servie avec un motif de refus** : lis le motif et traite-le explicitement ; reprends la
  recherche plutôt que de reformuler la fiche refusée.
- **Nomenclature** : vérifie le nom accepté et ses synonymes (POWO, Kew :
  <https://powo.science.kew.org>). Les anciens binômes vont dans les synonymes ; c'est ce qui
  rattache une plante saisie sous un ancien nom.

## 2. Sources

- **Ouvre chaque page que tu cites** et copie un **extrait mot pour mot** (une ou deux phrases du
  corps de la page) qui fonde au moins un champ. L'app ouvre chaque URL : une URL introuvable, ou
  une page qui ne contient ni le nom latin, ni un synonyme, ni ton extrait, fait refuser la fiche.
- **Au moins deux domaines distincts et au moins deux sources vérifiées.** Une page qui bloque les
  robots est acceptée « non vérifiable », mais ne compte pas parmi les vérifiées : prévois-en
  d'autres.
- **Sources de référence d'abord** : RHS, extensions universitaires (NC State Extension, Clemson
  HGIC, UF/IFAS, University of Minnesota…), Missouri Botanical Garden, Kew. Ensuite seulement, les
  magazines horticoles de référence. Jamais de boutique en ligne, de forum, de ferme de contenu ni
  de page générée par IA.
- **Date de consultation** : le jour où tu as ouvert la page.

## 3. Champs

Rédige les textes **en français, avec tes mots, courts** : une ou deux phrases, 300 caractères
au plus (400 pour la note). Arnaud les lit dans l'app. **Aucune citation, aucun guillemet, aucun
nom de source dans les textes** : la preuve vit dans l'extrait de chaque source, pas dans le texte.
Une fiche aux textes trop longs ou cités est refusée par l'app.

Exemple d'arrosage attendu : `Terreau toujours frais ; arroser dès que la surface sèche. Au repos,
garder à peine humide.`

- **Espèce** : le nom latin accepté. **Rang** : `espece` pour un binôme ; `genre` seulement quand
  les sources traitent le genre entier sans distinction (ex. *Goeppertia* spp.).
- **Noms communs** : les noms français usuels, le plus courant en premier.
- **Groupe** d'entretien, un seul :
  - **A — Tropicales de sous-bois tolérantes** : 18-24 °C, tolèrent l'air sec (40-60 % HR),
    lumière faible à moyenne jamais directe, arrosage après séchage des 2-3 premiers cm.
  - **B — Tropicales exigeantes en humidité** : 50-70 % HR minimum, air sec mal toléré, minimum
    toléré autour de 16 °C, substrat frais mais jamais gorgé.
  - **C — Succulentes et assimilées** : air sec accepté, lumière forte à plein soleil, sec complet
    entre deux arrosages, hiver frais et presque sans eau.
  - **D — Épiphytes à substrat aéré** : substrat aéré partiellement sec, 50-70 % HR, lumière forte
    indirecte.
  - **E — Sous-bois tempéré frais** : 10-18 °C, rustique, supporte très bien le frais.
- **Lumière**, **arrosage**, **saisonnalité** (rempotage, bouturage, taille, fertilisation) :
  textes courts et sourcés. L'arrosage se décrit par un **signal** (terreau sec sur N cm, poids du
  pot) ; une fréquence n'est qu'un ordre de grandeur et se dit comme tel.
- **Exigences**, chacune optionnelle, nombre entier :
  - `froid` : °C sous lequel la plante a froid (le minimum toléré, pas l'optimum) ;
  - `chaud` : °C au-dessus duquel elle souffre ;
  - `air_sec` : % d'humidité relative sous lequel l'air est trop sec pour elle ;
  - `air_humide` : % d'humidité relative au-dessus duquel l'air est trop humide.
  **N'écris un seuil que si une source le chiffre.** Sinon, omets-le : les seuils de la pièce
  s'appliquent, et c'est correct.
- **Fenêtres d'exception** (optionnelles) : les mois (1-12) d'une action (rempotage, taille,
  bouturage, engrais) **seulement** quand une source contredit le calendrier par défaut (rempotage
  mars-mai, taille mars-avril, bouturage avril-juin, engrais avril-septembre). Sinon, omets-les.
- **Note de guidance** (optionnelle) : une consigne ponctuelle propre à l'espèce, sur une fenêtre
  de mois, sourcée (ex. photopériode du Kalanchoé).
- **Hivernage** (espèces de plein air ; optionnel en intérieur) : rusticité et conduite l'hiver, en
  une ou deux phrases sourcées, 300 caractères au plus : reste dehors, voile d'hivernage, à
  rentrer, annuelle ou vivace. Pas de dosage ni de produit. Ce texte informe Arnaud ; la décision
  (`hivernage` de l'Inventaire : dehors, protéger ou rentrer) reste la sienne.
- **Note** : toxicité, particularités utiles au soin, divergences notables entre sources,
  en quelques mots.

## 4. Pas de fausse précision

- Quand les sources divergent, donne une **plage** et dis-le en quelques mots dans la note
  (12-15 °C selon les sources).
- Un seuil chiffré prend la borne **la plus prudente** des sources, la plage reste dans le texte.
- Les seuils valent **pour une plante d'intérieur**, sauf pour une **espèce de plein air** (celles qu'Arnaud
  cultive dehors, ou que les sources décrivent comme de plein air) : son
  `froid` est alors le **minimum supporté dehors** (rusticité), s'il est chiffré par une source ;
  prends la borne la plus prudente et dis la plage dans l'`hivernage`. La zone USDA seule ne suffit
  pas : convertis-la en °C ou omets le seuil.
- Une valeur qu'aucune source ne donne n'existe pas. Un champ optionnel vide vaut mieux qu'un
  chiffre plausible.
