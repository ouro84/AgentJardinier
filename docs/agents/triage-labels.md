# Triage Labels

Les skills parlent en termes de cinq rôles canoniques de triage. Ce fichier mappe ces rôles sur les
chaînes de labels réellement utilisées dans le tracker d'issues de ce repo.

| Label in mattpocock/skills | Label in our tracker | Meaning                                  |
| -------------------------- | -------------------- | ---------------------------------------- |
| `needs-triage`             | `needs-triage`       | Maintainer needs to evaluate this issue  |
| `needs-info`               | `needs-info`         | Waiting on reporter for more information |
| `ready-for-agent`          | `ready-for-agent`    | Fully specified, ready for an AFK agent  |
| `ready-for-human`          | `ready-for-human`    | Requires human implementation            |
| `wontfix`                  | `wontfix`            | Will not be actioned                     |

Quand un skill mentionne un rôle (ex. « appliquer le label triage AFK-ready »), utiliser la chaîne
de label correspondante de cette table. Les labels sont créés à la demande par `/triage`.

Hors périmètre triage : les labels de travail `loop`, `ui`, `ops`, `measure`, `documentation`
décrivent l'aire d'une contribution (voir `AGENTS.md` et `ROADMAP.md`), pas son état de triage.
