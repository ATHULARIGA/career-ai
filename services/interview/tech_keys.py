"""
Canonical technology key resolver shared by blueprints, decks, cheatsheet generator, and API routes.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from services.interview.tech_registry import EXTENDED_TECH_ALIASES, TECH_REGISTRY

BLUEPRINTS_DIR = Path(__file__).resolve().parent / "data" / "blueprints"

SYMBOL_TECH_MAP: dict[str, str] = {
    "c": "c",
    "c++": "cpp",
    "cpp": "cpp",
    "c#": "csharp",
    "csharp": "csharp",
    ".net": "dotnet",
    "dotnet": "dotnet",
    "node.js": "nodejs",
    "nodejs": "nodejs",
    "next.js": "nextjs",
    "nextjs": "nextjs",
    "vue.js": "vuejs",
    "vuejs": "vuejs",
}

CORE_ALIASES: dict[str, str] = {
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

_alias_cache: Optional[dict[str, str]] = None


def _strip_key(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", raw.lower().strip())


def _canonical_to_key(canonical: str) -> str:
    low = canonical.lower().strip()
    if low in SYMBOL_TECH_MAP:
        return SYMBOL_TECH_MAP[low]
    stripped = _strip_key(low)
    if stripped in CORE_ALIASES:
        return CORE_ALIASES[stripped]
    return stripped


def _get_alias_map() -> dict[str, str]:
    global _alias_cache
    if _alias_cache is not None:
        return _alias_cache

    table: dict[str, str] = {}
    table.update(CORE_ALIASES)

    # Blueprint file stems are always fixed points
    if BLUEPRINTS_DIR.exists():
        for p in BLUEPRINTS_DIR.glob("*.json"):
            stem = p.stem.lower()
            table[stem] = stem
            table[_strip_key(stem)] = stem

    # Pull TECH_REGISTRY + EXTENDED_TECH_ALIASES from leaf tech_registry module
    for k, meta in TECH_REGISTRY.items():
        target = table.get(_strip_key(k)) or _canonical_to_key(meta.get("canonical", k))
        table[_strip_key(k)] = target
        canon_key = _strip_key(meta.get("canonical", ""))
        if canon_key:
            table[canon_key] = target
        for alias in meta.get("aliases", []):
            ak = _strip_key(alias)
            if ak and ak not in table:
                table[ak] = target

    for canonical, ext_aliases in EXTENDED_TECH_ALIASES.items():
        target = _canonical_to_key(canonical)
        canon_low = canonical.lower().strip()
        if canon_low not in SYMBOL_TECH_MAP:
            ck = _strip_key(canonical)
            if ck:
                table.setdefault(ck, target)
        for alias in ext_aliases:
            alow = alias.lower().strip()
            if alow in SYMBOL_TECH_MAP:
                continue
            ak = _strip_key(alias)
            if ak and ak not in table:
                table[ak] = target

    _alias_cache = table
    return table


def resolve_tech_key(tech_name: str) -> str:
    """Resolves a display name or alias (e.g. 'C++', 'Apache Kafka', 'System Design') to a canonical key."""
    raw = (tech_name or "").strip().lower()
    if not raw:
        return ""
    if raw in SYMBOL_TECH_MAP:
        return SYMBOL_TECH_MAP[raw]

    # Check exact blueprint stem before stripping underscores
    aliases = _get_alias_map()
    if raw in aliases:
        return aliases[raw]

    cleaned = _strip_key(raw)
    return aliases.get(cleaned, cleaned)
