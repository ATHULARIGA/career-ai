"""Trace each job requirement back to the posting and each match to the current résumé."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from functools import lru_cache

from .knowledge import WorkIndex, retrieve_guides

# Role profiles are used only when there is no job description. A role title is
# not, by itself, proof that the applicant performed any of these tasks.
PROFILES = (
    (
        "marketing",
        r"brand|market(?:ing|er)|growth",
        "Brand strategy|Campaign management|Media buying|Audience segmentation|Analytics|SEO",
    ),
    (
        "sales",
        r"sales|account executive|business development",
        "Prospecting|Negotiation|CRM|Sales pipeline|Revenue|Account management",
    ),
    (
        "recruiting",
        r"recruit|talent|human resources|hr",
        "Recruiting|Sourcing|Onboarding|Employee relations|HRIS|Interviewing",
    ),
    (
        "finance",
        r"financial|accountant|finance|bookkeep",
        "Financial reporting|Budgeting|Forecasting|Reconciliation|Excel|Accounting",
    ),
    (
        "support",
        r"customer success|support|customer service",
        "Customer service|Troubleshooting|Ticketing|Customer retention|Escalations",
    ),
    ("retail", r"retail|cashier", "Customer service|Inventory|Merchandising|Point of sale|Sales"),
    (
        "nursing",
        r"nurs(?:e|ing)|clinical",
        "Patient care|Clinical documentation|Medication administration|Care planning|Patient safety",
    ),
    (
        "education",
        r"teacher|instructor|educator",
        "Teaching|Curriculum development|Lesson planning|Assessment|Classroom management",
    ),
    (
        "design",
        r"design|ux|ui",
        "User research|Prototyping|Figma|Usability testing|Design systems|Accessibility",
    ),
    ("writing", r"writer|editor|copywrit", "Writing|Editing|Research|Content strategy|SEO"),
    (
        "product",
        r"product manager|product owner",
        "Product strategy|Roadmapping|User research|Prioritization|Analytics|Stakeholder management",
    ),
    (
        "projects",
        r"project manager|program manager|operations manager",
        "Project management|Scheduling|Budgeting|Risk management|Stakeholder management",
    ),
    (
        "analytics",
        r"data analyst|business analyst|business intelligence",
        "SQL|Excel|Data analysis|Data visualization|Dashboards|Statistics",
    ),
    (
        "data-science",
        r"data scien|machine learning|ml engineer|ai engineer",
        "Python|Machine learning|Statistics|SQL|Model evaluation|Deployment",
    ),
    (
        "data-engineering",
        r"data engineer|pipeline|etl",
        "SQL|Python|ETL|Data modeling|Data pipelines|Data quality",
    ),
    (
        "infrastructure",
        r"cloud|devops|site reliability|sre",
        "Linux|CI/CD|Monitoring|Infrastructure as code|Cloud|Containers",
    ),
    ("web", r"front[- ]?end|web developer", "JavaScript|HTML|CSS|Accessibility|Testing|Git"),
    ("software", r"back[- ]?end|api developer", "REST API|SQL|Testing|Deployment|Monitoring|Git"),
    (
        "qa",
        r"qa engineer|test engineer|quality assurance|software tester",
        "Testing|Debugging|Quality assurance|Documentation",
    ),
    (
        "software",
        r"software|developer|full[- ]?stack|programmer",
        "Programming|Testing|Git|Debugging|System design",
    ),
)


def role_profile(role):
    return next(
        ((key, skills) for key, pattern, skills in PROFILES if re.search(r"\b(?:" + pattern + ")", role, re.I)),
        ("", ""),
    )


def review_guides(job, role, level):
    key, _ = role_profile(role)
    return retrieve_guides(key, role + " " + job, level)


TERMS = """Python|Perl|Drupal|Eclipse|SQL|SQLAlchemy|MySQL|Redis|Cassandra|Elasticsearch|S3|Unix|Spring|ASP.NET|AngularJS|jQuery|XML|JSON|Jenkins|Maven|Hibernate|Apache|DynamoDB|Powershell|Azure DevOps|JUnit|Selenium|RabbitMQ|PowerPoint|WordPress|Kafka|Airflow|PySpark|Spark|FastAPI|Flask|Django|Docker|Kubernetes|AWS|GCP|Azure|Git|GitHub|CI/CD|Linux|Bash|REST API|GraphQL|ETL|ELT|Pandas|NumPy|scikit-learn|PyTorch|TensorFlow|Terraform|Snowflake|BigQuery|Databricks|React|TypeScript|JavaScript|C++|Java|C#|.NET|Node.js|Next.js|Vue.js|Angular|Express.js|Spring Boot|Go|Rust|Ruby|Rails|Swift|Kotlin|PHP|dbt|LLM|RAG|NLP|NoSQL|MongoDB|PostgreSQL|SQLite|SQL Server|Oracle|Power BI|Tableau|Salesforce|SAP|Jira|Scrum|Agile|GDPR|HIPAA|Google Analytics|Google Ads|SEM|Marketing|A/B testing|Copywriting|Creative direction|Social media|Email marketing|Content marketing|Market research|Customer acquisition|Communication|Leadership|Mentoring|Collaboration|Team management|Public speaking|Compliance|Auditing|Supply chain|Logistics|Procurement|Quality assurance|Security|Microservices|Performance tuning|Production services|Unit testing|Integration testing|Distributed systems|Documentation|Problem solving|React Native|Flutter|iOS|Android|HTML|CSS|Figma|Canva|Photoshop|Illustrator|CPA|PMP|Bachelor's degree|Master's degree|PhD"""

