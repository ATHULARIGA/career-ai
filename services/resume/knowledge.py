"""Versioned occupational references for review. All coaching and evidence rules
are ResuMate's own interpretations. External text never becomes applicant evidence.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from math import log
import re

VERSION = "2026.12.1"
AMAZON = "https://www.aboutamazon.com/news/workplace/amazon-job-application-resume-writing-tips"
MIT = "https://capd.mit.edu/resources/resumes-writing-about-your-skills/"
SWE = "https://www.sweresume.app/resume-review/"
ONET = "https://www.onetonline.org/link/summary/"


@dataclass(frozen=True)
class Guide:
    key: str
    source: str
    search: str
    advice: str
    # Each task is a search expansion for a specific requirement. To earn credit,
    # an action AND its object must occur in the same applicant work example.
    tasks: tuple[tuple[str, str, str], ...] = ()

    def reference(self):
        return dict(id=self.key, source=self.source, guidance=self.advice)


GUIDES = (
    Guide(
        "marketing",
        ONET + "11-2021.00",
        "marketing brand segmentation audience advertising media campaigns",
        "Name the audience, the channel you chose and the business result you tracked.",
        (
            (
                "audience segmentation",
                "grouped|divided|segmented|clustered",
                "buyers|subscribers|customers|shoppers|audiences",
            ),
            (
                "analytics",
                "analyzed|analysed|compared",
                "conversion rates|campaign results|channel performance",
            ),
        ),
    ),
    Guide(
        "sales",
        ONET + "41-3091.00",
        "sales prospecting negotiation deals clients prospects sales pipeline",
        "Show how you found a prospect, learned their needs and advanced the sale.",
        (
            (
                "prospecting",
                "identified|sourced|qualified|contacted",
                "prospects|new leads|potential clients|potential customers",
            ),
            (
                "account management",
                "managed|retained|grew",
                "client accounts|customer accounts|client portfolios",
            ),
        ),
    ),
    Guide(
        "recruiting",
        ONET + "13-1071.00",
        "recruiting sourcing hiring recruitment onboarding interviewing HRIS",
        "Specify which hiring stage you handled and how you assessed candidates or supported new hires.",
        (
            (
                "onboarding",
                "trained|oriented|welcomed|inducted",
                "new hires|new staff|new employees|new recruits",
            ),
            ("sourcing", "identified|sourced|contacted", "potential candidates|applicants|job candidates"),
            (
                "interviewing",
                "conducted|led|scheduled and conducted",
                "candidate interviews|job interviews|screening calls",
            ),
        ),
    ),
    Guide(
        "finance",
        ONET + "13-2011.00",
        "accounting finance financial reporting reconciliation budgeting forecasting ledger",
        "Identify the records you checked, the discrepancy or decision involved and who used your report.",
        (
            (
                "financial reporting",
                "prepared|produced|compiled|generated",
                "balance sheets|income statements|financial statements|cash flow statements",
            ),
            (
                "reconciliation",
                "reconciled|balanced|matched",
                "ledger entries|accounts|ledgers|bank statements|account balances",
            ),
            (
                "forecasting",
                "projected|forecast|predicted|estimated",
                "revenue|cash flow|expenditure|sales growth",
            ),
        ),
    ),
    Guide(
        "support",
        ONET + "43-4051.00",
        "customer support service complaints troubleshooting ticketing escalations retention",
        "Describe the customer problem, how you resolved or escalated it and how you checked the result.",
        (
            (
                "customer service",
                "addressed|resolved|handled|answered",
                "customer questions|customer requests|client complaints|customer inquiries|customer complaints",
            ),
            (
                "ticketing",
                "triaged|closed|resolved|processed",
                "support tickets|service tickets|customer tickets|help desk tickets",
            ),
            ("escalations", "escalated|referred", "customer issues|cases|complaints|unresolved tickets"),
        ),
    ),
    Guide(
        "retail",
        ONET + "41-2031.00",
        "retail cashier merchandising inventory point of sale stock",
        "Connect a store task to a shopper's needs, stock availability or the accuracy of transactions.",
        (
            (
                "inventory",
                "audited|tracked|counted|replenished|monitored",
                "stock levels|stock|store supplies|merchandise",
            ),
            (
                "merchandising",
                "arranged|created|maintained|built",
                "store displays|product displays|window displays",
            ),
            ("point of sale", "operated|balanced", "cash register|checkout terminal|cash registers"),
        ),
    ),
    Guide(
        "nursing",
        ONET + "29-1141.00",
        "nurse nursing clinical documentation patient care medication administration",
        "Describe your care responsibilities and handoff process using aggregate details that protect patient privacy.",
        (
            (
                "clinical documentation",
                "recorded|documented|updated|maintained",
                "patient records|vital signs|patient charts|medical records",
            ),
            (
                "care planning",
                "created|developed|updated|implemented",
                "care plans|nursing plans|patient care plans",
            ),
            ("medication administration", "administered", "medications|medication|prescribed drugs"),
        ),
    ),
    Guide(
        "education",
        ONET + "25-2021.00",
        "education teaching teacher curriculum lesson planning classroom assessment",
        "Connect the learning goal to your lesson and the way you checked student understanding.",
        (
            ("lesson planning", "prepared|planned|designed|developed", "lessons|lesson plans|teaching units"),
            (
                "assessment",
                "graded|evaluated|assessed|measured",
                "student progress|assignments|exams|learning outcomes|student work",
            ),
            ("curriculum development", "designed|developed|created", "curricula|curriculum|course materials"),
        ),
    ),
    Guide(
        "design",
        ONET + "15-1255.00",
        "design designer interface UX UI user research prototypes usability testing accessibility",
        "Describe a user task, the usability issue you observed and the design decision it changed.",
        (
            ("user research", "interviewed|surveyed|observed", "end users|users|product users|customers about"),
            ("prototyping", "designed|created|built|tested", "wireframes|prototypes|interactive mockups"),
            (
                "usability testing",
                "conducted|ran|moderated",
                "usability studies|usability tests|user testing sessions",
            ),
        ),
    ),
    Guide(
        "writing",
        ONET + "27-3043.00",
        "writing editing content copywriting editorial publishing audience",
        "Name the intended reader and show how your editorial decision helped that audience.",
        (
            ("writing", "authored|drafted|published|produced", "articles|guides|manuals|reports|scripts"),
            ("editing", "revised|proofread|corrected", "articles|copy|manuscripts|drafts"),
        ),
    ),
    Guide(
        "product",
        ONET + "13-1161.00",
        "product management market research prioritization roadmapping product strategy",
        "Explain how customer evidence changed the feature or market opportunity you prioritized.",
        (
            (
                "prioritization",
                "prioritized|ranked|sequenced",
                "feature requests|features|backlog|product initiatives",
            ),
            ("roadmapping", "owned|defined|maintained|created", "product roadmap|release roadmap"),
            (
                "market research",
                "analyzed|analysed|investigated",
                "market demand|competitor pricing|market trends",
            ),
        ),
    ),
    Guide(
        "projects",
        ONET + "13-1082.00",
        "project management risk scheduling budget planning stakeholder management",
        "Show which dependency or constraint you handled and its effect on delivery.",
        (
            (
                "scheduling",
                "planned|coordinated|managed|maintained|created",
                "milestones|delivery timelines|project schedules|project timelines",
            ),
            (
                "risk management",
                "identified|mitigated|tracked|assessed",
                "delivery risks|project risks|operational risks",
            ),
            ("stakeholder management", "aligned|engaged|coordinated with", "stakeholders|project sponsors"),
        ),
    ),
    Guide(
        "analytics",
        ONET + "15-2051.01",
        "business intelligence analyst SQL dashboards data visualization reporting",
        "Name the business question, how you checked the data and which decision the analysis informed.",
        (
            (
                "data visualization",
                "built|produced|created|designed",
                "charts|visualizations|graphs|dashboards",
            ),
            ("dashboards", "built|created|designed", "interactive scorecards|reporting dashboards"),
        ),
    ),
    Guide(
        "data-science",
        ONET + "15-2051.00",
        "machine learning statistics model evaluation data science classification",
        "Explain the prediction task, how you compared models and how you checked generalization.",
        (
            (
                "model evaluation",
                "evaluated|compared|validated|benchmarked",
                "classifiers|prediction models|models|model accuracy",
            ),
            (
                "machine learning",
                "trained|tuned|fitted",
                "classifiers|neural networks|predictive models|random forests",
            ),
        ),
    ),
    Guide(
        "data-engineering",
        ONET + "15-1243.01",
        "data engineering ETL modeling pipelines warehouse ingestion data quality",
        "Trace a source through the transformation and show the check that caught bad data.",
        (
            (
                "data quality",
                "validated|checked|audited|detected|removed",
                "duplicate records|missing values|source records|data integrity|null values",
            ),
            (
                "data modeling",
                "designed|created|implemented",
                "dimensional schemas|star schemas|warehouse schemas|data models",
            ),
            (
                "etl",
                "built|automated|implemented",
                "extract transform load|extract transform and load|extraction transformation and loading",
            ),
        ),
    ),
    Guide(
        "infrastructure",
        ONET + "15-1244.00",
        "cloud operations infrastructure reliability linux monitoring incidents deployments",
        "Identify a failure mode, how you detected it and how you confirmed recovery.",
        (
            (
                "monitoring",
                "configured|implemented|created|set up|installed",
                "alerts|health checks|uptime checks|alarms",
            ),
            (
                "troubleshooting",
                "diagnosed|investigated|isolated|resolved",
                "outages|network failures|service failures|incidents",
            ),
        ),
    ),
    Guide(
        "web",
        ONET + "15-1254.00",
        "frontend web development JavaScript HTML CSS accessibility React browsers",
        "Show the user interaction you implemented and how you checked it across devices or assistive tools.",
        (
            (
                "accessibility",
                "implemented|improved|tested|added|validated",
                "keyboard navigation|screen reader support|aria labels|screen reader compatibility",
            ),
        ),
    ),
    Guide(
        "software",
        ONET + "15-1252.00",
        "backend developer software system design programming debugging API",
        "Name the system constraint, the implementation choice and an observable effect on users or operations.",
        (
            (
                "debugging",
                "diagnosed|fixed|resolved|isolated|reproduced",
                "software defects|memory leaks|race conditions|bugs|production bugs",
            ),
            (
                "system design",
                "designed|architected|defined",
                "system architecture|service boundaries|distributed systems|scalable architecture",
            ),
            (
                "programming",
                "wrote|developed|implemented",
                "source code|application code|software modules|software applications",
            ),
        ),
    ),
    Guide(
        "qa",
        ONET + "15-1253.00",
        "software quality assurance QA unit testing integration regression tests",
        "Explain which failure you tried to reproduce, your test method and what changed after the fix.",
        (
            (
                "testing",
                "wrote|created|automated|ran|executed|designed",
                "test cases|regression suites|integration suites|test suites|regression checks",
            ),
            ("unit testing", "wrote|added|created|automated", "unit tests|unit test suites"),
            ("integration testing", "wrote|added|created|automated", "integration tests|cross service tests"),
        ),
    ),
)
BY_ID = {g.key: g for g in GUIDES}
RECRUITER = Guide(
    "amazon-recruiting",
    AMAZON,
    "relevance impact",
    "Choose an accomplishment relevant to an essential requirement and use a result you can substantiate.",
)
PROJECT = Guide(
    "mit-par",
    MIT,
    "project action result",
    "Explain the project, your own action and what changed. A concrete decision can also be a result.",
)
SENIOR = Guide(
    "senior-ownership",
    SWE,
    "senior ownership architecture",
    "Lead with a consequential decision you owned and explain why it mattered.",
)


def terms(value):
    return re.findall(r"[a-z0-9]+", value.casefold())


# Static index over published occupational themes, never a shared index of applicant data.
_INDEX = {g.key: set(terms(g.search)) for g in GUIDES}
_DF = Counter(term for tokens in _INDEX.values() for term in tokens)


def retrieve_guides(role_key, query, level):
    selected = BY_ID.get(role_key)
    if not selected:
        tokens = set(terms(query[:6000]))
        ranking = {
            key: sum(log((len(GUIDES) + 1) / _DF[t]) for t in sorted(doc & tokens))
            for key, doc in _INDEX.items()
            if len(doc & tokens) >= 2
        }
        if ranking:
            selected = BY_ID[max(ranking, key=ranking.get)]
    level_guide = SENIOR if level.casefold() in {"senior", "lead", "staff", "principal"} else PROJECT
    return [doc.reference() for doc in (selected, RECRUITER, level_guide) if doc]


# Each requirement retrieves only the guides covering that competency. Do not
# infer credentials, specific technologies, dates or years from related work.
_TASK_INDEX = {}
for guide in GUIDES:
    for competency, actions, objects in guide.tasks:
        _TASK_INDEX.setdefault(competency, []).append((guide, actions.split("|"), objects.split("|")))

ACTION_WORDS = {
    action.split()[0] for doc in GUIDES for _, actions, _ in doc.tasks for action in actions.split("|")
}


# Common connectors otherwise outrank genuine context on very small documents.
_STOP_WORDS = frozenset(
    "a an and as at by for from in of on or the to with required preferred optional must experience".split()
)


class WorkIndex:
    """Request-local inverted index. Rank passages with BM25, then require
    an affirmative, bounded action and object before returning a citation.
    """

    def __init__(self, points):
        self.passages = points
        self.ids = {p: i for i, p in enumerate(points)}
        self.postings = {}
        self.lengths = []
        for i, line in enumerate(points):
            tokens = terms(line)
            self.lengths.append(len(tokens))
            for token, count in Counter(tokens).items():
                self.postings.setdefault(token, {})[i] = count
        self.average = (sum(self.lengths) / len(points) if points else 0) or 1

    def search(self, tokens):
        scores = Counter()
        for token in sorted(set(tokens) - _STOP_WORDS):
            postings = self.postings.get(token, {})
            weight = log(1 + (len(self.passages) - len(postings) + 0.5) / (len(postings) + 0.5))
            for i, freq in postings.items():
                scores[i] += weight * freq * 2.2 / (freq + 1.2 * (0.25 + 0.75 * self.lengths[i] / self.average))
        return scores

    def best(self, candidates, query):
        """Use job context to choose a quote among eligible statements only."""
        if len(candidates) < 2:
            return candidates[0] if candidates else ""
        scores = self.search(terms(query))
        return max(candidates, key=lambda p: scores.get(self.ids.get(p), 0))

    def find(self, keys, denied):
        for key in keys:
            for doc, actions, objects in _TASK_INDEX.get(key, ()):
                scores = self.search(terms(" ".join([key, *objects, *actions])))
                detector = re.compile(
                    r"\b(?:" + "|".join(actions) + r")\b[^.;:!?\n]{0,55}?\b(?:" + "|".join(objects) + r")\b",
                    re.I,
                )
                for i, score in scores.most_common():
                    point = self.passages[i]
                    for match in detector.finditer(point):
                        if (
                            denied(point, *match.span())
                            or denied(point, match.end(), match.end())
                            or re.search(
                                r"\b(?:no|never|not|without|unable|instead of|rather than|team that|proposal to|for|would|could|might)\b",
                                match[0],
                                re.I,
                            )
                        ):
                            continue
                        if re.search(
                            r"\b(?:considered|proposed|planned to|aimed to|attempted to|mock|simulated|hypothetical|could have)\b",
                            point[: match.end()],
                            re.I,
                        ):
                            continue
                        return point, dict(
                            method="task",
                            guide=doc.key,
                            source=doc.source,
                            anchor=match.group(),
                            rank_score=round(score, 4),
                        )
        return "", {}
