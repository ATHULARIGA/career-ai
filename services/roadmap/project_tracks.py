"""Project-based learning paths. Derive both map views from the same lessons."""


def _track(slug, role, area, duration, tagline, overview, project, lessons, questions):
    phases = []
    branches = []
    for number, (title, summary, skills) in enumerate(lessons, 1):
        phases.append(
            {
                "num": number,
                "title": title,
                "badge": f"Phase {number}",
                "summary": summary,
                "skills": [
                    {"name": name, "desc": desc, "tools": tools, "interview_tip": tip}
                    for name, desc, tools, tip in skills
                ],
            }
        )
        branches.append({"name": title, "children": [{"name": skill[0]} for skill in skills]})
    return {
        "slug": slug,
        "area": area,
        "role_name": role,
        "project": project,
        "h1_title": f"{role} Roadmap",
        "seo_title": f"{role} Roadmap – {project['topic']} | ResuMate",
        "meta_desc": project.get("meta_desc", tagline),
        "tagline": tagline,
        "overview": overview,
        "est_time": duration,
        "avg_salary": "Varies by location",
        "demand_level": "Varies by market",
        "phases": phases,
        "faqs": [{"q": q, "a": a} for q, a in questions],
        "mindmap_root": {"name": role, "children": branches},
    }


JAVA = _track(
    "java-backend-developer",
    "Java Backend Developer",
    "python-developer",
    "12-week plan",
    "Learn Java, Spring Boot and PostgreSQL by building a seat reservation API. Test competing requests and explain the transaction that picks a winner.",
    "Start with one screening and two people trying to reserve the same seat. Implement the rule in plain Java, expose it through HTTP, then make it hold when two application instances share a database. Spend roughly three weeks on each phase.",
    {
        "topic": "Spring Boot and SQL",
        "title": "Prevent a double booking",
        "exercise": "Create a Spring Boot endpoint for screening and seat IDs. Run two clients against the same free seat at once, then repeat with two screenings. Store confirmed bookings in PostgreSQL.",
        "checks": [
            "Release both requests together with a barrier. Expect one confirmation and one conflict.",
            "Read the table from a new connection and count one booking for the contested seat.",
            "Reserve that seat for another screening to check the scope of the constraint.",
        ],
        "evidence": "Save the failing race test, the migration and the passing test output. State how many clients ran together.",
        "question": "What happens if the transaction commits just before a client disconnects?",
        "problems": ["meeting-rooms", "contains-duplicate", "insert-interval"],
    },
    [
        (
            "Model a reservation",
            "Build a command-line version before choosing a web framework.",
            [
                (
                    "Value objects",
                    "Represent a seat with both a screening ID and a seat number. Reject blank or invalid numbers at creation.",
                    ["Java", "Records"],
                    "Which fields define equality for two seat keys?",
                ),
                (
                    "Collection behavior",
                    "Exercise duplicate requests against a set. Write a failing test for two seats in different screenings.",
                    ["JUnit", "HashSet"],
                    "Why must fields used for hashing remain stable?",
                ),
            ],
        ),
        (
            "Define the HTTP contract",
            "Keep transport errors separate from booking decisions.",
            [
                (
                    "Request validation",
                    "Bind a small request object and reject missing screening IDs before calling the service.",
                    ["Spring MVC", "Bean Validation"],
                    "Explain the difference between invalid input and an occupied seat.",
                ),
                (
                    "Integration testing",
                    "Exercise success, conflict and malformed JSON. Assert the response body as well as the status.",
                    ["MockMvc", "JUnit"],
                    "Which response can the client safely retry?",
                ),
            ],
        ),
        (
            "Protect shared state",
            "Move the final decision to the store shared by both servers.",
            [
                (
                    "Composite uniqueness",
                    "Write a migration with a unique pair of screening and seat. Check existing rows for conflicts first.",
                    ["PostgreSQL", "Flyway"],
                    "Why can two reads both report a seat as free?",
                ),
                (
                    "Transaction boundaries",
                    "Store the booking and confirmation record together. Force a failure between writes and check rollback.",
                    ["Spring Data", "Testcontainers"],
                    "When does a deferred write actually reach the database?",
                ),
            ],
        ),
        (
            "Observe failures",
            "Make the race reproducible on a clean machine.",
            [
                (
                    "Concurrent tests",
                    "Use separate connections and a start barrier. Record both client outcomes before checking final state.",
                    ["Executors", "JUnit"],
                    "How can a single test transaction hide this bug?",
                ),
                (
                    "Operational checks",
                    "Count expected conflicts separately from server errors and correlate each request with a trace ID.",
                    ["Micrometer", "Actuator"],
                    "How would a popular event change a normal conflict rate?",
                ),
            ],
        ),
    ],
    [
        (
            "Do I need microservices for this project?",
            "One service with two running instances is enough to demonstrate shared-state races. Splitting it into services adds deployment work without changing the booking rule.",
        ),
        (
            "Can I use an in-memory database?",
            "Use a fake store for early domain tests. Repeat the contention test on the same database engine you plan to deploy because constraint timing and locking matter.",
        ),
    ],
)