ALIASES = {
    "SQL Server": ("ms sql server", "mssql", "microsoft sql server"),
    "Elasticsearch": ("elastic search",),
    "ASP.NET": ("asp.net core", "asp net"),
    ".NET": ("dotnet", ".net core"),
    "PostgreSQL": ("postgres",),
    "JavaScript": ("js", "ecmascript"),
    "Go": ("golang",),
    "REST API": ("rest apis", "restful apis", "restful api", "rest-api", "rest-apis"),
    "C++": ("cpp", "c plus plus"),
    "C#": ("c sharp",),
    "Node.js": ("nodejs", "node js"),
    "Vue.js": ("vuejs", "vue"),
    "Next.js": ("nextjs",),
    "React": ("reactjs", "react.js"),
    "Kubernetes": ("k8s",),
    "scikit-learn": ("sklearn",),
    "AWS": ("amazon web services",),
    "GCP": ("google cloud", "google cloud platform"),
    "CI/CD": ("ci cd", "ci-cd", "ci / cd", "continuous integration and continuous delivery"),
    "Audience segmentation": ("segmenting audiences", "segmented audiences"),
    "SEO": ("search engine optimization",),
    "CRM": ("customer relationship management",),
    "Excel": ("microsoft excel",),
    "Power BI": ("powerbi",),
    "LLM": ("llms", "large language models"),
    "Testing": ("test", "tests", "tested", "test automation", "automated tests"),
    "Deployment": ("deployments", "deployed", "deploying"),
    "Monitoring": ("monitored", "observability"),
    "Mentoring": ("mentored", "mentorship"),
    "Recruiting": ("recruitment", "recruited"),
    "Dashboards": ("dashboard",),
    "Data pipelines": ("data pipeline",),
    "Data visualization": ("data visualisation",),
    "Campaign management": ("managed campaigns",),
    "Production services": ("production service", "production systems"),
    "Performance tuning": ("improve latency", "latency optimization", "optimize latency"),
    "Bachelor's degree": ("bachelor", "bachelors", "bachelor's", "b.sc", "bsc", "b.tech", "btech", "bs degree"),
    "Master's degree": ("master's", "masters", "m.sc", "msc", "m.tech", "mtech"),
    "PhD": ("ph.d.", "doctorate"),
}
LABELS = {x.lower(): x for x in TERMS.split("|") + [t for _, _, s in PROFILES for t in s.split("|")]}
LOOKUP = {alias.lower(): key for key, name in LABELS.items() for alias in (name, *ALIASES.get(name, ()))}
_SKILL = re.compile(
    r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(LOOKUP, key=len, reverse=True))) + r")(?!\w)", re.I
)
_NEGATION = re.compile(
    r"\b(?:no|not(?! only\b)|never|without|lack(?:s|ing|ed)?|unfamiliar|neither|"
    r"haven['’]t|hasn['’]t|didn['’]t|don['’]t|doesn['’]t|do(?:es)? not|want to learn|interested in learning|"
    r"planning to learn|learning to use|currently learning|zero experience|hope to learn|would like to learn|"
    r"instead of|rather than|could have|would have|might have|considered using|considering using|"
    r"propos(?:ed|al) to|planned to|intended to|simulated|hypothetical|slides about|read about|"
    r"willing to learn|seeking experience (?:in|with)|unable to use|no hands-on experience)\b",
    re.I,
)
_BOUNDARY = re.compile(r"[;!?]|\.(?:\s|$)|\b(?:but|however|although|instead(?! of\b)|yet)\b", re.I)
_OPTIONAL = re.compile(r"\b(?:preferred|optional|nice[- ]to[- ]have|bonus|desirable|a plus)\b", re.I)
_REQUIRED = re.compile(
    r"\b(?:required|requirements?|must[- ]have|essential|mandatory|minimum qualifications)\b", re.I
)
_NUMBER_WORDS = "zero one two three four five six seven eight nine ten eleven twelve".split()
_YEARS = re.compile(
    r"\b(\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")(?:\s*[-–]\s*\d+)?\s*\+?\s*(?:years?|yrs?)\b", re.I
)
_DATE_RANGE = re.compile(
    r"\b((?:19|20)\d\d)\s*(?:-|–|—|to)\s*(?:[a-z]{3,9}\s+)?((?:19|20)\d\d|present|current|now)\b", re.I
)


