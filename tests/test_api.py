"""Automated versions of the proposal's Appendix III test cases.
Run with:  python -m pytest -v
Uses a temporary SQLite file so no PostgreSQL server is needed for testing."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import create_app  # noqa: E402
from scripts.init_db import init  # noqa: E402

def _ensure_model():
    """Tests that make predictions need a trained model; train one if it is missing."""
    import subprocess
    if not (ROOT / "ml" / "model.joblib").exists():
        subprocess.check_call([sys.executable, str(ROOT / "ml" / "train_model.py")], stdout=subprocess.DEVNULL)


_ensure_model()

GOOD = {"age": 52, "glucose": 160, "glucose_unit": "mg/dL", "glucose_type": "random", "systolic_bp": 138,
        "diastolic_bp": 88, "weight_kg": 90, "height_cm": 170, "family_history": True,
        "symptoms": ["increased_thirst"]}


@pytest.fixture()
def client(tmp_path):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    init(url, "admin", "Admin@12345")
    app = create_app({"DATABASE_URL": url, "TESTING": True})
    c = app.test_client()
    c.app = app
    return c


def login(c, u="admin", p="Admin@12345"):
    return c.post("/api/auth/login", json={"username": u, "password": p})


def new_patient(c):
    r = c.post("/api/patients", json={"full_name": "Test Patient", "sex": "female", "village": "Suam"})
    assert r.status_code == 201
    return r.get_json()["id"]


def test_01_login_valid(client):
    r = login(client)
    assert r.status_code == 200 and r.get_json()["user"]["role"] == "admin"
    assert client.get("/api/auth/me").status_code == 200


def test_02_login_invalid(client):
    assert login(client, p="wrong").status_code == 401


def test_03_register_patient(client):
    login(client)
    pid = new_patient(client)
    p = client.get(f"/api/patients/{pid}").get_json()["patient"]
    assert p["patient_code"] == f"SHC-{pid:05d}"


def test_04_incomplete_patient(client):
    login(client)
    r = client.post("/api/patients", json={"sex": "male"})
    assert r.status_code == 400 and "full_name" in r.get_json()["fields"]


def test_05_invalid_measurements(client):
    login(client)
    pid = new_patient(client)
    for bad in ({"glucose": 5000}, {"age": -3}, {"diastolic_bp": "abc"}, {"bmi": None, "weight_kg": None}):
        r = client.post("/api/predictions", json={**GOOD, "patient_id": pid, **bad})
        assert r.status_code == 400, bad


def test_06_07_predict_and_save(client):
    login(client)
    pid = new_patient(client)
    r = client.post("/api/predictions", json={**GOOD, "patient_id": pid})
    assert r.status_code == 201
    p = r.get_json()["prediction"]
    assert p["risk_level"] in ("low", "medium", "high") and 0 <= p["probability"] <= 1
    assert p["bmi"] == pytest.approx(31.1, abs=0.1)
    saved = client.get(f"/api/predictions?patient_id={pid}").get_json()["predictions"]
    assert len(saved) == 1


def test_08_retrieve_patient_record(client):
    login(client)
    pid = new_patient(client)
    client.post("/api/predictions", json={**GOOD, "patient_id": pid})
    p = client.get(f"/api/patients/{pid}").get_json()["patient"]
    assert p["full_name"] == "Test Patient" and p["assessments"] == 1


def test_09_unauthorised_access(client):
    for path in ("/api/patients", "/api/predictions", "/api/reports/summary", "/api/users"):
        assert client.get(path).status_code == 401
    login(client)
    client.post("/api/users", json={"username": "nurse1", "full_name": "Nurse One", "password": "Nurse@1234"})
    client.post("/api/auth/logout")
    login(client, "nurse1", "Nurse@1234")
    assert client.get("/api/users").status_code == 403  # worker cannot manage users


def test_10_report(client):
    login(client)
    pid = new_patient(client)
    client.post("/api/predictions", json={**GOOD, "patient_id": pid})
    s = client.get("/api/reports/summary").get_json()
    assert s["total_assessments"] == 1 and sum(s["by_risk"].values()) == 1
    csv_resp = client.get("/api/reports/export.csv")
    assert csv_resp.status_code == 200 and b"Test Patient" in csv_resp.data


def test_11_model_unavailable(client):
    login(client)
    pid = new_patient(client)
    client.app.predictor.path = Path("/nonexistent/model.joblib")
    client.app.predictor._bundle = None
    r = client.post("/api/predictions", json={**GOOD, "patient_id": pid})
    assert r.status_code == 503
    assert client.get("/api/predictions").get_json()["predictions"] == []  # nothing stored


def test_12_symptoms_saved_and_urgent(client):
    login(client)
    pid = new_patient(client)
    r = client.post("/api/predictions", json={**GOOD, "patient_id": pid,
                                              "symptoms": ["increased_thirst", "persistent_vomiting"]})
    p = r.get_json()["prediction"]
    assert set(p["symptoms"]) == {"increased_thirst", "persistent_vomiting"}
    assert p["urgent_referral"] is True and "DANGER" in p["advice"]


def test_mmol_conversion(client):
    login(client)
    pid = new_patient(client)
    r = client.post("/api/predictions", json={**GOOD, "patient_id": pid, "glucose": 7.0, "glucose_unit": "mmol/L"})
    assert r.get_json()["prediction"]["glucose_mgdl"] == pytest.approx(126.1, abs=0.2)


def test_user_management_and_password(client):
    login(client)
    assert client.post("/api/users", json={"username": "x", "full_name": "X", "password": "short"}).status_code == 400
    assert client.post("/api/auth/change-password",
                       json={"current_password": "Admin@12345", "new_password": "NewPass@123"}).status_code == 200
    client.post("/api/auth/logout")
    assert login(client, p="NewPass@123").status_code == 200


def test_login_lockout(client):
    for _ in range(5):
        assert login(client, p="wrong").status_code == 401
    r = login(client)  # even the correct password is refused while locked
    assert r.status_code == 429
