# Tier Decision Sheet (`TIER_REVIEW.md`)

Every topic whose tier differs between `blueprints_blind` (`blind`), `blueprints_blind2` (`blind2`, for SQL/React/AWS/System Design), and `_tier_proposal_v2.json` (`v2`). Sorted with `must`-in-either-pass first. No tiers have been merged.

## Backlog Size: Union vs Intersection Rules

- **(a) Union**: topic is `must` if **any** pass (`blind`, `blind2`, `v2`) says `must`.
- **(b) Intersection**: topic is `must` only if **all** passes agree it is `must`.
- "Needing Work" counts `must` topics without a `yes` verdict in `_verdicts.json` (`partly` or unmapped).

| Tech | Union Must Topics | Union Must Needing Work | Intersection Must Topics | Intersection Must Needing Work |
|---|---:|---:|---:|---:|
| SQL | 15 | 4 | 8 | 2 |
| React | 15 | 5 | 10 | 3 |
| AWS | 15 | 8 | 9 | 3 |
| System Design | 15 | 4 | 10 | 4 |
| Django | 12 | 3 | 7 | 2 |
| Docker | 10 | 2 | 8 | 1 |
| FastAPI | 12 | 4 | 8 | 3 |
| Git | 9 | 2 | 7 | 2 |
| GraphQL | 9 | 1 | 7 | 1 |
| Kafka | 8 | 2 | 7 | 2 |
| Kubernetes | 10 | 1 | 7 | 1 |
| MongoDB | 9 | 1 | 5 | 0 |
| Node.js | 9 | 2 | 6 | 1 |
| Redis | 11 | 1 | 6 | 0 |
| TypeScript | 10 | 1 | 8 | 1 |

## Topics With Tier Disagreements (79 topics)