DATA_ENGINEERING = _track(
    "data-engineer",
    "Data Engineer",
    "data-scientist",
    "12-week plan",
    "Build a replayable data pipeline with SQL, Python and orchestration. Handle late events, verify daily totals and rehearse a safe backfill.",
    "Use a small event log you can check by hand. Start with a single daily file. Introduce a duplicate, a late correction and an interrupted run in turn. Spend three weeks per phase and keep the expected warehouse rows under version control.",
    {
        "topic": "SQL and Pipeline Design",
        "title": "Replay a daily sales pipeline",
        "exercise": "Load a sale of 40 and a sale of 25. Repeat the 40 event, then deliver a revised value of 35 for the first sale on the following day. Attribute the correction to the original sales date.",
        "checks": [
            "Verify a daily total of 65 after the first load and after its replay.",
            "Apply the correction and verify 60 for the original day, with no sale on the delivery date.",
            "Rebuild the same partition from raw files and compare event IDs and amounts row by row.",
        ],
        "evidence": "Keep a run log with accepted, repeated and revised row counts. Include one reconciliation query.",
        "question": "What prevents an older file from overwriting a newer correction?",
        "problems": ["time-based-kv-store", "merge-k-sorted-lists", "missing-number"],
    },
    [
        (
            "Define the grain",
            "Specify exactly what one raw event and one published row represent.",
            [
                (
                    "Source contract",
                    "Record event ID, version, event time, ingestion time and amount. Store amounts in minor units.",
                    ["JSON", "Python"],
                    "Which fields distinguish a replay from a correction?",
                ),
                (
                    "Staging tables",
                    "Retain each raw delivery with its file ID. Quarantine a row with an invalid timestamp and record why.",
                    ["SQL", "DuckDB"],
                    "How can you reproduce a rejected row without exposing customer details?",
                ),
            ],
        ),
        (
            "Build a repeatable load",
            "Make each transformation deterministic before automating it.",
            [
                (
                    "Window functions",
                    "Rank each event by source version. Reject conflicting rows with the same version instead of choosing arbitrarily.",
                    ["SQL", "ROW_NUMBER"],
                    "When is arrival order a poor substitute for version order?",
                ),
                (
                    "Atomic publication",
                    "Write to a temporary partition, check the totals and publish the validated rows in a transaction.",
                    ["PostgreSQL", "dbt"],
                    "Which data do readers see if validation fails?",
                ),
            ],
        ),
        (
            "Schedule and repair",
            "Make the date an input so the same job can run yesterday or last month.",
            [
                (
                    "Orchestration",
                    "Express ingestion, validation and publication as dependent tasks. Retry a failed task against the original file.",
                    ["Airflow", "Python"],
                    "Where should you record a successful checkpoint?",
                ),
                (
                    "Late events",
                    "Discover affected dates from incoming changes. Rebuild both partitions if a correction moves the sales date.",
                    ["SQL", "Partitions"],
                    "How would you detect a correction outside a rolling lookback?",
                ),
            ],
        ),
        (
            "Prove completeness",
            "Test recovery against a known set of events.",
            [
                (
                    "Reconciliation",
                    "Compare unique keys, amounts and missing rows across raw and published data. Include a duplicate that cancels a missing amount.",
                    ["SQL", "pytest"],
                    "How can identical sums conceal different records?",
                ),
                (
                    "Recovery drills",
                    "Stop the pipeline after staging. Resume it and compare output to a clean rebuild before publishing a runbook.",
                    ["Docker", "Airflow"],
                    "Which partitions can be safely rebuilt in parallel?",
                ),
            ],
        ),
    ],
    [
        (
            "Should I start with Spark?",
            "Start with a SQL engine on a small fixture so the expected rows are clear. Move a transformation to Spark when you can measure a partitioning or memory constraint.",
        ),
        (
            "How do I show reliability on a small dataset?",
            "Publish the input files and a repeatable failure script. A reviewer can verify replay behavior and late corrections without paying for a cloud warehouse.",
        ),
    ],
)

