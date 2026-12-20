"""Automated tests for the Unit Converter API.

They run locally with `pytest` and automatically in the GitHub Actions pipeline.
"""

import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.converter import ConversionError, convert
from app.main import app

client = TestClient(app)


# ---------- Tests for the conversion logic (no web server involved) ----------

def test_convert_km_to_miles():
    assert convert("length", 5, "km", "mi") == pytest.approx(3.106856, rel=1e-6)


def test_convert_celsius_to_fahrenheit():
    assert convert("temperature", 100, "c", "f") == pytest.approx(212.0)


def test_convert_rejects_unknown_unit():
    with pytest.raises(ConversionError):
        convert("length", 1, "km", "parsec")


# ---------- Tests for the HTTP endpoints ----------

def test_health_returns_ok_and_owner():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["owner"] == "Omar Alchavaf"


def test_units_lists_all_categories():
    response = client.get("/units")
    assert response.status_code == 200
    assert set(response.json()) == {"length", "mass", "temperature"}


def test_convert_endpoint_success():
    response = client.get("/convert", params={"category": "length", "value": 5, "from": "km", "to": "mi"})
    assert response.status_code == 200
    assert response.json()["result"] == pytest.approx(3.106856)


def test_convert_endpoint_unknown_unit_returns_400():
    response = client.get("/convert", params={"category": "length", "value": 5, "from": "km", "to": "parsec"})
    assert response.status_code == 400


def test_convert_endpoint_below_absolute_zero_returns_400():
    response = client.get("/convert", params={"category": "temperature", "value": -300, "from": "c", "to": "k"})
    assert response.status_code == 400


def test_convert_endpoint_invalid_number_returns_422():
    response = client.get("/convert", params={"category": "length", "value": "abc", "from": "km", "to": "mi"})
    assert response.status_code == 422


def test_fault_injection_returns_clean_500(monkeypatch):
    # Turn fault injection fully on for this one test only.
    monkeypatch.setattr(main, "FAULT_RATE", 1.0)
    response = client.get("/convert", params={"category": "length", "value": 5, "from": "km", "to": "mi"})
    assert response.status_code == 500
    assert response.json() == {"detail": "internal server error"}


def test_metrics_endpoint_exposes_prometheus_metrics():
    client.get("/health")  # make sure at least one request was counted
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "http_request_duration_seconds_bucket" in response.text
    assert 'owner="Omar Alchavaf"' in response.text