def denied(line, start, end):
    prefix = _BOUNDARY.split(line[max(0, start - 512) : start])[-1]
    # A negative scopes a list, but not the next positive clause.
    tail = re.split(
        r"(?:\band|,)\s*(?:built|used|worked|implemented|developed|have|know)\b", prefix, flags=re.I
    )[-1]
    return bool(
        _NEGATION.search(tail)
        or re.match(
            r"\s*(?:[:–-]\s*)?(?:(?:is|was|are)\s+)?(?:not (?:required|needed|used|known)|no experience|never used)\b",
            line[end : end + 60],
            re.I,
        )
    )


def occurrences(line):
    for hit in _SKILL.finditer(line):
        raw = hit.group()
        # Ordinary uses of "go" and "it" must not count as programming experience.
        if raw.lower() == "go":
            if re.match(
                r"[- ](?:to|live|ahead|forward|back|beyond|through)\b", line[hit.end() : hit.end() + 12], re.I
            ):
                continue
            if raw != "Go" and not re.match(
                r"^(?:lang| developer| programming)", line[hit.end() : hit.end() + 16], re.I
            ):
                continue
        if not denied(line, *hit.span()):
            yield hit, LOOKUP[raw.lower()]


def extract_resume_skills(text):
    return list(dict.fromkeys(key for line in (text or "").splitlines() for _, key in occurrences(line)))


def tool_list(body):
    """A stock introduction followed only by tool names is still an inventory."""
    intro = re.match(
        r"^(?:i )?(?:used?|utilized|worked with|applied|proficient in|experience with)\s+", body, re.I
    )
    if not intro:
        return False
    rest = _SKILL.sub("", body[intro.end() :])
    return not re.sub(r"\b(?:and|or|plus|including)\b|[^\w]+", "", rest, flags=re.I)


def _format_skill_label(skill):
    return LABELS.get(skill.lower(), skill)


@dataclass(frozen=True)
class Requirement:
    keys: tuple[str, ...]
    source: str
    optional: bool = False
    years: int = 0
    subject: tuple[str, ...] = ()

    @property
    def label(self):
        return " or ".join(_format_skill_label(k) for k in self.keys)


