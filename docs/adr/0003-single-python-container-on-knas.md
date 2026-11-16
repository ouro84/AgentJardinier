# Un container Python unique sur KNAS : cerveau FastAPI + UI Next.js statique

Le cerveau doit vivre sur un réseau qui joint HA en privé (token long-lived) : HA n'est exposé
nulle part (pas de port forwarding, pas de Nabu Casa, tailnet only), ce qui écarte Vercel et tout
cloud pour le cerveau. Décision (grilling du 2026-11-16) : **un seul container Python slim** sur le
KNAS — FastAPI (client HA, règles, API) servant une UI Next.js en *static export* (pas d'API routes
Next ; l'UI appelle FastAPI). Le precedent maison (backend Agentic OS : Python 3.13, uv, client HA
REST mocké avec respx, compose KNAS) est réutilisé tel quel.

Pourquoi : un seul runtime évite deux containers (la crainte de saturation du NAS est écartée par
les chiffres — ~100 Mo de RSS pour un service Python slim sur 16 Go, mais la contrainte réelle du
NAS est le disque à 85 %, d'où la discipline d'image slim) ; le precedent Python HA-client est rodé
chez Arnaud ; le stack TypeScript intégral (une seule UI Node) restait honorable mais aurait réécrit
le client HA sans precedent.

## Options considérées

- **Process natif QNAP + cron** : moins de disque mais pas d'init standard fiable sous QTS, venv qui
  pourrit, zéro isolation — plus fragile que docker pour un service continu.
- **PC Windows** : jamais allumé en continu — incompatible avec la boucle proactive.
- **Raspberry Pi dédié** : dupliquer l'ops pour un PoC = sur-ingénierie.
- **Vercel** : ne peut pas joindre HA en privé ; l'UI seule pourrait y vivre un jour, mais le
  tailnet couvre déjà l'accès depuis PC et téléphone.

## Conséquences

- L'UI est un *static export* : pas de routes API Next.js, pas de SSR côté Next.
- Toute nouvelle dépendance lourde se justifie avant d'entrer dans l'image (contrainte disque).
