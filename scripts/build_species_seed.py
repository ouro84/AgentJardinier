"""Build the seed of the agent's sourced memory (ADR 0008, issue #21).

One-off, deterministic, no network. Reads the 25 sourced fiches of
``docs/knowledge/entretien-plantes-interieures.md`` and the inventory, writes
``migrations/seeds/especes_v1.yaml`` (versioned, loaded by migration 0006).

Derivation, recorded so the seed stays auditable:

- Species already in the inventory (6, derived by an agent session on
  2026-11-18 from the same fiches): lumiere / groupe / arrosage /
  saisonnalite / exigences are taken from ``config/inventory.yaml`` as is.
- The 19 others: ``lumiere`` and ``arrosage`` are the fiche rows verbatim,
  ``saisonnalite`` joins the Rempotage / Bouturage / Fertilisation rows,
  ``note`` is the Particularités row, ``groupe`` comes from the summary table
  (section 1.1, first letter when two are given). Exigences, mechanically from
  section 1.1: ``froid`` = the tolerated minimum (upper bound of a range, the
  conservative alert); ``air_sec`` = 25 for "air sec" (succulents), the lower
  bound of a comfort range starting at 50 % or more, otherwise inherited from
  the room; ``air_humide`` and ``chaud`` always inherited.
- ``sources`` = the URLs of the fiche's Sources row.

Run: ``uv run python scripts/build_species_seed.py``
"""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE = ROOT / "docs" / "knowledge" / "entretien-plantes-interieures.md"
INVENTORY = ROOT / "config" / "inventory.yaml"
OUT = ROOT / "migrations" / "seeds" / "especes_v1.yaml"

HEADER = re.compile(r"^#### (?P<fr>.+?) — \*(?P<latin>[^*]+)\*(?P<rest>.*)$")
ITALIC = re.compile(r"\*([^*]+)\*")
URL = re.compile(r"\((https?://[^)\s]+)\)")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _summary_rows(text: str) -> dict[str, dict[str, str]]:
    section = text.split("### 1.1", 1)[1].split("### 1.2", 1)[0]
    lines = [line for line in section.splitlines() if line.startswith("|")]
    columns = _cells(lines[0])
    rows: dict[str, dict[str, str]] = {}
    for line in lines[2:]:
        cells = _cells(line)
        genus = ITALIC.search(cells[0]).group(1).split()[0]
        rows[genus.lower() + "|" + cells[0]] = dict(zip(columns, cells, strict=True))
    return rows


def _summary_for(latin: str, rows: dict[str, dict[str, str]]) -> dict[str, str]:
    for key, row in rows.items():
        if f"*{latin}*" in row["espèce"]:
            return row
    genus = latin.split()[0].lower()
    matches = [row for key, row in rows.items() if key.startswith(genus + "|")]
    if len(matches) != 1:
        raise SystemExit(f"no summary row for {latin}")
    return matches[0]


def _fiches(text: str) -> list[dict]:
    section = text.split("### 1.2", 1)[1].split("### 1.3", 1)[0]
    fiches: list[dict] = []
    current: dict | None = None
    for line in section.splitlines():
        header = HEADER.match(line)
        if header:
            current = {"fr": header["fr"], "latin": header["latin"].strip(), "rest": header["rest"], "rows": {}}
            fiches.append(current)
        elif current is not None and line.startswith("| ") and not line.startswith("| Champ"):
            cells = _cells(line)
            if len(cells) == 2 and not set(cells[0]) <= {"-"}:
                current["rows"][cells[0]] = cells[1]
    return fiches


def _rank_and_name(fiche: dict) -> tuple[str, str]:
    latin, rest = fiche["latin"], fiche["rest"]
    if " " not in latin and ("spp." in rest or "hybrides" in rest or "ex-" in rest):
        return "genre", latin
    return "espece", latin


