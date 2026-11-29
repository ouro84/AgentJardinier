"""Relevé lumière: pure frame analysis + classification (M4, issue #20).

Synthetic frames only (SPEC.md, fixture protocol): generated at the measured
resolution and ROI by ``scripts/make_synthetic_frames.py``.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from agentjardinier.light import (
    ARTIFICIELLE,
    INDISPONIBLE,
    NATURELLE,
    ROI,
    SOMBRE,
    FrameAnalysis,
    FrameError,
    analyze_frame,
    classify,
    light_payload,
)

FIXTURES = Path(__file__).parent / "fixtures"
COLOR = (FIXTURES / "kamera_salon_frame_color.jpg").read_bytes()
IR = (FIXTURES / "kamera_salon_frame_ir.jpg").read_bytes()


def test_color_frame_is_saturated_in_the_plant_zone():
    analysis = analyze_frame(COLOR)
    assert analysis.saturation > 50


def test_ir_frame_has_no_saturation():
    analysis = analyze_frame(IR)
    assert analysis.saturation < 1


def test_luminance_is_measured_on_the_roi_not_the_whole_frame():
    whole = analyze_frame(COLOR, roi=(0.0, 0.0, 1.0, 1.0))
    zone = analyze_frame(COLOR, roi=ROI)
    # The synthetic plant zone is darker than the bright wall around it.
    assert zone.luminance < whole.luminance - 20


def test_unreadable_frame_raises_frame_error():
    with pytest.raises(FrameError):
        analyze_frame(b"not a jpeg")


def test_ir_frame_is_dark_whatever_the_sun():
    analysis = analyze_frame(IR)
    assert classify(analysis, "above_horizon") == SOMBRE
    assert classify(analysis, "below_horizon") == SOMBRE


def test_lit_frame_with_sun_up_is_natural_light():
    assert classify(analyze_frame(COLOR), "above_horizon") == NATURELLE


def test_lit_frame_with_sun_down_is_artificial_light():
    assert classify(analyze_frame(COLOR), "below_horizon") == ARTIFICIELLE


def test_lit_frame_with_unknown_sun_is_unavailable():
    assert classify(analyze_frame(COLOR), None) == INDISPONIBLE
    assert classify(analyze_frame(COLOR), "unavailable") == INDISPONIBLE


def test_no_frame_is_unavailable():
    assert classify(None, "above_horizon") == INDISPONIBLE


def test_saturation_threshold_boundary():
    assert classify(FrameAnalysis(saturation=7.9, luminance=50.0), "above_horizon") == SOMBRE
    assert classify(FrameAnalysis(saturation=8.0, luminance=50.0), "above_horizon") == NATURELLE


# --- Summary payload (observatoire + MCP get_history) ---------------------

NOW = datetime(2026, 1, 15, 12, 0, tzinfo=UTC)


def _row(hours_ago: float, lumiere: str, luminance: float | None) -> dict:
    return {
        "horodatage": (NOW - timedelta(hours=hours_ago)).isoformat(),
        "lumiere": lumiere,
        "soleil": "above_horizon",
        "luminance": luminance,
        "saturation": None if luminance is None else 60.0,
    }


def test_light_payload_without_readings():
    payload = light_payload([], NOW)
    assert payload["dernier"] is None
    assert payload["sur_24h"]["releves"] == 0
    assert payload["sur_24h"]["luminance_moyenne_eclairee"] is None


def test_light_payload_splits_24h_and_7_days():
    rows = [
        _row(72, "naturelle", 120.0),  # outside 24 h, inside 7 days
        _row(10, "sombre", 30.0),
        _row(3, "artificielle", 80.0),
        _row(2, "naturelle", 100.0),
        _row(1, "indisponible", None),
    ]
    payload = light_payload(rows, NOW)
    assert payload["dernier"]["lumiere"] == "indisponible"
    assert payload["sur_24h"] == {
        "releves": 4,
        "par_type": {"sombre": 1, "naturelle": 1, "artificielle": 1, "indisponible": 1},
        "luminance_moyenne_eclairee": 90.0,
    }
    assert payload["sur_7j"]["releves"] == 5
    assert payload["sur_7j"]["par_type"]["naturelle"] == 2
    assert payload["sur_7j"]["luminance_moyenne_eclairee"] == 100.0