def _years(m):
    n = m[1].lower()
    return int(n) if n.isdigit() else _NUMBER_WORDS.index(n)


def _duration_subject(line, duration):
    """Tie a duration to the adjacent competency, never to every skill on the page."""
    suffix = line[duration.end() :]
    prefix = re.match(
        r"\s*(?:(?:of|professional|commercial|hands-on|working|experience|in|with|using|as|a|an)\s+)*",
        suffix,
        re.I,
    )
    offset = prefix.end()
    first = _SKILL.match(suffix, offset)
    if not first:
        preceding = re.search(r"(?:\s+experience)?\s*[:–-]\s*$", line[: duration.start()], re.I)
        if preceding:
            for hit, key in occurrences(line[: preceding.start()]):
                if hit.end() == preceding.start():
                    return (key,)
        return ()
    subjects = [LOOKUP[first.group().lower()]]
    alt = re.match(r"\s*(?:or|/)\s*", suffix[first.end() :], re.I)
    if alt:
        second = _SKILL.match(suffix, first.end() + alt.end())
        if second:
            subjects.append(LOOKUP[second.group().lower()])
    return tuple(subjects)


def _custom_terms(line, in_list):
    """Retain unfamiliar named tools and concise items in an explicit requirements list."""
    prefix = re.search(
        r"(?:required(?: skills)?|requirements?|skills|must have|experience (?:in|with)|preferred|optional|proficient in)\s*:?\s+",
        line,
        re.I,
    )
    if len(line) > 175 or (not prefix and len(line.split()) > 12):
        return
    if not (in_list or prefix or "," in line or re.fullmatch(r"[A-Z][\w+#.-]{1,30}", line)):
        return
    for piece in re.split(r",|;|\s+and\s+", line[prefix.end() :] if prefix else line, flags=re.I):
        term = piece.strip(" -*•:.")
        if re.fullmatch(r"(?:[a-z]\.)+[a-z]", term, re.I) or re.match(
            r"^(?:in|for|from|to|a|the|by|our|their|with|and)\s+", term, re.I
        ):
            continue
        if not (prefix or in_list or term[:1].isupper()):
            continue
        if not (prefix or in_list) and (
            len(term.split()) > 2 or not re.fullmatch(r"[A-Z][\w+#.-]*(?: [A-Z][\w+#.-]*)?", term)
        ):
            continue
        if re.search(
            r"\b(?:race|ethnicity|national origin|religion|sex|age|gender|disability|veteran|orientation|color|protected|identity|https?|copyright|reserved|inc|llc|company|organization|best|minor|today|dynamic|employment|opportunity|insurance|salary|benefit|dental|apply|rights|position|employer|supporting)\b",
            term,
            re.I,
        ):
            continue
        if re.match(
            r"^(?:build|maintain|manage|own|create|work|support|deliver|design|develop|help|lead|ship|join|drive|collaborate|write|perform|provide|implement|ensure|understand|coordinate|partner|plan|analyze|analyse)\b",
            term,
            re.I,
        ):
            continue
        if (
            not term
            or len(term) > 48
            or len(term.split()) > 4
            or _SKILL.search(term)
            or _NEGATION.search(term)
            or _YEARS.search(term)
            or not re.fullmatch(r"[\w+#.][\w .+/#-]*", term)
            or re.search(
                r"\b(?:we|you|our|required|requirements?|must|experience|role|including|etc|benefits|salary|team|looking|job|preferred|skills|optional|qualifications|responsibilities|nice to have|duties|apply|location|remote|proficiency|knowledge|about)\b",
                term,
                re.I,
            )
        ):
            continue
        yield term.lower()


