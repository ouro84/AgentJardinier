"""Sources registry: measured entity_ids, never invented (SPEC fait loi).

Each entry was measured on 2026-11-17 and recorded in ``SPEC.md`` with its
fixture. Extending the registry = measure first, then register here with a
fixture (issue #5, arbitrage 4/6: registry lives in code, not in config).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Source:
    entity_id: str
    kind: str  # "climate" or "weather"
    label: str  # French display label (domain vocabulary, glossary fait loi)


SOURCES: tuple[Source, ...] = (
    Source("climate.salon", "climate", "Salon"),
    Source("climate.ch_parents", "climate", "Ch. Parents"),
    Source("climate.ch_bastien", "climate", "Ch. Bastien"),
    Source("climate.bureau", "climate", "Bureau"),
    Source("weather.forecast_maison", "weather", "Météo"),
)

SOURCE_ENTITY_IDS = frozenset(source.entity_id for source in SOURCES)
