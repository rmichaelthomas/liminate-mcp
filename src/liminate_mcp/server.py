from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from . import interpreter_tools, translate_client

mcp = FastMCP(
    "Liminate Authoring",
    instructions=(
        "Help users author Liminate Agreements. Validate, explain, draft, and "
        "test Agreements locally; translate compliance documents into Liminate "
        "via the platform. This server NEVER installs Agreements — installation "
        "is the user's action. Always advise the user to review a drafted or "
        "translated Agreement before installing it."
    ),
)


@mcp.tool()
def validate_agreement(source: str) -> dict:
    """Parse and semantically check a Liminate Agreement. Returns parse/semantic
    errors and a per-rule deontic analysis (permit/forbid/require/define),
    annotating unbound evidence references separately from genuine errors."""
    return interpreter_tools.validate_agreement(source)


@mcp.tool()
def explain_clause(source: str) -> dict:
    """Explain each clause of a Liminate Agreement in plain English: verb,
    condition, rationale, temporal window (active/expired/future/unbounded),
    and any unless-exception."""
    return interpreter_tools.explain_clause(source)


@mcp.tool()
def draft_agreement(
    rules: list[dict] | None = None,
    about: str | None = None,
    template_id: str | None = None,
) -> dict:
    """Assemble a Liminate Agreement from structured rules (verb/condition/
    reason/unless/starting/until), or return a vendored template by
    template_id. Always validates the drafted source against the interpreter
    before returning — never claims a draft is valid without confirming it."""
    return interpreter_tools.draft_agreement(rules=rules, about=about, template_id=template_id)


@mcp.tool()
def test_agreement(source: str, evidence: dict) -> dict:
    """Run a Liminate Agreement against sample evidence and return the
    decision: blocked, incomplete (missing evidence), needs_review, or
    passed."""
    return interpreter_tools.test_agreement(source, evidence)


@mcp.tool()
def list_templates() -> dict:
    """List the four vendored Liminate Agreement templates (id, name,
    purpose, agreement source, and sample evidence)."""
    return interpreter_tools.list_templates()


@mcp.tool()
def translate(source_kind: str, text: str | None = None, url: str | None = None) -> dict:
    """PAID — convert a compliance document (source_kind: text/markdown/url)
    into a Liminate Agreement draft via the liminate.dev Translate API.
    Requires LIMINATE_API_KEY (get one at liminate.dev/keys); bills against
    that account. Always present the returned fidelity manifest to the user
    and warn them to review the draft before installing it — it controls
    what agents can do on their machine."""
    return translate_client.translate(source_kind=source_kind, text=text, url=url)


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
