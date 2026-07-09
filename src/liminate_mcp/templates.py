from __future__ import annotations

from copy import deepcopy
from typing import Any

# Vendored verbatim from liminate-dev/app/agreement_templates.py (blob SHA
# 9971901). The `agreement` and `sample_evidence` fields must stay
# byte-identical to that source — do not edit them here.
#
# NOTE: the source module's fifth template, `edgar_revenue_check`, is
# deliberately excluded here. It predates the interpreter's arithmetic
# operators (plus/minus/multiplied_by/divided_by) and its tolerance-band
# and derived-flag logic is computed in platform Python
# (app.agreements._add_derived_evidence) rather than expressed in Liminate
# itself — reproducing that derivation was out of scope for this package's
# helper-reproduction list (§10 invariant 4), and it would silently fail
# test_agreement's sample_evidence round trip. Deferred to a follow-up that
# rewrites the template natively; not shipped in v1.0.

AGREEMENT_TEMPLATES: list[dict[str, Any]] = [
    {
        "id": "quarterly_earnings_brief",
        "name": "Quarterly Earnings Brief",
        "purpose": (
            "For reviewing an AI-assisted summary of quarterly results. "
            "Checks source quality, revenue tolerance, and AI disclosure."
        ),
        # NOTE: the agreement references `evidence-source` (not bare `source`):
        # `source` is a reserved session-pack noun, and the run pipeline maps the
        # `source` evidence key to `evidence-source` (see app.agreements._evidence_name).
        "agreement": """remember a string called agreement-purpose with "quarterly earnings brief"
require evidence-source is equal to "earnings-release" because "not a news article, not a blog"
require ai-disclosure is not equal to "none" because "AI assistance must be disclosed"
forbid evidence-source is equal to "blog" because "blog posts are not primary evidence"
forbid evidence-source is equal to "news-article" because "news articles are not primary evidence"
permit final-answer is equal to "ready" because "all earnings evidence is verified" """,
        "sample_evidence": {
            "source": "earnings-release",
            "reported_revenue": 94900000000,
            "filed_revenue": 94930000000,
            "ai_disclosure": "claude-sonnet-assisted",
            "final_answer": "ready",
        },
    },
    {
        "id": "publication_review",
        "name": "Publication Review",
        "purpose": (
            "For checking whether AI-assisted content is ready to publish. "
            "Verifies citations, quotes, and brand review."
        ),
        "agreement": """remember a string called agreement-purpose with "publication review"
require statistics-cited is equal to "yes" because "all numbers need a named source"
require brand-review is equal to "complete" because "brand team must sign off before publication"
forbid unattributed-quotes is equal to "present" because "editorial policy prohibits unattributed quotes"
permit publication-status is equal to "ready" because "all publication criteria met" """,
        "sample_evidence": {
            "statistics_cited": "yes",
            "brand_review": "complete",
            "unattributed_quotes": "absent",
            "publication_status": "ready",
        },
    },
    {
        "id": "student_assignment_review",
        "name": "Student Assignment Review",
        "purpose": (
            "For checking whether a student's research essay meets assignment "
            "requirements. AI is permitted when disclosed."
        ),
        "agreement": """remember a string called agreement-purpose with "student assignment review"
require word-count is above 800 because "minimum length for research essays"
require sources-after is above 2020 because "current sources only"
forbid primary-source is equal to "Wikipedia" because "Wikipedia is not an acceptable primary source"
forbid ai-assisted is equal to "true" unless disclosure is equal to "yes" because "AI drafting is permitted only when disclosed" """,
        "sample_evidence": {
            "word_count": 1247,
            "sources_after": 2023,
            "primary_source": "PubMed",
            "ai_assisted": "true",
            "disclosure": "yes",
        },
    },
    {
        "id": "vendor_invoice_review",
        "name": "Vendor Invoice Review",
        "purpose": (
            "For checking whether a vendor invoice is ready to approve. "
            "Defines 'overdue' as a reusable term and requires manager "
            "sign-off unless the invoice is under the auto-approval limit."
        ),
        "agreement": """remember a string called agreement-purpose with "vendor invoice review"
define large: is above 5000
require amount is above 0 because "an invoice must have a positive amount"
forbid amount is large unless manager-approval is equal to "yes" because "large invoices need manager sign-off"
require purchase-order is equal to "matched" because "every invoice must match a PO"
permit approval-status is equal to "ready" because "all invoice criteria are met" """,
        "sample_evidence": {
            "amount": 4200,
            "manager_approval": "no",
            "purchase_order": "matched",
            "approval_status": "ready",
        },
    },
]


def get_templates() -> list[dict[str, Any]]:
    return deepcopy(AGREEMENT_TEMPLATES)


def get_template(template_id: str | None) -> dict[str, Any] | None:
    if template_id is None:
        return None
    for template in AGREEMENT_TEMPLATES:
        if template["id"] == template_id:
            return deepcopy(template)
    return None
