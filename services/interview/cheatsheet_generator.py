"""
Technology Interview Cheat Sheet Generator for ResuMate Mock Interview.
Generates interactive, resume-tailored technical interview cheat sheets
with category filters, answers, code snippets, real-world use cases,
interview tips, and revision tracking.
"""

import hashlib
import html
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
from typing import Any, Optional

_log = logging.getLogger(__name__)

from services.interview.blueprints import (
    DEFAULT_LANG_BY_TECH,
    card_to_legacy_row,
    compute_topic_id,
    infer_tier_level_weight,
    load_blueprint,
    load_deck,
    DECKS_DIR,
    summarize_blueprint,
    validate_blueprint_and_deck,
)
from services.interview.cheatsheet_decks import (
    EXTRA_CURATED_DECKS,
    build_domain_deterministic_cards,
)
from services.interview.tech_registry import EXTENDED_TECH_ALIASES, TECH_REGISTRY

# ---------------------------------------------------------------------------
# High-Quality Curated Card Decks
# ---------------------------------------------------------------------------
CURATED_DECKS: dict[str, list[list[str]]] = {
    "fastapi": [
        [
            "Basics",
            "App and running",
            "FastAPI is a modern, high-performance Python framework for building APIs. It is built on Starlette for the web routing and middleware layer, and Pydantic for data validation. It leverages standard Python type hints for automatic request validation, serialization, and interactive OpenAPI documentation at /docs. I run it with Uvicorn, an ASGI server.",
            "from fastapi import FastAPI\napp = FastAPI(title=\"Shop API\")\n\n@app.get(\"/\")\ndef root():\n    return {\"msg\": \"hello\"}\n\n# run: uvicorn main:app --reload",
            "Any JSON/REST backend: microservices, ML model serving, mobile backends.",
            "Stack architecture: Uvicorn (ASGI server) -> Starlette (routing, middleware) -> Pydantic (data parsing). FastAPI adds dependency injection and OpenAPI on top.",
        ],
        [
            "Basics",
            "HTTP methods",
            "A path operation is a URL path plus an HTTP method plus the function that handles it. I use GET to read, POST to create, PUT to replace, PATCH to update part of a resource, and DELETE to remove it. In FastAPI each is declared via a decorator like @app.get or @app.post.",
            "@app.post(\"/items\", status_code=201)\ndef create(item: Item): ...\n\n@app.put(\"/items/{id}\")\ndef replace(id: int, item: Item): ...\n\n@app.delete(\"/items/{id}\", status_code=204)\ndef remove(id: int): ...",
            "CRUD endpoints for any REST resource.",
            "PUT is an idempotent full replacement; PATCH is partial (use model_dump(exclude_unset=True)).",
        ],
        [
            "Requests",
            "Path parameters",
            "Path parameters are variables embedded inside the URL path, like /users/{user_id}. Declaring type hints automatically parses and validates them, returning a 422 Unprocessable Entity if invalid. I use Path() to add constraints like gt=0.",
            "from fastapi import Path\n\n@app.get(\"/users/{user_id}\")\ndef get_user(user_id: int = Path(gt=0)):\n    return {\"id\": user_id}",
            "Identifying a specific resource, e.g. /users/42.",
            "Always declare static routes like /users/me before dynamic routes like /users/{user_id}, otherwise 'me' will be parsed as an id.",
        ],
        [
            "Requests",
            "Query parameters",
            "Query parameters follow the question mark in URLs, like ?limit=10. Any function argument not declared in the path or as a Pydantic model is treated as a query parameter. Defaults make them optional. Query() adds validation like min_length.",
            "from fastapi import Query\n\n@app.get(\"/search\")\ndef search(q: str = Query(min_length=2),\n           limit: int = 10,\n           tags: list[str] = Query([])):\n    return {\"q\": q, \"limit\": limit}",
            "Filtering, sorting, and pagination across collections.",
            "Path identifies a resource; Query filters or modulates it.",
        ],
        [
            "Requests",
            "Request body & Pydantic",
            "The request body is JSON sent by the client. I define its structure using a Pydantic model declared as a parameter. FastAPI parses the body, validates every field against type hints, and auto-documents the schema in /docs.",
            "from pydantic import BaseModel\n\nclass Item(BaseModel):\n    name: str\n    price: float\n    tax: float | None = None\n\n@app.post(\"/items\")\ndef create(item: Item):\n    return item",
            "Creating or updating resources with structured JSON payloads.",
            "Rule of thumb: name in path -> path param; Pydantic model -> body; primitive type -> query param.",
        ],
        [
            "Validation",
            "Pydantic V2 validation",
            "Pydantic validates input using type hints. In Pydantic v2, rules are configured via Field() and custom validators using @field_validator. Validation errors automatically return detailed 422 JSON errors pinpointing exact field locations.",
            "from pydantic import BaseModel, Field, field_validator\n\nclass User(BaseModel):\n    name: str = Field(min_length=3)\n    age: int = Field(ge=18, le=100)\n    email: str\n\n    @field_validator(\"email\")\n    @classmethod\n    def chk_email(cls, v):\n        if \"@\" not in v:\n            raise ValueError(\"invalid email\")\n        return v.lower()",
            "Enforcing business invariants before endpoint execution.",
            "Key v1 to v2 differences: @validator -> @field_validator, .dict() -> .model_dump(), and orm_mode -> from_attributes.",
        ],
        [
            "Validation",
            "Response model filtering",
            "response_model tells FastAPI the expected output schema. FastAPI filters the outgoing data, validates it, and generates the OpenAPI response schema. This prevents accidental leakage of internal fields like hashed passwords.",
            "class UserIn(BaseModel):\n    name: str\n    password: str\n\nclass UserOut(BaseModel):\n    name: str\n\n@app.post(\"/users\", response_model=UserOut)\ndef create(user: UserIn):\n    return user  # password stripped automatically",
            "Protecting sensitive database fields and guaranteeing API contracts.",
            "Separate In, Out, and DB schemas. Use response_model_exclude_unset to avoid emitting unassigned defaults.",
        ],
        [
            "Errors",
            "Status codes & HTTPException",
            "I set successful status codes with status_code on the path decorator. When business logic fails, I raise HTTPException with a numeric status code and a descriptive detail, terminating function execution cleanly.",
            "from fastapi import HTTPException\n\n@app.get(\"/items/{id}\")\ndef read(id: int):\n    if id not in db:\n        raise HTTPException(status_code=404, detail=\"Item not found\")\n    return db[id]",
            "404 for missing resources, 403 for forbidden actions, 409 for unique conflicts.",
            "Memorize common codes: 200 OK, 201 Created, 204 No Content, 400 Bad Request, 401 Unauthorized, 403 Forbidden, 404 Not Found, 409 Conflict, 422 Unprocessable Entity, 500 Internal Error.",
        ],
        [
            "Structure",
            "Dependency injection (Depends)",
            "Dependency injection allows FastAPI to resolve shared resources before invoking endpoint handlers. I use Depends() for database sessions, authentication, and query parsing. Using yield enables cleanup after the request completes.",
            "from fastapi import Depends\n\ndef get_db():\n    db = SessionLocal()\n    try:\n        yield db\n    finally:\n        db.close()\n\n@app.get(\"/users\")\ndef list_users(db=Depends(get_db)):\n    return db.query(User).all()",
            "Managing database transactions, scoped auth credentials, and shared configurations.",
            "Top interview concept: DI dramatically simplifies unit tests because app.dependency_overrides allows mocking database sessions effortlessly.",
        ],
        [
            "Structure",
            "APIRouter modularization",
            "APIRouter splits monolithic applications into modular sub-routers, each with distinct URL prefixes, tags, and dependencies. Routers are registered on the root app via app.include_router().",
            "# routers/users.py\nrouter = APIRouter(prefix=\"/users\", tags=[\"users\"])\n\n@router.get(\"/\")\ndef list_users(): ...\n\n# main.py\napp.include_router(router)",
            "Structuring scalable production codebases into domain services.",
            "Similar to Blueprints in Flask. Router-level dependencies=[Depends(auth)] protect entire resource groups with a single declaration.",
        ],
        [
            "Security",
            "OAuth2 and JWT tokens",
            "For authentication, I use OAuth2 with Bearer JWT tokens. The client posts credentials to /token, the server returns an HMAC-SHA256 signed JWT with an expiry timestamp, and client requests include it in the Authorization header.",
            "from fastapi.security import OAuth2PasswordBearer\nimport jwt\n\noauth2 = OAuth2PasswordBearer(tokenUrl=\"token\")\n\ndef get_current_user(token: str = Depends(oauth2)):\n    try:\n        payload = jwt.decode(token, SECRET, algorithms=[\"HS256\"])\n        return payload[\"sub\"]\n    except jwt.PyJWTError:\n        raise HTTPException(status_code=401, detail=\"Invalid credentials\")",
            "Securing microservices and single-page application backends.",
            "Always store passwords hashed with bcrypt or argon2. Never store sensitive roles or credentials inside raw unverified JWT payloads.",
        ],
        [
            "Async",
            "async def vs def concurrency",
            "async def endpoints execute directly on the asyncio event loop and require await for non-blocking I/O. Standard def endpoints run inside a separate AnyIO worker threadpool, preventing blocking third-party calls from stalling the main event loop.",
            "@app.get(\"/async\")\nasync def async_fetch():\n    async with httpx.AsyncClient() as client:\n        resp = await client.get(\"https://api.example.com\")\n        return resp.json()\n\n@app.get(\"/sync\")\ndef sync_worker():\n    return time.sleep(1) # runs safely in threadpool",
            "Choosing between async non-blocking drivers vs legacy synchronous libraries.",
            "Classic interview trap: Never call blocking I/O (like requests.get or time.sleep) directly inside an async def function, as it freezes the entire event loop.",
        ],
        [
            "Async",
            "BackgroundTasks",
            "BackgroundTasks allows deferring secondary operations until after the HTTP response has been sent to the client. This keeps response latency low for tasks like sending confirmation emails or audit logs.",
            "from fastapi import BackgroundTasks\n\ndef send_welcome(email: str):\n    # email delivery logic\n    pass\n\n@app.post(\"/register\")\ndef register(email: str, bg: BackgroundTasks):\n    bg.add_task(send_welcome, email)\n    return {\"status\": \"registered\"}",
            "Sending emails, updating search indexes, or logging audit trails.",
            "BackgroundTasks runs in-process. For critical, retry-sensitive, or long-running jobs, use dedicated distributed queues like Celery, BullMQ, or Kafka.",
        ],
        [
            "Test and deploy",
            "Testing with TestClient & pytest",
            "FastAPI applications are tested using Starlette's TestClient powered by HTTPX. TestClient executes in-process without binding a network port, allowing sub-second test execution. Dependencies are swapped via app.dependency_overrides.",
            "from fastapi.testclient import TestClient\nfrom main import app, get_db\n\nclient = TestClient(app)\n\ndef test_read_main():\n    response = client.get(\"/\")\n    assert response.status_code == 200\n    assert response.json() == {\"msg\": \"hello\"}",
            "Unit testing, integration testing, and CI/CD pipelines.",
            "For testing async endpoints or WebSockets with pytest-asyncio, use httpx.AsyncClient with ASGITransport.",
        ],
        [
            "Q&A",
            "Why is FastAPI so fast?",
            "FastAPI runs on ASGI with Starlette and Uvicorn, which process asynchronous I/O concurrently on Python's event loop. In addition, Pydantic v2 executes all schema parsing and validation in compiled Rust, achieving high throughput with minimal overhead.",
            "",
            "Explaining framework performance trade-offs to senior interviewers.",
            "Performance gains are fully realized when underlying database drivers and HTTP clients are truly non-blocking (e.g. asyncpg, httpx).",
        ],
        [
            "Q&A",
            "FastAPI vs Flask vs Django?",
            "Flask is a minimal, synchronous microframework where developers must add validation and API documentation manually. Django is a batteries-included full-stack framework with an integrated ORM and admin interface. FastAPI is purpose-built for APIs: it is async-native, validates inputs via type hints, and automatically generates interactive OpenAPI documentation.",
            "",
            "System architectural reviews and technology selection discussions.",
            "Highlight when to choose each: FastAPI for APIs and microservices, Django for monolithic apps needing admin panels and auth out of the box, Flask for simple scripts.",
        ],
        [
            "Q&A",
            "How do you handle database sessions per request?",
            "I implement a dependency generator with yield that instantiates a scoped session, yields it to the route handler, and closes it inside a finally block. This ensures that every HTTP request has an isolated session that closes even if an unhandled exception occurs.",
            "",
            "Data access patterns and resource lifecycle management.",
            "In modern async FastAPI, use AsyncSession with SQLAlchemy 2.0 and asyncpg for optimal concurrency.",
        ],
    ],
}
CURATED_DECKS.update(EXTRA_CURATED_DECKS)

