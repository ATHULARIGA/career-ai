"""
Server-side Context.dev Styleguide integration.

Calls GET https://api.context.dev/v1/web/styleguide?domain=<domain>&maxAgeMs=7776000000
using CONTEXT_DEV_API_KEY from the server environment, caches normalized tokens locally,
and formats all styleguide categories (colors, typography, spacing, shadows, components)
into CSS custom properties (:root / .theme-dark) for ResuMate's theme provider.
"""

import json
import os
import re
import time
from pathlib import Path
from typing import Any, Optional

import requests

CONTEXT_DEV_BASE_URL = "https://api.context.dev/v1"
DEFAULT_MAX_AGE_MS = 7776000000  # 90 days (matches dashboard cURL config)
CACHE_DIR = (
    Path("/tmp/resumate_context_cache")
    if (os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
    else Path(__file__).resolve().parent / "cache"
)
BUNDLED_CACHE_DIR = Path(__file__).resolve().parent / "cache"


def _get_api_key() -> str:
    """Reads and validates CONTEXT_DEV_API_KEY from environment variables."""
    key = (os.getenv("CONTEXT_DEV_API_KEY") or "").strip()
    if not key:
        raise ValueError(
            "CONTEXT_DEV_API_KEY is not set. Add it to your .env file (local) or "
            "Vercel Environment Variables (preview/production) from https://www.context.dev/dashboard/api-keys."
        )
    return key


_HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9\-]{0,61}[a-z0-9])?)+$")
_IPV4_RE = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")


def _sanitize_domain(domain: str) -> str:
    cleaned = re.sub(r"^https?://", "", (domain or "").strip().lower()).split("/")[0].split("?")[0]
    cleaned = re.sub(r"[^a-z0-9.\-]", "", cleaned)
    if (
        not cleaned
        or len(cleaned) > 253
        or _IPV4_RE.match(cleaned)
        or cleaned == "localhost"
        or cleaned.endswith((".local", ".internal", ".localhost"))
        or not _HOST_LABEL_RE.match(cleaned)
    ):
        raise ValueError("Invalid domain for styleguide extraction")
    return cleaned


def _cache_path(domain: str) -> Path:
    safe_name = re.sub(r"[^a-z0-9.\-]", "_", domain.lower())
    return CACHE_DIR / f"{safe_name}.styleguide.json"