def requirements(job, role):
    if not job.strip():
        # Keep the named specialty, even if it shares a broader role profile.
        labels = extract_resume_skills(role)
        _, skills = role_profile(role)
        if skills:
            labels.extend(s.lower() for s in skills.split("|"))
        return [Requirement((key,), role) for key in dict.fromkeys(labels)][:100]
    found = {}
    optional = in_list = skip_section = False
    posting = re.sub(r"(?im)^Scraped from [^\n]*", "", job[:60000])
    posting = re.sub(r"[ \t]{2,}", " ", posting)
    posting = re.sub(
        r"(?i)\b(?:equal employment opportunity|equal opportunity employer|without regard to race|all qualified applicants|employment eligibility verification|company profile|company description)\b.*",
        "",
        posting,
    )
    posting = re.sub(
        r" +(?=(?:preferred qualifications|minimum requirements|minimum qualifications|minimum required skills|what you will be doing|what you need for this position|essential duties|benefits|about us)\s*:)",
        "\n",
        posting,
        flags=re.I,
    )
    posting = re.sub(
        r",? +(?=(?:preferred|optional|nice[- ]to[- ]have|must[- ]have|required)\s*:)",
        "\n",
        posting,
        flags=re.I,
    )
    # Split at explicit clause boundaries, leaving bare lists under the same heading.
    posting = re.sub(
        r"\b(preferred|optional|mandatory|required|a plus|essential)\s*,\s*", r"\1\n", posting, flags=re.I
    )
    posting = re.sub(
        r",\s*(?=(?:no |experience (?:with|in) |knowledge of |proficient (?:with|in) ))",
        "\n",
        posting,
        flags=re.I,
    )
    for piece in re.split(r"[\n;]|\.\s+", posting):
        line = piece.strip(" \t•-*")
        if not line or line.startswith("Scraped from "):
            continue
        if re.search(
            r"\b(?:equal (?:employment )?opportunity|without regard to|all qualified applicants|affirmative action|protected (?:class|status)|health insurance|about (?:our company|the company)|company overview|benefits package|eligible for benefits|copyright \d{4})\b",
            line,
            re.I,
        ) or re.match(r"^(?:benefits|perks|about us|compensation|what we offer)\b", line, re.I):
            in_list = optional = False
            skip_section = True
            continue
        if re.match(
            r"^(?:responsibilities|what you.ll do|qualifications|skills|the role|what you bring|about the role)\b",
            line,
            re.I,
        ):
            skip_section = optional = False
            if re.fullmatch(r"[\w ’']+:?", line) and not _SKILL.search(line):
                continue
        if _OPTIONAL.match(line) or _REQUIRED.match(line):
            in_list = True
            skip_section = False
            optional = bool(_OPTIONAL.match(line)) and not _SKILL.search(line)
        if skip_section:
            continue
        is_optional = bool(_OPTIONAL.search(line)) or (optional and not _REQUIRED.search(line))
        hits = list(occurrences(line))
        items = []
        for hit, key in hits:
            if items and re.fullmatch(r"\s*(?:or|/)\s*", line[items[-1][1] : hit.start()], re.I):
                items[-1] = (items[-1][0] + (key,), hit.end())
            else:
                items.append(((key,), hit.end()))
        keys = [k for k, _ in items] + [(t,) for t in _custom_terms(line, in_list)]
        for key in keys:
            if key not in found or not is_optional:
                found[key] = Requirement(key, line[:300], is_optional)
        for m in _YEARS.finditer(line):
            if _years(m) and not denied(line, *m.span()):
                subject = _duration_subject(line, m)
                label = " or ".join(_format_skill_label(k) for k in subject)
                key = (f"{_years(m)}+ years" + (f" with {label}" if label else ""),)
                if key not in found or not is_optional:
                    found[key] = Requirement(key, line[:300], is_optional, _years(m), subject)
        if len(found) >= 100:
            break
    # An alternative already covered by a stricter standalone requirement
    # must not inflate either denominator.
    return [
        item
        for item in found.values()
        if len(item.keys) == 1 or not any((key,) in found and not found[(key,)].optional for key in item.keys)
    ][:100]


# Map concrete applied tools to broader competencies, never the reverse.
_BROADER = {
    "aws": "cloud",
    "azure": "cloud",
    "gcp": "cloud",
    "terraform": "infrastructure as code",
    "docker": "containers",
    "kubernetes": "containers",
    "unit testing": "testing",
    "integration testing": "testing",
    "python": "programming",
    "java": "programming",
    "c++": "programming",
    "javascript": "programming",
    "typescript": "programming",
    "go": "programming",
    "rust": "programming",
    "c#": "programming",
}


