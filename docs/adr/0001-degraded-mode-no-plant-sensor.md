# Mode dégradé : la boucle démarre sans capteur dédié plante

La prémisse de départ (« j'ai déjà des capteurs à domicile ») s'est révélée fausse pour les plantes :
l'instance HA ne contient aucune mesure de sol ni de lumière dédiée (Netatmo = portes/fenêtres et
caméras, Airzone = clim, plus la météo). Décision (grilling du 2026-11-16) : la boucle démarre en
**mode dégradé** — climat par pièce (Airzone), météo (MET) et Déclarations d'Arnaud (« j'ai arrosé »)
comme Sources, sans aucun achat.

Pourquoi : une Source est une extension additive de la boucle, donc la plomberie se construit une
seule fois et les capteurs dédiés (type Mi Flora BLE + proxy ESP32, ou téléphone en caméra) s'y
branchent plus tard sans refonte. Prouver la boucle ne coûte alors zéro euro et zéro semaine de
livraison de matériel.

## Conséquences

- Les conseils d'arrosage restent approximatifs tant qu'aucune mesure de sol n'existe : les règles
  s'appuient sur des États climatiques (air sec, froid), pas sur l'humidité du sol.
- Le critère de succès (3 mois de service pertinent) s'évalue en mode dégradé, et c'est assumé.
