"""Assessment storage. Run python -m db.repositories.assessments before serverless rollout."""
from contextlib import closing

import db.backend as db


def ensure_assessments():
    with closing(db.get_conn()) as conn:
        _create_tables(conn)


def ensure_assessment_schema(conn):
    """Check a fresh request connection before any application writes."""
    cur = conn.cursor()
    if db.is_postgres():
        cur.execute("""SELECT to_regclass('interview_assessments'),
                              to_regclass('interview_assessment_questions'),
                              to_regclass('interview_assessment_attempts')""")
        if all(cur.fetchone()):
            return
        # Serialize concurrent cold starts before CREATE TABLE IF NOT EXISTS.
        cur.execute("SELECT pg_advisory_xact_lock(72418961)")
    else:
        cur.execute("""SELECT count(*) FROM sqlite_master WHERE type='table' AND name IN
                       ('interview_assessments','interview_assessment_questions','interview_assessment_attempts')""")
        if cur.fetchone()[0] == 3:
            return
    _create_tables(conn)


def _create_tables(conn):
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS interview_assessments (
        id TEXT PRIMARY KEY, owner_id BIGINT NOT NULL, title TEXT NOT NULL,
        settings TEXT NOT NULL, created BIGINT NOT NULL, expires BIGINT NOT NULL
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS interview_assessment_questions (
        assessment_id TEXT REFERENCES interview_assessments(id) ON DELETE CASCADE,
        position INTEGER NOT NULL, question TEXT NOT NULL, reference_text TEXT NOT NULL,
        PRIMARY KEY(assessment_id, position)
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS interview_assessment_attempts (
        id TEXT PRIMARY KEY, assessment_id TEXT NOT NULL REFERENCES interview_assessments(id) ON DELETE CASCADE,
        candidate_id BIGINT NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL,
        attempt_no INTEGER NOT NULL, consented BIGINT NOT NULL, deadline BIGINT NOT NULL,
        resume_text TEXT NOT NULL, answers TEXT NOT NULL DEFAULT '[]', submitted BIGINT,
        UNIQUE(assessment_id, candidate_id, attempt_no)
    )""")
    cur.execute("CREATE INDEX IF NOT EXISTS ia_owner ON interview_assessments(owner_id, created)")
    cur.execute("CREATE INDEX IF NOT EXISTS ia_candidate ON interview_assessment_attempts(candidate_id, consented)")
    if db.is_postgres():
        for table in ("interview_assessments", "interview_assessment_questions", "interview_assessment_attempts"):
            cur.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    conn.commit()


def rows(conn, query, *args):
    cur = conn.cursor()
    db.execute(cur, query, args)
    columns = [d[0] for d in cur.description]
    return [dict(zip(columns, row)) for row in cur.fetchall()]


def write(conn, query, *args):
    cur = conn.cursor()
    db.execute(cur, query, args)
    return cur.rowcount


if __name__ == "__main__":
    ensure_assessments()
