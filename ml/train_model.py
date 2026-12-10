"""Train and compare Logistic Regression, Decision Tree and Random Forest
(Chapter 3.8.3 - 3.8.4), then save the best one for the API to load.

Usage:  python ml/train_model.py
Data:   data/diabetes.csv  (Pima format OR the columns below). If missing, a
        synthetic practice dataset is generated.
Columns: age, glucose (mg/dL), blood_pressure (diastolic mmHg), bmi, family_history (0/1), outcome (0/1)
Pima columns (Age, Glucose, BloodPressure, BMI, DiabetesPedigreeFunction, Outcome) are auto-converted;
family_history is approximated as DiabetesPedigreeFunction > 0.5.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
FEATURES = ["age", "glucose", "blood_pressure", "bmi", "family_history"]
MODEL_FILE = ROOT / "ml" / "model.joblib"
METRICS_FILE = ROOT / "ml" / "metrics.json"


def load_data():
    real = ROOT / "data" / "diabetes.csv"
    if real.exists():
        df = pd.read_csv(real)
        source = str(real.name)
        if "Outcome" in df.columns:  # Pima format
            df = pd.DataFrame({
                "age": df["Age"], "glucose": df["Glucose"], "blood_pressure": df["BloodPressure"],
                "bmi": df["BMI"], "family_history": (df["DiabetesPedigreeFunction"] > 0.5).astype(int),
                "outcome": df["Outcome"]})
            # In the Pima data a zero in these columns means "not recorded"
            for col in ["glucose", "blood_pressure", "bmi"]:
                df[col] = df[col].replace(0, np.nan)
    else:
        from generate_dataset import generate
        df, source = generate(), "synthetic practice dataset (NOT real data)"
    return df.drop_duplicates(), source


def main():
    df, source = load_data()
    X, y = df[FEATURES], df["outcome"].astype(int)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=42)

    candidates = {
        "Logistic Regression": LogisticRegression(max_iter=1000, class_weight="balanced"),
        "Decision Tree": DecisionTreeClassifier(max_depth=5, min_samples_leaf=10, class_weight="balanced", random_state=42),
        "Random Forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=5, class_weight="balanced", random_state=42),
    }
    results, fitted = {}, {}
    for name, clf in candidates.items():
        # Imputer + scaler are fitted on training data only (avoids data leakage)
        pipe = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler()), ("clf", clf)])
        cv = cross_val_score(pipe, X_train, y_train, cv=5, scoring="f1").mean()
        pipe.fit(X_train, y_train)
        pred = pipe.predict(X_test)
        tn, fp, fn, tp = confusion_matrix(y_test, pred).ravel()
        results[name] = {
            "accuracy": round(accuracy_score(y_test, pred), 4),
            "precision": round(precision_score(y_test, pred, zero_division=0), 4),
            "recall_sensitivity": round(recall_score(y_test, pred), 4),
            "specificity": round(tn / (tn + fp), 4),
            "f1": round(f1_score(y_test, pred), 4),
            "cv_f1_mean": round(cv, 4),
            "confusion_matrix": {"TN": int(tn), "FP": int(fp), "FN": int(fn), "TP": int(tp)},
        }
        fitted[name] = pipe
        print(f"{name:20s} acc={results[name]['accuracy']:.3f} recall={results[name]['recall_sensitivity']:.3f} "
              f"f1={results[name]['f1']:.3f}")

    # Recall matters most (missed cases delay assessment), so weight it equally with F1
    best = max(results, key=lambda n: 0.5 * results[n]["f1"] + 0.5 * results[n]["recall_sensitivity"])
    version = datetime.now().strftime("%Y%m%d-%H%M")
    joblib.dump({"pipeline": fitted[best], "features": FEATURES, "name": best, "version": version}, MODEL_FILE)
    METRICS_FILE.write_text(json.dumps({
        "selected_model": best, "version": version, "data_source": source,
        "train_rows": int(len(X_train)), "test_rows": int(len(X_test)),
        "features": FEATURES, "results": results}, indent=2), encoding="utf-8")
    print(f"\nSelected model: {best}  (saved to {MODEL_FILE.name}; metrics in {METRICS_FILE.name})")


if __name__ == "__main__":
    main()
