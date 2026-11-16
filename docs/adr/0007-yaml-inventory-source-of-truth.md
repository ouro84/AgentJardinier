# Inventaire YAML versionné comme source de vérité des besoins

La vérité « un Ficus en pot de 20 cm, dans un salon à 21°C, veut X » devait vivre dans un YAML tenu
à la main, dans une API externe (type Perenual) ou dans la connaissance du LLM. Décision (grilling
du 2026-11-16) : **YAML versionné dans le repo** — par plante : espèce, pot, pièce, seuils
(humidité ambiante acceptable, température, saisonnalité). En V1 la saisie est manuelle via le
formulaire de l'app ; le préremplissage par analyse photo (vision LLM → formulaire prérempli →
relecture humaine) est un incrément postérieur.

Pourquoi : mesurable, versionnable, sans dépendance externe, et fidèle à l'éthos du projet
(« ne jamais inventer ») appliqué aux faits du domaine — la connaissance d'espèce d'un LLM est
invérifiable et peut arroser un cactus comme une fougère. L'API externe reste un enrichissement
post-PoC, pas une fondation.

## Conséquences

- Ajouter une plante = éditer le YAML (directement ou via le formulaire de l'app qui écrit le
  fichier monté en volume) ; la version git reste canonique.
- Un Conseil ne peut jamais reposer sur une connaissance d'espèce qui n'est pas dans l'Inventaire.
