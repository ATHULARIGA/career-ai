from bs4 import BeautifulSoup
from fastapi.testclient import TestClient

from core.app import init_all_tables
from main import app
from services.roadmap.roadmap_tracks import get_all_tracks


def test_each_roadmap_has_its_own_controls(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "roadmaps.sqlite"))
    init_all_tables()
    client = TestClient(app, follow_redirects=False)

    def check_controls(path, expected_maps):
        response = client.get(path)
        assert response.status_code == 200
        page = BeautifulSoup(response.text, "html.parser")
        assert page.select_one('script[src^="/static/roadmap-graph.js"]')
        assert {m["id"] for m in page.select(".rm-map")} == expected_maps
        ids = [button["id"] for button in page.select("button[data-action]")]
        assert len(ids) == len(set(ids))
        for canvas in page.select(".rm-map"):
            panel = canvas.parent
            controls = panel.select_one('[aria-label="Map controls"]')
            assert controls, (path, canvas["id"])
            assert {b["data-action"] for b in controls.select("button[data-action]")} == {
                "zoom-in", "zoom-out", "fit", "expand", "collapse"
            }
            assert {b["data-view"] for b in panel.select("button[data-view]")} == {"structured", "classic"}
            assert bool(controls.select_one("#btn-clear")) == (canvas["id"] == "rm-svg")

    check_controls("/career-map", {"example-map"})
    for track in get_all_tracks():
        check_controls("/roadmap/" + track["slug"], {"detail-svg"})

    signup = client.post("/signup", data={
        "full_name": "Roadmap Candidate",
        "email": "roadmap-controls@example.test",
        "password": "RoadmapTest123!",
        "confirm_password": "RoadmapTest123!",
    })
    assert signup.status_code == 303
    check_controls("/career-map", {"example-map", "rm-svg"})