# ---------------------------------------------------------------------------
# Technology Extraction from Resume
# ---------------------------------------------------------------------------
_SKILL_STOPWORDS = {
    "and", "or", "with", "using", "etc", "tools", "languages", "frameworks",
    "databases", "cloud", "platforms", "libraries", "technologies", "skills",
    "technical skills", "core competencies", "software", "engineering", "other",
}


def _clean_skill_token(raw: str) -> str:
    """Normalizes a raw skill token extracted from a resume skills line."""
    tok = re.sub(r"\([^)]*\)", "", raw)
    tok = re.sub(r"\([^)]*$", "", tok)
    tok = tok.replace("\\\\", " ").strip(" .,:;-•*|/\\()\t\r\n")
    if not tok or len(tok) > 35 or len(tok) < 2:
        return ""
    if tok.lower() in _SKILL_STOPWORDS:
        return ""
    # Skip sentences or prose fragments (> 4 words)
    if len(tok.split()) > 4:
        return ""
    return tok


def extract_technologies_from_resume(resume_text: str, report: Optional[dict[str, Any]] = None) -> list[str]:
    """
    Extracts all recognized and listed technologies from the candidate's resume text and report.
    Combines canonical registry matching, extended tech aliases, and dynamic skills-line parsing
    so users can select any technology from their resume.
    """
    detected: list[str] = []
    seen_lower = set()

    def _add(name: str) -> None:
        key = re.sub(r"[^a-zA-Z0-9\+\#\.]+", "", name.lower())
        if key and key not in seen_lower:
            seen_lower.add(key)
            detected.append(name)

    full_corpus = (resume_text or "").lower()
    if report and isinstance(report, dict):
        # Only scan positive skill/summary fields — never keyword_gaps (missing skills)
        positive_parts = []
        for field_key in ("skills", "matched_skills", "extracted_skills", "technologies", "summary"):
            val = report.get(field_key)
            if val:
                positive_parts.append(json.dumps(val))
        if positive_parts:
            full_corpus += " " + " ".join(positive_parts).lower()

    # 1. Match against canonical registry
    for tech_id, meta in TECH_REGISTRY.items():
        canonical = meta["canonical"]
        aliases = meta.get("aliases", [canonical.lower()])
        for alias in aliases:
            pattern = r"(?:\b|_)" + re.escape(alias) + r"(?:\b|_)"
            if re.search(pattern, full_corpus):
                _add(canonical)
                break

    # 2. Match against extended tech aliases
    for canonical, aliases in EXTENDED_TECH_ALIASES.items():
        for alias in aliases:
            pattern = r"(?:^|[\s,;|/(])" + re.escape(alias) + r"(?:$|[\s,;|/)])"
            if re.search(pattern, full_corpus):
                _add(canonical)
                break

    # 3. Dynamically parse explicit skills lines in resume_text (e.g. "Skills: Python, Airflow, Snowflake")
    if resume_text:
        clean_res = re.sub(r"\\textbf\{([^}]*)\}", r"\1", resume_text)
        clean_res = re.sub(r"\\[a-zA-Z]+\*?\{?", " ", clean_res).replace("}", " ")
        for line in clean_res.splitlines():
            stripped = line.strip()
            lower = stripped.lower()
            if any(k in lower for k in ["skills:", "technologies:", "tools:", "frameworks:", "languages:", "databases:", "platforms:", "stack:", "competencies:"]):
                after_colon = stripped.split(":", 1)[1] if ":" in stripped else stripped
                for part in re.split(r"[,|•;/]+", after_colon):
                    tok = _clean_skill_token(part)
                    if tok:
                        _add(tok)

    # 4. Also inspect structured skill lists in report if available
    if report and isinstance(report, dict):
        for field_key in ("skills", "matched_skills", "extracted_skills", "technologies"):
            vals = report.get(field_key)
            if isinstance(vals, list):
                for item in vals:
                    tok = _clean_skill_token(str(item))
                    if tok:
                        _add(tok)

    # If no resume skills detected, fallback to popular full-stack stack
    if not detected:
        return ["FastAPI", "Python", "PostgreSQL", "Docker", "React"]

    return detected

