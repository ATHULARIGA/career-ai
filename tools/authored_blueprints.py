"""
Hand-authored blueprints, written from an interviewer's perspective and NOT derived from existing cards.

Each topic: (id, title, tier, level, weight)
  tier   in must / common / advanced
  level  in junior / mid / senior
  weight 1-10, how often it comes up

Workflow for reviewers: edit this file, run tools/convert_decks.py, then tools/coverage_report.py
to see which topics still have no card.
"""

AUTHORED = {
    "postgresql": {
        "version": "2026-12",
        "areas": [
            ("fundamentals", "Fundamentals", [
                ("pg-sql-core", "Joins, aggregates, window functions and CTEs", "must", "junior", 9),
                ("pg-constraints", "Constraints and keys (PK, FK, UNIQUE, CHECK)", "must", "junior", 8),
                ("pg-datatypes", "Choosing data types (timestamptz, numeric, text, uuid, identity)", "common", "junior", 6),
                ("pg-jsonb", "JSONB vs relational modelling", "common", "mid", 6),
            ]),
            ("internals", "Internals", [
                ("pg-mvcc", "MVCC and tuple visibility", "must", "mid", 9),
                ("pg-isolation", "Transaction isolation levels and anomalies", "must", "mid", 9),
                ("pg-wal", "WAL, checkpoints and durability", "must", "mid", 8),
                ("pg-vacuum", "VACUUM, bloat and transaction ID wraparound", "must", "senior", 8),
                ("pg-update-hot", "What UPDATE does physically (HOT updates, fillfactor)", "common", "senior", 7),
            ]),
            ("indexing", "Indexing and query performance", [
                ("pg-index-types", "Index types: B-tree, GIN, GiST, BRIN, partial", "must", "mid", 9),
                ("pg-composite-covering", "Composite and covering indexes (leftmost prefix, INCLUDE)", "must", "mid", 8),
                ("pg-explain", "Reading EXPLAIN (ANALYZE, BUFFERS)", "must", "mid", 9),
                ("pg-planner-stats", "Planner statistics, ANALYZE and join algorithms", "common", "senior", 7),
                ("pg-pagination", "Keyset vs OFFSET pagination", "common", "mid", 6),
            ]),
            ("concurrency", "Concurrency and locking", [
                ("pg-locking", "Row locks, SELECT FOR UPDATE and SKIP LOCKED", "common", "mid", 7),
                ("pg-deadlocks", "Deadlocks: causes, detection, prevention", "common", "mid", 7),
                ("pg-advisory-locks", "Advisory locks", "advanced", "senior", 4),
            ]),
            ("operations", "Operations and reliability", [
                ("pg-pooling", "Connection pooling and PgBouncer", "must", "mid", 8),
                ("pg-replication", "Streaming replication, failover and read replicas", "must", "senior", 8),
                ("pg-backup-pitr", "Backups and point-in-time recovery", "must", "mid", 8),
                ("pg-monitoring", "Finding slow queries (pg_stat_statements, logs, pg_stat views)", "must", "mid", 7),
                ("pg-migrations", "Zero-downtime schema migrations", "common", "senior", 7),
                ("pg-partitioning", "Declarative partitioning vs sharding", "common", "senior", 7),
                ("pg-config-tuning", "Key configuration (shared_buffers, work_mem, max_connections)", "common", "mid", 6),
            ]),
            ("security", "Security", [
                ("pg-security", "Roles, RLS, TLS and SQL injection", "must", "mid", 7),
            ]),
            ("ecosystem", "Ecosystem and trade-offs", [
                ("pg-extensions", "Extensions (pg_trgm, PostGIS, pgvector)", "common", "mid", 5),
                ("pg-vs-others", "When to choose PostgreSQL vs MySQL or MongoDB", "common", "mid", 6),
            ]),
        ],
    },
    "python": {
        "version": "2026-12",
        "areas": [
            ("language-core", "Language core", [
                ("py-types-mutability", "Mutability, identity vs equality, copying, mutable defaults", "must", "junior", 9),
                ("py-data-structures", "Built-in data structures and their complexity", "must", "junior", 8),
                ("py-exceptions", "Exceptions and error handling patterns", "must", "junior", 8),
                ("py-iterators-generators", "Iterators, generators and lazy evaluation", "must", "mid", 8),
                ("py-functions-args", "Functions: *args/**kwargs, scope, closures", "must", "mid", 8),
                ("py-decorators", "Decorators and functools", "must", "mid", 8),
                ("py-data-model", "Data model and dunder methods", "must", "mid", 8),
                ("py-oop-mro", "Inheritance, MRO and super()", "must", "mid", 8),
                ("py-context-managers", "Context managers and resource lifecycle", "common", "mid", 7),
                ("py-typing", "Type hints, Protocol and static checking", "common", "mid", 7),
                ("py-dataclasses", "dataclasses, attrs and Pydantic models", "common", "mid", 6),
                ("py-descriptors-meta", "Descriptors and metaclasses", "advanced", "senior", 5),
                ("py-packaging", "Modules, packaging and virtual environments", "common", "mid", 6),
            ]),
            ("runtime", "Runtime and concurrency", [
                ("py-gil-concurrency", "GIL and choosing threads vs processes vs asyncio", "must", "mid", 9),
                ("py-asyncio", "asyncio event loop, tasks and pitfalls", "must", "mid", 9),
                ("py-memory-gc", "Memory management, reference counting and GC", "common", "senior", 7),
                ("py-profiling", "Profiling and performance tuning", "common", "mid", 7),
            ]),
            ("quality", "Quality and tooling", [
                ("py-testing", "Testing with pytest (fixtures, parametrize, mocking)", "must", "mid", 8),
                ("py-logging-debugging", "Logging and debugging", "common", "mid", 6),
            ]),
            ("production", "Production", [
                ("py-security", "Secure serialization, subprocess and input handling", "common", "mid", 7),
                ("py-scaling", "Serving and scaling Python (WSGI/ASGI, workers, when to choose Python)", "common", "senior", 6),
            ]),
        ],
    },
}

