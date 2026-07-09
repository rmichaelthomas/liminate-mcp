from __future__ import annotations

import re
from datetime import date, datetime, timezone
from typing import Any

import liminate

from . import templates as _templates

# ── Reproduced helpers ───────────────────────────────────────────────────
# The following helpers mirror logic that exists in seshat-app/agreements.py
# (SHA 8a6bb69) and liminate-dev/app/agreements.py + translator.py (SHA
# cac690e). They are reproduced here, not imported — this package depends
# only on liminate, mcp, and httpx (see build prompt §1 / §10 invariant 4).

_ERROR_STATUS_NAMES = {"ERROR_PARSE", "ERROR_SEMANTIC"}
_DEONTIC_VERBS = {"permit", "forbid", "require", "define"}


def _is_missing_evidence(message: str | None) -> bool:
    """Mirrors app.agreements._is_missing_evidence / translator.py's helper of
    the same name: True for `ERROR_SEMANTIC: I can't find 'X'` — a reference
    to a field that hasn't been given a value yet, not a syntax mistake."""
    return bool(message) and "I can't find" in message


def _verb_of(canonical: str | None) -> str | None:
    """Mirrors seshat-app/agreements.py._verb_of: extracts the verb word from
    a canonical rendering, skipping any statement-initial modifiers
    (starting, until, inherited)."""
    if not canonical:
        return None
    words = canonical.split()
    i = 0
    while i < len(words):
        w = words[i]
        if w == "starting" or w == "until":
            i += 2
            continue
        if w == "inherited":
            i += 1
            continue
        return w
    return None


def _temporal_window(canonical: str | None) -> str:
    """Mirrors seshat-app/agreements.py._temporal_window: returns 'active' |
    'expired' | 'future' | 'unbounded' | 'malformed' for a rule's
    starting/until prefix, read from the canonical string only."""
    if not canonical:
        return "unbounded"
    starting_date = None
    until_date = None
    words = canonical.split()
    i = 0
    while i < len(words):
        w = words[i]
        if w == "starting" and i + 1 < len(words):
            raw = words[i + 1].strip('"')
            try:
                starting_date = date.fromisoformat(raw)
            except ValueError:
                return "malformed"
            i += 2
            continue
        if w == "until" and i + 1 < len(words):
            raw = words[i + 1].strip('"')
            try:
                until_date = date.fromisoformat(raw)
            except ValueError:
                return "malformed"
            i += 2
            continue
        break
    if starting_date is None and until_date is None:
        return "unbounded"
    today = datetime.now(timezone.utc).date()
    if starting_date is not None and today < starting_date:
        return "future"
    if until_date is not None and today > until_date:
        return "expired"
    return "active"


def _evidence_name(key: str) -> str:
    """Mirrors app.agreements._evidence_name: sanitizes an evidence dict key
    into a hyphenated-lowercase Liminate name. `source` is remapped to
    `evidence-source` because `source` is a reserved session-pack noun."""
    name = key.strip().replace("_", "-")
    name = re.sub(r"[^a-zA-Z0-9-]+", "-", name).strip("-").lower()
    if name == "source":
        return "evidence-source"
    return name


def _quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _compose_evidence(evidence: dict[str, Any]) -> str:
    """Mirrors app.agreements._compose_evidence for scalar evidence values:
    strings -> `remember a string called <n> with "<v>"`; numbers ->
    `remember a number called <n> with <v>`; bools -> the string "true"/
    "false". Dict/list-valued evidence (platform records) are out of scope
    for this package and are skipped."""
    lines = []
    for key, value in evidence.items():
        if value is None or isinstance(value, (dict, list)):
            continue
        name = _evidence_name(key)
        if isinstance(value, bool):
            lines.append(f'remember a string called {name} with "{str(value).lower()}"')
        elif isinstance(value, (int, float)):
            lines.append(f"remember a number called {name} with {value}")
        else:
            lines.append(f'remember a string called {name} with "{_quote(str(value))}"')
    return "\n".join(lines)


# ── Canonical-clause parsing (for explain_clause) ───────────────────────


def _tokens_with_spans(s: str) -> list[tuple[str, int, int]]:
    return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\S+", s)]


def _verb_span(s: str) -> tuple[str | None, int]:
    """Return (verb, char-index-right-after-verb), skipping the same
    starting/until/inherited prefix tokens as `_verb_of`."""
    tokens = _tokens_with_spans(s)
    i = 0
    while i < len(tokens):
        w = tokens[i][0]
        if w in ("starting", "until"):
            i += 2
            continue
        if w == "inherited":
            i += 1
            continue
        return tokens[i][0], tokens[i][2]
    return None, len(s)


def _find_unquoted_word(s: str, word: str) -> int:
    """Index of the first standalone occurrence of `word` in `s` that is not
    inside a quoted string, or -1 if none exists."""
    in_quotes = False
    i = 0
    n = len(s)
    wl = len(word)
    while i < n:
        c = s[i]
        if c == '"' and (i == 0 or s[i - 1] != "\\"):
            in_quotes = not in_quotes
        elif not in_quotes and s.startswith(word, i):
            before_ok = i == 0 or not (s[i - 1].isalnum() or s[i - 1] == "-")
            after_idx = i + wl
            after_ok = after_idx == n or not (s[after_idx].isalnum() or s[after_idx] == "-")
            if before_ok and after_ok:
                return i
        i += 1
    return -1