# ---------------------------------------------------------------------------
# Dynamic AI Generator for All Technologies
# ---------------------------------------------------------------------------
def get_ai_providers(timeout: int = 25) -> list[tuple[Any, list[str], str]]:
    """Delegates to centralized AI provider factory."""
    from services.ai.provider import get_ai_providers as _shared_get_ai_providers

    return _shared_get_ai_providers(timeout=timeout)


def _invoke_json_llm(
    providers: list[tuple[Any, list[str], str]],
    prompt: str,
    max_tokens: int = 4000,
) -> Optional[dict[str, Any]]:
    """Delegates to centralized JSON LLM invocation helper."""
    from services.ai.provider import invoke_json_llm

    return invoke_json_llm(providers, prompt, max_tokens=max_tokens)


def _discover_interview_topics_via_ai(
    tech_name: str,
    role_name: str,
    providers: Optional[list[tuple[Any, list[str], str]]] = None,
) -> list[dict[str, str]]:
    """
    Stage 1 Prompt: Identifies the exact high-signal interview topics and tricky
    real-world questions specifically tested for `tech_name` in `role_name` interviews.
    """
    if providers is None:
        providers = get_ai_providers(timeout=8)
    if not providers:
        return []
    discovery_prompt = f"""You are a Bar-Raiser Principal Engineer designing an exhaustive technical interview rubric for "{tech_name}" (Target Role: "{role_name}").

Identify the 20 to 24 MOST IMPORTANT, frequently tested interview topics and real-world interview questions specifically for "{tech_name}".
Do NOT list generic filler topics—every topic must reflect what senior interviewers actually grill candidates on for "{tech_name}" specifically (its unique internals, execution engine, data/state model, concurrency/locking, performance tuning, common production failure modes, security pitfalls, trade-offs vs alternatives, and gotcha Q&As).

Ensure balanced coverage across:
- Basics & Core Primitives (2-3 topics)
- Architecture & Deep Internals specific to {tech_name} (4 topics)
- Concurrency, State & Consistency (2-3 topics)
- Performance Tuning, Profiling & Scaling (3 topics)
- Reliability, Debugging & Production Operations (3 topics)
- Security & Hardening (2 topics)
- System Design & When to Choose {tech_name} vs Alternatives (2 topics)
- High-Bar Interview Q&A & Traps (6-7 specific interview questions starting with "Q: ")

Return valid JSON only:
{{
  "topics": [
    {{
      "category": "Basics | Architecture | Concurrency | Performance | Reliability | Security | System Design | Q&A",
      "topic": "Specific {tech_name} topic title (or 'Q: <Exact Interview Question>' for Q&A)",
      "focus": "1-sentence note on the exact internal mechanism, trade-off, or trap interviewers test."
    }}
  ]
}}
No emojis."""

    data = _invoke_json_llm(providers, discovery_prompt, max_tokens=2000)
    if not data:
        return []
    raw_topics = data.get("topics", [])
    if not isinstance(raw_topics, list):
        return []
    cleaned: list[dict[str, str]] = []
    for item in raw_topics:
        if isinstance(item, dict) and str(item.get("topic", "")).strip():
            cleaned.append({
                "category": str(item.get("category", "Basics")).strip(),
                "topic": str(item.get("topic", "")).strip(),
                "focus": str(item.get("focus", "")).strip(),
            })
    return cleaned


def _strip_code_fences(raw_code: str) -> str:
    text = (raw_code or "").strip()
    m = re.match(r"^```[a-zA-Z0-9_+-]*\n([\s\S]*?)\n?```$", text)
    return m.group(1).strip() if m else text


def _infer_code_lang(norm_key: str, code_body: str) -> str:
    tech_key = (norm_key or "").strip().lower()
    body = (code_body or "").strip()
    if not body:
        return DEFAULT_LANG_BY_TECH.get(tech_key, "text")
    mapped = DEFAULT_LANG_BY_TECH.get(tech_key)
    if mapped and mapped != "python":
        return mapped
    lower = body.lower()
    if any(k in lower for k in ("select ", "create table", "create index", "insert into", "alter table")):
        return "sql"
    if any(line.lstrip().startswith(("def ", "async def ", "from ", "import ", "class ", "@")) for line in body.splitlines()):
        candidate_lang = "python"
    elif mapped == "python":
        candidate_lang = "python"
    elif any(k in body for k in ("const ", "let ", "export ", "function ", "=>")):
        return "typescript" if ": " in body or "interface " in body else "javascript"
    else:
        return mapped or "text"

    if candidate_lang == "python" and not body.startswith("#"):
        try:
            import ast

            ast.parse(body)
            return "python"
        except SyntaxError:
            return "text"
    return candidate_lang


