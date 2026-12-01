"""
Canonical technology registry and extended alias tables (leaf data module).
"""

from typing import Any

TECH_REGISTRY: dict[str, dict[str, Any]] = {
    "fastapi": {
        "canonical": "FastAPI",
        "category": "Backend Framework",
        "aliases": ["fastapi", "fast-api", "fast api"],
    },
    "python": {
        "canonical": "Python",
        "category": "Programming Language",
        "aliases": ["python", "python3", "py"],
    },
    "react": {
        "canonical": "React",
        "category": "Frontend Framework",
        "aliases": ["react", "react.js", "reactjs"],
    },
    "postgresql": {
        "canonical": "PostgreSQL",
        "category": "Database",
        "aliases": ["postgresql", "postgres", "psql"],
    },
    "sql": {
        "canonical": "SQL",
        "category": "Database",
        "aliases": ["sql", "rdbms", "relational database"],
    },
    "docker": {
        "canonical": "Docker",
        "category": "DevOps & Containers",
        "aliases": ["docker", "containerization", "containers", "dockerfile"],
    },
    "kubernetes": {
        "canonical": "Kubernetes",
        "category": "Cloud & DevOps",
        "aliases": ["kubernetes", "k8s", "kubectl"],
    },
    "redis": {
        "canonical": "Redis",
        "category": "Caching & In-Memory",
        "aliases": ["redis", "in-memory cache"],
    },
    "aws": {
        "canonical": "AWS",
        "category": "Cloud Infrastructure",
        "aliases": ["aws", "amazon web services", "ec2", "s3", "lambda"],
    },
    "git": {
        "canonical": "Git",
        "category": "Developer Tools",
        "aliases": ["git", "github", "version control"],
    },
    "system_design": {
        "canonical": "System Design",
        "category": "Architecture",
        "aliases": ["system design", "distributed systems", "microservices"],
    },
    "kafka": {
        "canonical": "Apache Kafka",
        "category": "Messaging & Streaming",
        "aliases": ["kafka", "apache kafka", "event streaming"],
    },
    "nodejs": {
        "canonical": "Node.js",
        "category": "Backend Runtime",
        "aliases": ["node", "node.js", "nodejs"],
    },
    "typescript": {
        "canonical": "TypeScript",
        "category": "Programming Language",
        "aliases": ["typescript", "ts"],
    },
    "graphql": {
        "canonical": "GraphQL",
        "category": "API Technology",
        "aliases": ["graphql", "gql"],
    },
    "django": {
        "canonical": "Django",
        "category": "Backend Framework",
        "aliases": ["django", "django-rest-framework", "drf"],
    },
    "mongodb": {
        "canonical": "MongoDB",
        "category": "NoSQL Database",
        "aliases": ["mongodb", "mongo"],
    },
}

EXTENDED_TECH_ALIASES: dict[str, list[str]] = {
    "Apache Spark": ["apache spark", "pyspark", "spark"],
    "Apache Airflow": ["apache airflow", "airflow"],
    "Snowflake": ["snowflake"],
    "dbt": ["dbt", "data build tool"],
    "Terraform": ["terraform", "iac"],
    "Go": ["golang", "go"],
    "Rust": ["rust", "cargo"],
    "Java": ["java", "jvm"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp", ".net", "dotnet"],
    "Next.js": ["next.js", "nextjs"],
    "Vue.js": ["vue.js", "vuejs", "vue"],
    "Tailwind CSS": ["tailwind", "tailwindcss", "tailwind css"],
    "MySQL": ["mysql"],
    "Elasticsearch": ["elasticsearch", "elastic search", "opensearch"],
    "RabbitMQ": ["rabbitmq"],
    "Linux": ["linux", "ubuntu", "bash"],
    "GCP": ["gcp", "google cloud", "google cloud platform"],
    "Azure": ["azure", "microsoft azure"],
    "BigQuery": ["bigquery"],
    "Databricks": ["databricks"],
    "PyTorch": ["pytorch"],
    "TensorFlow": ["tensorflow"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Flask": ["flask"],
    "Spring Boot": ["spring boot", "springboot"],
    "GitHub Actions": ["github actions"],
    "CI/CD": ["ci/cd", "cicd"],
    "SQLite": ["sqlite"],
    "Fastly": ["fastly"],
    "Nginx": ["nginx"],
    "Jenkins": ["jenkins"],
}
