import csv
import io
from datetime import date

from flask import Blueprint, Response, current_app, jsonify, request

from .auth import admin_required, check_password_strength, hash_password, login_required
from .db import get_db, jsonable
from .ml_service import ModelUnavailable
from .validators import (SYMPTOMS, URGENT_SYMPTOMS, ValidationError, build_advice,
                         validate_assessment, validate_patient)

bp = Blueprint("api", __name__, url_prefix="/api")


# ---------------------------------------------------------------- health / model
@bp.get("/health")
def health():
    get_db().one("SELECT 1 AS ok")
    return jsonify(status="ok", date=date.today().isoformat())


@bp.get("/symptoms")
@login_required
def symptoms():
    return jsonify(symptoms=[{"key": k, "label": v, "urgent": k in URGENT_SYMPTOMS} for k, v in SYMPTOMS.items()])


@bp.get("/model/info")
@login_required
def model_info():
    return jsonify(current_app.predictor.info())


# ---------------------------------------------------------------- users (admin)
@bp.get("/users")
@admin_required
def list_users():
    rows = get_db().query("SELECT id, username, full_name, role, is_active, created_at FROM users ORDER BY id")
    return jsonify(users=[jsonable(r) for r in rows])


@bp.post("/users")
@admin_required
def create_user():
    d = request.get_json(silent=True) or {}
    errors = {}
    username = (d.get("username") or "").strip().lower()
    if len(username) < 3:
        errors["username"] = "At least 3 characters."
    if not (d.get("full_name") or "").strip():
        errors["full_name"] = "This field is required."
    role = d.get("role") or "health_worker"
    if role not in ("admin", "health_worker"):
        errors["role"] = "Invalid role."
    pw_err = check_password_strength(d.get("password"))
    if pw_err:
        errors["password"] = pw_err
    db = get_db()
    if not errors and db.one("SELECT id FROM users WHERE username = %s", (username,)):
        errors["username"] = "Username already exists."
    if errors:
        raise ValidationError(errors)
    uid = db.insert("INSERT INTO users (username, full_name, password_hash, role) VALUES (%s, %s, %s, %s)",
                    (username, d["full_name"].strip(), hash_password(d["password"]), role))
    return jsonify(id=uid), 201


@bp.patch("/users/<int:uid>")
@admin_required
def update_user(uid):
    d = request.get_json(silent=True) or {}
    db = get_db()
    if not db.one("SELECT id FROM users WHERE id = %s", (uid,)):
        return jsonify(error="User not found."), 404
    if uid == request.user["id"] and (d.get("is_active") is False or d.get("role") == "health_worker"):
        return jsonify(error="You cannot deactivate or demote your own account."), 400
    if d.get("role") and d["role"] not in ("admin", "health_worker"):
        return jsonify(error="Invalid role."), 400
    if d.get("password"):
        err = check_password_strength(d["password"])
        if err:
            return jsonify(error=err), 400
        db.execute("UPDATE users SET password_hash = %s WHERE id = %s", (hash_password(d["password"]), uid))
    for field in ("full_name", "role", "is_active"):
        if field in d:
            db.execute(f"UPDATE users SET {field} = %s WHERE id = %s", (d[field], uid))
    return jsonify(ok=True)


# ---------------------------------------------------------------- patients
PATIENT_LIST_SQL = """
SELECT p.*,
  (SELECT risk_level FROM predictions pr WHERE pr.patient_id = p.id ORDER BY pr.id DESC LIMIT 1) AS last_risk,
  (SELECT COUNT(*) FROM predictions pr WHERE pr.patient_id = p.id) AS assessments
FROM patients p
"""


@bp.get("/patients")
@login_required
def list_patients():
    q = (request.args.get("q") or "").strip().lower()
    sql, params = PATIENT_LIST_SQL, []
    if q:
        sql += " WHERE LOWER(p.full_name) LIKE %s OR LOWER(p.patient_code) LIKE %s"
        params += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY p.id DESC LIMIT 200"
    return jsonify(patients=[jsonable(r) for r in get_db().query(sql, params)])


