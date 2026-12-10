from datetime import date

SYMPTOMS = {
    "frequent_urination": "Frequent urination",
    "increased_thirst": "Increased thirst",
    "increased_hunger": "Increased hunger",
    "weight_loss": "Unexplained weight loss",
    "fatigue": "Fatigue",
    "blurry_vision": "Blurry vision",
    "slow_healing_sores": "Slow-healing sores",
    "numbness_tingling": "Numbness / tingling in hands or feet",
    # Danger signs -> immediate referral
    "persistent_vomiting": "Persistent vomiting",
    "abdominal_pain": "Severe stomach pain",
    "rapid_breathing_confusion": "Rapid breathing / confusion",
}
URGENT_SYMPTOMS = {"persistent_vomiting", "abdominal_pain", "rapid_breathing_confusion"}


class ValidationError(Exception):
    def __init__(self, errors):
        self.errors = errors


def _num(data, key, lo, hi, errors, required=True, integer=False):
    val = data.get(key)
    if val in (None, ""):
        if required:
            errors[key] = "This field is required."
        return None
    try:
        val = float(val)
    except (TypeError, ValueError):
        errors[key] = "Must be a number."
        return None
    if not (lo <= val <= hi):
        errors[key] = f"Must be between {lo} and {hi}."
        return None
    return int(round(val)) if integer else val


def _bool(v):
    return v is True or str(v).lower() in ("1", "true", "yes", "on")


def validate_patient(data, partial=False):
    errors = {}
    name = (data.get("full_name") or "").strip()
    if not name:
        errors["full_name"] = "This field is required."
    sex = (data.get("sex") or "").strip().lower()
    if sex not in ("male", "female"):
        errors["sex"] = "Must be male or female."
    dob = (data.get("date_of_birth") or "").strip() or None
    if dob:
        try:
            if date.fromisoformat(dob) > date.today():
                errors["date_of_birth"] = "Cannot be in the future."
        except ValueError:
            errors["date_of_birth"] = "Use format YYYY-MM-DD."
    if errors:
        raise ValidationError(errors)
    return {"full_name": name, "sex": sex, "date_of_birth": dob,
            "phone": (data.get("phone") or "").strip() or None,
            "village": (data.get("village") or "").strip() or None}


def validate_assessment(data):
    errors = {}
    if not data.get("patient_id"):
        errors["patient_id"] = "This field is required."
    age = _num(data, "age", 1, 120, errors, integer=True)

    unit = (data.get("glucose_unit") or "mg/dL").strip()
    glucose = None
    if unit == "mmol/L":
        g = _num(data, "glucose", 1.1, 33.3, errors)
        glucose = round(g * 18.016, 1) if g is not None else None
    elif unit == "mg/dL":
        glucose = _num(data, "glucose", 20, 600, errors)
    else:
        errors["glucose_unit"] = "Must be mg/dL or mmol/L."

    gtype = (data.get("glucose_type") or "random").lower()
    if gtype not in ("fasting", "random"):
        errors["glucose_type"] = "Must be fasting or random."

    dia = _num(data, "diastolic_bp", 30, 150, errors, integer=True)
    sys_ = _num(data, "systolic_bp", 50, 260, errors, required=False, integer=True)
    if sys_ and dia and sys_ <= dia and "systolic_bp" not in errors:
        errors["systolic_bp"] = "Systolic must be higher than diastolic."

    weight = _num(data, "weight_kg", 2, 300, errors, required=False)
    height = _num(data, "height_cm", 50, 250, errors, required=False)
    bmi = _num(data, "bmi", 10, 70, errors, required=False)
    if bmi is None and "bmi" not in errors:
        if weight and height:
            bmi = round(weight / ((height / 100) ** 2), 1)
            if not (10 <= bmi <= 70):
                errors["height_cm"] = "Weight and height give an impossible BMI."
        else:
            errors["bmi"] = "Enter BMI, or both weight and height."

    symptoms = data.get("symptoms") or []
    if not isinstance(symptoms, list) or any(s not in SYMPTOMS for s in symptoms):
        errors["symptoms"] = "Unknown symptom in list."
    if errors:
        raise ValidationError(errors)
    return {"patient_id": int(data["patient_id"]), "age": age, "glucose_mgdl": glucose, "glucose_type": gtype,
            "systolic_bp": sys_, "diastolic_bp": dia, "weight_kg": weight, "height_cm": height, "bmi": bmi,
            "family_history": _bool(data.get("family_history")), "symptoms": sorted(set(symptoms))}


def build_advice(risk, urgent, glucose, gtype, symptoms):
    """Decision-support text only. The system never diagnoses or prescribes."""
    if urgent:
        return ("DANGER SIGNS reported. Refer the client for immediate clinical assessment - do not wait for "
                "this prediction.")
    parts = []
    if (gtype == "fasting" and glucose >= 126) or (gtype == "random" and glucose >= 200):
        parts.append("The recorded glucose is within the diabetes range; confirmatory laboratory testing is needed.")
    if risk == "high":
        parts.append("High risk: arrange confirmatory testing (fasting glucose / HbA1c) and clinical review soon.")
    elif risk == "medium":
        parts.append("Medium risk: advise a confirmatory glucose test, lifestyle counselling and follow-up screening.")
    else:
        parts.append("Low risk: give healthy-lifestyle advice and rescreen at the next routine visit.")
    if symptoms and risk != "high":
        parts.append("Classic symptoms were reported; consider testing even if the risk is not high.")
    parts.append("This is a risk estimate, not a diagnosis.")
    return " ".join(parts)
