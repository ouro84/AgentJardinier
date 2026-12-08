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

# Image Source and its auxiliary entity (M4, issue #20; measured 2026-11-29,
# SPEC.md). Kept OUT of SOURCES on purpose: the polling reads them from the
# same listing for the Relevé lumière only, so the camera attributes (which
# carry an access token) never enter the snapshots.
IMAGE_SOURCE = "camera.kamera_salon"
# The room the image Source watches: its plants get the Relevé lumière
# (ADR 0010, S4 light factor).
IMAGE_ROOM = "climate.salon"
SUN_ENTITY = "sun.sun"
# Pseudo-entity (ADR 0015): the summary of the hourly forecast, one snapshot
# per cycle. Not an HA entity - it never appears in the listing - and kept out
# of SOURCES so no reader mistakes it for a Source to measure.
FORECAST_ENTITY = "previsions.meteo"
WEATHER_ENTITY = "weather.forecast_maison"
