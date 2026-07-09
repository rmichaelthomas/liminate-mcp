from __future__ import annotations

from datetime import datetime, timedelta, timezone

from liminate_mcp import interpreter_tools as it


# ── validate_agreement ──────────────────────────────────────────────────


def test_validate_agreement_unbound_reference_is_valid():
    result = it.validate_agreement('forbid action is equal to "set_secret" because "manual"')
    assert result["valid"] is True
    assert result["errors"] == []
    assert len(result["rules"]) == 1
    rule = result["rules"][0]
    assert rule["verb"] == "forbid"
    assert rule["status"] == "unbound_reference"
    assert result["summary"] == {"permits": 0, "forbids": 1, "requires": 0, "defines": 0}


def test_validate_agreement_genuine_parse_error_is_invalid():
    result = it.validate_agreement('forbid because "no condition"')
    assert result["valid"] is False
    assert len(result["errors"]) == 1
    assert result["errors"][0]["status"] == "ERROR_PARSE"
    assert result["rules"] == []


def test_validate_agreement_genuine_semantic_error_not_annotated():
    # 'above' on a string value is a genuine type error, not a missing-evidence one.
    source = 'remember a string called amount with "not-a-number"\nrequire amount is above 5 because "test"'
    result = it.validate_agreement(source)
    assert result["valid"] is False
    assert len(result["errors"]) == 1
    assert "I can't find" not in (result["errors"][0]["message"] or "")


def test_validate_agreement_counts_multiple_verbs():
    source = (
        'permit alpha is equal to "1" because "p"\n'
        'forbid beta is equal to "2" because "f"\n'
        'require gamma is equal to "3" because "r"\n'
        "define large: is above 5000"
    )
    result = it.validate_agreement(source)
    assert result["summary"] == {"permits": 1, "forbids": 1, "requires": 1, "defines": 1}
    assert len(result["rules"]) == 4


# ── explain_clause ──────────────────────────────────────────────────────


def test_explain_clause_forbid_unless_because():
    source = (
        'remember a string called action with "wire_transfer"\n'
        'remember a string called override with "no"\n'
        'forbid action is equal to "wire_transfer" unless override is equal to "yes" '
        'because "wire transfers need dual control"'
    )
    result = it.explain_clause(source)
    assert len(result["clauses"]) == 1
    clause = result["clauses"][0]
    assert clause["verb"] == "forbid"
    assert clause["exception"] is not None and "override" in clause["exception"]
    assert clause["rationale"] == "wire transfers need dual control"
    assert clause["temporal_window"] == "unbounded"
    assert "FORBIDS" in clause["explanation"]


def _utc_today():
    # _temporal_window (mirroring the platform) compares against UTC "today" —
    # tests must use the same clock to avoid flaking near a local/UTC day boundary.
    return datetime.now(timezone.utc).date()


def test_explain_clause_temporal_window_active():
    yesterday = (_utc_today() - timedelta(days=1)).isoformat()
    source = f'remember a string called x with "1"\nstarting "{yesterday}" permit x is equal to "1" because "t"'
    result = it.explain_clause(source)
    assert result["clauses"][0]["temporal_window"] == "active"


def test_explain_clause_temporal_window_future():
    tomorrow = (_utc_today() + timedelta(days=1)).isoformat()
    source = f'remember a string called x with "1"\nstarting "{tomorrow}" permit x is equal to "1" because "t"'
    result = it.explain_clause(source)
    assert result["clauses"][0]["temporal_window"] == "future"


def test_explain_clause_temporal_window_expired():
    yesterday = (_utc_today() - timedelta(days=1)).isoformat()
    source = f'remember a string called x with "1"\nuntil "{yesterday}" permit x is equal to "1" because "t"'
    result = it.explain_clause(source)
    assert result["clauses"][0]["temporal_window"] == "expired"


# ── test_agreement ──────────────────────────────────────────────────────