def _generate_custom_cards_via_ai(
    tech_name: str,
    target_role: str = "",
    resume_context: str = "",
    usage_info: Optional[dict[str, Any]] = None,
) -> list[list[str]]:
    """
    Two-stage multi-provider LLM pipeline:
    1) Discovers the exact high-signal interview topics for `tech_name`.
    2) Generates 16 to 28 neutral, globally cacheable cards covering discovered topics + Q&A.
    Resume personalization happens strictly per-user downstream in tailor_cheatsheet_for_resume().
    """
    # Card-generation batches need a 30s timeout so larger JSON payloads don't time out.
    raw_providers = get_ai_providers(timeout=30)
    providers = [(cli, models[:1], name) for cli, models, name in raw_providers if models]
    if not providers:
        return []

    role_name = target_role.strip() or "Software Engineer"
    tech_clean = tech_name.strip()

    # Stage 1: Topic Discovery using the already-resolved providers (1 LLM call).
    discovered_topics = _discover_interview_topics_via_ai(tech_clean, role_name, providers=providers)

    if discovered_topics:
        seen_disc: set[str] = set()
        unique_topics = []
        for t in discovered_topics:
            key = str(t.get("topic") or "").strip().lower()
            if key and key not in seen_disc:
                seen_disc.add(key)
                unique_topics.append(t)
        discovered_topics = unique_topics
        mid = (len(discovered_topics) + 1) // 2
        part_a = "\n".join(
            f"- [{t['category']}] {t['topic']}: {t['focus']}" for t in discovered_topics[:mid]
        )
        part_b = "\n".join(
            f"- [{t['category']}] {t['topic']}: {t['focus']}" for t in discovered_topics[mid:]
        )
        batches: list[tuple[str, str]] = [
            ("Discovered Topics Part 1", f"Cover EVERY topic below cleanly (1 card per topic):\n{part_a}"),
        ]
        if part_b:
            batches.append(("Discovered Topics Part 2", f"Cover EVERY topic below cleanly (1 card per topic):\n{part_b}"))
    else:
        # Fallback to balanced category batches covering all 8 interview categories (including System Design).
        batches = [
            ("Basics & Architecture", "Basics (3 cards) and Architecture (3 cards): core runtime model, internals, and design philosophy."),
            ("Concurrency, Performance & System Design", f"Concurrency (3 cards), Performance (3 cards), and System Design (2 cards): async/locking, latency profiling, scaling, and choosing {tech_clean} vs alternatives."),
            ("Reliability, Security & Q&A", "Reliability (2 cards), Security (2 cards), and Q&A (4 cards prefixed with 'Q: ' and answered with 'A: ')."),
        ]

    neutral_framing = (
        f"Context: Target role is '{role_name}'. Frame 'work_experience' as a realistic, neutral production use case "
        f"(never invent personal past jobs, employer names, or fabricated percentage improvements)."
    )

    def _run_batch(batch_name: str, batch_spec: str) -> list[list[str]]:
        batch_prompt = f"""You are a Principal Staff Engineer and Senior Technical Interviewer.
Generate cards for "{tech_clean}" (Target Role: "{role_name}").
{batch_spec}
{neutral_framing}

Return valid JSON only:
{{
  "cards": [
    {{
      "category": "Basics|Architecture|Concurrency|Performance|Reliability|Security|System Design|Q&A",
      "title": "Concise topic title (or 'Q: <Question>' for Q&A)",
      "definition": "Clear 3-4 sentence spoken-length explanation (or 'A: <Model answer>' for Q&A).",
      "code": "Valid, runnable snippet, CLI command, or config (no '...' placeholders).",
      "work_experience": "Neutral typical production use case (never invent personal metrics).",
      "interview_tip": "What interviewers look for, follow-ups, and pitfalls to avoid."
    }}
  ]
}}
No emojis. Escape newlines as \\n."""
        data = _invoke_json_llm(providers, batch_prompt, max_tokens=2800)
        out: list[list[str]] = []
        if data and isinstance(data, dict):
            for item in data.get("cards", []):
                if not isinstance(item, dict):
                    continue
                c_cat = str(item.get("category", "Basics")).strip()
                c_title = str(item.get("title", "")).strip()
                c_def = str(item.get("definition", "")).strip()
                c_code = _strip_code_fences(str(item.get("code", "")))
                c_work = str(item.get("work_experience", "")).strip()
                c_tip = str(item.get("interview_tip", "")).strip()
                if c_title and (c_def or c_work):
                    out.append([c_cat, c_title, c_def, c_code, c_work, c_tip])
        return out

    parsed_cards: list[list[str]] = []
    with ThreadPoolExecutor(max_workers=len(batches)) as pool:
        futures = [pool.submit(_run_batch, b_name, b_spec) for b_name, b_spec in batches]
        for fut in as_completed(futures):
            try:
                parsed_cards.extend(fut.result())
            except Exception:
                _log.warning("AI batch generation failed for %s", tech_name, exc_info=True)

    if len(parsed_cards) >= 4:
        return parsed_cards

    return []


def _detect_technology_domain(tech_name: str) -> str:
    """Classifies a technology into its engineering domain."""
    norm = re.sub(r"[^a-zA-Z0-9]+", "", tech_name.lower().strip())
    meta = TECH_REGISTRY.get(norm, {})
    cat = meta.get("category", "").lower()

    if "database" in cat or any(db in norm for db in ["postgres", "sql", "mongo", "redis", "mysql", "cassandra", "dynamo", "sqlite", "db"]):
        return "database"
    if "streaming" in cat or any(st in norm for st in ["kafka", "rabbit", "queue", "sqs", "event", "stream", "pulsar"]):
        return "streaming"
    if "frontend" in cat or any(fe in norm for fe in ["react", "vue", "angular", "svelte", "next", "tailwind", "css"]):
        return "frontend"
    if "container" in cat or any(co in norm for co in ["docker", "kubernetes", "k8s", "helm", "terraform", "ansible", "ci", "cd"]):
        return "devops"
    if "cloud" in cat or any(cl in norm for cl in ["aws", "gcp", "azure", "cloud"]):
        return "cloud"
    if "framework" in cat or any(fw in norm for fw in ["fastapi", "django", "flask", "express", "nest", "spring", "rails"]):
        return "framework"
    if "runtime" in cat or any(rt in norm for rt in ["node", "deno", "bun"]):
        return "runtime"
    if "language" in cat or any(pl in norm for pl in ["python", "typescript", "javascript", "golang", "go", "rust", "java", "cplusplus", "cpp"]):
        return "language"
    return "general"


def _generate_deterministic_cards(tech_name: str, target_role: str = "") -> list[list[str]]:
    """
    Deterministic domain-aware offline fallback generator for any technology.
    Produces 12-14 rich, structured cards covering all critical interview pillars
    and important Q&A with realistic syntax.
    """
    domain = _detect_technology_domain(tech_name)
    return build_domain_deterministic_cards(tech_name, target_role, domain)