def _unescape(text: str) -> str:
    return text.replace('\\"', '"').replace("\\\\", "\\")


def _parse_clause(canonical: str) -> dict[str, Any]:
    """Extract verb, condition, rationale, and unless-exception from a
    canonical clause string, by reading it directly (never reformatting or
    re-inferring quoting the interpreter didn't produce)."""
    working = canonical
    rationale = None

    b_idx = _find_unquoted_word(working, "because")
    if b_idx != -1:
        m = re.match(r'because\s+"((?:[^"\\]|\\.)*)"\s*(.*)$', working[b_idx:])
        if m:
            rationale = _unescape(m.group(1))
            tail = m.group(2)
            working = (working[:b_idx].rstrip() + (" " + tail if tail else "")).strip()

    exception = None
    u_idx = _find_unquoted_word(working, "unless")
    if u_idx != -1:
        exception = working[u_idx + len("unless"):].strip() or None
        working = working[:u_idx].strip()

    verb, verb_end = _verb_span(working)
    condition = working[verb_end:].strip() or None if verb is not None else (working.strip() or None)

    return {"verb": verb, "condition": condition, "rationale": rationale, "exception": exception}


_VERB_LABELS = {"permit": "PERMITS", "forbid": "FORBIDS", "require": "REQUIRES"}


def _explain_sentence(
    verb: str, condition: str | None, rationale: str | None, exception: str | None
) -> str:
    if verb == "define":
        sentence = f"This rule DEFINES a term: {condition}." if condition else "This rule DEFINES a term."
    else:
        label = _VERB_LABELS.get(verb, verb.upper())
        sentence = (
            f"This rule {label} the action when {condition}."
            if condition
            else f"This rule {label} the action."
        )
    if exception:
        sentence += f" Unless {exception}."
    if rationale:
        sentence += f" Rationale: {rationale}."
    return sentence


# ── Tools ─────────────────────────────────────────────────────────────


def validate_agreement(source: str) -> dict[str, Any]:
    """Parse and semantically check a Liminate Agreement source string."""
    result = liminate.run(source)

    errors: list[dict[str, Any]] = []
    rules: list[dict[str, Any]] = []
    summary = {"permits": 0, "forbids": 0, "requires": 0, "defines": 0}

    for r in result.results:
        status_name = r.status.name
        is_error = status_name in _ERROR_STATUS_NAMES
        unbound = status_name == "ERROR_SEMANTIC" and _is_missing_evidence(r.message)

        if is_error and not unbound:
            errors.append(
                {"line": r.line, "status": status_name, "message": r.message, "source": r.source}
            )
            continue

        verb = _verb_of(r.canonical)
        if verb not in _DEONTIC_VERBS:
            continue

        rule_status = "unbound_reference" if unbound else status_name
        rules.append({"line": r.line, "verb": verb, "canonical": r.canonical, "status": rule_status})

        if verb == "permit":
            summary["permits"] += 1
        elif verb == "forbid":
            summary["forbids"] += 1
        elif verb == "require":
            summary["requires"] += 1
        elif verb == "define":
            summary["defines"] += 1

    return {"valid": len(errors) == 0, "errors": errors, "rules": rules, "summary": summary}


def explain_clause(source: str) -> dict[str, Any]:
    """Explain each deontic clause of a Liminate Agreement in plain English."""
    result = liminate.run(source)
    clauses: list[dict[str, Any]] = []

    for r in result.results:
        if r.canonical is None:
            continue
        verb = _verb_of(r.canonical)
        if verb not in _DEONTIC_VERBS:
            continue

        parsed = _parse_clause(r.canonical)
        window = _temporal_window(r.canonical)
        explanation = _explain_sentence(
            verb, parsed["condition"], parsed["rationale"], parsed["exception"]
        )
        clauses.append(
            {
                "canonical": r.canonical,
                "verb": verb,
                "condition": parsed["condition"],
                "rationale": parsed["rationale"],
                "temporal_window": window,
                "exception": parsed["exception"],
                "explanation": explanation,
            }
        )

    return {"clauses": clauses}


def test_agreement(source: str, evidence: dict[str, Any]) -> dict[str, Any]:
    """Run a Liminate Agreement against sample evidence and classify the decision."""
    evidence_source = _compose_evidence(evidence)
    composed = "\n".join(part for part in (evidence_source, source.strip()) if part.strip())
    result = liminate.run(composed)

    evidence_line_count = len(evidence_source.splitlines()) if evidence_source else 0
    rule_results = [r for r in result.results if (r.line or 0) > evidence_line_count]

    results_out: list[dict[str, Any]] = []
    passed = 0
    failed = 0
    blocked = False
    incomplete = False
    needs_review = False

    for r in rule_results:
        status_name = r.status.name
        results_out.append(
            {"line": r.line, "status": status_name, "canonical": r.canonical, "message": r.message}
        )
        if status_name in ("PROHIBITION_VIOLATED", "REQUIREMENT_NOT_MET"):
            blocked = True
            failed += 1
        elif status_name == "ERROR_SEMANTIC" and _is_missing_evidence(r.message):
            incomplete = True
        elif status_name == "HANDLER_FIRE":
            needs_review = True
        elif status_name in ("SUCCESS", "PERMITTED"):
            passed += 1

    if blocked:
        decision = "blocked"
    elif incomplete:
        decision = "incomplete"
    elif needs_review:
        decision = "needs_review"
    else:
        decision = "passed"

    return {
        "decision": decision,
        "results": results_out,
        "summary": {"passed": passed, "failed": failed, "blocked": decision == "blocked"},
    }


