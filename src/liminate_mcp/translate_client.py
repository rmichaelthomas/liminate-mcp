from __future__ import annotations

import os
from typing import Any

import httpx

_DEFAULT_API_BASE = "https://liminate.dev"
_VALID_SOURCE_KINDS = {"text", "markdown", "url"}

REVIEW_WARNING = (
    "Review this agreement before installing it — it controls what agents "
    "can do on your machine."
)


def translate(
    source_kind: str,
    text: str | None = None,
    url: str | None = None,
) -> dict[str, Any]:
    """Convert a compliance document into a Liminate Agreement draft via the
    platform's Translate API (POST /api/v1/translate on liminate.dev).

    Authenticates with the platform API key only (LIMINATE_API_KEY env var,
    sent as an Authorization: Bearer header) — this package never sends an
    X-User-Api-Key header (BYO-Anthropic-key is out of scope for v1.0).
    """
    if source_kind == "pdf":
        return {
            "error": (
                "source_kind='pdf' is not supported in v1.0 — use 'text', "
                "'markdown', or 'url' instead."
            )
        }
    if source_kind not in _VALID_SOURCE_KINDS:
        return {"error": f"source_kind must be one of {sorted(_VALID_SOURCE_KINDS)}."}

    api_key = os.environ.get("LIMINATE_API_KEY")
    if not api_key:
        return {
            "error": (
                "LIMINATE_API_KEY is not set. Get a platform API key at "
                "https://liminate.dev/keys and set it in your environment."
            )
        }

    if source_kind == "url":
        if not url:
            return {"error": "url is required for source_kind='url'."}
    elif not text:
        return {"error": f"text is required for source_kind={source_kind!r}."}

    api_base = os.environ.get("LIMINATE_API_BASE", _DEFAULT_API_BASE)

    form: dict[str, str] = {"source_kind": source_kind}
    if text is not None:
        form["text"] = text
    if url is not None:
        form["url"] = url

    try:
        response = httpx.post(
            f"{api_base}/api/v1/translate",
            data=form,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=60.0,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = None
        try:
            detail = exc.response.json().get("detail")
        except Exception:
            pass
        return {"error": f"Translate API returned {exc.response.status_code}: {detail or exc.response.text}"}
    except httpx.HTTPError as exc:
        return {"error": f"Could not reach the Translate API: {exc}"}

    payload = response.json()

    return {
        "translation_id": payload.get("translation_id"),
        "draft_limn": payload.get("draft_limn"),
        "manifest": payload.get("manifest"),
        "summary_counts": payload.get("summary_counts"),
        "review_warning": REVIEW_WARNING,
    }


def revalidate(
    draft_limn: str,
    translation_id: str | None = None,
) -> dict[str, Any]:
    """Re-check an edited Liminate Agreement draft's fidelity via the platform's
    deterministic Phase-B endpoint (POST /api/v1/translate/revalidate on
    liminate.dev).

    FREE and unauthenticated: this endpoint runs the interpreter and reconciles
    the fidelity manifest without an LLM call or a credit spend, so — unlike
    translate() — no LIMINATE_API_KEY is required or sent. Use it after editing
    a translated draft to confirm it still parses and see the updated fidelity
    report, without paying for a fresh translation.
    """
    if not draft_limn or not draft_limn.strip():
        return {"error": "draft_limn is required and cannot be empty."}

    api_base = os.environ.get("LIMINATE_API_BASE", _DEFAULT_API_BASE)

    body: dict[str, Any] = {"draft_limn": draft_limn}
    if translation_id is not None:
        body["translation_id"] = translation_id

    try:
        response = httpx.post(
            f"{api_base}/api/v1/translate/revalidate",
            json=body,
            timeout=30.0,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = None
        try:
            detail = exc.response.json().get("detail")
        except Exception:
            pass
        return {"error": f"Revalidate API returned {exc.response.status_code}: {detail or exc.response.text}"}
    except httpx.HTTPError as exc:
        return {"error": f"Could not reach the Revalidate API: {exc}"}

    payload = response.json()

    return {
        "results": payload.get("results"),
        "state": payload.get("state"),
        "warnings": payload.get("warnings"),
        "errors": payload.get("errors"),
        "manifest": payload.get("manifest"),
        "summary_counts": payload.get("summary_counts"),
    }
