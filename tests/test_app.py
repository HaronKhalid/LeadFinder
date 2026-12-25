from fastapi.testclient import TestClient

from app.main import app
from app.services.discovery.normalizer import Normalizer
from app.services.enrichment.contact_extractor import ContactExtractor
from app.services.export.exporter import Exporter


def test_demo_pipeline_end_to_end():
    with TestClient(app) as client:
        job = client.post("/api/search", json={
            "query": "Dentists", "location": "Islamabad", "limit": 12, "provider": "mock",
        }).json()
        assert client.get(f"/api/search/{job['id']}").json()["status"] == "COMPLETED"

        leads = client.get("/api/leads?include_mock=true").json()
        assert leads
        assert client.get("/api/stats?include_mock=true").json()["total_businesses"] == len(leads)
        assert client.get("/api/stats").json()["total_businesses"] == 0

        for fmt in ("csv", "xlsx", "json"):
            export = client.post("/api/export", json={"format": fmt}).json()
            assert client.get(export["download_url"]).status_code == 200


def test_maps_url_gives_place_id_and_pin():
    url = ("https://www.google.com/maps/place/X/@33.1,73.1,17z/data="
           "!4m6!1s0x38dfbf:0x9a1b!3d33.7001!4d73.0502")
    record = Normalizer.normalize_record(
        {"name": "X", "google_maps_url": url, "place_id": "@33.1,73.1,17z", "country": "Pakistan"},
        "dentist", "Dallas", "local_scraper",
    )
    assert record["google_place_id"] == "0x38dfbf:0x9a1b"
    assert (record["latitude"], record["longitude"]) == (33.7001, 73.0502)
    assert record["country"] == "Pakistan"


def test_website_cleaning_keeps_identifying_parameters():
    assert Normalizer.clean_website("facebook.com/profile.php?id=5&utm_source=g") == \
        "https://facebook.com/profile.php?id=5"
    assert Normalizer.clean_website("https://www.google.com/maps/place/x") is None


def test_unsafe_scraped_values_are_neutralised():
    assert ContactExtractor.extract_socials(["javascript:alert(1)//facebook.com/x"]) == {}
    assert Exporter._safe_cell("=HYPERLINK(1)") == "'=HYPERLINK(1)"
    assert Exporter._safe_cell("+92 300 1234567") == "+92 300 1234567"


def test_city_comes_from_the_searched_location():
    assert Normalizer.extract_city_from_address("Sector G-9, Islamabad", "islamabad") == "Islamabad"
