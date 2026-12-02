"""Mocked unit tests for Context.dev Styleguide integration (no live API calls)."""

from types import SimpleNamespace

import pytest
from starlette.testclient import TestClient

from main import app
from services.design import context_dev


def test_missing_api_key_raises_clear_error(monkeypatch, tmp_path):
    monkeypatch.delenv("CONTEXT_DEV_API_KEY", raising=False)
    monkeypatch.setattr(context_dev, "CACHE_DIR", tmp_path)
    with pytest.raises(ValueError, match="CONTEXT_DEV_API_KEY is not set"):
        context_dev.extract_design_tokens("animejs.com")


def test_extract_design_tokens_and_cache(monkeypatch, tmp_path):
    monkeypatch.setenv("CONTEXT_DEV_API_KEY", "ctxt_test_key_123")
    monkeypatch.setattr(context_dev, "CACHE_DIR", tmp_path)

    calls = []

    def fake_get(url, params=None, headers=None, timeout=15.0):
        calls.append({"url": url, "params": params, "headers": headers})
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "styleguide": {
                    "colors": {
                        "dark": {"background": "#252423", "text": "#d5d3d1", "accent": "#ff4b4b"},
                        "light": {"background": "#f8fafc", "text": "#0f172a", "accent": "#ff4b4b"},
                    },
                    "typography": {
                        "fontFamilies": {"display": "DIN, sans-serif", "mono": "Mono, monospace"},
                        "headings": {"h1": {"fontSize": "64px"}, "h2": {"fontSize": "48px"}, "p": {"fontSize": "20px"}},
                    },
                    "elementSpacing": {"xs": "8px", "sm": "16px", "md": "28px", "lg": "40px", "xl": "64px"},
                    "shadows": {"sm": "none", "md": "none", "lg": "none"},
                    "components": {"buttonPrimary": {"borderRadius": "4px"}, "card": {"borderRadius": "8px"}},
                }
            },
        )

    monkeypatch.setattr(context_dev.requests, "get", fake_get)

    res = context_dev.extract_design_tokens("https://animejs.com/")
    assert res["domain"] == "animejs.com"
    assert res["cache_hit"] is False
    assert len(calls) == 1
    assert calls[0]["url"] == "https://api.context.dev/v1/web/styleguide"
    assert calls[0]["params"] == {"domain": "animejs.com", "maxAgeMs": 7776000000}
    assert calls[0]["headers"]["Authorization"] == "Bearer ctxt_test_key_123"
    assert "--brand-bg: #252423;" in res["css_variables"]
    assert "--brand-accent: #ff4b4b;" in res["css_variables"]
    assert "--brand-space-md: 28px;" in res["css_variables"]

    # Second call hits local cache without calling httpx.get again
    cached = context_dev.extract_design_tokens("animejs.com")
    assert cached["cache_hit"] is True
    assert len(calls) == 1

    # force_refresh=True bypasses local cache
    refreshed = context_dev.extract_design_tokens("animejs.com", force_refresh=True)
    assert refreshed["cache_hit"] is False
    assert len(calls) == 2

    # /theme-tokens.css serves the cached CSS variables cleanly
    client = TestClient(app)
    css_resp = client.get("/theme-tokens.css?domain=animejs.com")
    assert css_resp.status_code == 200
    assert "text/css" in css_resp.headers["content-type"]
    assert "--brand-bg: #252423;" in css_resp.text
