from __future__ import annotations

from typing import Any

_VALID_VERBS = {"permit", "forbid", "require"}


class AssemblerError(ValueError):
    """Raised when a rule dict can't be composed into a valid Liminate clause."""


def _quote(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def compose_rule(rule: dict[str, Any]) -> str:
    """Compose one rule dict into a single canonical-order Liminate line:
    [starting "<d>"] [until "<d>"] <verb> <condition> [unless <exception>]
    [because "<reason>"].

    `condition` and `unless` are caller-provided Liminate expression text,
    passed through verbatim — this function only arranges what the caller
    supplies, it never invents or guesses vocabulary. `reason` is a plain
    string and is always quoted (Liminate's `because` clause takes a quoted
    rationale); numbers are never quoted.
    """
    verb = rule.get("verb")
    if verb not in _VALID_VERBS:
        raise AssemblerError(
            f"Invalid rule verb {verb!r}: must be one of {sorted(_VALID_VERBS)}."
        )

    condition = rule.get("condition")
    if not condition or not isinstance(condition, str):
        raise AssemblerError("Rule is missing a required 'condition' string.")

    parts: list[str] = []

    starting = rule.get("starting")
    if starting:
        parts.append(f'starting "{starting}"')

    until = rule.get("until")
    if until:
        parts.append(f'until "{until}"')

    parts.append(verb)
    parts.append(condition)

    unless = rule.get("unless")
    if unless:
        parts.append("unless")
        parts.append(unless)

    reason = rule.get("reason")
    if reason:
        parts.append(f'because "{_quote(str(reason))}"')

    return " ".join(parts)


def compose_agreement(rules: list[dict[str, Any]], about: str | None = None) -> str:
    """Compose a full Agreement source from a list of rule dicts, optionally
    prefixed with an `about "<topic>"` declaration."""
    lines: list[str] = []
    if about:
        lines.append(f'about "{_quote(about)}"')
    for rule in rules:
        lines.append(compose_rule(rule))
    return "\n".join(lines)
