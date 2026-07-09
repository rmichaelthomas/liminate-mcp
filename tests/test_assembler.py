from __future__ import annotations

import pytest

from liminate_mcp import assembler


def test_compose_rule_forbid_with_reason():
    line = assembler.compose_rule(
        {"verb": "forbid", "condition": 'action is equal to "set_secret"', "reason": "manual"}
    )
    assert line == 'forbid action is equal to "set_secret" because "manual"'


def test_compose_rule_permit_minimal_no_reason():
    line = assembler.compose_rule({"verb": "permit", "condition": "x is equal to 1"})
    assert line == "permit x is equal to 1"


def test_compose_rule_with_unless():
    line = assembler.compose_rule(
        {
            "verb": "forbid",
            "condition": "amount is above 5000",
            "unless": 'manager-approval is equal to "yes"',
            "reason": "large invoices need manager sign-off",
        }
    )
    assert line == (
        'forbid amount is above 5000 unless manager-approval is equal to "yes" '
        'because "large invoices need manager sign-off"'
    )


def test_compose_rule_with_starting_and_until():
    line = assembler.compose_rule(
        {
            "verb": "permit",
            "condition": "x is equal to 1",
            "starting": "2026-01-01",
            "until": "2026-12-31",
            "reason": "seasonal",
        }
    )
    assert line == 'starting "2026-01-01" until "2026-12-31" permit x is equal to 1 because "seasonal"'


def test_compose_rule_quotes_reason_with_embedded_quote():
    line = assembler.compose_rule(
        {"verb": "require", "condition": "x is equal to 1", "reason": 'the "policy" requires it'}
    )
    assert line == 'require x is equal to 1 because "the \\"policy\\" requires it"'


def test_compose_rule_invalid_verb_raises():
    with pytest.raises(assembler.AssemblerError):
        assembler.compose_rule({"verb": "banish", "condition": "x is equal to 1"})


def test_compose_rule_missing_condition_raises():
    with pytest.raises(assembler.AssemblerError):
        assembler.compose_rule({"verb": "permit"})


def test_compose_rule_does_not_invent_vocabulary():
    # The assembler only arranges caller-provided text — it never adds words
    # beyond the fixed skeleton (verb/unless/because/starting/until literals).
    line = assembler.compose_rule({"verb": "require", "condition": "custom-noun is equal to 1"})
    assert line == "require custom-noun is equal to 1"


def test_compose_agreement_with_about_prefix():
    source = assembler.compose_agreement(
        [{"verb": "permit", "condition": "x is equal to 1", "reason": "ok"}],
        about="expense authorization",
    )
    assert source.splitlines()[0] == 'about "expense authorization"'
    assert source.splitlines()[1] == 'permit x is equal to 1 because "ok"'


def test_compose_agreement_multiple_rules_preserve_order():
    source = assembler.compose_agreement(
        [
            {"verb": "require", "condition": "a is equal to 1", "reason": "r1"},
            {"verb": "forbid", "condition": "b is equal to 2", "reason": "r2"},
        ]
    )
    lines = source.splitlines()
    assert lines[0].startswith("require")
    assert lines[1].startswith("forbid")


def test_compose_agreement_no_about_when_none():
    source = assembler.compose_agreement([{"verb": "permit", "condition": "x is equal to 1"}])
    assert not source.startswith("about")
