# Issue tracker: GitHub

Issues et specs de ce repo vivent en GitHub issues. Toutes les opérations passent par la CLI `gh`.

## Conventions

- **Créer une issue** : `gh issue create --title "..." --body "..."`. Heredoc pour les corps multi-lignes.
- **Lire une issue** : `gh issue view <number> --comments`, filtrer les commentaires par `jq` et récupérer aussi les labels.
- **Lister les issues** : `gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'` avec filtres `--label` et `--state` appropriés.
- **Commenter une issue** : `gh issue comment <number> --body "..."`
- **Appliquer / retirer un label** : `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- **Fermer** : `gh issue close <number> --comment "..."`

Le repo s'infère de `git remote -v` ; `gh` le fait automatiquement dans un clone.

## Spécificités de ce repo

- Jalons : titres exacts (lire les tirets tels quels : cadratin pour M0/M1/M3-M5, trait d'union
  pour M2a/M2b) — `M0 — Découverte`, `M1 — Boucle dégradée (lecture)`,
  `M2a - Conseil & canal (à la demande)`, `M2b - L'agent prend l'initiative`, `M3 — UI & auth`,
  `M4 — Source image`, `M5 — Évaluation` — à utiliser tels
  quels dans `gh issue create --milestone "..."`. Contenu : voir `ROADMAP.md`.
- Projet : « AgentJardinier », numéro 12 — ajouter une issue au projet :
  `gh project item-add 12 --owner ouro84 --url <issue-url>`.
- Labels existants hors périmètre triage : `loop`, `ui`, `ops`, `measure`, `documentation`.
- Langue des issues : français (contenu produit), titres compris.

## Pull requests as a triage surface

**PRs as a request surface: no.** _(Passer à `yes` si ce repo traite les PRs externes comme des
demandes de fonctionnalités ; `/triage` lit ce flag.)_

Quand le flag est à `yes`, les PRs suivent les mêmes labels et états que les issues, via les
équivalents `gh pr` :

- **Lire une PR** : `gh pr view <number> --comments` et `gh pr diff <number>` pour le diff.
- **Lister les PRs externes à trier** : `gh pr list --state open --json number,title,body,labels,author,authorAssociation,comments` puis ne garder que les `authorAssociation` `CONTRIBUTOR`, `FIRST_TIME_CONTRIBUTOR` ou `NONE` (éliminer `OWNER`/`MEMBER`/`COLLABORATOR`).
- **Commenter / labelliser / fermer** : `gh pr comment`, `gh pr edit --add-label`/`--remove-label`, `gh pr close`.

GitHub partage un espace de numérotation entre issues et PRs : un `#42` nu peut être l'un ou
l'autre — résoudre avec `gh pr view 42`, puis `gh issue view 42` en repli.

## When a skill says "publish to the issue tracker"

Créer une GitHub issue.

## When a skill says "fetch the relevant ticket"

Exécuter `gh issue view <number> --comments`.

## Wayfinding operations

Utilisé par `/wayfinder`. La **map** est une issue unique avec des issues **enfants** comme tickets.

- **Map** : une issue unique labellisée `wayfinder:map`, portant le corps Notes / Decisions-so-far /
  Fog. `gh issue create --label wayfinder:map`.
- **Ticket enfant** : une issue liée à la map comme sub-issue GitHub (`gh api` sur l'endpoint
  sub-issues). Où les sub-issues ne sont pas disponibles, ajouter l'enfant à une task list dans le
  corps de la map et mettre `Part of #<map>` en tête du corps de l'enfant. Labels : `wayfinder:<type>`
  (`research`/`prototype`/`grilling`/`task`). Une fois claimé, le ticket est assigné au dev pilote.
- **Blocking** : les **issue dependencies** natives de GitHub, représentation canonique visible dans
  l'UI. Ajouter une arête avec
  `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`,
  où `<blocker-db-id>` est l'id numérique **database** du bloqueur
  (`gh api repos/<owner>/<repo>/issues/<n> --jq .id`, _pas_ le `#number` ni le `node_id`). GitHub
  expose `issue_dependencies_summary.blocked_by` (bloqueurs ouverts seulement, la porte vivante).
  Où les dépendances ne sont pas disponibles, retomber sur une ligne `Blocked by: #<n>, #<n>` en
  tête du corps de l'enfant. Un ticket est débloqué quand tous ses bloqueurs sont fermés.
- **Frontier query** : lister les enfants ouverts de la map (`gh issue list --state open`, scopés aux
  sub-issues / task list de la map), écarter ceux avec un bloqueur ouvert
  (`issue_dependencies_summary.blocked_by > 0`, ou une issue ouverte dans la ligne `Blocked by`) ou
  un assigné ; premier dans l'ordre de la map gagne.
- **Claim** : `gh issue edit <n> --add-assignee @me`, première écriture de la session.
- **Resolve** : `gh issue comment <n> --body "<answer>"`, puis `gh issue close <n>`, puis ajouter un
  context pointer (gist + lien) aux Decisions-so-far de la map.
