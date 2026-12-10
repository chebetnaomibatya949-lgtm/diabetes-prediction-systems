import json
from pathlib import Path

import joblib
import pandas as pd

LOW_MAX, MEDIUM_MAX = 0.35, 0.65


class ModelUnavailable(Exception):
    pass


class PredictionService:
    def __init__(self, path):
        self.path = Path(path)
        self._bundle = None

    def _load(self):
        if self._bundle is None:
            if not self.path.exists():
                raise ModelUnavailable("The prediction model is not available. Run: python ml/train_model.py")
            try:
                self._bundle = joblib.load(self.path)
            except Exception as exc:  # corrupt / incompatible file
                raise ModelUnavailable(f"The prediction model could not be loaded: {exc}")
        return self._bundle

    def info(self):
        bundle = self._load()
        metrics_file = self.path.with_name("metrics.json")
        metrics = json.loads(metrics_file.read_text()) if metrics_file.exists() else {}
        return {"name": bundle["name"], "version": bundle["version"], "features": bundle["features"], "metrics": metrics}

    def predict(self, age, glucose_mgdl, diastolic_bp, bmi, family_history):
        bundle = self._load()
        row = pd.DataFrame([{"age": age, "glucose": glucose_mgdl, "blood_pressure": diastolic_bp,
                             "bmi": bmi, "family_history": int(family_history)}])[bundle["features"]]
        prob = float(bundle["pipeline"].predict_proba(row)[0][1])
        level = "low" if prob < LOW_MAX else "medium" if prob < MEDIUM_MAX else "high"
        return {"probability": round(prob, 4), "risk_level": level, "predicted_label": int(prob >= 0.5),
                "model_name": bundle["name"], "model_version": bundle["version"]}