# Bounded, auditable patterns for actions that demonstrate the competency
# without necessarily using the noun phrase from the posting.
_APPLIED_PATTERNS = {
    key: re.compile(pattern, re.I)
    for key, pattern in {
        "performance tuning": r"\b(?:cut|reduced|lowered|optimized|improved)\b.{0,34}\b(?:latency|response times?|query performance)\b",
        "campaign management": r"\b(?:ran|led|managed|launched|executed|coordinated)\b.{0,45}\bcampaigns?\b",
        "media buying": r"\b(?:managed|allocated|negotiated)\b.{0,36}\b(?:media (?:budget|spend|placements)|ad spend)\b",
        "budgeting": r"\b(?:managed|allocated|planned|oversaw)\b.{0,35}\bbudgets?\b",
        "mentoring": r"\b(?:coached|trained|mentored)\b",
        "leadership": r"\b(?:led|oversaw|directed|managed)\b.{0,36}\b(?:staff|teams?|employees|engineers|people)\b",
        "customer service": r"\b(?:helped|served|supported|assisted)\b.{0,20}\bcustomers?\b",
        "teaching": r"\b(?:taught|instructed|educated)\b",
        "recruiting": r"\b(?:hired|screened|interviewed)\b.{0,25}\bcandidates\b",
        "creative direction": r"\b(?:directed|oversaw|led)\b.{0,30}\bcreative (?:work|teams?|production|development)\b",
        "brand strategy": r"\b(?:defined|developed|led|designed|created)\b.{0,25}\bbrand (?:positioning|strategies|identity)\b",
        "communication": r"\b(?:presented|communicated|briefed)\b",
        "collaboration": r"\b(?:collaborated|partnered|coordinated with)\b",
        "sales pipeline": r"\b(?:managed|grew|built)\b.{0,25}\bpipeline\b.{0,15}\b(?:deals?|opportunities|leads)\b",
        "negotiation": r"\bnegotiated\b",
        "writing": r"\bwrote\b",
        "editing": r"\bedited\b",
        "prototyping": r"\bprototyped\b",
        "data analysis": r"\banaly[zs]ed\b.{0,35}\b(?:data|datasets|trends|metrics)\b",
        "patient care": r"\b(?:treated|cared for|monitored)\b.{0,25}\bpatients\b",
    }.items()
}


@lru_cache(maxsize=256)
def _literal(key):
    return re.compile(r"(?<!\w)" + re.escape(key) + r"(?!\w)", re.I)


def _mentioned_keys(content, custom):
    keys = {key for _, key in occurrences(content)}
    for key in custom:
        if any(not denied(content, *hit.span()) for hit in _literal(key).finditer(content)):
            keys.add(key)
    return keys


