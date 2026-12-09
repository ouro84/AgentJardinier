# AgentJardinier

PoC d'agent IA d'accompagnement au jardinage : lit les sources de données domotique (Home
Assistant) et produit des conseils d'entretien pour les plantes d'intérieur et d'extérieur.

## Language

### La boucle

**Boucle** :
Le cœur du PoC : sources de données → analyse → conseil. Toute contribution fait avancer la boucle
ou l'affermir.
_Avoid_ : pipeline, workflow

**Mode dégradé** :
Le fonctionnement de la boucle sans capteur dédié plante (pas de mesure d'humidité du sol) : le
climat ambiant, la météo et l'historique déclaré remplacent la mesure.
_Avoid_ : fallback, mode sans capteur

**Pièce** :
Un lieu de la maison où vivent des plantes (`config/rooms.yaml`, ADR 0013). Une pièce mesurée a un
thermostat Airzone ; une pièce estimée n'en a pas et reçoit un climat estimé depuis les pièces
mesurées (distance + ensoleillement par les fenêtres). L'estimation est traitée comme une mesure
et marquée « estimée ».
_Avoid_ : room (en français à l'écran)

**Pièce extérieure** :
Un lieu dehors où vivent des plantes (`exterieur: true` dans `config/rooms.yaml`, ADR 0014). Son
climat est celui de la météo (met.no), prévisions comprises (ADR 0015), pas un thermostat ni une
estimation. Elle n'a pas d'États d'humidité.
_Avoid_ : jardin (trop flou), extérieur seul

**Zone** :
Un sous-découpage nommé d'une Pièce extérieure (terrasse, massif nord) : exposition, abri et un
décalage de température non calibré (ADR 0014). La plante d'extérieur référence sa Zone, jamais
directement une coordonnée.
_Avoid_ : secteur, emplacement

**Plan** :
Une vue de la maison (intérieur) ou du jardin (extérieur) faite de formes dans `config/plans.yaml`
(ADR 0017). Une forme de pièce ou de zone porte l'id de `rooms.yaml` ; la plante y a une position
(`position` de l'Inventaire), pour l'affichage seulement : la Zone reste la référence de climat.
_Avoid_ : carte, schéma

**Source** :
Une entrée de données de la boucle. Sources actées en mode dégradé : climat par pièce (Airzone),
météo (met.no), image (caméra Netatmo).
_Avoid_ : capteur (réservé à un futur capteur physique dédié plante), intégration

**Relevé lumière** :
Le constat horaire tiré de la Source image sur la zone des plantes : pièce sombre (caméra en
vision nocturne infrarouge), lumière naturelle (soleil levé) ou artificielle (soleil couché),
avec une luminance relative. Seul le relevé est historisé, jamais l'image. Ce n'est pas un État :
aucune règle ne le juge en M4.
_Avoid_ : capteur de lumière, mesure lux

**Déclaration** :
Un événement saisi par Arnaud que les sources ne voient pas : « j'ai arrosé », rempotage,
taille, rentrée ou sortie d'une plante en pot (qui change sa pièce). Fait partie des données de la boucle au même titre qu'une mesure.
_Avoid_ : saisie manuelle, log utilisateur

### Le conseil

**État d'une plante** :
Un état discret calculé par les règles à partir des sources : air sec, froid, sombre… Entrée
déterministe et testable du conseil.
_Avoid_ : alerte (réservé à la notification), statut

**Conseil** :
La sortie de la boucle : une recommandation d'entretien en français, formulée par le LLM à partir
des états, de l'inventaire et de l'historique.
_Avoid_ : réponse, output

**Avis** :
La réponse de l'agent à une question d'Arnaud sur une plante, avec photo éventuelle (ADR 0012).
Distinct du Conseil : il peut porter un jugement du modèle, étiqueté « non sourcé » et borné par
des garde-fous. Noté comme un Conseil, mais hors S1-S4 pendant la Période d'évaluation en cours.
_Avoid_ : diagnostic, réponse

**Inventaire** :
La vérité sur les plantes suivies : nom, espèce, pièce, ce qui est propre à la plante (pot,
emplacement…) et ses seuls écarts à la Fiche espèce. Tenu dans un fichier YAML ; une plante s'y
ajoute depuis une photo.
_Avoid_ : catalogue, base de plantes

**Fiche espèce** :
Ce que l'agent sait d'une espèce, toujours sourcé : exigences, lumière, arrosage, saisonnalité,
avec les références qui les fondent. L'agent la rédige lui-même et la révise sans jamais effacer
une version passée. Un Conseil ne s'appuie que sur la Fiche espèce ou sur les écarts de
l'Inventaire, jamais sur la mémoire du modèle.
_Avoid_ : encyclopédie, base de plantes, connaissance du LLM

**Ébauche** :
Une plante ajoutée à l'Inventaire alors que son espèce n'a pas encore de Fiche espèce. Ses États
suivent les seuils de sa pièce et aucun conseil d'espèce n'est formulé tant que l'agent n'a pas
rédigé la fiche.
_Avoid_ : brouillon, plante incomplète

### Le canal

**Sollicitation** :
Une prise de parole dans le canal Hermes, initiée par l'agent (récap hebdomadaire, alerte,
guidance saisonnière) ou par Arnaud (question, Déclaration). L'agent pilote : la majorité des
Sollicitations part de lui. Unité de mesure de la pertinence (M5).
_Avoid_ : notification (réservée au futur push HA), message, interaction

### L'évaluation

**Notation** :
Le jugement d'Arnaud sur une Sollicitation poussée ou un Conseil demandé : pertinent, non
pertinent ou dangereux (avec un motif). Donnée depuis Hermes, en réponse au message, ou depuis le
Journal. En ajout seul : la plus récente fait foi. Matière de S1 et S2 (ADR 0010).
_Avoid_ : note, vote, feedback, rating

**Cas multi-facteur** :
Un Conseil dont une plante cumule au moins deux familles de facteurs (climat, entretien, lumière,
saison, météo), confirmé par Arnaud avec la raison pour laquelle une règle Home Assistant ne
l'aurait pas produit. La preuve du delta du projet (S4).
_Avoid_ : cas complexe, corrélation

**Période d'évaluation** :
Les 3 mois de service continu sur lesquels se calculent S1-S4. Démarre au déploiement du journal
M5 ; un trou de service la prolonge de sa durée, sans la remettre à zéro.
_Avoid_ : phase de test, période d'essai

**Incident** :
Un échec de la Boucle ou de son canal, enregistré en ajout seul : écrit par l'app (cycle HA
échoué, cascade LLM épuisée, réveil Hermes en échec, démarrage de l'app) ou déclaré par Arnaud
pour ce que l'app ne voit pas. Matière du volet incidents du verdict (ADR 0011). Une interruption
de plus de 24 h n'est pas un Incident : elle prolonge la Période d'évaluation.
_Avoid_ : erreur, panne, bug

**Bilan intermédiaire** :
Le point d'étape aux bornes de mois de la Période d'évaluation (M+1, M+2), posté sur l'issue du
verdict : S1-S4, couverture, Incidents, coûts, candidats S4. Il signale, il ne décide pas.
_Avoid_ : rapport, revue mensuelle
