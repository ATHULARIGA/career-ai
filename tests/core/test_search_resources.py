"""Verify the examples and downloads behind the search previews."""
import csv
import io
import json
import sqlite3
from collections import Counter
from contextlib import closing
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from core.config import PUBLIC_BASE_URL, Settings, _public_base_url
from main import app
from services.coding.coding_platform import DEFAULT_PROBLEMS
from services.roadmap.roadmap_tracks import TRACKS_DATA


def page(client, path):
    response = client.get(path)
    assert response.status_code == 200
    return BeautifulSoup(response.text, "html.parser")


def test_missing_public_origin_keeps_the_canonical_domain(monkeypatch):
    monkeypatch.delenv("TRUSTED_HOSTS", raising=False)
    monkeypatch.delenv("PUBLIC_BASE_URL", raising=False)
    monkeypatch.setenv("VERCEL_URL", "preview.example.com")
    assert _public_base_url() == "https://resumate.quest"
    assert "resumate.quest" in Settings.from_env().trusted_hosts
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://custom.example.com/")
    assert _public_base_url() == "https://custom.example.com"
    assert "custom.example.com" in Settings.from_env().trusted_hosts


def import_payments(db, source):
    db.execute("CREATE TABLE payments (attempt_id, order_id, week_start, attempt_time, category, status)")
    db.executemany(
        "INSERT INTO payments VALUES (:attempt_id, :order_id, :week_start, :attempt_time, :category, :status)",
        csv.DictReader(source),
    )


def test_run_sql_lesson_against_its_download():
    client = TestClient(app, follow_redirects=False)
    guide = page(client, "/resume/sql-project")
    link = guide.select_one("#dataset a[download]")["href"]
    graphs = [json.loads(s.string) for s in guide.select('script[type="application/ld+json"]')]
    dataset = next(g for g in graphs if g.get("@type") == "Dataset")
    assert dataset["distribution"]["contentUrl"] == PUBLIC_BASE_URL + link
    assert dataset["url"] == PUBLIC_BASE_URL + "/resume/sql-project#dataset"
    response = client.get(link)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(response.text)))
    assert len({row["attempt_id"] for row in rows}) == len(rows) == 120
    assert Counter(row["category"] for row in rows if row["status"] == "paid") == {
        "Fiction": 31, "Stationery": 32, "Textbooks": 51,
    }
    instructions, counts, retries, weekly = [code.text for code in guide.select("pre.rm-query code")]
    assert f".import {link.split('/')[-1]} payments" in instructions
    with closing(sqlite3.connect(":memory:")) as db:
        import_payments(db, io.StringIO(response.text))
        assert db.execute(counts).fetchone() == (120, 114, 114)
        assert [n for _, n in db.execute(weekly)] == [26, 31, 28, 29]
        duplicates = db.execute(retries).fetchall()
        assert len(duplicates) == 6
        assert all((n, paid) == (2, 1) for _, n, paid in duplicates)


def test_sql_challenge_reimports_only_the_revised_csv(tmp_path):
    client = TestClient(app)
    guide = page(client, "/resume/sql-project")
    lesson = guide.select_one("article")
    text = lesson.get_text(" ", strip=True)
    assert "pivot table source" in text
    assert "new, empty SQLite database" in text
    assert ".import revised.csv payments" in [code.text for code in lesson.select("p code")]
    _, counts, retries, _ = [code.text for code in lesson.select("pre.rm-query code")]
    original = client.get(lesson.select_one("#dataset a[download]")["href"]).text
    rows = list(csv.DictReader(io.StringIO(original)))
    failed, = [row for row in rows if row["order_id"] == "1031" and row["status"] == "failed"]
    failed["status"] = "paid"
    revised = tmp_path / "revised.csv"
    with revised.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    with closing(sqlite3.connect(":memory:")) as first, closing(sqlite3.connect(":memory:")) as second:
        import_payments(first, io.StringIO(original))
        with revised.open(newline="") as file:
            import_payments(second, file)
        assert second.execute(counts).fetchone() == (120, 114, 114)
        assert second.execute("SELECT COUNT(*) FROM payments WHERE status='paid'").fetchone() == (115,)
        assert ("1031", 2, 2) in second.execute(retries).fetchall()
        assert ("1031", 2, 1) in first.execute(retries).fetchall()


def test_fresher_template_is_a_public_editable_word_document():
    client = TestClient(app, follow_redirects=False)
    guide = page(client, "/resume/for-freshers")
    assert guide.select_one("#template")
    link = guide.select_one("article a[download]")["href"]
    assert link.endswith(".docx")
    response = client.get(link)
    assert response.status_code == 200
    with ZipFile(io.BytesIO(response.content)) as doc:
        root = ElementTree.fromstring(doc.read("word/document.xml"))
        assert not root.findall(".//{*}tbl")
        text = " ".join(root.itertext())
        assert all(s in text for s in ("[Your full name]", "Education", "Technical skills", "Projects"))
    for path in ("/resume/for-freshers", "/roadmap/data-analyst/resume-examples", "/interview/for-freshers"):
        assert page(client, path).find("a", href="/resume/sql-project")


@pytest.mark.parametrize("slug", TRACKS_DATA)
def test_roadmap_labels_track_the_actual_learning_path(slug):
    client = TestClient(app)
    track = TRACKS_DATA[slug]
    card = page(client, "/roadmap").select_one(f'article[data-slug="{slug}"]')
    guide = page(client, "/roadmap/" + slug)
    for container in (card, guide):
        stats = container.select_one(".rm-stats-grid")
        assert track["phases"][0]["skills"][0]["name"] in stats.text
        assert track["phases"][-1]["skills"][-1]["name"] in stats.text
    if "reference" in track:
        assert guide.find("a", href=track["reference"][1])
    if slug == "devops-engineer":
        assert all(s in guide.select_one(".rm-phases").text for s in ("Weeks 1–4", "Weeks 5–10", "Weeks 11–16", "Weeks 17–24"))
        assert "10:00:50" in guide.select_one(".rm-faq").text


def test_public_problems_format_code_and_bullets_like_the_editor():
    client = TestClient(app)
    for problem in DEFAULT_PROBLEMS:
        if "`" in problem["description"]:
            detail = page(client, "/coding/problems/" + problem["id"])
            statement = detail.select_one('[aria-labelledby="problem-statement"]')
            assert statement.select_one("code.lc-prose-code")
            assert "`" not in statement.text and "**" not in statement.text
    fizz = page(client, "/coding/problems/fizzbuzz")
    assert len(fizz.select("ul.lc-desc-list li")) == 4
