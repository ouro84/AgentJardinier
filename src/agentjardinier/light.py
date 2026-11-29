"""Relevé lumière: pure analysis of the image Source frame (M4, issue #20).

Contract (grilling M4, 2026-11-29):

- The frame is analysed in memory on the plant zone (ROI) and then dropped:
  no image is ever stored or served.
- Infrared night vision turns the frame grey (R == G == B): a mean saturation
  under ``SATURATION_IR_MAX`` means the room is dark (``sombre``). Netatmo
  exposes no IR attribute (SPEC.md), hence the detection on the pixels.
- A lit frame is ``naturelle`` when ``sun.sun`` is above the horizon,
  ``artificielle`` when it is below; any other sun state leaves the reading
  ``indisponible`` (never guessed), like a missing or unreadable frame.
- The luminance is relative: the camera sets its exposure on the whole field.

ROI and threshold are measured constants (SPEC.md, Zone des plantes), like the
Sources registry: a camera move means re-measuring, then editing here.
No HTTP, no clock: callers pass the frame bytes, the store and ``now``.
"""

import io
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import fmean
from typing import Any

from PIL import Image, ImageStat, UnidentifiedImageError

SOMBRE = "sombre"
NATURELLE = "naturelle"
ARTIFICIELLE = "artificielle"
INDISPONIBLE = "indisponible"

# Plant zone of camera.kamera_salon as frame fractions (x, y, w, h),
# measured and validated on 2026-11-29 (SPEC.md).
ROI: tuple[float, float, float, float] = (0.301, 0.431, 0.043, 0.139)

# Mean saturation (0-255) under which the frame is IR grey. Measured day
# value on the ROI: ~62; IR is ~0 by construction. To recalibrate on the
# first real night frame (SPEC.md, checklist M4).
SATURATION_IR_MAX = 8.0

_SUN_TO_LIGHT = {"above_horizon": NATURELLE, "below_horizon": ARTIFICIELLE}


class FrameError(Exception):
    """The camera answered bytes that are not a readable image."""


@dataclass(frozen=True)
class FrameAnalysis:
    saturation: float  # mean HSV saturation on the ROI, 0-255
    luminance: float  # mean luma on the ROI, 0-255 (relative)


def analyze_frame(
    data: bytes, roi: tuple[float, float, float, float] = ROI
) -> FrameAnalysis:
    """Mean saturation and luminance of the ROI of a JPEG frame."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            rgb = image.convert("RGB")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError) as exc:
        raise FrameError(f"unreadable frame: {type(exc).__name__}") from exc
    width, height = rgb.size
    x, y, w, h = roi
    left, top = round(x * width), round(y * height)
    box = (left, top, left + max(1, round(w * width)), top + max(1, round(h * height)))
    zone = rgb.crop(box)
    saturation = ImageStat.Stat(zone.convert("HSV")).mean[1]
    luminance = ImageStat.Stat(zone.convert("L")).mean[0]
    return FrameAnalysis(saturation=round(saturation, 1), luminance=round(luminance, 1))


def classify(analysis: FrameAnalysis | None, sun_state: str | None) -> str:
    """The Relevé lumière category for one cycle."""
    if analysis is None:
        return INDISPONIBLE
    if analysis.saturation < SATURATION_IR_MAX:
        return SOMBRE
    return _SUN_TO_LIGHT.get(sun_state or "", INDISPONIBLE)


_CATEGORIES = (SOMBRE, NATURELLE, ARTIFICIELLE, INDISPONIBLE)


def _summary(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    par_type = {category: 0 for category in _CATEGORIES}
    for row in rows:
        par_type[row["lumiere"]] = par_type.get(row["lumiere"], 0) + 1
    lit = [
        row["luminance"]
        for row in rows
        if row["lumiere"] in (NATURELLE, ARTIFICIELLE) and row["luminance"] is not None
    ]
    return {
        "releves": len(rows),
        "par_type": par_type,
        "luminance_moyenne_eclairee": round(fmean(lit), 1) if lit else None,
    }


def light_payload(rows: Sequence[dict[str, Any]], now: datetime) -> dict[str, Any]:
    """Latest reading + 24 h and 7 day summaries, from chronological rows.

    ``rows`` are the readings of the last 7 days (UTC ISO ``horodatage``,
    so string order is time order); rolling windows, no calendar day.
    """
    cutoff_24h = (now - timedelta(hours=24)).isoformat()
    return {
        "dernier": dict(rows[-1]) if rows else None,
        "sur_24h": _summary([row for row in rows if row["horodatage"] >= cutoff_24h]),
        "sur_7j": _summary(rows),
    }


def light_overview(store: Any, now: datetime) -> dict[str, Any]:
    """The salon Relevés lumière as served by /activity and get_history."""
    return light_payload(store.light_readings_since(now - timedelta(days=7)), now)