# ---------------------------------------------------------------------------
# Tailoring Cards with Resume Context & Project Bullet Points
# ---------------------------------------------------------------------------
def extract_project_talking_points_for_tech(resume_context: str, tech_name: str) -> list[dict[str, str]]:
    """
    Extracts candidate projects, work experiences, metrics, and bullet points from
    the resume that utilize or relate to the given technology.
    Completely dynamic - zero hardcoded company or project names.
    """
    if not resume_context or not tech_name:
        return []

    tech_lower = tech_name.lower().strip()
    norm_key = re.sub(r"[^a-zA-Z0-9]+", "", tech_lower)
    aliases = [tech_lower]
    for k, meta in TECH_REGISTRY.items():
        if norm_key == k or norm_key in [re.sub(r"[^a-zA-Z0-9]+", "", a) for a in meta.get("aliases", [])]:
            aliases.extend([a.lower() for a in meta.get("aliases", [])])
            break

    # Clean LaTeX / Markdown formatting
    clean_text = resume_context
    clean_text = re.sub(r"\\resumeSubheading\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}", r"\n### \1 - \3\n", clean_text)
    clean_text = re.sub(r"\\resumeProjectHeading\{([^}]+)\}\{([^}]+)\}", r"\n### \1\n", clean_text)
    clean_text = re.sub(r"\\[a-zA-Z]+\*?\{?", " ", clean_text)
    clean_text = clean_text.replace("}", " ").replace(r"\\", "\n")

    lines = [ln.strip() for ln in clean_text.splitlines() if ln.strip()]
    matches = []
    current_context = ""

    in_skills_section = False
    for line in lines:
        lower = line.lower()
        if "technical skills" in lower or ("skills" in lower and len(line) < 35 and ":" in line):
            in_skills_section = True
            continue
        if any(sec in lower for sec in ["experience", "employment", "work history", "projects", "key initiatives"]) and len(line) < 40:
            in_skills_section = False
            continue

        if in_skills_section:
            continue

        # Detect dynamic project or company headings
        if (
            line.startswith(("#", "**", "Project:", "Role:", "Company:"))
            or (" | " in line and len(line) < 80)
            or (" – " in line and len(line) < 80 and not line.startswith("-"))
            or (" - " in line and len(line) < 80 and not line.startswith("-"))
        ):
            cleaned_heading = re.sub(r"[\#\*\_\:]", "", line).strip()
            cleaned_heading = re.split(r"\||–|-|,", cleaned_heading)[0].strip()
            if len(cleaned_heading) >= 3 and len(cleaned_heading) <= 45 and not any(h in cleaned_heading.lower() for h in ["skills", "education", "summary", "languages", "tools"]):
                current_context = cleaned_heading

        # Check for tech mention
        if any(re.search(r"(?:\b|_)" + re.escape(alias) + r"(?:\b|_)", lower) for alias in set(aliases)):
            clean_line = re.sub(r"[\#\*\-\t\r]", "", line).strip()
            words = clean_line.split()
            if len(words) >= 5 and not any(h in lower for h in ["languages:", "frameworks:", "tools:", "platforms:", "libraries:"]):
                ctx = current_context or "Production Architecture"
                matches.append({"context": ctx, "point": clean_line})

    seen = set()
    deduped = []
    for m in matches:
        if m["point"] not in seen:
            seen.add(m["point"])
            deduped.append(m)

    return deduped


def check_tech_used_in_resume(resume_context: str, tech_name: str) -> dict[str, Any]:
    """
    Parses the candidate's resume to determine whether `tech_name` was used in their
    experience/projects, listed in skills only, or not present on the resume.
    """
    if not resume_context or not tech_name:
        return {
            "used_in_resume": False,
            "in_experience": False,
            "in_skills_only": False,
            "project_points": [],
            "resume_match_status": "not_found",
        }

    project_points = extract_project_talking_points_for_tech(resume_context, tech_name)
    if project_points:
        return {
            "used_in_resume": True,
            "in_experience": True,
            "in_skills_only": False,
            "project_points": project_points,
            "resume_match_status": "experience",
        }

    tech_lower = tech_name.lower().strip()
    norm_key = re.sub(r"[^a-zA-Z0-9]+", "", tech_lower)
    aliases = [tech_lower]
    for k, meta in TECH_REGISTRY.items():
        if norm_key == k or norm_key in [re.sub(r"[^a-zA-Z0-9]+", "", a) for a in meta.get("aliases", [])]:
            aliases.extend([a.lower() for a in meta.get("aliases", [])])
            break
    for canonical, ext_aliases in EXTENDED_TECH_ALIASES.items():
        if norm_key == re.sub(r"[^a-zA-Z0-9]+", "", canonical.lower()) or tech_lower in ext_aliases:
            aliases.extend(ext_aliases)
            break

    corpus = resume_context.lower()
    in_resume_text = any(
        re.search(r"(?:^|[\s,;|/(\b_])" + re.escape(alias) + r"(?:$|[\s,;|/)\b_])", corpus)
        for alias in set(aliases)
    )
    if in_resume_text:
        return {
            "used_in_resume": True,
            "in_experience": False,
            "in_skills_only": True,
            "project_points": [],
            "resume_match_status": "skills_only",
        }

    return {
        "used_in_resume": False,
        "in_experience": False,
        "in_skills_only": False,
        "project_points": [],
        "resume_match_status": "not_found",
    }


_STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "using",
    "used", "use", "built", "build", "over", "when", "what", "how", "why",
    "can", "are", "was", "were", "have", "has", "had", "not", "but", "all",
    "code", "data", "api", "apis", "service", "services", "system", "systems",
    "server", "web", "app", "application", "applications", "model", "production",
    "team", "work", "scaling", "answer", "engineering",
}


def compute_card_id(category: str, title: str) -> str:
    """Stable short identifier for a card based on its category and title."""
    raw = f"{(category or '').strip().lower()}::{(title or '').strip().lower()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def compute_resume_hash(resume_text: str) -> str:
    """Short content hash of resume text for cache invalidation."""
    return hashlib.sha256((resume_text or "").strip().encode("utf-8")).hexdigest()[:12]


def _score_bullet_relevance(bullet: str, title: str, definition: str, tech_name: str = "") -> int:
    """Scores keyword overlap between a resume bullet and a cheat sheet card."""
    card_tokens = set(re.findall(r"[a-z0-9\+\#\.]{3,}", f"{title} {definition}".lower())) - _STOP_WORDS
    bullet_tokens = set(re.findall(r"[a-z0-9\+\#\.]{3,}", (bullet or "").lower())) - _STOP_WORDS
    if tech_name:
        tech_tok = tech_name.strip().lower()
        card_tokens.discard(tech_tok)
    return len(card_tokens & bullet_tokens)


def extract_gap_technologies_from_report(
    report: Optional[dict[str, Any]],
    detected_techs: Optional[list[str]] = None,
) -> list[str]:
    """Extracts missing/gap technologies from resume report keyword_gaps."""
    if not report or not isinstance(report, dict):
        return []
    detected_keys = {re.sub(r"[^a-zA-Z0-9\+\#\.]+", "", t.lower()) for t in (detected_techs or [])}
    gaps_raw = report.get("keyword_gaps") or []
    gap_techs: list[str] = []
    seen_keys: set[str] = set()
    for item in gaps_raw:
        kw = item.get("keyword") if isinstance(item, dict) else str(item)
        tok = _clean_skill_token(str(kw or ""))
        if not tok:
            continue
        key = re.sub(r"[^a-zA-Z0-9\+\#\.]+", "", tok.lower())
        if key and key not in detected_keys and key not in seen_keys:
            seen_keys.add(key)
            gap_techs.append(tok)
    return gap_techs


