from fastapi.testclient import TestClient

import main


def test_healthz_ok():
    client = TestClient(main.app)
    resp = client.get('/healthz')
    assert resp.status_code == 200
    assert resp.json().get('status') == 'ok'


def test_public_pages():
    client = TestClient(main.app)
    assert client.get('/').status_code == 200
    assert client.get('/login').status_code == 200
    assert client.get('/signup').status_code == 200


def test_protected_redirect_when_logged_out():
    client = TestClient(main.app)
    resp = client.get('/account', follow_redirects=False)
    assert resp.status_code in (302, 303, 307)


def test_pricing_guest_and_demo_views_render_cleanly():
    client = TestClient(main.app)
    guest = client.get('/pricing', follow_redirects=False)
    assert guest.status_code == 200
    assert 'Essential Prep' in guest.text
    assert 'Full Career Accelerator' in guest.text
    assert 'Plan Comparison Matrix' in guest.text
    assert 'Current plan: Premium Active' not in guest.text
    assert 'Sign in to Upgrade' in guest.text

    demo = client.get('/pricing/demo', follow_redirects=False)
    assert demo.status_code == 200
    assert 'Preview Mode' in demo.text
    assert 'id="rzpPayBtn"' in demo.text
    assert 'Current plan: Premium Active' not in demo.text