def _read_local_cache(domain: str, max_age_ms: int) -> Optional[dict[str, Any]]:
    safe_name = re.sub(r"[^a-z0-9.\-]", "_", domain.lower())
    candidates = [_cache_path(domain)]
    if CACHE_DIR != BUNDLED_CACHE_DIR and (os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME")):
        candidates.append(BUNDLED_CACHE_DIR / f"{safe_name}.styleguide.json")
    for path in candidates:
        if not path.exists():
            continue
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            fetched_ms = int(cached.get("fetched_at_ms", 0))
            if (time.time() * 1000) - fetched_ms <= max_age_ms:
                return cached
        except Exception:
            continue
    return None


def _write_local_cache(domain: str, payload: dict[str, Any]) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        _cache_path(domain).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    except Exception:
        pass


def fetch_styleguide_raw(
    domain: str,
    max_age_ms: int = DEFAULT_MAX_AGE_MS,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Calls Context.dev REST API GET /v1/web/styleguide for a domain."""
    clean_domain = _sanitize_domain(domain)
    api_key = _get_api_key()
    url = f"{CONTEXT_DEV_BASE_URL}/web/styleguide"
    resp = requests.get(
        url,
        params={"domain": clean_domain, "maxAgeMs": max_age_ms},
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    return data if isinstance(data, dict) else {}


def _normalize_styleguide(raw: dict[str, Any]) -> dict[str, Any]:
    """Extracts colors, typography, spacing, shadows, and components from raw Context.dev JSON."""
    sg = raw.get("styleguide") if isinstance(raw.get("styleguide"), dict) else raw
    colors = sg.get("colors") or {}
    dark_colors = colors.get("dark") or colors.get("darkMode") or colors
    light_colors = colors.get("light") or colors.get("lightMode") or {}

    typo = sg.get("typography") or {}
    fonts = typo.get("fontFamilies") or typo.get("fonts") or {}
    headings = typo.get("headings") or typo.get("scale") or {}

    spacing = sg.get("elementSpacing") or sg.get("spacing") or {}
    shadows = sg.get("shadows") or {}
    components = sg.get("components") or {}

    return {
        "colors": {
            "dark": {
                "background": dark_colors.get("background") or "#252423",
                "text": dark_colors.get("text") or "#d5d3d1",
                "accent": dark_colors.get("accent") or "#ff4b4b",
                "border": dark_colors.get("border") or "#615e5b",
            },
            "light": {
                "background": light_colors.get("background") or "#f8fafc",
                "text": light_colors.get("text") or "#0f172a",
                "accent": light_colors.get("accent") or dark_colors.get("accent") or "#ff4b4b",
                "border": light_colors.get("border") or "#e2e8f0",
            },
        },
        "typography": {
            "display_font": fonts.get("display") or fonts.get("sans") or 'DIN, "Helvetica Neue", Helvetica, Arial, sans-serif',
            "body_font": fonts.get("body") or fonts.get("sans") or 'DIN, "Helvetica Neue", Helvetica, Arial, sans-serif',
            "mono_font": fonts.get("mono") or "Mono, ui-monospace, Menlo, Consolas, monospace",
            "h1_size": (headings.get("h1") or {}).get("fontSize") or "64px",
            "h2_size": (headings.get("h2") or {}).get("fontSize") or "48px",
            "p_size": (headings.get("p") or {}).get("fontSize") or "20px",
        },
        "spacing": {
            "xs": spacing.get("xs") or "8px",
            "sm": spacing.get("sm") or "16px",
            "md": spacing.get("md") or "28px",
            "lg": spacing.get("lg") or "40px",
            "xl": spacing.get("xl") or "64px",
        },
        "shadows": {
            "sm": shadows.get("sm") or "none",
            "md": shadows.get("md") or "none",
            "lg": shadows.get("lg") or "none",
        },
        "components": {
            "button_primary": components.get("buttonPrimary") or components.get("button") or {},
            "button_secondary": components.get("buttonSecondary") or {},
            "card": components.get("card") or {},
        },
    }


def _sanitize_css_value(val: Any, default: str) -> str:
    text = str(val or "").strip()
    if not text or any(bad in text.lower() for bad in (";", "{", "}", "/*", "*/", "<", ">", "url(", "expression(", "@import", "\\")):
        return default
    text = re.sub(r"[\r\n]+", " ", text)
    if not re.match(r"^[#a-zA-Z0-9\s.,()%\"'_\-]+$", text):
        return default
    return text[:160]


def tokens_to_css_variables(tokens: dict[str, Any]) -> str:
    """Formats normalized design tokens into :root and .theme-dark CSS variables."""
    light_raw = tokens["colors"]["light"]
    dark_raw = tokens["colors"]["dark"]
    typo_raw = tokens["typography"]
    sp_raw = tokens["spacing"]
    sh_raw = tokens["shadows"]
    comp = tokens["components"]
    btn = comp.get("button_primary") or {}
    card = comp.get("card") or {}

    light = {k: _sanitize_css_value(v, d) for k, v, d in (
        ("background", light_raw.get("background"), "#f8fafc"),
        ("text", light_raw.get("text"), "#0f172a"),
        ("accent", light_raw.get("accent"), "#ff4b4b"),
        ("border", light_raw.get("border"), "#e2e8f0"),
    )}
    dark = {k: _sanitize_css_value(v, d) for k, v, d in (
        ("background", dark_raw.get("background"), "#252423"),
        ("text", dark_raw.get("text"), "#d5d3d1"),
        ("accent", dark_raw.get("accent"), "#ff4b4b"),
        ("border", dark_raw.get("border"), "#615e5b"),
    )}
    typo = {k: _sanitize_css_value(v, d) for k, v, d in (
        ("display_font", typo_raw.get("display_font"), 'DIN, "Helvetica Neue", Helvetica, Arial, sans-serif'),
        ("body_font", typo_raw.get("body_font"), 'DIN, "Helvetica Neue", Helvetica, Arial, sans-serif'),
        ("mono_font", typo_raw.get("mono_font"), "Mono, ui-monospace, Menlo, Consolas, monospace"),
        ("h1_size", typo_raw.get("h1_size"), "64px"),
        ("h2_size", typo_raw.get("h2_size"), "48px"),
        ("p_size", typo_raw.get("p_size"), "20px"),
    )}
    sp = {k: _sanitize_css_value(v, d) for k, v, d in (
        ("xs", sp_raw.get("xs"), "8px"),
        ("sm", sp_raw.get("sm"), "16px"),
        ("md", sp_raw.get("md"), "28px"),
        ("lg", sp_raw.get("lg"), "40px"),
        ("xl", sp_raw.get("xl"), "64px"),
    )}
    sh = {k: _sanitize_css_value(v, "none") for k, v in (
        ("sm", sh_raw.get("sm")),
        ("md", sh_raw.get("md")),
        ("lg", sh_raw.get("lg")),
    )}
    btn_radius = _sanitize_css_value(btn.get("borderRadius"), "4px")
    card_radius = _sanitize_css_value(card.get("borderRadius"), "8px")

    return f""":root {{
  --brand-bg: {light["background"]};
  --brand-text: {light["text"]};
  --brand-accent: {light["accent"]};
  --brand-border: {light["border"]};
  --brand-font-display: {typo["display_font"]};
  --brand-font-body: {typo["body_font"]};
  --brand-font-mono: {typo["mono_font"]};
  --brand-h1-size: {typo["h1_size"]};
  --brand-h2-size: {typo["h2_size"]};
  --brand-p-size: {typo["p_size"]};
  --brand-space-xs: {sp["xs"]};
  --brand-space-sm: {sp["sm"]};
  --brand-space-md: {sp["md"]};
  --brand-space-lg: {sp["lg"]};
  --brand-space-xl: {sp["xl"]};
  --brand-shadow-sm: {sh["sm"]};
  --brand-shadow-md: {sh["md"]};
  --brand-shadow-lg: {sh["lg"]};
  --brand-btn-radius: {btn_radius};
  --brand-card-radius: {card_radius};
}}

.theme-dark {{
  --brand-bg: {dark["background"]};
  --brand-text: {dark["text"]};
  --brand-accent: {dark["accent"]};
  --brand-border: {dark["border"]};
  --bg: {dark["background"]};
  --text: {dark["text"]};
  --ui-bg: {dark["background"]};
  --ui-text: {dark["text"]};
  --ui-accent: {dark["accent"]};
  --ui-border: {dark["border"]};
}}
"""


def extract_design_tokens(
    domain: str,
    force_refresh: bool = False,
    max_age_ms: int = DEFAULT_MAX_AGE_MS,
) -> dict[str, Any]:
    """
    Takes a domain, checks local cache (unless force_refresh=True), calls Context.dev
    /v1/web/styleguide if needed, and returns normalized tokens + CSS variables.
    """
    clean_domain = _sanitize_domain(domain)
    if not force_refresh:
        cached = _read_local_cache(clean_domain, max_age_ms)
        if cached and cached.get("tokens") and cached.get("css_variables"):
            cached["cache_hit"] = True
            return cached

    raw = fetch_styleguide_raw(clean_domain, max_age_ms=max_age_ms)
    tokens = _normalize_styleguide(raw)
    css_variables = tokens_to_css_variables(tokens)
    result = {
        "domain": clean_domain,
        "fetched_at_ms": int(time.time() * 1000),
        "cache_hit": False,
        "tokens": tokens,
        "css_variables": css_variables,
    }
    _write_local_cache(clean_domain, result)
    return result
