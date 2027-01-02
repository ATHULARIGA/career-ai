"""
Programmatic SEO Roadmap Tracks Data
Curated, high-intent career tracks designed for search engine indexing and user conversion.
"""

from .project_tracks import PROJECT_TRACKS

TRACKS_DATA = {
    "python-developer": {
        "slug": "python-developer",
        "role_name": "Python Developer",
        "project": {
            "title": "Build an API that handles retries",
            "exercise": "Create an order endpoint with FastAPI and SQLite. Send the same request twice with one idempotency key. Add a unique constraint and test two simultaneous requests. Verify that only one order exists.",
            "evidence": "Describe the duplicate order you prevented and link to the test that proves it.",
            "question": "What happens if the database commits an order but the client times out?",
            "checks": [
                "Record the order ID and the response to the first request. Repeat the same payload and key. Both responses should identify the same order.",
                "Reuse the key with a different quantity. Return a conflict and verify that the stored order still has its original quantity.",
                "Run two requests concurrently on separate connections. Query the database by key to confirm exactly one row survived.",
            ],
            "problems": ["two-sum-indices", "longest-consecutive-sequence", "lru-cache-ops", "coin-change-min"],
        },
        "h1_title": "Python Developer Roadmap for Beginners",
        "seo_title": "Python Developer Roadmap – 4 to 6 Month Plan | ResuMate",
        "meta_desc": "Build a FastAPI order service as you learn Python, SQL and async programming. Test duplicate orders and rehearse interview questions about retries.",
        "tagline": "Learn Python, SQL and FastAPI by building a checkout service that can handle a retry without creating a second order.",
        "est_time": "4 – 6 Months",
        "overview": "Watch what happens when a checkout request times out after the database commits. Can your API return the same order to the same customer on a retry? Explain how you protect the database write and keep slow I/O from blocking other requests.",
        "reference": (
            "Python’s guide to running blocking I/O in a thread",
            "https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread",
        ),
        "phases": [
            {
                "num": 1,
                "title": "Language Internals & Modern Python",
                "badge": "Phase 1 · Foundation",
                "summary": "Master Python 3.10+ idioms, memory management, and typing before touching frameworks.",
                "skills": [
                    {
                        "name": "Type Hints & Pydantic v2",
                        "desc": "Modern Python codebases rely on strict type safety with MyPy and runtime data validation via Pydantic.",
                        "tools": ["MyPy", "Pydantic v2", "typing module"],
                        "interview_tip": "Be prepared to explain the difference between static type checking and runtime validation."
                    },
                    {
                        "name": "Asyncio & Concurrency",
                        "desc": "Event loops, coroutines, tasks, and task groups (Python 3.11+) for high-throughput I/O.",
                        "tools": ["asyncio", "httpx", "aiofiles"],
                        "interview_tip": "Know the difference between CPU-bound (multiprocessing) and I/O-bound (asyncio) tasks."
                    },
                    {
                        "name": "Metaprogramming & Decorators",
                        "desc": "Writing reusable decorators with functools.wraps, understanding dunder methods and descriptors.",
                        "tools": ["functools", "contextlib", "inspect"],
                        "interview_tip": "Interviews frequently ask candidates to write a timing or caching decorator from scratch."
                    }
                ]
            },
            {
                "num": 2,
                "title": "Production Web Frameworks & APIs",
                "badge": "Phase 2 · Web Engineering",
                "summary": "Building scalable, documented REST and WebSocket APIs conforming to OpenAPI standards.",
                "skills": [
                    {
                        "name": "FastAPI & Dependency Injection",
                        "desc": "High-performance asynchronous REST endpoints, middleware pipelines, and structured dependency injection.",
                        "tools": ["FastAPI", "Starlette", "Uvicorn"],
                        "interview_tip": "Understand how FastAPI manages thread pools for synchronous routes versus native async routes."
                    },
                    {
                        "name": "Django & Django REST Framework",
                        "desc": "Full-featured monoliths, migrations, administrative tools, and robust ORM integration.",
                        "tools": ["Django 5", "DRF", "django-filter"],
                        "interview_tip": "Expect questions on solving N+1 query problems using select_related and prefetch_related."
                    },
                    {
                        "name": "Authentication & API Security",
                        "desc": "JWT access/refresh token rotation, OAuth2 password flows, rate limiting, and CORS.",
                        "tools": ["python-jose", "passlib", "slowapi"],
                        "interview_tip": "Explain how to securely store passwords using bcrypt and validate JWT expiry timestamps."
                    }
                ]
            },
            {
                "num": 3,
                "title": "Data Persistence & Caching",
                "badge": "Phase 3 · Data Tier",
                "summary": "Writing robust data layers with relational models, indexing strategies, and caching.",
                "skills": [
                    {
                        "name": "PostgreSQL & Advanced SQL",
                        "desc": "Complex joins, window functions, CTEs, transactions (ACID), and query planning with EXPLAIN ANALYZE.",
                        "tools": ["PostgreSQL", "pgvector", "psycopg3"],
                        "interview_tip": "Know how B-Tree indexes work and when composite indexes improve query performance."
                    },
                    {
                        "name": "SQLAlchemy 2.0 & Alembic",
                        "desc": "Declarative mapping, modern select() syntax, session lifecycles, and automated schema migrations.",
                        "tools": ["SQLAlchemy 2.0", "Alembic"],
                        "interview_tip": "Know how connection pooling avoids database socket exhaustion during peak load."
                    },
                    {
                        "name": "Redis In-Memory Caching",
                        "desc": "Cache-aside patterns, TTL expiration, distributed locking, and rate limiter storage.",
                        "tools": ["Redis", "redis-py"],
                        "interview_tip": "Be prepared to design a cache invalidation strategy for high-write endpoints."
                    }
                ]
            },
            {
                "num": 4,
                "title": "Asynchronous Workers & Distributed Systems",
                "badge": "Phase 4 · Scalability",
                "summary": "Offloading long-running jobs, sending notifications, and messaging between microservices.",
                "skills": [
                    {
                        "name": "Celery & Background Tasks",
                        "desc": "Distributed task queues, retry logic with exponential backoff, and task routing.",
                        "tools": ["Celery", "RabbitMQ", "Redis"],
                        "interview_tip": "Discuss how idempotency prevents duplicate task execution in at-least-once queues."
                    },
                    {
                        "name": "Event Streaming & Message Brokers",
                        "desc": "Publish/subscribe architectures and decoupling producer/consumer services.",
                        "tools": ["Kafka", "RabbitMQ", "AWS SQS"],
                        "interview_tip": "Explain the architectural trade-offs between a queue (RabbitMQ) and an event log (Kafka)."
                    }
                ]
            },
            {
                "num": 5,
                "title": "Testing, CI/CD & Cloud Deployment",
                "badge": "Phase 5 · Production Delivery",
                "summary": "Delivering reliable code through automated pipelines, Docker microcontainers, and cloud monitoring.",
                "skills": [
                    {
                        "name": "Automated Testing with Pytest",
                        "desc": "Unit tests, fixtures, mocking third-party APIs, and test coverage targets.",
                        "tools": ["Pytest", "pytest-asyncio", "unittest.mock"],
                        "interview_tip": "Highlight how fixtures provide deterministic database states before each test execution."
                    },
                    {
                        "name": "Docker & Multi-Stage Builds",
                        "desc": "Containerizing Python apps with slim Linux bases, non-root users, and minimal bundle sizes.",
                        "tools": ["Docker", "Docker Compose", "distroless"],
                        "interview_tip": "Know why multi-stage builds reduce image vulnerabilities and decrease deployment times."
                    },
                    {
                        "name": "Cloud & CI/CD Pipelines",
                        "desc": "Automated linting (Ruff), test runners in GitHub Actions, and deployments to AWS/Vercel.",
                        "tools": ["GitHub Actions", "AWS ECS", "Vercel", "Ruff"],
                        "interview_tip": "Be ready to explain how healthcheck endpoints (/healthz, /readyz) orchestrate zero-downtime rollouts."
                    }
                ]
            }
        ],
        "faqs": [
            {
                "q": "How long should I spend learning Python for a backend role?",
                "a": "Use four to six months as a planning estimate. Move on when you can write an endpoint, reproduce a failing request in a test and explain what the database stored."
            },
            {
                "q": "Should I learn FastAPI or Django first?",
                "a": "Learn FastAPI first if you are building modern REST APIs or AI application backends. Learn Django if you want to understand full-stack monolithic architectures and built-in ORM tooling."
            },
            {
                "q": "How can I practise explaining a slow API in an interview?",
                "a": "Load ten orders, then a hundred. Log how many queries each request makes. If one extra query runs per order, show how you would fetch the related data together and check the query count again."
            }
        ],
        "mindmap_root": {
            "name": "Python Developer",
            "children": [
                {
                    "name": "Core Language",
                    "children": [{"name": "Type Hints & Pydantic"}, {"name": "Asyncio & Tasks"}, {"name": "Decorators & Generators"}]
                },
                {
                    "name": "Web Frameworks",
                    "children": [{"name": "FastAPI"}, {"name": "Django REST"}, {"name": "OAuth2 & JWT"}]
                },
                {
                    "name": "Databases & ORM",
                    "children": [{"name": "PostgreSQL"}, {"name": "SQLAlchemy 2.0"}, {"name": "Redis Caching"}]
                },
                {
                    "name": "Async Systems",
                    "children": [{"name": "Celery Queues"}, {"name": "RabbitMQ / Kafka"}]
                },
                {
                    "name": "Testing & DevOps",
                    "children": [{"name": "Pytest"}, {"name": "Docker"}, {"name": "GitHub Actions"}]
                }
            ]
        }
    },

    "react-frontend-engineer": {
        "slug": "react-frontend-engineer",
        "role_name": "Frontend & React Engineer",
        "project": {
            "title": "Build an accessible search box",
            "exercise": "Implement autocomplete in React. Delay an earlier response so it arrives after a newer one. Keep the latest results visible and test selection using only the arrow keys, Enter and Escape.",
            "evidence": "Show the interaction in a short recording and include a test that reproduces the stale response.",
            "question": "How would you keep keyboard focus stable when the results change?",
            "checks": [
                "Type two search terms quickly. Make the older request finish last and confirm that only results for the current term appear.",
                "Move through the suggestions with the arrow keys. Press Enter to select one, then reopen and press Escape to dismiss the list without losing focus.",
                "Test an empty response and a failed request. Check that assistive technology announces distinct messages and that the search box remains editable.",
            ],
            "problems": ["longest-common-prefix", "implement-trie-ops", "longest-palindromic-substring", "valid-parentheses"],
        },
        "h1_title": "React Frontend Developer Roadmap",
        "seo_title": "React Developer Roadmap – TypeScript to Testing | ResuMate",
        "meta_desc": "Follow a 4 to 5 month frontend plan. Build an autocomplete component in React and TypeScript, test keyboard controls and fix out-of-order results.",
        "tagline": "Start with HTML, CSS and JavaScript, then learn React state and TypeScript. Build an accessible search box and test keyboard navigation and delayed results.",
        "est_time": "4 – 5 Months",
        "overview": "Type “ca” and then “cat” into a search box. If the first response arrives last, the results should still match “cat”. Explain how you ignore stale data, preserve keyboard focus and distinguish an empty result from a failed request.",
        "reference": (
            "React’s example of fetching data with Effects",
            "https://react.dev/reference/react/useEffect#fetching-data-with-effects",
        ),
        "phases": [
            {
                "num": 1,
                "title": "TypeScript & Modern JavaScript",
                "badge": "Phase 1 · Foundations",
                "summary": "Mastering modern ES2024 features and strict TypeScript type systems.",
                "skills": [
                    {
                        "name": "Strict TypeScript",
                        "desc": "Generics, utility types (Partial, Pick, Omit), discriminated unions, and strict null checking.",
                        "tools": ["TypeScript 5+", "tsc"],
                        "interview_tip": "Explain how discriminated unions prevent runtime bugs in API response handling."
                    },
                    {
                        "name": "Modern DOM & Async JS",
                        "desc": "Event delegation, bubbling, Promise.allSettled, Fetch API, and AbortController for request cancellation.",
                        "tools": ["AbortController", "Web APIs"],
                        "interview_tip": "Interviews often ask you to implement an auto-cancelling search input with AbortController."
                    }
                ]
            },
            {
                "num": 2,
                "title": "React 19 & Next.js Architecture",
                "badge": "Phase 2 · Framework Core",
                "summary": "Building modern full-stack web applications with React 19 and Next.js App Router.",
                "skills": [
                    {
                        "name": "React Server Components (RSC)",
                        "desc": "Understanding server-side rendering, streaming HTML with Suspense, and boundary separation.",
                        "tools": ["Next.js App Router", "React 19"],
                        "interview_tip": "Articulate clearly what code executes on the server vs what ships in the client bundle."
                    },
                    {
                        "name": "State Management & Server State",
                        "desc": "TanStack Query for server cache, Zustand for lightweight client state, and optimistic mutations.",
                        "tools": ["TanStack Query", "Zustand"],
                        "interview_tip": "Explain why server cache (TanStack Query) has largely replaced monolithic global stores like Redux."
                    },
                    {
                        "name": "Modern CSS & Tailwind UI",
                        "desc": "Tailwind CSS, CSS Grid, container queries, and headless UI accessibility primitives.",
                        "tools": ["Tailwind CSS", "shadcn/ui", "Radix UI"],
                        "interview_tip": "Discuss the performance and bundle size benefits of utility-first CSS over runtime CSS-in-JS."
                    }
                ]
            },
            {
                "num": 3,
                "title": "Performance & Web Vitals",
                "badge": "Phase 3 · Optimization",
                "summary": "Passing Google Core Web Vitals and eliminating re-render bottlenecks.",
                "skills": [
                    {
                        "name": "Interaction to Next Paint (INP) & LCP",
                        "desc": "Diagnosing main thread blockers, optimizing bundle splitting, and deferring non-critical scripts.",
                        "tools": ["Chrome DevTools", "Lighthouse", "Web Vitals API"],
                        "interview_tip": "Know how INP differs from FID and how to break long tasks using requestIdleCallback or setTimeout."
                    },
                    {
                        "name": "React Re-Render Optimization",
                        "desc": "Using React Compiler, memoization strategies, and moving state down to avoid cascade renders.",
                        "tools": ["React DevTools Profiler", "useMemo", "useCallback"],
                        "interview_tip": "Explain when memoization adds unnecessary overhead vs when it prevents expensive tree re-renders."
                    }
                ]
            },
            {
                "num": 4,
                "title": "Testing & Automated Quality",
                "badge": "Phase 4 · Reliability",
                "summary": "Unit and end-to-end testing user interactions across browsers.",
                "skills": [
                    {
                        "name": "Component Testing with Vitest",
                        "desc": "Testing user interactions rather than implementation details.",
                        "tools": ["Vitest", "React Testing Library"],
                        "interview_tip": "Explain why queries like getByRole are preferred over getByTestId for accessibility."
                    },
                    {
                        "name": "End-to-End (E2E) with Playwright",
                        "desc": "Automating critical user journeys like authentication, cart checkout, and form submissions.",
                        "tools": ["Playwright", "GitHub Actions"],
                        "interview_tip": "Describe how to test resilience against network latency and mock API error responses in Playwright."
                    }
                ]
            }
        ],
        "faqs": [
            {
                "q": "Should I learn JavaScript before React?",
                "a": "Start with JavaScript events, arrays and promises. Build a search box that filters a list. Rebuild it in React, then add a network request and test what happens when the response arrives late."
            },
            {
                "q": "Do frontend engineers need to know backend concepts?",
                "a": "With Next.js App Router, Server Actions, and BFF (Backend-for-Frontend) architectures, frontend engineers are expected to understand API design, HTTP cookies, and server rendering."
            }
        ],
        "mindmap_root": {
            "name": "Frontend & React",
            "children": [
                {
                    "name": "TypeScript & Core",
                    "children": [{"name": "Strict Types"}, {"name": "Async & Promises"}, {"name": "DOM & Events"}]
                },
                {
                    "name": "React 19 & Next.js",
                    "children": [{"name": "Server Components"}, {"name": "Hooks & Context"}, {"name": "Next.js App Router"}]
                },
                {
                    "name": "Styling & UI",
                    "children": [{"name": "Tailwind CSS"}, {"name": "Radix / shadcn"}, {"name": "Responsive Design"}]
                },
                {
                    "name": "Performance",
                    "children": [{"name": "Core Web Vitals"}, {"name": "Code Splitting"}, {"name": "Profiler"}]
                },
                {
                    "name": "Testing",
                    "children": [{"name": "Vitest"}, {"name": "React Testing Library"}, {"name": "Playwright E2E"}]
                }
            ]
        }
    },

    "data-scientist": {
        "slug": "data-scientist",
        "role_name": "Data Scientist",
        "project": {
            "title": "Forecast demand with a time-based split",
            "exercise": "Reserve the final four weeks of sales for evaluation. Compare a model with a baseline that predicts the same weekday last week. Generate each forecast using only observations available at prediction time.",
            "evidence": "Report the test period and mean absolute error for both methods. Include a chart of the largest misses.",
            "question": "Why might a random train-test split make this forecast look more accurate?",
            "checks": [
                "List the last training date and first forecast date. Refit every data transformation on training observations only.",
                "Compare the model and weekday baseline on identical dates. For actual demand of 20 and 30 and forecasts of 18 and 35, the mean absolute error is (2 + 5) / 2 = 3.5 units.",
                "Separate weekday and weekend errors. If one group is consistently worse, show one missed spike and explain which information was available that day.",
            ],
            "problems": ["sliding-window-maximum", "find-median-data-stream", "top-k-frequent-elements", "subarray-sum-equals-k"],
        },
        "h1_title": "Data Scientist Roadmap for Beginners",
        "seo_title": "Data Scientist Roadmap – Python, ML and Forecasting | ResuMate",
        "meta_desc": "Compare a sales forecast with a simple baseline. Follow a 5 to 7 month plan covering statistics, Python, machine learning and data leakage checks.",
        "tagline": "Use Python and SQL to forecast sales. Compare your model against last week’s sales and check for data leakage.",
        "est_time": "5 – 7 Months",
        "overview": "Explain what you could have known on the day of a forecast. A feature built with tomorrow’s sales can make a model look accurate in testing and fail in use. Set aside the latest dates and compare errors against a simple forecast on those same days.",
        "reference": (
            "scikit-learn’s guide to time series cross-validation",
            "https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-of-time-series-data",
        ),
        "phases": [
            {
                "num": 1,
                "title": "Mathematics & Practical Statistics",
                "badge": "Phase 1 · Theory & Math",
                "summary": "Building the statistical and mathematical foundation for model confidence.",
                "skills": [
                    {
                        "name": "Hypothesis Testing & A/B Testing",
                        "desc": "P-values, statistical power, confidence intervals, sample size determination, and multi-armed bandits.",
                        "tools": ["Scipy", "Statsmodels"],
                        "interview_tip": "Be ready to calculate minimum sample size and explain how to avoid peeking bias in A/B experiments."
                    },
                    {
                        "name": "Linear Algebra & Probability",
                        "desc": "Eigenvalues, matrix factorization, Bayes' theorem, probability distributions, and likelihood functions.",
                        "tools": ["NumPy", "Linear Algebra"],
                        "interview_tip": "Interviews often ask you to derive linear regression or explain PCA through eigenvalue decomposition."
                    }
                ]
            },
            {
                "num": 2,
                "title": "Data Wrangling & Exploration",
                "badge": "Phase 2 · Feature Prep",
                "summary": "Extracting, cleaning, and transforming terabytes of structured and semi-structured data.",
                "skills": [
                    {
                        "name": "Advanced SQL & Warehousing",
                        "desc": "Window functions (ROW_NUMBER, LAG, LEAD), cumulative metrics, cohort analysis, and Snowflake/BigQuery queries.",
                        "tools": ["PostgreSQL", "Snowflake", "BigQuery"],
                        "interview_tip": "Expect live SQL challenges calculating retention rates or moving averages across rolling windows."
                    },
                    {
                        "name": "Pandas & Polars Data Manipulation",
                        "desc": "High-performance tabular manipulation, vectorization, handling missing data, and encoding strategies.",
                        "tools": ["Pandas", "Polars", "PyArrow"],
                        "interview_tip": "Explain why vectorization in NumPy/Polars is orders of magnitude faster than iterating with Python for loops."
                    }
                ]
            },
            {
                "num": 3,
                "title": "Supervised & Unsupervised Machine Learning",
                "badge": "Phase 3 · Machine Learning",
                "summary": "Developing robust models that generalize without overfitting.",
                "skills": [
                    {
                        "name": "Gradient Boosted Decision Trees",
                        "desc": "Tabular data champions: hyperparameter tuning, handling class imbalance, and cross-validation.",
                        "tools": ["XGBoost", "LightGBM", "CatBoost", "Scikit-Learn"],
                        "interview_tip": "Explain the difference between Bagging (Random Forest) and Boosting (XGBoost) and how each affects bias and variance."
                    },
                    {
                        "name": "Model Evaluation & Interpretability",
                        "desc": "ROC-AUC, Precision-Recall curves, SHAP values, feature importance, and confusion matrix diagnostics.",
                        "tools": ["SHAP", "Scikit-Learn Metrics"],
                        "interview_tip": "Explain why Accuracy is misleading for imbalanced datasets (e.g. fraud detection) and why PR-AUC is preferred."
                    }
                ]
            },
            {
                "num": 4,
                "title": "Deep Learning & Applied Generative AI",
                "badge": "Phase 4 · Modern AI",
                "summary": "Harnessing neural networks, embeddings, and foundational LLM integrations.",
                "skills": [
                    {
                        "name": "PyTorch Fundamentals",
                        "desc": "Tensors, autograd, forward/backward passes, loss functions, and building multi-layer perceptrons.",
                        "tools": ["PyTorch", "TorchVision"],
                        "interview_tip": "Walk through how backpropagation computes gradients using the chain rule."
                    },
                    {
                        "name": "Embeddings & Vector Search",
                        "desc": "Semantic search, text embeddings, cosine similarity, and Retrieval-Augmented Generation (RAG).",
                        "tools": ["SentenceTransformers", "pgvector", "LangChain"],
                        "interview_tip": "Give an example of a wrong answer caused by retrieving an outdated document. Explain how you would catch it in an evaluation."
                    }
                ]
            }
        ],
        "faqs": [
            {
                "q": "Do Data Scientists need to write production software?",
                "a": "Yes. Modern employers expect Data Scientists to write modular, tested Python code, package models into Docker containers, and deliver clean APIs."
            },
            {
                "q": "What is the difference between a Data Scientist and a Machine Learning Engineer?",
                "a": "Data Scientists focus heavily on business experimentation, hypothesis testing, insights, and model prototyping. Machine Learning Engineers focus on scaling models, low-latency inference pipelines, and MLOps infrastructure."
            }
        ],
        "mindmap_root": {
            "name": "Data Scientist",
            "children": [
                {
                    "name": "Math & Stats",
                    "children": [{"name": "A/B Testing"}, {"name": "Probability & Distributions"}, {"name": "Linear Algebra"}]
                },
                {
                    "name": "Data Wrangling",
                    "children": [{"name": "Advanced SQL"}, {"name": "Pandas & Polars"}, {"name": "Feature Engineering"}]
                },
                {
                    "name": "Machine Learning",
                    "children": [{"name": "XGBoost & LightGBM"}, {"name": "Cross Validation"}, {"name": "SHAP Explainability"}]
                },
                {
                    "name": "Deep Learning & LLM",
                    "children": [{"name": "PyTorch"}, {"name": "Embeddings & Vectors"}, {"name": "RAG Pipelines"}]
                },
                {
                    "name": "Delivery",
                    "children": [{"name": "Docker & APIs"}, {"name": "Streamlit Dashboards"}]
                }
            ]
        }
    },

    "devops-engineer": {
        "slug": "devops-engineer",
        "role_name": "DevOps & Cloud Engineer",
        "project": {
            "title": "Rehearse a failed deployment",
            "exercise": "Deploy a container locally with a readiness check. Introduce a broken release, watch the rollout stop and restore the last working version. Time the recovery from the first failed check to the first successful request.",
            "evidence": "Document the failure signal, rollback steps and measured recovery time in a runbook.",
            "question": "How would you distinguish an application failure from a slow dependency during rollout?",
            "checks": [
                "Record the working image version and a successful response before the exercise. Save a timestamp for the first failed readiness check.",
                "Confirm the failed version receives no new traffic. Check the deployment events to identify which readiness condition prevented the rollout.",
                "Restore the previous image. Verify a response from a replacement pod using both its ID and its version. A successful reply from a pod that never restarted does not prove the rollback finished.",
            ],
            "problems": ["task-scheduler", "course-schedule", "network-delay-time", "course-schedule-ii"],
        },
        "h1_title": "DevOps Engineer Roadmap for Beginners",
        "seo_title": "DevOps Engineer Roadmap – 5 to 6 Month Study Plan | ResuMate",
        "meta_desc": "Learn Linux, Docker, CI/CD and Kubernetes in order. Practice recovering from a failed deployment, verify the rollback and measure recovery time.",
        "tagline": "Follow a 24-week plan from Linux and Docker to Kubernetes. Finish with a rollback drill you can demonstrate in an interview.",
        "est_time": "5 – 6 Months",
        "overview": "When a deployment stalls, can you identify the failing check and show which version is still serving users? In your project log, distinguish the time spent restoring a release from the time customers experienced errors.",
        "reference": (
            "Kubernetes guide to rolling back a Deployment",
            "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment",
        ),
        "phases": [
            {
                "num": 1,
                "title": "Linux Systems & Networking Fundamentals",
                "badge": "Phase 1 · Foundation",
                "summary": "Weeks 1–4. Run a small HTTP service locally. Change its port and use the process list, listening sockets and logs to explain why a request fails.",
                "skills": [
                    {
                        "name": "Linux Administration & Bash",
                        "desc": "Systemd services, process management (htop, lsof), disk I/O, permissions, and shell automation.",
                        "tools": ["Bash", "systemd", "SSH", "Linux CLI"],
                        "interview_tip": "Be ready to troubleshoot high CPU load and identify zombie or leaking processes in Linux."
                    },
                    {
                        "name": "TCP/IP, DNS & Networking",
                        "desc": "HTTP/HTTPS protocols, TLS certificates, DNS records (A, CNAME, TXT), subnets, and firewalls.",
                        "tools": ["curl", "dig", "iptables", "Wireshark"],
                        "interview_tip": "Classic interview question: Explain step-by-step what happens when a user types a URL into a browser."
                    }
                ]
            },
            {
                "num": 2,
                "title": "Containers & Kubernetes Orchestration",
                "badge": "Phase 2 · Containers",
                "summary": "Weeks 5–10. Package the service in Docker, deploy it to a local Kubernetes cluster and return the image version in a response. Test a failing readiness check.",
                "skills": [
                    {
                        "name": "Docker & Container Security",
                        "desc": "Multi-stage builds, non-root users, vulnerability scanning, and Docker Compose environments.",
                        "tools": ["Docker", "Trivy", "Containerd"],
                        "interview_tip": "Explain why running Docker containers as root poses severe host security risks."
                    },
                    {
                        "name": "Kubernetes (K8s) Core",
                        "desc": "Pods, Deployments, Services, ConfigMaps, Secrets, Ingress, and Horizontal Pod Autoscaling (HPA).",
                        "tools": ["Kubernetes", "kubectl", "Helm"],
                        "interview_tip": "Explain how Kubernetes rolling updates maintain zero downtime during a deployment."
                    }
                ]
            },
            {
                "num": 3,
                "title": "Infrastructure as Code (IaC) & Cloud",
                "badge": "Phase 3 · Cloud Automation",
                "summary": "Weeks 11–16. Describe a test environment in Terraform. Review the plan with a teammate, change one variable and identify which resources would change before applying anything.",
                "skills": [
                    {
                        "name": "Terraform & OpenTofu",
                        "desc": "State management, remote backends with S3/DynamoDB locks, modules, and plan/apply workflows.",
                        "tools": ["Terraform", "OpenTofu"],
                        "interview_tip": "Discuss how Terraform state locking prevents conflicting concurrent infrastructure changes."
                    },
                    {
                        "name": "AWS Cloud Architecture",
                        "desc": "VPC networking, IAM least-privilege security, ECS/EKS compute, S3, and RDS Aurora.",
                        "tools": ["AWS IAM", "AWS VPC", "AWS EKS", "AWS S3"],
                        "interview_tip": "Design a multi-AZ highly available web architecture resilient to single datacenter failures."
                    }
                ]
            },
            {
                "num": 4,
                "title": "CI/CD Automation & Observability",
                "badge": "Phase 4 · SRE & Pipelines",
                "summary": "Weeks 17–24. Add a CI check for the service, rehearse a failed rollout locally and record the time to verify the restored version. Keep your test output with the runbook.",
                "skills": [
                    {
                        "name": "CI/CD Pipelines & GitOps",
                        "desc": "GitHub Actions workflows, automated testing gates, semantic versioning, and ArgoCD deployment.",
                        "tools": ["GitHub Actions", "ArgoCD"],
                        "interview_tip": "Describe GitOps: why storing infrastructure and deployment state in Git provides superior auditability."
                    },
                    {
                        "name": "Observability & APM",
                        "desc": "Metrics collection, OpenTelemetry distributed tracing, log aggregation, and SLO/SLA alerting.",
                        "tools": ["Prometheus", "Grafana", "OpenTelemetry", "Datadog"],
                        "interview_tip": "Explain the four golden signals of monitoring: Latency, Traffic, Errors, and Saturation."
                    }
                ]
            }
        ],
        "faqs": [
            {
                "q": "How do I measure a Kubernetes rollback in a portfolio project?",
                "a": "Suppose readiness fails at 10:00:00, you begin the rollback at 10:00:20 and verify the restored version on a replacement pod at 10:00:50. That is 50 seconds from detection and 30 seconds from the rollback command. Check client logs separately for any failed requests."
            },
            {
                "q": "Should I learn AWS or GCP first for DevOps?",
                "a": "Look at a few roles you plan to apply for. Pick one provider they use and learn how it handles identity, networks and logs. You can practise the rollback project locally without a paid cloud account."
            },
            {
                "q": "Is Kubernetes required for junior or entry-level DevOps roles?",
                "a": "Check the job description. Start by running a container and reading its logs. For roles that mention Kubernetes, show how a Service routes requests while a Deployment replaces pods."
            }
        ],
        "mindmap_root": {
            "name": "DevOps Engineer",
            "children": [
                {
                    "name": "Linux & Networking",
                    "children": [{"name": "Bash & Shell"}, {"name": "Systemd"}, {"name": "DNS & TCP/IP"}]
                },
                {
                    "name": "Containers & K8s",
                    "children": [{"name": "Docker Multi-stage"}, {"name": "Kubernetes Pods & Services"}, {"name": "Helm Charts"}]
                },
                {
                    "name": "IaC & AWS",
                    "children": [{"name": "Terraform State"}, {"name": "AWS VPC & IAM"}, {"name": "ECS / EKS"}]
                },
                {
                    "name": "CI/CD & SRE",
                    "children": [{"name": "GitHub Actions"}, {"name": "Prometheus & Grafana"}, {"name": "OpenTelemetry"}]
                }
            ]
        }
    },
    **PROJECT_TRACKS,
}


def get_all_tracks():
    return list(TRACKS_DATA.values())


def get_track_by_slug(slug: str):
    return TRACKS_DATA.get(slug.lower().strip())