def test_test_agreement_blocked():
    result = it.test_agreement(
        'forbid amount is above 5000 because "large invoices need manager sign-off"',
        {"amount": 6000},
    )
    assert result["decision"] == "blocked"
    assert result["summary"]["blocked"] is True


def test_test_agreement_passed():
    result = it.test_agreement(
        'require amount is above 0 because "must be positive"\n'
        'permit approval-status is equal to "ready" because "criteria met"',
        {"amount": 100, "approval_status": "ready"},
    )
    assert result["decision"] == "passed"


def test_test_agreement_incomplete_missing_evidence():
    result = it.test_agreement(
        'require amount is above 0 because "must be positive"', {}
    )
    assert result["decision"] == "incomplete"


# ── list_templates ───────────────────────────────────────────────────────


def test_list_templates_returns_five_known_ids():
    result = it.list_templates()
    ids = sorted(t["id"] for t in result["templates"])
    assert ids == sorted(
        [
            "edgar_revenue_check",
            "quarterly_earnings_brief",
            "publication_review",
            "student_assignment_review",
            "vendor_invoice_review",
        ]
    )
    assert len(result["templates"]) == 5


# ── draft_agreement ──────────────────────────────────────────────────────


def test_draft_agreement_validates_its_own_output():
    result = it.draft_agreement(
        rules=[
            {
                "verb": "forbid",
                "condition": 'action is equal to "set_secret"',
                "reason": "manual",
            }
        ]
    )
    assert result["validation"]["valid"] is True
    assert 'forbid action is equal to "set_secret" because "manual"' == result["source"]


def test_draft_agreement_rejects_invalid_verb():
    result = it.draft_agreement(rules=[{"verb": "banish", "condition": "x is equal to 1"}])
    assert result["source"] is None
    assert "error" in result


def test_draft_agreement_template_shortcut():
    result = it.draft_agreement(template_id="vendor_invoice_review")
    assert result["validation"]["valid"] is True
    assert "vendor invoice review" in result["source"]


def test_draft_agreement_unknown_template_id():
    result = it.draft_agreement(template_id="does_not_exist")
    assert result["source"] is None
    assert "error" in result


# ── draft_agreement: Seshat mode ──────────────────────────────────────────


def test_draft_agreement_seshat_basic_rule():
    result = it.draft_agreement(
        template_type="seshat",
        rules=[{"effect": "permit", "actor": "claude-code", "action": "start_project"}],
    )
    assert result["source"] == 'permit actor is "claude-code" and action is "start_project"'
    assert result["validation"]["valid"] is True


def test_draft_agreement_seshat_scope_and_reason():
    result = it.draft_agreement(
        template_type="seshat",
        rules=[
            {
                "effect": "forbid",
                "actor": "claude-code",
                "action": "stop_orphan",
                "scope": "prod",
                "reason": "orphans stay in the dashboard",
            }
        ],
    )
    assert result["source"] == (
        'forbid actor is "claude-code" and action is "stop_orphan" '
        'and scope is "prod" because "orphans stay in the dashboard"'
    )
    assert result["validation"]["valid"] is True


def test_draft_agreement_seshat_rejects_bad_effect():
    result = it.draft_agreement(
        template_type="seshat",
        rules=[{"effect": "require", "actor": "claude-code", "action": "start_project"}],
    )
    assert result["source"] is None
    assert "error" in result


def test_draft_agreement_seshat_allows_unknown_action():
    result = it.draft_agreement(
        template_type="seshat",
        rules=[{"effect": "permit", "actor": "claude-code", "action": "restart_universe"}],
    )
    assert result["source"] == 'permit actor is "claude-code" and action is "restart_universe"'
    assert result["validation"]["valid"] is True


def test_draft_agreement_general_path_unchanged_with_new_signature():
    result = it.draft_agreement(
        rules=[
            {
                "verb": "forbid",
                "condition": 'action is equal to "set_secret"',
                "reason": "manual",
            }
        ]
    )
    assert result["validation"]["valid"] is True
    assert 'forbid action is equal to "set_secret" because "manual"' == result["source"]
