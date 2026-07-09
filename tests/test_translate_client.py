from __future__ import annotations

from unittest.mock import MagicMock, patch

import httpx
import pytest

from liminate_mcp import translate_client


def test_translate_no_api_key_makes_no_network_call(monkeypatch):
    monkeypatch.delenv("LIMINATE_API_KEY", raising=False)
    with patch("liminate_mcp.translate_client.httpx.post") as mock_post:
        result = translate_client.translate(source_kind="text", text="hello")
    mock_post.assert_not_called()
    assert "error" in result
    assert "liminate.dev/keys" in result["error"]


def test_translate_pdf_not_supported_makes_no_network_call(monkeypatch):
    monkeypatch.setenv("LIMINATE_API_KEY", "receipts_test_key")
    with patch("liminate_mcp.translate_client.httpx.post") as mock_post:
        result = translate_client.translate(source_kind="pdf", text="whatever")
    mock_post.assert_not_called()
    assert "error" in result
    assert "not supported in v1.0" in result["error"]


def test_translate_invalid_source_kind_makes_no_network_call(monkeypatch):
    monkeypatch.setenv("LIMINATE_API_KEY", "receipts_test_key")
    with patch("liminate_mcp.translate_client.httpx.post") as mock_post:
        result = translate_client.translate(source_kind="csv", text="whatever")
    mock_post.assert_not_called()
    assert "error" in result


def test_translate_success_returns_manifest_and_review_warning(monkeypatch):
    monkeypatch.setenv("LIMINATE_API_KEY", "receipts_test_key")

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "translation_id": "abc12345",
        "draft_limn": 'forbid amount is above 5000 because "policy"',
        "manifest": [
            {"provision": "invoices over $5000 need approval", "limn": "forbid ...", "category": "expressed", "reason": None}
        ],
        "summary_counts": {"expressed": 1, "residue": 0},
    }

    with patch("liminate_mcp.translate_client.httpx.post", return_value=mock_response) as mock_post:
        result = translate_client.translate(source_kind="text", text="Invoices over $5000 need manager approval.")

    mock_post.assert_called_once()
    call_args, call_kwargs = mock_post.call_args
    assert call_args[0].endswith("/api/v1/translate")
    assert call_kwargs["headers"]["Authorization"] == "Bearer receipts_test_key"
    assert "X-User-Api-Key" not in call_kwargs["headers"]

    assert result["translation_id"] == "abc12345"
    assert result["draft_limn"] == 'forbid amount is above 5000 because "policy"'
    assert result["manifest"][0]["category"] == "expressed"
    assert result["summary_counts"] == {"expressed": 1, "residue": 0}
    assert result["review_warning"] == translate_client.REVIEW_WARNING


def test_translate_uses_custom_api_base(monkeypatch):
    monkeypatch.setenv("LIMINATE_API_KEY", "receipts_test_key")
    monkeypatch.setenv("LIMINATE_API_BASE", "https://staging.liminate.dev")

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "translation_id": "x",
        "draft_limn": "",
        "manifest": [],
        "summary_counts": {},
    }

    with patch("liminate_mcp.translate_client.httpx.post", return_value=mock_response) as mock_post:
        translate_client.translate(source_kind="text", text="doc")

    call_args, _ = mock_post.call_args
    assert call_args[0] == "https://staging.liminate.dev/api/v1/translate"


def test_translate_http_status_error_returns_structured_error(monkeypatch):
    monkeypatch.setenv("LIMINATE_API_KEY", "receipts_test_key")

    request = httpx.Request("POST", "https://liminate.dev/api/v1/translate")
    error_response = httpx.Response(401, request=request, json={"detail": "Sign in required."})

    def _raise(*args, **kwargs):
        raise httpx.HTTPStatusError("unauthorized", request=request, response=error_response)

    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = _raise

    with patch("liminate_mcp.translate_client.httpx.post", return_value=mock_response):
        result = translate_client.translate(source_kind="text", text="doc")

    assert "error" in result
    assert "401" in result["error"]


def test_translate_url_requires_url_field(monkeypatch):
    monkeypatch.setenv("LIMINATE_API_KEY", "receipts_test_key")
    with patch("liminate_mcp.translate_client.httpx.post") as mock_post:
        result = translate_client.translate(source_kind="url")
    mock_post.assert_not_called()
    assert "error" in result


# ── revalidate ────────────────────────────────────────────────────────────


def test_revalidate_empty_draft_limn_makes_no_network_call():
    with patch("liminate_mcp.translate_client.httpx.post") as mock_post:
        result = translate_client.revalidate(draft_limn="")
    mock_post.assert_not_called()
    assert "error" in result


def test_revalidate_whitespace_draft_limn_makes_no_network_call():
    with patch("liminate_mcp.translate_client.httpx.post") as mock_post:
        result = translate_client.revalidate(draft_limn="   \n  ")
    mock_post.assert_not_called()
    assert "error" in result


def test_revalidate_sends_json_body_with_no_auth_header():
    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "results": [],
        "state": "ok",
        "warnings": [],
        "errors": [],
        "manifest": [],
        "summary_counts": {},
    }

    with patch("liminate_mcp.translate_client.httpx.post", return_value=mock_response) as mock_post:
        result = translate_client.revalidate(draft_limn='forbid amount is above 5000 because "policy"')

    mock_post.assert_called_once()
    call_args, call_kwargs = mock_post.call_args
    assert call_args[0].endswith("/api/v1/translate/revalidate")
    assert "headers" not in call_kwargs
    assert call_kwargs["json"] == {"draft_limn": 'forbid amount is above 5000 because "policy"'}

    assert result["state"] == "ok"
    assert result["results"] == []
    assert result["manifest"] == []
    assert result["summary_counts"] == {}


def test_revalidate_includes_translation_id_when_supplied():
    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "results": [],
        "state": "ok",
        "warnings": [],
        "errors": [],
        "manifest": [],
        "summary_counts": {},
    }

    with patch("liminate_mcp.translate_client.httpx.post", return_value=mock_response) as mock_post:
        translate_client.revalidate(draft_limn="permit x is equal to 1", translation_id="abc12345")

    call_args, call_kwargs = mock_post.call_args
    assert "headers" not in call_kwargs
    assert call_kwargs["json"] == {
        "draft_limn": "permit x is equal to 1",
        "translation_id": "abc12345",
    }


def test_revalidate_http_status_error_returns_structured_error():
    request = httpx.Request("POST", "https://liminate.dev/api/v1/translate/revalidate")
    error_response = httpx.Response(400, request=request, json={"detail": "Malformed draft."})

    def _raise(*args, **kwargs):
        raise httpx.HTTPStatusError("bad request", request=request, response=error_response)

    mock_response = MagicMock()
    mock_response.raise_for_status.side_effect = _raise

    with patch("liminate_mcp.translate_client.httpx.post", return_value=mock_response):
        result = translate_client.revalidate(draft_limn="permit x is equal to 1")

    assert "error" in result
    assert "400" in result["error"]


def test_revalidate_uses_custom_api_base(monkeypatch):
    monkeypatch.setenv("LIMINATE_API_BASE", "https://staging.liminate.dev")

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "results": [],
        "state": "ok",
        "warnings": [],
        "errors": [],
        "manifest": [],
        "summary_counts": {},
    }

    with patch("liminate_mcp.translate_client.httpx.post", return_value=mock_response) as mock_post:
        translate_client.revalidate(draft_limn="permit x is equal to 1")

    call_args, _ = mock_post.call_args
    assert call_args[0] == "https://staging.liminate.dev/api/v1/translate/revalidate"
