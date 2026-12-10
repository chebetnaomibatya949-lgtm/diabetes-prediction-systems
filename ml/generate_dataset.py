"""Creates a SYNTHETIC practice dataset so the system runs out of the box.

It is NOT real patient data. For your research, replace it with the Pima
Indians Diabetes dataset (save it as data/diabetes.csv) or anonymised records
from Suam Health Centre II (with ethical approval), then run:  python ml/train_model.py
"""
import numpy as np
import pandas as pd
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "synthetic_diabetes.csv"


def generate(n=2000, seed=42):
    rng = np.random.default_rng(seed)
    age = np.clip(rng.normal(42, 14, n), 18, 85).round()
    bmi = np.clip(rng.normal(27.5, 6, n) + (age - 42) * 0.03, 15, 55).round(1)
    family = rng.binomial(1, 0.25, n)
    glucose = np.clip(rng.normal(105, 25, n) + (bmi - 27) * 0.9 + (age - 42) * 0.25 + family * 6, 55, 300).round()
    bp = np.clip(rng.normal(76, 11, n) + (age - 42) * 0.2 + (bmi - 27) * 0.3, 40, 130).round()
    z = -5.9 + 0.045 * glucose + 0.07 * (bmi - 27) + 0.03 * (age - 42) + 0.015 * (bp - 76) + 0.7 * family
    p = 1 / (1 + np.exp(-z))
    outcome = rng.binomial(1, p)
    return pd.DataFrame({"age": age, "glucose": glucose, "blood_pressure": bp,
                         "bmi": bmi, "family_history": family, "outcome": outcome})


if __name__ == "__main__":
    df = generate()
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"Wrote {len(df)} rows to {OUT}  (positive rate {df.outcome.mean():.1%})")