def _synonyms(fiche: dict, espece: str) -> list[str]:
    genus = espece.split()[0]
    found: list[str] = []
    for token in ITALIC.findall(fiche["rest"]):
        name = token.strip()
        if re.match(r"^[A-Z]\.\s", name):  # "Y. elephantipes" -> full genus
            name = genus + name[2:]
        if " " not in name and " " in espece:
            # "ex-Sansevieria" on a species fiche: the old binomial, never the
            # whole genus (a Sansevieria cylindrica is not this species).
            name = f"{name} {espece.split()[1]}"
        if name != espece and name not in found:
            found.append(name)
    return found


def _froid(raw: str) -> float | None:
    numbers = [float(n.replace(",", ".")) for n in NUMBER.findall(raw.split("(")[0])]
    if not numbers:
        return None
    return max(numbers)


def _air_sec(raw: str) -> float | None:
    if "air sec" in raw:
        return 25.0
    numbers = [float(n) for n in NUMBER.findall(raw.split("(")[0])]
    if numbers and numbers[0] >= 50:
        return numbers[0]
    return None


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value.replace("**", "")).strip()


def main() -> None:
    text = KNOWLEDGE.read_text(encoding="utf-8")
    rows = _summary_rows(text)
    inventory = yaml.safe_load(INVENTORY.read_text(encoding="utf-8"))["plants"]
    by_species = {}
    for plant in inventory:
        by_species.setdefault(plant["espece"], plant)

    entries = []
    for fiche in _fiches(text):
        rang, espece = _rank_and_name(fiche)
        summary = _summary_for(espece, rows)
        sources = URL.findall(fiche["rows"].get("Sources", ""))
        if not sources:
            raise SystemExit(f"fiche without sources: {espece}")
        noms = [n.strip() for n in summary["nom_francais"].split(",")]
        entry: dict = {
            "espece": espece,
            "rang": rang,
            "noms_communs": noms,
            "synonymes": _synonyms(fiche, espece),
        }
        plant = by_species.get(espece)
        if plant is not None:
            entry.update(
                groupe=plant["groupe"],
                lumiere=_clean(plant["lumiere"]),
                arrosage=_clean(plant["arrosage"]),
                saisonnalite=_clean(plant["saisonnalite"]),
                exigences={k: float(v) for k, v in plant.get("exigences", {}).items()},
                derivation="reprise de l'Inventaire (session 2026-11-18)",
            )
            if plant.get("note"):
                entry["note"] = _clean(plant["note"])
        else:
            exigences: dict[str, float] = {}
            froid = _froid(summary["t_min_toleree"])
            if froid is not None:
                exigences["froid"] = froid
            air_sec = _air_sec(summary["hr_confort"])
            if air_sec is not None:
                exigences["air_sec"] = air_sec
            saison = " ; ".join(
                f"{label} : {_clean(fiche['rows'][label])}"
                for label in ("Rempotage", "Bouturage", "Fertilisation")
                if label in fiche["rows"]
            )
            entry.update(
                groupe=summary["groupe"][0],
                lumiere=_clean(fiche["rows"]["Lumière"]),
                arrosage=_clean(fiche["rows"]["Arrosage"]),
                saisonnalite=saison,
                exigences=exigences,
                derivation="fiche docs/knowledge § 1.2 + tableau § 1.1 (règle mécanique)",
            )
            if "Particularités" in fiche["rows"]:
                entry["note"] = _clean(fiche["rows"]["Particularités"])
        entry["sources"] = sources
        entries.append(entry)

    header = (
        "# Amorce de la mémoire sourcée de l'agent (ADR 0008, issue #21).\n"
        "# Générée par scripts/build_species_seed.py depuis docs/knowledge/ et\n"
        "# config/inventory.yaml — ne pas éditer à la main : régénérer.\n"
        "# Chargée une fois par la migration 0006 (auteur « amorce »).\n"
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        header + yaml.safe_dump({"especes": entries}, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8",
    )
    print(f"{len(entries)} species written to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
