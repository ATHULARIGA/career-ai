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


def test_accessibility_landmarks_aria_and_names():
    from bs4 import BeautifulSoup
    from pathlib import Path

    client = TestClient(main.app)

    for path in ('/resume', '/interview', '/coding/problems', '/roadmap', '/book-call'):
        resp = client.get(path)
        assert resp.status_code == 200
        assert '&#34;page&#34;' not in resp.text
        soup = BeautifulSoup(resp.text, 'html.parser')
        active_nav = soup.select_one('.nav-links a.nav-active')
        assert active_nav is not None
        assert active_nav.get('aria-current') == 'page'

    problems_soup = BeautifulSoup(client.get('/coding/problems').text, 'html.parser')
    for heading in problems_soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6']):
        assert not heading.select('[role="status"]')

    roadmap_soup = BeautifulSoup(client.get('/roadmap').text, 'html.parser')
    for tools_box in roadmap_soup.select('.rm-tools[aria-label]'):
        assert tools_box.get('role') == 'group'
    for rm_link in roadmap_soup.select('a.rm-link[aria-label]'):
        visible = rm_link.get_text(' ', strip=True)
        assert rm_link['aria-label'].lower().startswith(visible.lower())

    book_soup = BeautifulSoup(client.get('/book-call').text, 'html.parser')
    for chip_row in book_soup.select('.bc-chip-row[aria-label]'):
        assert chip_row.get('role') == 'group'

    home_soup = BeautifulSoup(client.get('/').text, 'html.parser')
    stage = home_soup.select_one('#resumeScrollStage')
    assert stage is not None and not stage.has_attr('aria-label')

    resume_guest = BeautifulSoup(client.get('/resume').text, 'html.parser')
    panel_file = resume_guest.select_one('#panelFile')
    assert panel_file is not None and panel_file.name == 'div'
    file_input = resume_guest.select_one('#file')
    assert file_input is not None and not file_input.has_attr('aria-label')

    styles_css = (Path(__file__).resolve().parents[2] / 'static/styles.css').read_text(encoding='utf-8')
    assert 'a {\n  color: #0f4c81;\n}' in styles_css

    interactive_roles = {'button', 'link', 'tab', 'switch', 'menuitem', 'checkbox', 'radio', 'option'}
    audited_paths = (
        '/', '/resume', '/resume/demo', '/resume/demo/fix', '/interview',
        '/coding', '/coding/problems', '/coding/problems/two-sum-indices', '/coding/u/demo',
        '/roadmap', '/roadmap/python-developer', '/career-map',
        '/book-call', '/pricing', '/account/demo', '/login', '/signup', '/feedback',
        '/nonexistent-page-404',
    )
    for path in audited_paths:
        soup = BeautifulSoup(client.get(path).text, 'html.parser')
        for el in soup.find_all(['div', 'span', 'p', 'strong', 'em', 'i', 'b', 'code', 'small']):
            assert not ((el.has_attr('aria-label') or el.has_attr('aria-labelledby')) and not el.has_attr('role')), f'{path}: {el}'
        for el in soup.select('[aria-label]'):
            if el.name in ('input', 'select', 'textarea') or el.get('aria-hidden') == 'true':
                continue
            if el.name in ('a', 'button', 'summary') or el.get('role') in interactive_roles:
                vis = ' '.join(el.get_text(' ', strip=True).split()).lower()
                lbl = ' '.join(el['aria-label'].split()).lower()
                if vis and len(vis) > 1:
                    assert vis in lbl, f'{path}: {vis!r} not in {lbl!r}'
        headings = [int(h.name[1]) for h in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6']) if not h.has_attr('hidden')]
        if headings:
            assert headings[0] == 1, f'{path}: first heading h{headings[0]}'
            for a, b in zip(headings, headings[1:]):
                assert b - a <= 1, f'{path}: heading jump h{a} -> h{b}'