@bp.post("/patients")
@login_required
def create_patient():
    data = validate_patient(request.get_json(silent=True) or {})
    db = get_db()
    pid = db.insert(
        "INSERT INTO patients (full_name, sex, date_of_birth, phone, village, created_by) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (data["full_name"], data["sex"], data["date_of_birth"], data["phone"], data["village"], request.user["id"]))
    code = f"SHC-{pid:05d}"
    db.execute("UPDATE patients SET patient_code = %s WHERE id = %s", (code, pid))
    return jsonify(id=pid, patient_code=code), 201


@bp.get("/patients/<int:pid>")
@login_required
def get_patient(pid):
    row = get_db().one(PATIENT_LIST_SQL + " WHERE p.id = %s", (pid,))
    if not row:
        return jsonify(error="Patient not found."), 404
    return jsonify(patient=jsonable(row))


@bp.put("/patients/<int:pid>")
@login_required
def update_patient(pid):
    db = get_db()
    if not db.one("SELECT id FROM patients WHERE id = %s", (pid,)):
        return jsonify(error="Patient not found."), 404
    d = validate_patient(request.get_json(silent=True) or {})
    db.execute("UPDATE patients SET full_name=%s, sex=%s, date_of_birth=%s, phone=%s, village=%s WHERE id=%s",
               (d["full_name"], d["sex"], d["date_of_birth"], d["phone"], d["village"], pid))
    return jsonify(ok=True)


# ---------------------------------------------------------------- predictions
PRED_SQL = """
SELECT pr.id, pr.patient_id, pr.probability, pr.risk_level, pr.predicted_label, pr.urgent_referral, pr.advice,
       pr.model_name, pr.model_version, pr.created_at, pr.measurement_id,
       p.full_name AS patient_name, p.patient_code,
       m.age, m.glucose_mgdl, m.glucose_type, m.systolic_bp, m.diastolic_bp, m.weight_kg, m.height_cm,
       m.bmi, m.family_history, u.full_name AS recorded_by
FROM predictions pr
JOIN patients p ON p.id = pr.patient_id
JOIN measurements m ON m.id = pr.measurement_id
LEFT JOIN users u ON u.id = pr.created_by
"""


def _attach_symptoms(db, rows):
    for r in rows:
        syms = db.query("SELECT symptom FROM reported_symptoms WHERE measurement_id = %s ORDER BY id",
                        (r["measurement_id"],))
        r["symptoms"] = [s["symptom"] for s in syms]
        r["family_history"] = bool(r["family_history"])
        r["urgent_referral"] = bool(r["urgent_referral"])
    return rows


@bp.post("/predictions")
@login_required
def create_prediction():
    data = validate_assessment(request.get_json(silent=True) or {})
    db = get_db()
    if not db.one("SELECT id FROM patients WHERE id = %s", (data["patient_id"],)):
        return jsonify(error="Patient not found."), 404

    # Run the model BEFORE writing anything: if the model service is down we
    # return an error instead of storing an unreliable/empty result (test case 11).
    try:
        result = current_app.predictor.predict(data["age"], data["glucose_mgdl"], data["diastolic_bp"],
                                               data["bmi"], data["family_history"])
    except ModelUnavailable as exc:
        return jsonify(error=str(exc)), 503

    urgent = bool(set(data["symptoms"]) & URGENT_SYMPTOMS)
    advice = build_advice(result["risk_level"], urgent, data["glucose_mgdl"], data["glucose_type"],
                          bool(data["symptoms"]))
    mid = db.insert(
        "INSERT INTO measurements (patient_id, age, glucose_mgdl, glucose_type, systolic_bp, diastolic_bp, "
        "weight_kg, height_cm, bmi, family_history, recorded_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (data["patient_id"], data["age"], data["glucose_mgdl"], data["glucose_type"], data["systolic_bp"],
         data["diastolic_bp"], data["weight_kg"], data["height_cm"], data["bmi"], data["family_history"],
         request.user["id"]))
    for s in data["symptoms"]:
        db.execute("INSERT INTO reported_symptoms (measurement_id, symptom) VALUES (%s, %s)", (mid, s))
    pred_id = db.insert(
        "INSERT INTO predictions (measurement_id, patient_id, probability, risk_level, predicted_label, "
        "urgent_referral, advice, model_name, model_version, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (mid, data["patient_id"], result["probability"], result["risk_level"], result["predicted_label"],
         urgent, advice, result["model_name"], result["model_version"], request.user["id"]))
    row = _attach_symptoms(db, db.query(PRED_SQL + " WHERE pr.id = %s", (pred_id,)))[0]
    return jsonify(prediction=jsonable(row)), 201