def match_requirements(text, bullets, job, role):
    targets = requirements(job, role)
    custom = {k for t in targets if not t.years for k in t.keys if k not in LABELS}
    applied = set(bullets)
    evidence, mentions = {}, {}
    history = {}
    durations = []
    education_section = False
    for line in dict.fromkeys([*text.splitlines(), *bullets]):
        if re.fullmatch(r"(?:academic )?education:?", line.strip(), re.I):
            education_section = True
        if re.fullmatch(
            r"(?:(?:work|professional|employment) )?(?:experience|history|projects|employment):?",
            line.strip(),
            re.I,
        ):
            education_section = False
        if not line.strip() or "@" in line:
            continue
        content = re.sub(r"(?:https?://|www\.)\S+", "", line)
        keys = _mentioned_keys(content, custom)
        # PDF extraction sometimes places the next section on the same line.
        # Keywords after an explicit inventory heading are mentions only.
        inventory = re.search(
            r"\b(?:(?:technical |core )?skills|technologies|tools|languages)\s*:", content, re.I
        )
        if inventory and line in applied:
            for key in keys:
                mentions.setdefault(key, line)
            content = content[: inventory.start()]
            keys = _mentioned_keys(content, custom)
        if line in applied:
            for key, pattern in _APPLIED_PATTERNS.items():
                hit = pattern.search(content)
                if hit and not denied(content, *hit.span()):
                    keys.add(key)
        keys.update(_BROADER[k] for k in list(keys) if k in _BROADER)
        # Explicit years in a named specialty and dated role titles substantiate
        # that specialty. A headline, a wishlist or a technology inventory alone cannot.
        job_line = bool(
            _DATE_RANGE.search(content)
            and re.search(
                r"\b(?:developer|engineer|administrator|designer|consultant|analyst|specialist|accountant|nurse|manager)\b",
                content,
                re.I,
            )
        )
        tenure = bool(_YEARS.search(content) and re.search(r"\bexperience\b", content, re.I))
        if (
            not education_section
            and (job_line or tenure)
            and len(content) < 250
            and not re.search(
                r"\b(?:looking for|seeking|aspiring|desired|want|studying|coursework|interest|training|skills|technologies|college|school|education|degree|planned)\b",
                content,
                re.I,
            )
        ):
            for hit, key in occurrences(content):
                if job_line and re.search(
                    r"\b(?:developer|engineer|administrator|designer|consultant|analyst|specialist|accountant|nurse|manager)\b",
                    content[max(0, hit.start() - 35) : hit.end() + 35],
                    re.I,
                ):
                    history.setdefault(key, line)
                elif tenure and any(
                    key in _duration_subject(content, m) and _years(m) > 0 and not denied(content, *m.span())
                    for m in _YEARS.finditer(content)
                ):
                    history.setdefault(key, line)
        for key in keys:
            mentions.setdefault(key, line)
            credential = key in ("bachelor's degree", "master's degree", "phd", "cpa", "pmp")
            if credential and re.search(
                r"\b(?:pursuing|in progress|expected|candidate for|studying for|preparing for|pending|coursework)\b",
                content,
                re.I,
            ):
                continue
            if line in applied or credential:
                evidence.setdefault(key, []).append(line)
        if education_section or re.search(
            r"\b(?:school|university|bachelor|college|degree|bsc|education|student)\b", line, re.I
        ):
            continue
        for m in _YEARS.finditer(line):
            subject = _duration_subject(line, m)
            if not denied(line, *m.span()) and (
                subject
                or re.search(
                    r"experience|working|professional|engineer|developer|years? (?:in|as|with)", line, re.I
                )
            ):
                durations.append((_years(m), line, subject))
        for m in _DATE_RANGE.finditer(line):
            # Only count full intervening years. Do not add overlapping roles or
            # attribute a whole employer's date range to each tool in its bullets.
            this_year = date.today().year
            end = min(int(m[2]), this_year) if m[2].isdigit() else this_year
            durations.append((end - int(m[1]) - 1, line, keys))
    work = WorkIndex(bullets)
    result = []
    for target in targets:
        citation = {}
        if target.years:
            proof = next(
                (
                    line
                    for yrs, line, subjects in durations
                    if yrs >= target.years
                    and (not target.subject or set(target.subject).intersection(subjects))
                ),
                "",
            )
            mention = proof
        else:
            alternatives = [p for k in target.keys for p in evidence.get(k, ())]
            proof = work.best(alternatives, target.source)
            if proof:
                citation = dict(method="direct", candidates=len(alternatives))
            mention = next((mentions[k] for k in target.keys if k in mentions), "")
            if not proof:
                proof, citation = work.find(target.keys, denied)
            if not proof:
                proof = next((history[k] for k in target.keys if k in history), "")
                if proof:
                    citation = dict(method="work_history")
        result.append(
            dict(
                requirement=target.label,
                source=target.source,
                optional=target.optional,
                keyword=not target.years,
                mentioned=bool(mention),
                evidence=proof,
                mention=mention,
                verified=bool(proof),
                retrieval=citation
                or {"method": "duration" if proof and target.years else "direct" if proof else "none"},
            )
        )
    return result
