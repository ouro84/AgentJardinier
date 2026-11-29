# AgentJardinier

PoC d'agent IA d'accompagnement au jardinage : lit les sources de données domotique (Home
Assistant) et produit des conseils d'entretien pour les plantes d'intérieur.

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
taille. Fait partie des données de la boucle au même titre qu'une mesure.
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

**Inventaire** :
La vérité sur les plantes suivies : espèce, pot, pièce, exigences (seuils par espèce). Tenu dans
un fichier YAML versionné, préremplissable depuis l'app via analyse photo d'une plante.
_Avoid_ : catalogue, base de plantes

### Le canal

**Sollicitation** :
Une prise de parole dans le canal Hermes, initiée par l'agent (récap hebdomadaire, alerte,
guidance saisonnière) ou par Arnaud (question, Déclaration). L'agent pilote : la majorité des
Sollicitations part de lui. Unité de mesure de la pertinence (M5).
_Avoid_ : notification (réservée au futur push HA), message, interaction