@bp.get("/predictions")
@login_required
def list_predictions():
    where, params = [], []
    if request.args.get("patient_id"):
        where.append("pr.patient_id = %s")
        params.append(int(request.args["patient_id"]))
    if request.args.get("risk") in ("low", "medium", "high"):
        where.append("pr.risk_level = %s")
        params.append(request.args["risk"])
    sql = PRED_SQL + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY pr.id DESC LIMIT %s"
    params.append(min(int(request.args.get("limit", 100)), 500))
    db = get_db()
    return jsonify(predictions=[jsonable(r) for r in _attach_symptoms(db, db.query(sql, params))])


@bp.get("/predictions/<int:pid>")
@login_required
def get_prediction(pid):
    db = get_db()
    rows = _attach_symptoms(db, db.query(PRED_SQL + " WHERE pr.id = %s", (pid,)))
    if not rows:
        return jsonify(error="Prediction not found."), 404
    return jsonify(prediction=jsonable(rows[0]))


# ---------------------------------------------------------------- reports
def _range():
    d_from, d_to = request.args.get("from"), request.args.get("to")
    where, params = [], []
    try:
        if d_from:
            where.append("DATE(pr.created_at) >= %s")
            params.append(date.fromisoformat(d_from).isoformat())
        if d_to:
            where.append("DATE(pr.created_at) <= %s")
            params.append(date.fromisoformat(d_to).isoformat())
    except ValueError:
        raise ValidationError({"from": "Dates must use format YYYY-MM-DD."})
    return (" WHERE " + " AND ".join(where)) if where else "", params


@bp.get("/reports/summary")
@login_required
def report_summary():
    clause, params = _range()
    db = get_db()
    by_risk = {r["risk_level"]: int(r["c"]) for r in db.query(
        "SELECT pr.risk_level, COUNT(*) AS c FROM predictions pr" + clause + " GROUP BY pr.risk_level", params)}
    totals = db.one(
        "SELECT COUNT(*) AS total, COUNT(DISTINCT pr.patient_id) AS patients, "
        "SUM(CASE WHEN pr.urgent_referral THEN 1 ELSE 0 END) AS urgent, AVG(pr.probability) AS avg_prob "
        "FROM predictions pr" + clause, params)
    daily = db.query("SELECT DATE(pr.created_at) AS day, COUNT(*) AS c FROM predictions pr" + clause +
                     " GROUP BY DATE(pr.created_at) ORDER BY day DESC LIMIT 30", params)
    return jsonify(
        total_assessments=int(totals["total"] or 0), patients_assessed=int(totals["patients"] or 0),
        urgent_referrals=int(totals["urgent"] or 0),
        average_probability=round(float(totals["avg_prob"] or 0), 4),
        by_risk={k: by_risk.get(k, 0) for k in ("low", "medium", "high")},
        total_patients=int(db.one("SELECT COUNT(*) AS c FROM patients")["c"]),
        daily=[{"day": str(r["day"]), "count": int(r["c"])} for r in daily])


@bp.get("/reports/export.csv")
@login_required
def export_csv():
    clause, params = _range()
    db = get_db()
    rows = db.query(PRED_SQL + clause + " ORDER BY pr.id DESC", params)
    rows = _attach_symptoms(db, rows)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Date", "Patient code", "Patient", "Age", "Glucose (mg/dL)", "Glucose type", "Systolic",
                "Diastolic", "BMI", "Family history", "Symptoms", "Probability", "Risk level",
                "Urgent referral", "Model", "Recorded by"])
    for r in rows:
        r = jsonable(r)
        w.writerow([r["created_at"], r["patient_code"], r["patient_name"], r["age"], r["glucose_mgdl"],
                    r["glucose_type"], r["systolic_bp"], r["diastolic_bp"], r["bmi"],
                    "Yes" if r["family_history"] else "No", "; ".join(r["symptoms"]), r["probability"],
                    r["risk_level"], "Yes" if r["urgent_referral"] else "No", r["model_name"], r["recorded_by"]])
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename=prediction_report_{date.today()}.csv"})
