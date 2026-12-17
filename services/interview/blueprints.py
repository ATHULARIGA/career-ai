"""
Blueprint (syllabus) and named-field card deck loader, validator, and study plan builder.

Layer 1: Blueprints define the reviewed topic map per technology (areas, tier, level, weight).
Layer 2: Named-field card decks store one card per blueprint topic, validated before use.
Layer 4: build_plan() computes time-boxed study plans from blueprint weights and card states.
"""

import ast
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any, Optional

from services.interview.tech_keys import resolve_tech_key

DATA_DIR = Path(__file__).resolve().parent / "data"
BLUEPRINTS_DIR = DATA_DIR / "blueprints"
DECKS_DIR = DATA_DIR / "decks"

TIER_RANK: dict[str, int] = {"must": 3, "common": 2, "advanced": 1}
LEVEL_RANK: dict[str, int] = {"junior": 1, "mid": 2, "senior": 3}

DEFAULT_LANG_BY_TECH: dict[str, str] = {
    "python": "python",
    "fastapi": "python",
    "django": "python",
    "postgresql": "sql",
    "sql": "sql",
    "snowflake": "sql",
    "dbt": "sql",
    "react": "javascript",
    "nodejs": "javascript",
    "javascript": "javascript",
    "typescript": "typescript",
    "html": "html",
    "css": "css",
    "go": "go",
    "golang": "go",
    "rust": "rust",
    "java": "java",
    "spring": "java",
    "cpp": "cpp",
    "terraform": "hcl",
    "docker": "dockerfile",
    "kubernetes": "yaml",
    "aws": "bash",
    "git": "bash",
    "redis": "bash",
    "kafka": "bash",
    "mongodb": "javascript",
    "graphql": "graphql",
    "system_design": "text",
}

TECH_ALIASES: dict[str, str] = {
    "python": "python",
    "python3": "python",
    "py": "python",
    "fastapi": "fastapi",
    "postgresql": "postgresql",
    "postgres": "postgresql",
    "psql": "postgresql",
    "pg": "postgresql",
    "sql": "sql",
    "rdbms": "sql",
    "relationaldatabase": "sql",
    "react": "react",
    "reactjs": "react",
    "nodejs": "nodejs",
    "node": "nodejs",
    "typescript": "typescript",
    "ts": "typescript",
    "docker": "docker",
    "containerization": "docker",
    "containers": "docker",
    "dockerfile": "docker",
    "kubernetes": "kubernetes",
    "k8s": "kubernetes",
    "kubectl": "kubernetes",
    "aws": "aws",
    "amazonwebservices": "aws",
    "ec2": "aws",
    "s3": "aws",
    "lambda": "aws",
    "git": "git",
    "github": "git",
    "versioncontrol": "git",
    "redis": "redis",
    "inmemorycache": "redis",
    "kafka": "kafka",
    "apachekafka": "kafka",
    "eventstreaming": "kafka",
    "mongodb": "mongodb",
    "mongo": "mongodb",
    "graphql": "graphql",
    "gql": "graphql",
    "django": "django",
    "djangorestframework": "django",
    "drf": "django",
    "system_design": "system_design",
    "systemdesign": "system_design",
    "distributedsystems": "system_design",
    "microservices": "system_design",
}


def compute_topic_id(tech_key: str, category: str, title: str) -> str:
    """Stable short topic/card ID derived from category and title."""
    raw = f"{(category or '').strip().lower()}::{(title or '').strip().lower()}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:10]
    prefix = re.sub(r"[^a-z0-9]+", "", (tech_key or "tech").lower())[:6] or "tech"
    return f"{prefix}-{digest}"


def infer_tier_level_weight(category: str, title: str, idx: int) -> tuple[str, str, int]:
    """Determines balanced tier, level, and weight when generating or migrating cards."""
    cat_l = (category or "").strip().lower()
    title_l = (title or "").strip().lower()

    is_senior_topic = any(
        k in title_l
        for k in (
            "sharding", "distributed", "mvcc", "consensus", "zero-downtime",
            "canary", "backpressure", "profiling", "cprofile", "semaphore",
            "internals", "lock",
        )
    )

    if cat_l in ("system design", "scaling", "ops") or is_senior_topic:
        tier = "advanced"
        weight = 6
    elif cat_l in ("basics", "core", "validation") or (cat_l == "architecture" and idx % 2 == 0) or idx < 2:
        tier = "must"
        weight = 9 if idx < 3 else 8
    else:
        tier = "common"
        weight = 7 if cat_l in ("security", "reliability") else 6

    if is_senior_topic:
        level = "senior"
    elif cat_l in ("basics",):
        level = "junior"
    else:
        level = "mid"

    return tier, level, weight


