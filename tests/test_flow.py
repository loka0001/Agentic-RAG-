"""The care cycle, run offline with the rule-based fallbacks."""
import os

os.environ.pop("OPENAI_API_KEY", None)
os.environ.pop("GITHUB_TOKEN", None)
os.environ["PYTHON_DOTENV_DISABLED"] = "1"

import pytest
from fastapi.testclient import TestClient

from agents.mediator_agent import screen
from api.app import app
from schemas.risk_level import RiskLevel

client = TestClient(app)


def report(patient, symptoms):
    body = {"patient_info": {"age": 50}, "surgery_protocol": "knee arthroscopy", "symptoms": symptoms}
    response = client.post(f"/api/patients/{patient}/report", json=body)
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize(
    "text,level",
    [
        ("mild soreness", RiskLevel.LOW),
        ("no fever", RiskLevel.LOW),
        ("walked around campus", RiskLevel.LOW),
        ("fever and redness", RiskLevel.MODERATE),
        ("pus from the wound", RiskLevel.HIGH),
        ("I can't breathe", RiskLevel.CRITICAL),
        ("عندي ألم في الصدر", RiskLevel.CRITICAL),
    ],
)
def test_screen(text, level):
    assert screen(text) == level


def test_low_risk_is_delivered_at_once():
    assert report("low", "mild soreness")["status"] == "plan_delivered"


def test_risk_waits_for_the_doctor_and_is_kept_per_patient():
    assert report("a", "fever")["status"] == "doctor_review_required"
    assert report("b", "pus")["status"] == "doctor_review_required"
    done = client.post("/api/patients/a/doctor-feedback", json={"instructions": "Recheck tomorrow."}).json()
    assert done["status"] == "plan_delivered"
    assert done["decision"]["risk_level"] == "Moderate"
    assert done["decision"]["recovery_plan"]["steps"][-1]["instruction"] == "Recheck tomorrow."
    assert client.post("/api/patients/a/doctor-feedback", json={}).json()["status"] == "error"
    assert client.post("/api/patients/b/doctor-feedback", json={}).json()["decision"]["risk_level"] == "High"


def test_patient_follow_up_goes_back_to_review():
    report("c", "mild soreness")
    assert client.post("/api/patients/c/feedback", json={"confirmed": True}).json()["status"] == "unchanged"
    again = client.post("/api/patients/c/feedback", json={"notes_for_modification": "now I have chest pain"}).json()
    assert again["status"] == "doctor_review_required"
    assert again["decision"]["risk_level"] == "Critical"


def test_unknown_patient_is_not_given_someone_elses_case():
    assert client.post("/api/patients/nobody/feedback", json={"confirmed": True}).json()["status"] == "error"
