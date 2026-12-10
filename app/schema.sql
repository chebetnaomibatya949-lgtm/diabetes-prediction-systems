CREATE TABLE IF NOT EXISTS users (
    id {PK},
    username VARCHAR(50) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'health_worker',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS patients (
    id {PK},
    patient_code VARCHAR(20) UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    sex VARCHAR(10) NOT NULL,
    date_of_birth DATE,
    phone VARCHAR(30),
    village VARCHAR(120),
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS measurements (
    id {PK},
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    age INTEGER NOT NULL,
    glucose_mgdl REAL NOT NULL,
    glucose_type VARCHAR(10) NOT NULL DEFAULT 'random',
    systolic_bp INTEGER,
    diastolic_bp INTEGER NOT NULL,
    weight_kg REAL,
    height_cm REAL,
    bmi REAL NOT NULL,
    family_history BOOLEAN NOT NULL DEFAULT FALSE,
    recorded_by INTEGER REFERENCES users(id),
    recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS reported_symptoms (
    id {PK},
    measurement_id INTEGER NOT NULL REFERENCES measurements(id) ON DELETE CASCADE,
    symptom VARCHAR(50) NOT NULL
);
CREATE TABLE IF NOT EXISTS predictions (
    id {PK},
    measurement_id INTEGER NOT NULL REFERENCES measurements(id) ON DELETE CASCADE,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    probability REAL NOT NULL,
    risk_level VARCHAR(10) NOT NULL,
    predicted_label SMALLINT NOT NULL,
    urgent_referral BOOLEAN NOT NULL DEFAULT FALSE,
    advice TEXT NOT NULL,
    model_name VARCHAR(60),
    model_version VARCHAR(30),
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_meas_patient ON measurements(patient_id);
CREATE INDEX IF NOT EXISTS idx_pred_patient ON predictions(patient_id);
CREATE INDEX IF NOT EXISTS idx_pred_risk ON predictions(risk_level);