def list_templates() -> dict[str, Any]:
    """Return the five vendored Liminate Agreement templates."""
    return {"templates": _templates.get_templates()}


# The Seshat-enforced action vocabulary (the _enforce()-gated MCP tools in
# seshat-app/mcp_server.py SHA 1843fd5). Listed for the drafting agent's
# guidance; unknown actions are NOT rejected (forward-compatibility — a future
# Seshat version may add a ninth action).
_SESHAT_ACTIONS = (
    "start_project",
    "stop_project",
    "start_group",
    "stop_group",
    "register_project",
    "stop_orphan",
    "set_secret",
    "set_project_override",
)

_SESHAT_EFFECTS = {"permit", "forbid"}


def _compose_seshat_rule(rule: dict[str, Any]) -> str:
    """Compose one Seshat-idiom rule dict into a Liminate line in the
    actor/action/scope fact model:

        <permit|forbid> actor is "<actor>" and action is "<action>"
            [and scope is "<scope>"] [because "<reason>"]

    Mirrors the AGREEMENT_STARTER idiom in seshat-app/cli.py (SHA 00b42f5):
    because is omitted unless a reason is supplied. Raises AssemblerError on a
    missing/invalid effect, actor, or action.
    """
    from . import assembler as _assembler

    effect = rule.get("effect")
    if effect not in _SESHAT_EFFECTS:
        raise _assembler.AssemblerError(
            f"Invalid effect {effect!r}: must be one of {sorted(_SESHAT_EFFECTS)}."
        )
    actor = rule.get("actor")
    if not actor or not isinstance(actor, str):
        raise _assembler.AssemblerError("Seshat rule is missing a required 'actor' string.")
    action = rule.get("action")
    if not action or not isinstance(action, str):
        raise _assembler.AssemblerError("Seshat rule is missing a required 'action' string.")

    parts = [effect, f'actor is "{_assembler._quote(actor)}"', "and", f'action is "{_assembler._quote(action)}"']

    scope = rule.get("scope")
    if scope:
        if not isinstance(scope, str):
            raise _assembler.AssemblerError("Seshat rule 'scope' must be a string when present.")
        parts.extend(["and", f'scope is "{_assembler._quote(scope)}"'])

    reason = rule.get("reason")
    if reason:
        parts.append(f'because "{_assembler._quote(str(reason))}"')

    return " ".join(parts)


def _compose_seshat_agreement(rules: list[dict[str, Any]]) -> str:
    """Compose a full Seshat-idiom Agreement from a list of Seshat rule dicts."""
    return "\n".join(_compose_seshat_rule(rule) for rule in rules)


def draft_agreement(
    rules: list[dict[str, Any]] | None = None,
    about: str | None = None,
    template_id: str | None = None,
    template_type: str = "general",
) -> dict[str, Any]:
    """Assemble a Liminate Agreement from structured rules, or return a
    vendored template by id. Always validates the drafted source before
    returning (§10 invariant 5: the interpreter is the trust root).

    template_type="general" (default): general-purpose Liminate. `rules` are
    {verb, condition, reason?, unless?, starting?, until?} dicts composed via
    the assembler, or use `template_id` for a vendored template.

    template_type="seshat": Seshat's agent-permission idiom. `rules` are
    {effect, actor, action, scope?, reason?} dicts composed into
    `<permit|forbid> actor is "..." and action is "..."` lines. Known actions:
    start_project, stop_project, start_group, stop_group, register_project,
    stop_orphan, set_secret, set_project_override (unknown actions are allowed).
    """
    from . import assembler as _assembler

    if template_id is not None:
        template = _templates.get_template(template_id)
        if template is None:
            return {"source": None, "validation": None, "error": f"Unknown template_id: {template_id!r}"}
        source = template["agreement"]
    elif template_type == "seshat":
        try:
            source = _compose_seshat_agreement(rules or [])
        except _assembler.AssemblerError as exc:
            return {"source": None, "validation": None, "error": str(exc)}
    elif template_type == "general":
        try:
            source = _assembler.compose_agreement(rules or [], about=about)
        except _assembler.AssemblerError as exc:
            return {"source": None, "validation": None, "error": str(exc)}
    else:
        return {
            "source": None,
            "validation": None,
            "error": f"Unknown template_type: {template_type!r} (expected 'general' or 'seshat').",
        }

    validation = validate_agreement(source)
    return {"source": source, "validation": validation}