ANALYTICS = _track(
    "data-analyst",
    "Data Analyst",
    "data-scientist",
    "8-week plan",
    "Learn SQL, spreadsheets and dashboard design by investigating a conversion drop. Check denominators, separate traffic mix from performance and present the decision.",
    "Work backward from the decision to change a checkout flow. Use two weeks for each phase. A spreadsheet calculation should agree with your SQL result before you publish the dashboard. Finish with a short memo that states what the data cannot establish.",
    {
        "topic": "8-Week SQL and Dashboard Plan",
        "meta_desc": "Learn SQL, Excel and dashboard design in eight weeks. Run a sample query to explain why conversion fell from 18% to 12% and present your findings.",
        "title": "Explain a conversion drop",
        "sql": """WITH traffic (wk, device, visits, converted) AS (
  VALUES (1, 'desktop', 80, 16),
         (1, 'mobile',  20,  2),
         (2, 'desktop', 20,  4),
         (2, 'mobile',  80,  8)
)
SELECT wk, SUM(visits) AS sessions,
       100.0 * SUM(converted)
       / NULLIF(SUM(visits), 0) AS conversion_pct
FROM traffic
GROUP BY wk
ORDER BY wk""",
        "exercise": "In week one, desktop converts 16 of 80 sessions and mobile converts 2 of 20. In week two, desktop converts 4 of 20 and mobile converts 8 of 80. Explain the change without assuming a checkout defect.",
        "checks": [
            "Reconcile both weeks to 100 sessions and calculate overall rates of 18% and 12%.",
            "Confirm desktop stays at 20% and mobile stays at 10% in both weeks.",
            "Apply the first traffic mix to the second rates and recover 18%.",
        ],
        "evidence": "Attach a calculation sheet, the grouped SQL and a one-paragraph recommendation with its assumptions.",
        "question": "Would averaging the two device rates explain the observed total?",
        "problems": ["group-anagrams", "top-k-frequent-words", "sum-array"],
    },
    [
        (
            "Specify the metric",
            "Define the unit of analysis and write down every exclusion.",
            [
                (
                    "Session boundaries",
                    "Count each eligible session once and convert it if it contains at least one completed checkout.",
                    ["Spreadsheets", "Pivot tables"],
                    "How would two purchases in one visit affect the numerator?",
                ),
                (
                    "Data checks",
                    "List missing IDs, test sessions and devices without a label. Reconcile exclusion counts before computing rates.",
                    ["Excel", "Power Query"],
                    "Would treating every unknown device as mobile introduce bias?",
                ),
            ],
        ),
        (
            "Query events",
            "Build one row per session before comparing cohorts.",
            [
                (
                    "Join cardinality",
                    "Collapse orders to a session flag. Left join to eligible sessions to preserve visitors who never bought.",
                    ["SQL", "CTEs"],
                    "What goes missing when you switch to an inner join?",
                ),
                (
                    "Weekly aggregates",
                    "Group by device and week. Divide total conversions by eligible sessions with decimal arithmetic and a zero guard.",
                    ["SQL", "PostgreSQL"],
                    "How does an undefined rate differ from a measured zero?",
                ),
            ],
        ),
        (
            "Test explanations",
            "Separate a change in audience from a change within a group.",
            [
                (
                    "Weighted averages",
                    "Rebuild the overall rate with device weights. Hold those weights fixed to isolate within-device changes.",
                    ["Excel", "SUMPRODUCT"],
                    "Why can an overall rate fall while both segment rates stay steady?",
                ),
                (
                    "Sensitivity checks",
                    "Compare complete weeks in one time zone. Remove a campaign day and record whether the conclusion changes.",
                    ["SQL", "Calendar tables"],
                    "What other data would you need to infer cause?",
                ),
            ],
        ),
        (
            "Present the decision",
            "Give readers a quick way to verify the headline.",
            [
                (
                    "Dashboard validation",
                    "Show counts next to rates. Filter by one device and confirm totals against an independent query.",
                    ["Power BI", "Tableau"],
                    "How do filters change the denominator?",
                ),
                (
                    "Decision memo",
                    "Recommend the next investigation, identify the owner and specify the evidence that would change your advice.",
                    ["Charts", "Writing"],
                    "Which finding is an observation and which is a hypothesis?",
                ),
            ],
        ),
    ],
    [
        (
            "What should I learn before dashboards?",
            "Practice joining sessions and purchases and checking counts in a spreadsheet. You should be able to explain why every row is present before choosing chart types.",
        ),
        (
            "How can I show analysis without company data?",
            "Use the four device-week rows in this exercise, label them as simulated and include the formulas. Then test your method on an independent public dataset with an appropriate license.",
        ),
    ],
)

PROJECT_TRACKS = {t["slug"]: t for t in (JAVA, DATA_ENGINEERING, ANALYTICS)}
