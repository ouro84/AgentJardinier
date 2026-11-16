# Domain Docs

Comment les engineering skills doivent consommer la documentation domaine de ce repo quand ils
explorent le codebase.

## Before exploring, read these

- **`CONTEXT.md`** à la racine du repo — le glossaire fait loi (`Boucle`, `Mode dégradé`, `Source`,
  `Déclaration`, `État d'une plante`, `Conseil`, `Inventaire`).
- **`docs/adr/`** : lire les ADRs qui touchent l'aire dans laquelle on s'apprête à travailler.

Si l'un de ces fichiers n'existe pas, **continuer silencieusement**. Ne pas signaler l'absence ; ne
pas suggérer de les créer d'office. Le skill `/domain-modeling` (atteint via `/grill-with-docs` et
`/improve-codebase-architecture`) les crée paresseusement quand des termes ou des décisions se
résolvent réellement.

## File structure

Repo single-context :

```
/
├── CONTEXT.md
├── docs/adr/
│   ├── 0001-degraded-mode-no-plant-sensor.md
│   └── 0002-hybrid-advice-engine.md
└── src/
```

Un `CONTEXT-MAP.md` à la racine signifierait plusieurs contextes (un `CONTEXT.md` + `docs/adr/` par
contexte sous `src/<contexte>/`) ; ce repo n'en a pas.

## Use the glossary's vocabulary

Quand une sortie nomme un concept du domaine (titre d'issue, proposition de refactor, hypothèse, nom
de test), utiliser le terme tel que défini dans `CONTEXT.md`. Ne pas dériver vers les synonymes que
le glossaire liste explicitement sous _Avoid_.

Si le concept nécessaire n'est pas encore dans le glossaire, c'est un signal : soit on invente du
langage que le projet n'utilise pas (à reconsiderer), soit il y a un vrai trou (à noter pour
`/domain-modeling`).

## Flag ADR conflicts

Si une sortie contredit un ADR existant, le signaler explicitement plutôt que d'écraser
silencieusement — et s'arrêter, conformément à `AGENTS.md` :

> _Contredit ADR-0005 (polling REST lecture seule), mais mérite réouverture parce que…_
