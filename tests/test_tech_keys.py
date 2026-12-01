from pathlib import Path

import pytest

from services.interview import blueprints as bp
from services.interview.cheatsheet_generator import EXTENDED_TECH_ALIASES, TECH_REGISTRY
from services.interview.tech_keys import resolve_tech_key

BLUEPRINT_STEMS = sorted(p.stem for p in Path("services/interview/data/blueprints").glob("*.json"))
CANONICAL_NAMES = [meta["canonical"] for meta in TECH_REGISTRY.values()]
EXTENDED_KEYS = list(EXTENDED_TECH_ALIASES.keys())


def test_c_variants_resolve_to_distinct_keys():
    keys = [resolve_tech_key("C"), resolve_tech_key("C++"), resolve_tech_key("C#")]
    assert keys == ["c", "cpp", "csharp"]
    assert len(set(keys)) == 3


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Apache Kafka", "kafka"),
        ("System Design", "system_design"),
        ("Node.js", "nodejs"),
        ("Next.js", "nextjs"),
        (".NET", "dotnet"),
    ],
)
def test_known_display_names_resolve(raw: str, expected: str):
    assert resolve_tech_key(raw) == expected


@pytest.mark.parametrize("stem", BLUEPRINT_STEMS)
def test_blueprint_file_stems_are_fixed_points(stem: str):
    assert resolve_tech_key(stem) == stem


@pytest.mark.parametrize("name", CANONICAL_NAMES + EXTENDED_KEYS)
def test_resolve_is_idempotent_for_registry_and_extended(name: str):
    once = resolve_tech_key(name)
    assert once
    assert resolve_tech_key(once) == once


def test_unknown_name_gives_safe_slug_and_no_blueprint():
    slug = resolve_tech_key("Foo Bar!")
    assert slug == "foobar"
    assert bp.load_blueprint("Foo Bar!") is None