# legacy card title substring -> (primary topic id, [extra topic ids it also covers])
TOPIC_MAP = {
    "postgresql": {
        "ACID, WAL & MVCC": ("pg-mvcc", ["pg-wal"]),
        "Indexing Strategies": ("pg-index-types", []),
        "EXPLAIN (ANALYZE, BUFFERS)": ("pg-explain", []),
        "VACUUM, Dead Tuples": ("pg-vacuum", []),
        "Connection Pooling": ("pg-pooling", []),
        "Explicit Locking": ("pg-locking", []),
        "Table Partitioning": ("pg-partitioning", []),
        "Streaming Replication": ("pg-replication", []),
        "Row-Level Security": ("pg-security", []),
        "JSONB vs Relational": ("pg-jsonb", []),
        "What happens under the hood when you run UPDATE": ("pg-update-hot", []),
        "prevent and resolve deadlocks": ("pg-deadlocks", []),
        "B-Tree vs Hash vs GIN": ("pg-index-types", []),
        "OFFSET pagination": ("pg-pagination", []),
        "UNION and UNION ALL": ("pg-sql-core", []),
        "zero-downtime schema migrations": ("pg-migrations", []),
    },
    "python": {
        "Global Interpreter Lock": ("py-gil-concurrency", []),
        "Asyncio Event Loop": ("py-asyncio", []),
        "Generators, Iterators": ("py-iterators-generators", []),
        "Decorators, Closures": ("py-decorators", []),
        "Data Structure Complexities": ("py-data-structures", []),
        "Memory Management & Garbage": ("py-memory-gc", []),
        "Context Managers & Resource": ("py-context-managers", []),
        "Descriptors, Properties": ("py-descriptors-meta", []),
        "Testing, Fixtures": ("py-testing", []),
        "Secure Serialization": ("py-security", []),
        "mutable default argument": ("py-types-mutability", []),
        "difference between == and is": ("py-types-mutability", []),
        "*args, **kwargs": ("py-functions-args", []),
        "MRO": ("py-oop-mro", []),
        "memory leak in a long-running": ("py-memory-gc", ["py-profiling"]),
        "choose Python over Go": ("py-scaling", []),
    },
}