def list_available_blueprints() -> list[str]:
    """Returns sorted technology keys that have blueprint JSON files."""
    if not BLUEPRINTS_DIR.exists():
        return []
    return sorted(p.stem for p in BLUEPRINTS_DIR.glob("*.json"))


def load_blueprint(tech_key: str) -> Optional[dict[str, Any]]:
    """Loads a technology blueprint JSON file if it exists."""
    key = resolve_tech_key(tech_key)
    if not key:
        return None
    path = BLUEPRINTS_DIR / f"{key}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def load_deck(tech_key: str) -> Optional[dict[str, Any]]:
    """Loads a technology named-field card deck JSON file if it exists."""
    key = resolve_tech_key(tech_key)
    if not key:
        return None
    path = DECKS_DIR / f"{key}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def card_to_legacy_row(card: dict[str, Any]) -> list[str]:
    """Converts a named-field card dict into the legacy 6-element list format."""
    code_obj = card.get("code") or {}
    code_body = code_obj.get("body", "") if isinstance(code_obj, dict) else str(code_obj)
    pitfalls = card.get("pitfalls") or []
    pitfall_text = pitfalls[0] if isinstance(pitfalls, list) and pitfalls else str(pitfalls or "")
    return [
        str(card.get("category", "Core")),
        # The original title is part of the stable ID used by saved ratings.
        str(card.get("display_title") or card.get("title") or card.get("question", "")),
        str(card.get("answer_30s", "")),
        str(code_body),
        str(card.get("typical_use", "")),
        str(pitfall_text),
    ]


