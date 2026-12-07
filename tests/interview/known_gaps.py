"""Ratchet: must-know topics that currently have no card in an authored blueprint. The list may only shrink."""

KNOWN_MUST_GAPS: dict[str, set[str]] = {
    "django": {"dj-custom-user-auth"},
    "fastapi": {"fa-middleware-lifespan"},
    "kafka": {"kafka-partitioning-ordering"},
    "kubernetes": {"k8s-configmaps-secrets"},
    "sql": {"sql-constraints-keys"},
    "system_design": {"sd-back-of-envelope", "sd-message-queues"},
}