def tailor_cheatsheet_for_resume(
    cards: list[list[str]],
    resume_context: str = "",
    target_role: str = "",
    tech_name: str = "",
    usage_info: Optional[dict[str, Any]] = None,
) -> list[list[str]]:
    """
    Enriches cheat sheet cards with personalized candidate talking points
    only when a resume bullet actually matches the card's topic.
    """
    if not resume_context and not target_role:
        return cards

    if usage_info is None:
        usage_info = check_tech_used_in_resume(resume_context, tech_name) if resume_context else {
            "used_in_resume": False,
            "in_experience": False,
            "in_skills_only": False,
            "project_points": [],
            "resume_match_status": "not_found",
        }

    project_points = usage_info.get("project_points", [])
    used_in_resume = bool(usage_info.get("used_in_resume"))
    in_skills_only = bool(usage_info.get("in_skills_only"))
    role_mention = target_role or "Software Engineer"
    first_qa_idx = next((i for i, c in enumerate(cards) if c and c[0] == "Q&A"), -1)
    tailored_cards = []

    for idx, card in enumerate(cards):
        c_cat, c_title, c_say, c_code, c_use, c_tip = card

        if project_points:
            best_pt = None
            best_score = 0
            for pt in project_points:
                score = _score_bullet_relevance(pt.get("point", ""), c_title, c_say, tech_name)
                if score > best_score:
                    best_score = score
                    best_pt = pt

            if best_pt and best_score >= 1:
                ctx_name = best_pt["context"]
                pt_text = best_pt["point"]
                c_use = f"In {ctx_name}: {pt_text}"
                if idx == 0:
                    c_tip = f"Resume anchor ({ctx_name}): Mention your experience: '{pt_text}'. Lead with this concrete project outcome when answering! " + c_tip
                elif c_cat == "Q&A":
                    c_tip = f"Project talking point ({ctx_name}): Connect this question to: '{pt_text}'. " + c_tip
            elif idx == 0:
                lead_pt = project_points[0]
                ctx_name = lead_pt["context"]
                pt_text = lead_pt["point"]
                c_use = f"In {ctx_name}: {pt_text}"
                c_tip = f"Resume anchor ({ctx_name}): Lead with your concrete project work: '{pt_text}'. " + c_tip
            elif idx == first_qa_idx:
                lead_pt = project_points[0]
                ctx_name = lead_pt["context"]
                pt_text = lead_pt["point"]
                c_tip = f"Project talking point ({ctx_name}): Connect this question to: '{pt_text}'. " + c_tip
        elif in_skills_only:
            if idx == 0:
                c_use = f"Listed in your {role_mention} resume skills: Prepare one concrete project example showing how you applied {tech_name or c_title} in practice."
                c_tip = f"Resume check: {tech_name or 'This tech'} appears in your skills section without a detailed experience bullet—prepare one crisp 30-second production story. " + c_tip
            elif idx == first_qa_idx:
                c_tip = f"Resume anchor: Connect this {tech_name or 'topic'} question to the closest project on your resume. " + c_tip
        elif resume_context and not used_in_resume:
            if idx == 0:
                c_use = f"Not listed on your selected resume yet — Recommended {role_mention} framing: Bridge from your existing stack and explain how you would apply {c_title}."
                c_tip = f"Honest interview framing: {tech_name or 'This technology'} is not on your selected resume. State your transferable foundation rather than claiming prior production ownership. " + c_tip
            elif idx == first_qa_idx:
                c_tip = f"Transferable angle: Relate {c_title} to analogous patterns you built in your resume projects. " + c_tip

        tailored_cards.append([c_cat, c_title, c_say, c_code, c_use, c_tip])

    return tailored_cards


# ---------------------------------------------------------------------------
# Main API: Get or Generate Cheatsheet
# ---------------------------------------------------------------------------
def _resolve_canonical_tech(tech_name: str) -> tuple[str, str]:
    from services.interview.tech_keys import resolve_tech_key

    norm_key = resolve_tech_key(tech_name)
    canonical_name = tech_name.strip()
    for k, meta in TECH_REGISTRY.items():
        if norm_key == resolve_tech_key(k) or norm_key in [resolve_tech_key(a) for a in meta.get("aliases", [])]:
            return norm_key, meta["canonical"]
    return norm_key, canonical_name


def _load_global_ai_cache(norm_key: str) -> tuple[Any, Any, str]:
    try:
        from db.repositories.cheatsheets import get_global_cheatsheet_deck

        cached = get_global_cheatsheet_deck(norm_key)
        if cached and cached.get("deck", {}).get("cards"):
            return cached.get("blueprint"), cached.get("deck"), "ai_generated"
    except Exception as exc:
        _log.warning("Global cheatsheet cache read skipped for %s: %s", norm_key, exc)
    return None, None, "template"


def _build_ai_blueprint_and_deck(
    norm_key: str,
    canonical_name: str,
    raw_cards: list[list[str]],
    *,
    save_global: bool = True,
) -> tuple[Any, Any]:
    areas_map: dict[str, Any] = {}
    deck_cards: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for idx, row in enumerate(raw_cards):
        c_cat, c_title, c_def, c_code, c_work, c_tip = (list(row) + [""] * 6)[:6]
        c_code_clean = _strip_code_fences(c_code)
        c_lang = _infer_code_lang(norm_key, c_code_clean)
        tid = compute_topic_id(norm_key, c_cat, c_title)
        if tid in seen_ids:
            continue
        seen_ids.add(tid)
        tier, level, weight = infer_tier_level_weight(c_cat, c_title, idx)
        area_id = re.sub(r"[^a-z0-9]+", "-", c_cat.lower()).strip("-") or "core"
        if area_id not in areas_map:
            areas_map[area_id] = {"id": area_id, "name": c_cat, "topics": []}
        areas_map[area_id]["topics"].append({
            "id": tid,
            "title": c_title,
            "tier": tier,
            "level": level,
            "weight": weight,
            "follow_ups": [],
        })
        deck_cards.append({
            "id": tid,
            "topic_id": tid,
            "category": c_cat,
            "title": c_title,
            "question": c_title if c_title.startswith("Q:") else f"Explain {c_title}",
            "answer_30s": c_def,
            "deep_dive": "",
            "code": {"lang": c_lang, "body": c_code_clean},
            "typical_use": c_work,
            "pitfalls": [c_tip] if c_tip else [],
            "follow_ups": [],
            "tier": tier,
            "level": level,
            "weight": weight,
            "reviewed_on": "",
            "status": "ai_unreviewed",
        })
    gen_bp = {"tech": norm_key, "version": "ai-v1", "areas": list(areas_map.values())}
    gen_dk = {"tech": norm_key, "version": "ai-v1", "cards": deck_cards}
    if validate_blueprint_and_deck(gen_bp, gen_dk):
        return None, None
    if save_global:
        try:
            from db.repositories.cheatsheets import save_global_cheatsheet_deck

            save_global_cheatsheet_deck(norm_key, canonical_name, gen_bp, gen_dk, status="ai_unreviewed")
        except Exception as exc:
            _log.warning("Global cheatsheet cache write skipped for %s: %s", norm_key, exc)
    return gen_bp, gen_dk


def _build_structured_cards(
    tailored_cards: list[list[str]],
    base_structured: list[dict[str, Any]],
    card_ids: list[str],
    blueprint: Any,
    source: str,
) -> list[dict[str, Any]]:
    topic_meta_by_id: dict[str, dict[str, Any]] = {}
    if blueprint:
        for area in blueprint.get("areas") or []:
            for topic in area.get("topics") or []:
                tid = str(topic.get("id") or "").strip()
                if tid:
                    topic_meta_by_id[tid] = topic

    structured_cards: list[dict[str, Any]] = []
    for i, c in enumerate(tailored_cards):
        base_c = dict(base_structured[i]) if i < len(base_structured) else {
            "id": card_ids[i],
            "topic_id": card_ids[i],
            "category": c[0],
            "title": c[1],
            "question": c[1] if str(c[1]).startswith("Q:") else f"Explain {c[1]}",
            "answer_30s": c[2],
            "deep_dive": "",
            "code": {"lang": "text", "body": c[3]},
            "pitfalls": [c[5]] if c[5] else [],
            "follow_ups": [],
            "reviewed_on": "",
            "status": "template" if source == "template" else "ai_unreviewed",
        }
        if source == "template":
            base_c.pop("tier", None)
        else:
            tid_key = str(base_c.get("topic_id") or base_c.get("id") or "").strip()
            t_meta = topic_meta_by_id.get(tid_key, {})
            if not base_c.get("tier") or not base_c.get("level") or base_c.get("weight") is None:
                inferred_tier, inferred_level, inferred_weight = infer_tier_level_weight(c[0], c[1], i)
                if not base_c.get("tier"):
                    base_c["tier"] = t_meta.get("tier") or inferred_tier
                if not base_c.get("level"):
                    base_c["level"] = t_meta.get("level") or inferred_level
                if base_c.get("weight") is None:
                    base_c["weight"] = t_meta.get("weight") if t_meta.get("weight") is not None else inferred_weight

        base_c.setdefault("partially_covers", [])
        use_val = c[4]
        if str(use_val).startswith(("In ", "Listed in", "Not listed")):
            base_c["your_story"] = use_val
        else:
            base_c["typical_use"] = use_val
        if c[5]:
            base_c["pitfalls"] = [c[5]]
        structured_cards.append(base_c)
    return structured_cards