def summarize_blueprint(blueprint: dict[str, Any], deck: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Returns coverage summary metadata for UI trust signals and dashboards."""
    areas = blueprint.get("areas") or []
    total_topics = 0
    must_count = 0
    common_count = 0
    advanced_count = 0
    area_summaries: list[dict[str, Any]] = []

    for area in areas:
        topics = area.get("topics") or []
        total_topics += len(topics)
        for t in topics:
            tier = t.get("tier", "common")
            if tier == "must":
                must_count += 1
            elif tier == "advanced":
                advanced_count += 1
            else:
                common_count += 1
        area_summaries.append({
            "id": area.get("id", ""),
            "name": area.get("name", ""),
            "topic_count": len(topics),
            "topic_ids": [t.get("id", "") for t in topics],
        })

    cards = (deck or {}).get("cards") or []
    reviewed_count = sum(1 for c in cards if c.get("status") == "reviewed")
    status = "reviewed" if cards and reviewed_count == len(cards) else "ai_unreviewed"

    covered_ids: set[str] = set()
    partial_ids: set[str] = set()
    for c in cards:
        if c.get("topic_id"):
            covered_ids.add(str(c["topic_id"]))
        for extra in c.get("covers") or []:
            if extra:
                covered_ids.add(str(extra))
        for part in c.get("partially_covers") or []:
            if part:
                partial_ids.add(str(part))
    partial_only_ids = partial_ids - covered_ids

    all_topics = [t for a in areas for t in (a.get("topics") or [])]
    must_covered = sum(1 for t in all_topics if t.get("tier") == "must" and t.get("id") in covered_ids)
    total_weight = sum(int(t.get("weight", 0)) for t in all_topics)
    covered_weight = sum(int(t.get("weight", 0)) for t in all_topics if t.get("id") in covered_ids)
    weighted_coverage_pct = round(100 * covered_weight / total_weight) if total_weight else 0

    return {
        "tech": blueprint.get("tech", ""),
        "version": blueprint.get("version", ""),
        "total_topics": total_topics,
        "must_count": must_count,
        "common_count": common_count,
        "advanced_count": advanced_count,
        "covered_topics": len(covered_ids),
        "must_covered": must_covered,
        "partial_only_topics": len(partial_only_ids),
        "weighted_coverage_pct": weighted_coverage_pct,
        "areas": area_summaries,
        "status": status,
    }


def validate_blueprint_and_deck(blueprint: dict[str, Any], deck: dict[str, Any]) -> list[str]:
    """
    Validates schema completeness, must-topic coverage, non-empty answers,
    absence of known fabricated metric strings, and Python code syntax.
    Returns a list of error strings (empty means valid).
    """
    errors: list[str] = []
    if not isinstance(blueprint, dict) or not blueprint.get("areas"):
        return ["Blueprint missing areas"]
    if not isinstance(deck, dict) or not deck.get("cards"):
        return ["Deck missing cards"]

    cards = deck["cards"]
    cards_by_topic: dict[str, dict[str, Any]] = {}
    seen_ids: set[str] = set()
    for idx, card in enumerate(cards):
        cid = card.get("id")
        tid = card.get("topic_id")
        partial_refs = [p for p in (card.get("partially_covers") or []) if p]
        if not cid:
            errors.append(f"Card {idx} missing id")
            continue
        if not tid and not partial_refs:
            errors.append(f"Card {cid} has neither topic_id nor partially_covers")
            continue
        if cid in seen_ids:
            errors.append(f"Duplicate card id: {cid}")
        seen_ids.add(cid)
        if tid:
            cards_by_topic[tid] = card
        # A card may also cover secondary topics (e.g. one card spanning MVCC and WAL).
        # partially_covers is intentionally excluded from cards_by_topic so it never counts as coverage.
        full_refs = ({tid} if tid else set()) | {str(e) for e in (card.get("covers") or []) if e}
        overlap = full_refs & set(partial_refs)
        if overlap:
            errors.append(f"Card {cid} lists topic(s) in both full coverage and partially_covers: {sorted(overlap)}")
        for extra in card.get("covers") or []:
            cards_by_topic.setdefault(extra, card)
        answer_30s = (card.get("answer_30s") or "").strip()
        if not answer_30s:
            errors.append(f"Card {cid} missing answer_30s")

        # Guard against known fabricated metrics
        use_text = (card.get("typical_use") or "").lower()
        for banned in (
            "320ms to 42ms",
            "45m+ rows",
            "40+ containerized",
            "mttr) by 60%",
            "cutting memory overhead by 35%",
            "450ms to 85ms",
            "saving weeks of maintenance",
            "workloads 10x",
            "workflows 10x",
        ):
            if banned in use_text:
                errors.append(f"Card {cid} contains fabricated metric: {banned}")

        # Validate Python code snippets when complete statements are provided
        code_obj = card.get("code") or {}
        if isinstance(code_obj, dict) and code_obj.get("lang") == "python":
            body = (code_obj.get("body") or "").strip()
            if body and not body.startswith("#"):
                try:
                    ast.parse(body)
                except SyntaxError as exc:
                    errors.append(f"Card {cid} has invalid Python syntax: {exc}")

    blueprint_topic_ids = {
        t.get("id", "") for a in blueprint["areas"] for t in (a.get("topics") or [])
    }
    for card in cards:
        refs = (
            ([card.get("topic_id")] if card.get("topic_id") else [])
            + list(card.get("covers") or [])
            + list(card.get("partially_covers") or [])
        )
        for ref in refs:
            if ref and ref not in blueprint_topic_ids:
                errors.append(f"Card {card.get('id')} references unknown topic {ref}")

    for area in blueprint["areas"]:
        for topic in area.get("topics") or []:
            tid = topic.get("id", "")
            tier = topic.get("tier", "common")
            level = topic.get("level", "mid")
            if tier not in TIER_RANK:
                errors.append(f"Topic {tid} has invalid tier: {tier}")
            if level not in LEVEL_RANK:
                errors.append(f"Topic {tid} has invalid level: {level}")
            if tier == "must" and tid not in cards_by_topic:
                errors.append(f"Must-know topic {tid} has no matching card in deck")

    return errors


def build_plan(
    blueprint: dict[str, Any],
    state: Optional[dict[str, str]] = None,
    jd_weights: Optional[dict[str, float]] = None,
    minutes_available: int = 60,
    level: str = "senior",
) -> list[str]:
    """
    Computes an ordered list of topic_ids fitting within minutes_available,
    prioritizing must-tier items, JD relevance weights, and unmastered cards.
    """
    state = state or {}
    jd_weights = jd_weights or {}
    max_level = LEVEL_RANK.get(level, 3)

    candidates: list[tuple[int, float, str, int]] = []
    for area in blueprint.get("areas") or []:
        for topic in area.get("topics") or []:
            tid = topic.get("id", "")
            t_level = LEVEL_RANK.get(topic.get("level", "mid"), 2)
            if t_level > max_level:
                continue
            tier = topic.get("tier", "common")
            weight = float(topic.get("weight", 5))
            card_state = state.get(tid, "new")
            state_mult = 2.0 if card_state in ("new", "missed") else (1.2 if card_state == "shaky" else 0.5)
            score = weight * float(jd_weights.get(tid, 1.0)) * state_mult
            cost = 6 if tier == "must" else 8
            candidates.append((TIER_RANK.get(tier, 2), score, tid, cost))

    candidates.sort(key=lambda item: (-item[0], -item[1]))
    plan: list[str] = []
    used = 0
    for _tier_rank, _score, tid, cost in candidates:
        if used + cost > minutes_available:
            continue
        plan.append(tid)
        used += cost
    return plan


_JD_STOP = {
    "a", "an", "and", "are", "as", "at", "be", "build", "building", "by",
    "developer", "do", "engineer", "engineering", "engineers", "fast", "for",
    "from", "go", "good", "great", "has", "have", "help", "high", "i", "if",
    "in", "into", "is", "it", "large", "like", "looking", "make", "need",
    "new", "no", "of", "on", "open", "or", "our", "plan", "rollout", "scale",
    "senior", "so", "software", "solid", "strong", "that", "the", "this",
    "to", "up", "us", "use", "used", "using", "want", "way", "we", "well",
    "will", "with", "you", "your",
    "ability", "experience", "preferred", "required", "role", "skills",
    "team", "work", "years",
}

_SHORT_TECH_TOKENS = {
    "c", "c#", "r", "js", "ts", "py", "pg", "s3", "db", "io", "os", "ha", "dr",
    "ci", "cd", "ui", "qa", "ml", "ai", "v8", "l4", "l7",
}

_JD_TOKEN_RE = re.compile(
    r"(?<![a-z0-9\+\#\.])(?:\.[a-z0-9]+|[a-z0-9]+(?:[\+\#\.][a-z0-9]*)*)(?![a-z0-9\+\#\.])"
)


def _tokenize_jd(text: str) -> set[str]:
    tokens: set[str] = set()
    for t in _JD_TOKEN_RE.findall((text or "").lower()):
        if t in _JD_STOP:
            continue
        if len(t) <= 2 and t not in _SHORT_TECH_TOKENS:
            continue
        tokens.add(t)
    return tokens


def score_jd_relevance(
    cards: list[dict[str, Any]], jd_text: str, tech_key: str = ""
) -> dict[str, float]:
    """
    Computes graded per-topic JD relevance weights in [1.0, 2.0] using IDF-weighted
    distinct token overlap normalized by max_raw across the deck:
      weight = 1.0 + (raw / max_raw) ** 1.5
    1-2 char tokens only count when in the card's title or the deck's tech_key.
    A card needs >=2 matched tokens or 1 title-matched token to exceed 1.3.
    """
    jd_tokens = _tokenize_jd(jd_text)
    if not jd_tokens or not cards:
        return {}

    norm_deck_key = resolve_tech_key(tech_key) if tech_key else ""
    card_entries: list[tuple[dict[str, Any], set[str], set[str]]] = []
    df: dict[str, int] = {}

    for card in cards:
        title_tokens = _tokenize_jd(str(card.get("title") or ""))
        cat_ans_tokens = _tokenize_jd(
            f"{card.get('category', '')} {card.get('answer_30s', '')}"
        )
        # 1-2 char tokens only count if in card's title or equal to deck's tech_key
        filtered_body = {
            t for t in cat_ans_tokens
            if len(t) > 2 or t in title_tokens or (norm_deck_key and t == norm_deck_key)
        }
        c_tokens = title_tokens | filtered_body

        is_go_card = (
            norm_deck_key == "go"
            or str(card.get("category") or "").strip().lower() == "go"
            or str(card.get("id") or "").startswith("go-")
            or str(card.get("topic_id") or "").startswith("go-")
        )
        if is_go_card:
            c_tokens.add("golang")
            title_tokens.add("golang")

        card_entries.append((card, c_tokens, title_tokens))
        for tok in c_tokens:
            df[tok] = df.get(tok, 0) + 1

    n_cards = len(cards)
    idf: dict[str, float] = {
        tok: math.log((n_cards + 1) / (freq + 1)) + 1.0 for tok, freq in df.items()
    }

    scored_cards: list[tuple[dict[str, Any], set[str], set[str], float]] = []
    max_raw = 0.0
    for card, c_tokens, title_tokens in card_entries:
        matched = jd_tokens & c_tokens
        raw = sum(idf.get(tok, 1.0) for tok in matched)
        if raw > max_raw:
            max_raw = raw
        scored_cards.append((card, matched, title_tokens, raw))

    weights: dict[str, float] = {}
    for card, matched, title_tokens, raw in scored_cards:
        tid = str(card.get("topic_id") or "")
        covers = [str(x) for x in (card.get("covers") or []) if x]
        partials = [str(x) for x in (card.get("partially_covers") or []) if x]
        if not tid and not covers and not partials:
            tid = str(card.get("id") or "")
        if not tid and not covers and not partials:
            continue

        if max_raw > 0.0 and raw > 0.0:
            score = 1.0 + (raw / max_raw) ** 1.5
            if len(matched) == 1 and not (matched & title_tokens):
                score = min(score, 1.3)
            score = round(score, 4)
        else:
            score = 1.0

        for target_tid in ([tid] if tid else []) + covers:
            if target_tid:
                weights[target_tid] = max(weights.get(target_tid, 1.0), score)
        if partials and score > 1.0:
            partial_score = round(min(score, 1.4), 4)
            for target_tid in partials:
                weights[target_tid] = max(weights.get(target_tid, 1.0), partial_score)
    return weights