| Tech | Topic ID | Topic Title | `blind` | `blind2` | `v2` | Reason(s) | Decision |
|---|---|---|---|---|---|---|---|
| AWS | `aws-dynamodb-modeling` | DynamoDB single-table design, partition/sort keys, GSIs, and hot partitions | must | advanced | advanced | v2: Single-table design, GSIs, and hot-partition mitigation differentiate senior AWS engineers. | |
| AWS | `aws-kms-envelope` | KMS customer-managed keys, envelope encryption, and key rotation | must | must | advanced | v2: Envelope encryption (DEK/KEK) and KMS key policies differentiate senior cloud architects. | blind2: Hiring-manager pass tier. | |
| AWS | `aws-lambda-execution` | Lambda execution environment, cold starts, concurrency limits, and SnapStart | must | common | common | v2: Cold starts and SnapStart are asked often for serverless roles, less universally for container roles. | |
| AWS | `aws-multi-az-dr` | Multi-AZ high availability and Multi-Region DR (RPO/RTO patterns) | must | advanced | advanced | v2: Multi-region DR with RPO/RTO tradeoffs differentiates senior architects (Multi-AZ HA alone is baseline). | |
| AWS | `aws-secrets-ssm` | Secrets Manager (auto-rotation) vs SSM Parameter Store | must | must | common | v2: Secrets Manager vs SSM Parameter Store is a common operational comparison, rarely a round-ender. | blind2: Hiring-manager pass tier. | |
| AWS | `aws-sqs-dlq-visibility` | SQS visibility timeout, long polling, and dead-letter queue handling | must | common | common | v2: Visibility timeout and DLQs are common follow-ups once SQS vs SNS is chosen. | |
| Django | `dj-atomic-locking` | F() expressions, select_for_update(), and transaction.atomic() | must | n/a | advanced | v2: F() expressions and select_for_update() lock semantics differentiate senior backend engineers. | |
| Django | `dj-field-null-blank` | Model fields: null=True vs blank=True, indexes, and constraints | must | n/a | common | v2: null=True vs blank=True is classic Django trivia; weak recall hurts but does not fail. | |
| Django | `dj-migrations-zerodowntime` | Migrations internals, squashing, and zero-downtime expand/contract changes | must | n/a | advanced | v2: Zero-downtime expand/contract migrations and table-lock avoidance differentiate senior Django engineers. | |
| Django | `dj-qs-methods` | len(qs) vs qs.count() vs qs.exists() and iterator() memory usage | must | n/a | common | v2: len(qs) vs count() vs exists() is a common ORM optimization follow-up. | |
| Django | `dj-wsgi-asgi` | WSGI (Gunicorn) vs ASGI (Uvicorn/Daphne) and async views/ORM caveats | must | n/a | common | v2: WSGI vs ASGI and async ORM caveats are asked often, rarely failing a Django round alone. | |
| Docker | `docker-compose-prod` | Docker Compose networking, depends_on healthchecks, and profiles | must | n/a | common | v2: Compose healthchecks and profiles are common dev/CI topics rather than production fail criteria. | |
| Docker | `docker-overlayfs-cow` | Union filesystems (OverlayFS), immutable layers, and copy-on-write | must | n/a | common | v2: OverlayFS lowerdir/upperdir CoW internals are asked often, though missing exact layer names rarely fails. | |
| FastAPI | `fa-db-session-async` | Per-request DB sessions (async SQLAlchemy), pooling, and session leaks | must | n/a | advanced | v2: Async SQLAlchemy session lifecycle, pooling, and leak prevention differentiate senior FastAPI engineers. | |
| FastAPI | `fa-params-validation` | Path, query, header, and cookie parameters with Annotated constraints | must | n/a | common | v2: Path/query Annotated constraints are routine syntax rather than a fail-the-round concept. | |
| FastAPI | `fa-routers-structure` | APIRouter modularization, versioning, and domain-driven layout | must | n/a | common | v2: APIRouter layout is standard project structure rather than a round-ending concept. | |
| FastAPI | `fa-testing-overrides` | TestClient vs httpx AsyncClient and app.dependency_overrides | must | n/a | common | v2: TestClient and dependency_overrides are asked often, though weak recall rarely fails alone. | |
| Git | `git-fetch-pull` | git fetch vs git pull (--rebase vs --ff-only) and remote tracking | must | n/a | common | v2: fetch vs pull is a junior/mid baseline check that rarely fails a senior round. | |
| Git | `git-reflog-recovery` | git reflog, fsck, and recovering lost commits or deleted branches | must | n/a | common | v2: Reflog recovery is a frequent rescue question; weak recall hurts but rarely fails. | |
| GraphQL | `gql-errors-modeling` | Transport 200 + errors[] vs typed union/payload error modeling | must | n/a | common | v2: 200 + errors[] vs typed union payloads is a common schema-design follow-up. | |
| GraphQL | `gql-schema-evolution` | Evolving schemas without breaking clients (@deprecated, additive changes) | must | n/a | common | v2: Additive evolution and @deprecated telemetry are common API lifecycle topics. | |
| Kafka | `kafka-vs-brokers` | Kafka vs RabbitMQ vs SQS architectural tradeoffs | must | n/a | common | v2: Kafka vs RabbitMQ vs SQS is a common architecture comparison rather than a deep Kafka fail point. | |
| Kubernetes | `k8s-control-plane` | Control plane (API server, etcd, scheduler, controller-manager) and kubelet/kube-proxy | must | n/a | common | v2: Reciting every control-plane component is asked often; partial recall hurts rather than fails. | |
| Kubernetes | `k8s-workload-selection` | Deployment vs StatefulSet vs DaemonSet vs Job/CronJob | must | n/a | common | v2: Deployment vs StatefulSet vs DaemonSet vs Job is a common workload-modeling question. | |
| Kubernetes | `k8s-zero-downtime` | RollingUpdate maxSurge/maxUnavailable, preStop hooks, terminationGracePeriodSeconds, and PDBs | must | n/a | advanced | v2: Coordinating maxUnavailable, preStop sleep, SIGTERM draining, and PDBs differentiates senior K8s engineers. | |
| MongoDB | `mongo-aggregation-opt` | Aggregation pipeline stages, $match/$sort pushdown, and allowDiskUse | must | n/a | common | v2: Aggregation $match/$sort pushdown and allowDiskUse are common tuning follow-ups. | |
| MongoDB | `mongo-bson-wiredtiger` | BSON types, ObjectId structure, and WiredTiger concurrency/compression | must | n/a | common | v2: BSON types and ObjectId byte layout are common trivia; WiredTiger internals are deeper. | |
| MongoDB | `mongo-read-write-concern` | WriteConcern (w:majority), ReadConcern (local/majority/linearizable), and readPreference | must | n/a | advanced | v2: WriteConcern/ReadConcern/linearizable tradeoffs differentiate senior MongoDB engineers. | |
| MongoDB | `mongo-sharding-keys` | Sharded cluster topology (mongos, config servers) and shard key selection | must | n/a | advanced | v2: Shard key cardinality, scatter-gather avoidance, and chunk balancing differentiate senior MongoDB engineers. | |
| Node.js | `node-cjs-esm` | CommonJS vs ES Modules, dual-package hazard, and top-level await | must | n/a | common | v2: CommonJS vs ESM is asked often, rarely a sole round-failer. | |
| Node.js | `node-promise-combinators` | Promise.all, allSettled, race, any, and unhandled rejection traps | must | n/a | common | v2: Promise.all vs allSettled vs race vs any is a common warm-up rather than a senior fail point. | |
| Node.js | `node-v8-gc-leaks` | V8 heap (New/Old Space), GC pauses, and debugging memory leaks via heap snapshots | must | n/a | advanced | v2: V8 New/Old Space GC and heap-snapshot leak diagnosis differentiate senior Node engineers. | |
| React | `react-controlled-forms` | Controlled vs uncontrolled inputs, refs, and form validation tradeoffs | must | common | common | v2: Controlled vs uncontrolled forms is a standard mid-level topic; weak recall hurts but rarely fails. | |
| React | `react-error-suspense` | Error Boundaries, Suspense boundaries, and streaming SSR | must | common | common | v2: Error Boundaries and Suspense are asked often; streaming SSR details are a deeper follow-up. | |
| React | `react-profiler-debugging` | Diagnosing slow renders with React DevTools Profiler and flamegraphs | must | common | common | v2: Profiler flamegraph debugging is a common performance follow-up rather than universal fail criteria. | |
| React | `react-server-components` | React Server Components (RSC), server actions, and client/server bundle boundaries | common | must | advanced | v2: RSC execution boundaries and server actions differentiate senior full-stack React engineers. | blind2: Hiring-manager pass tier. | |
| React | `react-xss-security` | XSS risks (dangerouslySetInnerHTML, javascript: URLs) and safe escaping | must | common | must | v2: Kept at original blind tier. | blind2: Hiring-manager pass tier. | |
| Redis | `redis-cluster-slots` | Redis Cluster 16384 hash slots, hash tags, resharding, and hot-key mitigation | must | n/a | advanced | v2: 16,384 hash slots, hash tags, resharding, and hot-key mitigation differentiate senior Redis engineers. | |
| Redis | `redis-eviction-ttl` | maxmemory eviction policies (allkeys-lru, lfu, volatile-*) and active/lazy expiration | must | n/a | common | v2: Eviction policies and active/lazy expiration are common tuning questions. | |
| Redis | `redis-locks-lua` | Distributed locks (SET NX PX + token), Redlock controversy, and atomic Lua scripts | must | n/a | advanced | v2: Safe distributed locks (SET NX PX + Redlock controversy) and atomic Lua differentiate senior engineers. | |
| Redis | `redis-pipeline-multi` | Pipelining vs MULTI/EXEC transactions vs Lua atomicity and rate limiting | must | n/a | common | v2: Pipelining vs MULTI/EXEC vs Lua is a common atomicity follow-up. | |
| Redis | `redis-replication-sentinel` | Async replication, replication backlog, and Sentinel automatic failover | must | n/a | common | v2: Async replication and Sentinel failover are common HA questions. | |
| SQL | `sql-covering-index-only` | Covering indexes, index-only scans, and heap fetch avoidance | must | common | common | v2: Index-only scans are a common optimization follow-up rather than baseline fail criteria. | |
| SQL | `sql-cte-recursive` | Non-recursive vs recursive CTEs, subqueries, and temp tables | must | common | must | v2: Kept at original blind tier. | blind2: Hiring-manager pass tier. | |
| SQL | `sql-dml-ddl-truncate` | DELETE vs TRUNCATE vs DROP and cascading referential actions | must | common | common | v2: DELETE vs TRUNCATE vs DROP is routine trivia; weak cascading detail hurts rather than fails. | |
| SQL | `sql-explain-diagnostics` | Reading EXPLAIN/EXPLAIN ANALYZE plans and fixing bad cardinality estimates | must | advanced | advanced | v2: Interpreting EXPLAIN ANALYZE nodes and fixing bad cardinality estimates differentiates senior engineers. | |
| SQL | `sql-logical-order` | Logical query evaluation order (FROM through LIMIT) | must | common | common | v2: Useful mental model, but missing exact clause order rarely fails a round if queries are written correctly. | |
| SQL | `sql-n-plus-one-orm` | N+1 query patterns in ORMs and set-based batching | common | must | common | v2: Kept at original blind tier. | blind2: Hiring-manager pass tier. | |
| SQL | `sql-normalization-forms` | 1NF through BCNF normalization vs intentional denormalization | must | common | must | v2: Kept at original blind tier. | blind2: Hiring-manager pass tier. | |
| System Design | `sd-interview-structure` | Structured 45-minute system design flow (requirements, API, high-level, deep dives) | must | common | common | v2: Meta-framework for pacing the interview rather than a technical concept that fails on its own. | |
| System Design | `sd-news-feed` | Social feed: fan-out on write vs read and celebrity hybrid model | must | common | common | v2: Fan-out on write vs read is a common case study rather than universal fail criteria. | |
| System Design | `sd-realtime-transport` | WebSockets vs Server-Sent Events (SSE) vs Long Polling | must | common | common | v2: WebSockets vs SSE vs Long Polling is situational to real-time prompts. | |
| System Design | `sd-sli-slo-sla` | Availability vs reliability, nines math, and SLI / SLO / error budgets | must | common | common | v2: SLI/SLO/error budgets are asked often in reliability follow-ups, rarely failing a design round alone. | |
| System Design | `sd-url-shortener` | URL shortener: key generation, read-heavy caching, and analytics | must | common | common | v2: Classic warm-up case study rather than a core distributed-systems primitive. | |
| TypeScript | `ts-enums-unions` | enum (const/numeric/string) vs string literal unions and as const | must | n/a | common | v2: enum vs string literal unions and as const is common style/bundle trivia. | |
| TypeScript | `ts-interface-type` | interface vs type aliases, declaration merging, and performance tradeoffs | must | n/a | common | v2: interface vs type and declaration merging is a classic mid-level question. | |
| AWS | `aws-autoscaling` | Auto Scaling policies, target tracking, and Spot vs On-Demand vs Savings Plans | common | missing | common | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| AWS | `aws-step-functions` | Step Functions (Standard vs Express) for distributed orchestration | advanced | missing | advanced | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| Docker | `docker-distroless-sbom` | Distroless/scratch images, CVE scanning, SBOMs, and image signing | common | n/a | advanced | v2: Distroless/scratch images, SBOMs, and image signing differentiate senior platform engineers. | |
| Git | `git-filter-repo-secrets` | Purging leaked secrets/large files with git filter-repo and BFG | common | n/a | advanced | v2: History rewriting with filter-repo/BFG for leaked secrets differentiates senior maintainers. | |
| Git | `git-objects-dag` | Git object model (blob, tree, commit, tag), SHA-1/SHA-256, and the DAG | common | n/a | advanced | v2: Git's content-addressable object model (blob/tree/commit/DAG) differentiates senior engineers. | |
| GraphQL | `gql-federation-stitching` | Apollo Federation (subgraphs, entities, @key) vs schema stitching | common | n/a | advanced | v2: Apollo Federation subgraphs/@key vs stitching differentiates senior API architects. | |
| Kafka | `kafka-eos-transactions` | Exactly-Once Semantics (EOS), transactional producers, and read_committed | common | n/a | advanced | v2: Exactly-Once Semantics, transactional producers, and read_committed differentiate senior Kafka engineers. | |
| Kafka | `kafka-rebalancing` | Eager vs CooperativeStickyAssignor rebalancing and static membership | common | n/a | advanced | v2: Eager vs CooperativeStickyAssignor and static membership internals differentiate senior Kafka engineers. | |
| Node.js | `node-high-concurrency` | Scaling to 100k+ connections: socket limits, keep-alive, and stateless horizontal scaling | common | n/a | advanced | v2: Scaling to 100k+ connections with socket limits and keep-alive differentiates senior engineers. | |
| React | `react-compiler-internals` | React Compiler automatic memoization and rules of React purity | advanced | missing | advanced | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| React | `react-concurrent-transitions` | useTransition, useDeferredValue, and keeping UI responsive under load | common | advanced | advanced | v2: useTransition/useDeferredValue scheduling internals differentiate senior React engineers. | |
| React | `react-external-store` | useSyncExternalStore and tearing prevention in concurrent rendering | advanced | missing | advanced | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| SQL | `sql-lateral-joins` | Correlated subqueries vs LATERAL / CROSS APPLY joins | advanced | missing | advanced | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| SQL | `sql-locking-deadlocks` | Shared vs exclusive locks, deadlock detection, and optimistic vs pessimistic locking | common | advanced | advanced | v2: Analyzing lock modes, deadlocks, and optimistic vs pessimistic locking differentiates senior engineers. | |
| SQL | `sql-temporal-scd` | Slowly changing dimensions, soft deletes, and temporal tables | common | missing | common | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| SQL | `sql-views-matviews` | Standard views vs materialized views and refresh strategies | common | missing | common | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| System Design | `sd-chat-presence` | Real-time chat & presence system at millions of concurrent connections | common | advanced | common | v2: Kept at original blind tier. | blind2: Hiring-manager pass tier. | |
| System Design | `sd-crdts-clocks` | Logical clocks (Lamport/Vector), conflict resolution, and CRDTs | advanced | missing | advanced | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| System Design | `sd-distributed-lock` | Distributed locking & lease service (fencing tokens, clock skew) | advanced | missing | advanced | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| System Design | `sd-distributed-tracing` | Distributed tracing, tail sampling, and correlation IDs at scale | advanced | missing | advanced | v2: Kept at original blind tier. | blind2: Omitted in hiring-manager pass. | |
| System Design | `sd-distributed-tx` | Distributed transactions: 2PC vs Saga (orchestration vs choreography) | common | advanced | advanced | v2: 2PC vs Saga and compensating actions differentiate senior distributed-systems candidates. | |
| TypeScript | `ts-mapped-conditional` | Mapped types (key remapping), conditional types, infer, and distributive unions | common | n/a | advanced | v2: Mapped types, conditional infer, and distributive unions differentiate senior TypeScript engineers. | |
| TypeScript | `ts-template-literals` | Template literal types for typed routes, event names, and CSS/SQL DSLs | common | n/a | advanced | v2: Template literal types for typed DSLs/routes differentiate senior TypeScript engineers. | |