@lru_cache(maxsize=1)
def _bundled_names() -> tuple[str, ...]:
    """The shipped decks are immutable for the lifetime of a deployment."""
    names = (deck["tech"] for path in DECKS_DIR.glob("*.json")
             if (deck := load_deck(path.stem)) and deck.get("cards"))
    return tuple(sorted(names, key=str.casefold))


def bundled_cheatsheet_names() -> list[str]:
    return list(_bundled_names())


def has_bundled_cheatsheet(tech_name: str) -> bool:
    key, _ = _resolve_canonical_tech(tech_name)
    return bool((load_deck(key) or {}).get("cards"))


def get_cheatsheet_for_technology(
    tech_name: str,
    resume_text: str = "",
    target_role: str = "",
    force_ai: bool = False,
    *,
    allow_ai: bool = True,
) -> dict[str, Any]:
    """
    Returns full cheat sheet payload for a technology.
    Dynamically generates via AI for any technology when AI providers are available.
    Falls back gracefully to curated decks or domain-aware deterministic cards
    when running offline or in test environments.
    """
    norm_key, canonical_name = _resolve_canonical_tech(tech_name)
    raw_cards: list[list[str]] = []
    blueprint = load_blueprint(norm_key)
    deck = load_deck(norm_key)
    is_curated = bool(deck and deck.get("cards")) or (norm_key in CURATED_DECKS)
    source = "curated" if is_curated else "template"

    if allow_ai and not is_curated and not force_ai:
        cached_bp, cached_dk, cached_src = _load_global_ai_cache(norm_key)
        if cached_dk:
            blueprint, deck, source = cached_bp, cached_dk, cached_src

    usage_info = check_tech_used_in_resume(resume_text, canonical_name) if resume_text else {
        "used_in_resume": False,
        "in_experience": False,
        "in_skills_only": False,
        "project_points": [],
        "resume_match_status": "not_found",
    }

    if allow_ai and (force_ai or (not is_curated and not (deck and deck.get("cards")))) and get_ai_providers():
        try:
            raw_cards = _generate_custom_cards_via_ai(canonical_name, target_role, "", usage_info=None)
        except Exception:
            _log.warning("AI cheatsheet generation failed for %s; falling back", canonical_name, exc_info=True)
            raw_cards = []
        if raw_cards and len(raw_cards) >= 4:
            gen_bp, gen_dk = _build_ai_blueprint_and_deck(
                norm_key,
                canonical_name,
                raw_cards,
                save_global=not is_curated,
            )
            if gen_dk:
                blueprint, deck, source = gen_bp, gen_dk, "ai_generated"
                raw_cards = [card_to_legacy_row(c) for c in deck["cards"]]
            else:
                raw_cards = []

    base_structured = [dict(c) for c in deck["cards"]] if deck and deck.get("cards") else []

    if not raw_cards or len(raw_cards) < 4:
        if base_structured:
            raw_cards = [card_to_legacy_row(c) for c in base_structured]
        elif norm_key in CURATED_DECKS:
            source = "curated"
            raw_cards = [list(c) for c in CURATED_DECKS[norm_key]]
        else:
            source = "template"
            raw_cards = _generate_deterministic_cards(canonical_name, target_role)

    tailored_cards = tailor_cheatsheet_for_resume(
        raw_cards,
        resume_text,
        target_role,
        canonical_name,
        usage_info=usage_info,
    )
    categories = ["All"] + list(dict.fromkeys(c[0] for c in tailored_cards if c[0]))
    card_ids = [
        base_structured[i]["id"] if i < len(base_structured) else compute_card_id(c[0], c[1])
        for i, c in enumerate(tailored_cards)
    ]
    structured_cards = _build_structured_cards(tailored_cards, base_structured, card_ids, blueprint, source)

    blueprint_summary = (
        summarize_blueprint(blueprint, deck)
        if blueprint and source != "template"
        else {
            "tech": norm_key,
            "version": "",
            "total_topics": len(structured_cards),
            "must_count": 0,
            "common_count": 0 if source == "template" else len(structured_cards),
            "advanced_count": 0,
            "areas": [],
            "status": "template" if source == "template" else "ai_unreviewed",
        }
    )

    return {
        "tech_name": canonical_name,
        "source": source,
        "cards": tailored_cards,
        "card_ids": card_ids,
        "structured_cards": structured_cards,
        "blueprint_summary": blueprint_summary,
        "categories": categories,
        "total_cards": len(tailored_cards),
        "target_role": target_role or "Software Engineer",
        "has_resume_tailoring": bool(resume_text or target_role),
        "used_in_resume": bool(usage_info.get("used_in_resume")),
        "resume_match_status": usage_info.get("resume_match_status", "not_found"),
        "resume_hash": compute_resume_hash(resume_text) if resume_text else "",
        "deck_version": 4,
    }

