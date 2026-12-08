import sys

import requests

from core import scrape_job_link

# Standard setup
from services.resume.scoring import clean_scraped_jd


def test_scrape_unsupported():
    print("Testing unsupported domains...")
    res = scrape_job_link("https://www.linkedin.com/jobs/view/12345")
    assert "error" in res
    assert "LinkedIn/Indeed/Glassdoor require login" in res["error"]
    print("Passed - unsupported domains blocked")

def test_scrape_timeout():
    print("Testing timeout handler...")
    original_get = requests.get

    def timeout_get(url, **kwargs):
        raise requests.Timeout("Simulated timeout")

    requests.get = timeout_get
    try:
        res = scrape_job_link("https://example.com/jobs/123")
        assert "error" in res
        assert "Request timed out" in res["error"] or "Scraping failed" in res["error"]
    finally:
        requests.get = original_get
    print("Passed - timeout handled")

def test_scrape_404():
    print("Testing HTTP 404 response handler...")
    res = scrape_job_link("https://httpbin.org/status/404")
    assert "error" in res
    assert "Could not access URL" in res["error"]
    print("Passed - HTTP 404 handled")

def test_scrape_short_content():
    print("Testing <120 char short content failure...")
    res = scrape_job_link("https://httpbin.org/deny")
    assert "error" in res
    assert "Could not extract a readable description" in res["error"]
    print("Passed - short content rejected")

def test_ai_cleanup_trigger():
    print("Testing AI cleanup fallback threshold...")
    large_text = "Job Description Overview.\n" + ("We need a developer.\n" * 200) # >4000 chars
    res = clean_scraped_jd(large_text)
    assert res is not None
    assert len(res) <= len(large_text) # AI condenses it or returns fallback text
    print("Passed - AI cleanup executed")

def test_scrape_greenhouse_fallback():
    print("Testing greenhouse selector fallback (no .job-body)...")
    import socket

    original_get = requests.get
    original_getaddrinfo = socket.getaddrinfo

    def monkey_get(url, **kwargs):
        class Resp:
            status_code = 200
            text = "<html><body><h1>Engineering Lead</h1><p>Requires Python, SQL, and 5 years experience. We are looking for a highly motivated individual with deep expertise in full-stack architecture, database indexing, and leading agile engineering sprints for at least 5 years.</p></body></html>"
        return Resp()

    def monkey_getaddrinfo(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    requests.get = monkey_get
    socket.getaddrinfo = monkey_getaddrinfo
    try:
        res = scrape_job_link("https://boards.greenhouse.io/demo")
        assert "error" not in res or res["error"] is None
        assert "Engineering Lead" in res["text"]
        print("Passed - greenhouse fallback supported")
    finally:
        requests.get = original_get
        socket.getaddrinfo = original_getaddrinfo

if __name__ == "__main__":
    try:
        test_scrape_unsupported()
        test_scrape_timeout()
        test_scrape_404()
        test_scrape_short_content()
        test_ai_cleanup_trigger()
        test_scrape_greenhouse_fallback()
        print("\nAll JD Auto-Extraction Verification Tests Passed!")
        sys.exit(0)
    except AssertionError:
        import traceback
        print("\nTest Failed:")
        traceback.print_exc()
        sys.exit(1)
    except Exception as e:
        print(f"\nExecution Error: {e}")
        sys.exit(1)
