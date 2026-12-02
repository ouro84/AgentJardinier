"""Relevance journal rules (ADR 0010, issue #22): pure, zero network."""

import pytest

from agentjardinier.journal import (
    JournalError,
    is_actionable,
    validate_notation,
)


@pytest.mark.parametrize("type_", ["alerte_etat", "retard", "consigne_meteo", "guidance"])
def test_pushed_families_carrying_an_action_are_actionable(type_):
    assert is_actionable(type_) is True


def test_recap_is_actionable_only_with_its_conseil():
    assert is_actionable("recap", conseil_inclus=True) is True
    assert is_actionable("recap", conseil_inclus=False) is False


def test_unknown_type_is_not_actionable():
    assert is_actionable("type_futur") is False


def test_valid_notations_pass():
    validate_notation("sollicitation", "pertinent", None, "ui")
    validate_notation("conseil", "non_pertinent", None, "hermes")
    validate_notation("sollicitation", "dangereux", "dosage d'engrais chiffré", "hermes")


def test_dangereux_requires_a_motif():
    with pytest.raises(JournalError, match="motif"):
        validate_notation("sollicitation", "dangereux", None, "ui")
    with pytest.raises(JournalError, match="motif"):
        validate_notation("sollicitation", "dangereux", "   ", "ui")


@pytest.mark.parametrize(
    ("cible", "note", "canal"),
    [
        ("declaration", "pertinent", "ui"),
        ("sollicitation", "bof", "ui"),
        ("sollicitation", "pertinent", "whatsapp"),
    ],
)
def test_unknown_values_are_refused(cible, note, canal):
    with pytest.raises(JournalError):
        validate_notation(cible, note, None, canal)


def test_references():
    from agentjardinier.journal import reference

    assert reference("sollicitation", 412) == "S412"
    assert reference("conseil", 87) == "C87"


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        ("S412", ("sollicitation", 412)),
        ("réf. C87", ("conseil", 87)),
        ("  s12 ", ("sollicitation", 12)),
        ("ref C3", ("conseil", 3)),
    ],
)
def test_parse_reference(texte, attendu):
    from agentjardinier.journal import parse_reference

    assert parse_reference(texte) == attendu


@pytest.mark.parametrize("texte", ["", "S", "412", "X3", "S12 et C4", "S-3"])
def test_unreadable_reference_is_refused(texte):
    from agentjardinier.journal import parse_reference

    with pytest.raises(JournalError, match="référence"):
        parse_reference(texte)