# ---------------------------------------------------------------------------
# Standalone HTML Exporter (Matches User Attachment Exactly)
# ---------------------------------------------------------------------------
def build_standalone_cheatsheet_html(
    tech_name: str,
    cards: list[list[str]],
    target_role: str = "",
) -> str:
    """
    Produces a self-contained, offline-compatible HTML interview cheat sheet
    identical to the user's provided example file with WCAG AAA accessibility.
    """
    cards_json = json.dumps(cards).replace("</", "<\\/")
    safe_tech = html.escape(tech_name or "", quote=True)
    role_sub = html.escape(f"Tailored for {target_role} interviews." if target_role else "", quote=True)

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{safe_tech} interview cheatsheet</title>
<style>
:root{{--bg:#f8fafc;--card:#ffffff;--ink:#0f172a;--mute:#334155;--line:#e2e8f0;--ac:#0f172a;--onac:#f8fafc;--acs:#f1f5f9;--cb:#0f172a;--cf:#f8fafc;--tip:#f1f5f9;--tl:#334155;box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}}
@media(prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#090d16;--card:#0f172a;--ink:#f8fafc;--mute:#cbd5e1;--line:#1e293b;--ac:#f8fafc;--onac:#090d16;--acs:#141d2e;--cb:#050811;--cf:#e2e8f0;--tip:#141d2e;--tl:#cbd5e1}}}}
:root[data-theme="dark"]{{--bg:#090d16;--card:#0f172a;--ink:#f8fafc;--mute:#cbd5e1;--line:#1e293b;--ac:#f8fafc;--onac:#090d16;--acs:#141d2e;--cb:#050811;--cf:#e2e8f0;--tip:#141d2e;--tl:#cbd5e1}}
*{{box-sizing:border-box}}html{{scroll-padding-top:env(safe-area-inset-top,0px)}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
body::before{{content:"";position:fixed;inset:0 0 auto;height:env(safe-area-inset-top,0px);background:var(--card);z-index:10}}
header{{position:sticky;top:env(safe-area-inset-top,0px);z-index:9;background:var(--card);border-bottom:1px solid var(--line);padding:14px 16px 10px}}
.w{{max-width:1100px;margin:0 auto}}
h1{{margin:0;font:700 1.5rem/1.2 Georgia,"Times New Roman",serif}}
.sub{{margin:2px 0 0;color:var(--mute);font-size:.9rem}}
.row{{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;align-items:center}}
input{{flex:1 1 220px;padding:9px 12px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink);font:inherit}}
button{{font:inherit;cursor:pointer;border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:8px;padding:7px 11px}}
button:hover{{border-color:var(--ac)}}:focus-visible{{outline:2px solid var(--ac);outline-offset:2px}}
.bar{{height:4px;background:var(--line);border-radius:2px;margin-top:10px}}.bar i{{display:block;height:100%;width:0;background:var(--ac);border-radius:2px;transition:width .3s}}
.chips{{display:flex;gap:6px;overflow-x:auto;padding:12px 0 2px}}
.ch{{border-radius:99px;white-space:nowrap;padding:5px 12px}}.ch.on{{background:var(--ac);border-color:var(--ac);color:var(--onac)}}
main{{padding:14px 16px 40px}}
#g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,420px),1fr));gap:12px;align-items:start}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:10px;min-width:0}}
.card.done{{border-left:4px solid var(--ac)}}
summary{{cursor:pointer;padding:12px 14px;display:flex;gap:10px;align-items:center;list-style:none}}
summary::-webkit-details-marker{{display:none}}
summary::after{{content:"+";margin-left:auto;color:var(--ac);font-size:1.3rem;line-height:1}}
details[open] summary::after{{content:"\\2013"}}
.tg{{font-size:.75rem;background:var(--acs);color:var(--ac);padding:2px 8px;border-radius:99px;white-space:nowrap}}
.bd{{padding:12px 14px 14px;display:flex;flex-direction:column;gap:10px;border-top:1px solid var(--line)}}
.sec{{background:var(--bg);border:1px solid var(--line);border-radius:8px;padding:10px 12px}}
.sec-lbl{{display:block;font-size:.72rem;font-weight:800;text-transform:uppercase;letter-spacing:.5px;margin-bottom:4px}}
.sec-def{{border-left:3.5px solid var(--mute)}}.lbl-def{{color:var(--mute)}}
.sec-project{{background:var(--acs);border:1px solid var(--line);border-left:4px solid var(--ac)}}.lbl-project{{color:var(--ac)}}
.cw{{position:relative;margin:0}}
pre{{margin:0;background:var(--cb);color:var(--cf);padding:36px 12px 12px;border-radius:8px;overflow-x:auto;font:12.5px/1.5 ui-monospace,Menlo,Consolas,monospace}}
.cp{{position:absolute;right:6px;top:6px;font-size:.75rem;padding:2px 8px}}
.tip{{background:var(--tip);border:1px solid var(--line);border-left:4px solid var(--tl);padding:10px 12px;border-radius:8px}}.lbl-tip{{color:var(--tl)}}
.dn{{margin-top:4px;font-size:.85rem}}.done .dn{{background:var(--acs);color:var(--ac)}}
#E{{text-align:center;color:var(--mute)}}
@media(prefers-reduced-motion:reduce){{*{{transition:none!important}}}}
</style></head><body>
<header><div class="w">
<h1>{safe_tech} interview cheatsheet</h1>
<p class="sub" id="sub">{role_sub}</p>
<div class="row"><input id="S" type="search" placeholder="Search topics, e.g. architecture, scaling (press /)" aria-label="Search">
<button id="ea">Expand all</button><button id="ca">Collapse all</button><button id="rn">Random card</button><button id="th">Theme</button></div>
<div class="row" style="margin-top:8px"><span id="pt" class="sub"></span></div><div class="bar"><i id="pb"></i></div>
<div class="chips" id="chips"></div></div></header>
<main><div class="w"><div id="g"></div><p id="E" hidden>No match. Try another keyword or clear the filter.</p></div></main>
<script>
const D={cards_json};
const $=id=>document.getElementById(id),esc=s=>(s||'').replace(/[&<>\"']/g,m=>({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[m]));
const g=$('g');let cat='All',q='';
$('sub').textContent=D.length+' cards. ' + ($('sub').textContent || 'Tap a card to open it: interview answer, example, use case and tip.');
const useLabel=u=>(u||'').startsWith('In ')||u.startsWith('Listed in')||u.startsWith('Not listed')?'My Resume & Framing':'Typical Production Use';
g.innerHTML=D.map(r=>`<details class="card" data-c="${{esc(r[0])}}"><summary><span class="tg">${{esc(r[0])}}</span><b>${{esc(r[1])}}</b></summary><div class="bd">${{r[2]?`<div class="sec sec-def"><span class="sec-lbl lbl-def">Standard Definition</span>${{esc(r[2])}}</div>`:''}}${{r[4]?`<div class="sec sec-project"><span class="sec-lbl lbl-project">${{useLabel(r[4])}}</span>${{esc(r[4])}}</div>`:''}}${{r[3]?`<div class="cw"><span class="sec-lbl" style="color:var(--mute);margin:0 0 6px 2px;">Production Code &amp; Syntax Example</span><button class="cp">Copy</button><pre><code>${{esc(r[3])}}</code></pre></div>`:''}}${{r[5]?`<div class="tip"><span class="sec-lbl lbl-tip">Interview Pro Tip &amp; Gotchas</span>${{esc(r[5])}}</div>`:''}}<button class="dn">Mark as revised</button></div></details>`).join('');
const cards=()=>[...document.querySelectorAll('.card')],vis=()=>cards().filter(c=>!c.hidden);
const C=['All',...new Set(D.map(r=>r[0]))];
$('chips').innerHTML=C.map((c,i)=>`<button class="ch${{i?'':' on'}}">${{esc(c)}}</button>`).join('');
function f(){{let n=0;cards().forEach(c=>{{const ok=(cat=='All'||c.dataset.c==cat)&&c.textContent.toLowerCase().includes(q);c.hidden=!ok;n+=ok;if(ok&&q.length>1)c.open=true}});$('E').hidden=n>0}}
const p=()=>{{const d=document.querySelectorAll('.done').length;$('pt').textContent='Revised '+d+' of '+D.length;$('pb').style.width=d/D.length*100+'%'}};
$('S').oninput=e=>{{q=e.target.value.toLowerCase().trim();f()}};
$('chips').onclick=e=>{{const b=e.target.closest('.ch');if(!b)return;cat=b.textContent;document.querySelectorAll('.ch').forEach(x=>x.classList.toggle('on',x==b));f()}};
$('ea').onclick=()=>vis().forEach(c=>c.open=true);
$('ca').onclick=()=>cards().forEach(c=>c.open=false);
$('rn').onclick=()=>{{const v=vis();if(!v.length)return;const c=v[Math.random()*v.length|0];v.forEach(x=>x.open=false);c.open=true;c.scrollIntoView({{block:'center'}})}};
$('th').onclick=()=>{{const r=document.documentElement,d=r.dataset.theme?r.dataset.theme=='dark':matchMedia('(prefers-color-scheme:dark)').matches;r.dataset.theme=d?'light':'dark'}};
g.onclick=async e=>{{const t=e.target;
if(t.classList.contains('cp')){{try{{await navigator.clipboard.writeText(t.nextElementSibling.textContent);t.textContent='Copied'}}catch{{t.textContent='Select and copy'}}setTimeout(()=>t.textContent='Copy',1400)}}
if(t.classList.contains('dn')){{const c=t.closest('.card');c.classList.toggle('done');t.textContent=c.classList.contains('done')?'Revised':'Mark as revised';p()}}}};
onkeydown=e=>{{if(e.key=='/'&&document.activeElement!=$('S')){{e.preventDefault();$('S').focus()}}}};
p();
</script></body></html>"""
