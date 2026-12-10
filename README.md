# AI-Based Diabetes Prediction System
**Case study: Suam Health Centre II, Bukwo, Uganda** - Chebet Naomi Batya (23C/BCS/080/UMC)

A web application that records patients and health measurements, predicts diabetes risk
(low / medium / high) with a machine-learning model, raises an early-warning alert, and stores everything in **PostgreSQL**.

```
Browser (HTML/CSS/JS)  -->  Flask REST API  -->  PostgreSQL
                              |
                              +--> scikit-learn model (Logistic Regression / Decision Tree / Random Forest)
```

## 1. What you need (one-time)
1. **Python 3.10 or newer** - https://www.python.org/downloads/ (tick **"Add Python to PATH"**).
2. **PostgreSQL 14 or newer** - https://www.postgresql.org/download/windows/
   During installation, set a password for the `postgres` user and keep port `5432`. Remember the password.

## 2. Set up (Windows)
1. Unzip the folder anywhere (e.g. `C:\diabetes_prediction_system`).
2. Double-click **`setup.bat`**. It will:
   - create a Python virtual environment and install the libraries (internet needed),
   - open `.env` in Notepad - change `YOUR_PASSWORD` in `DATABASE_URL` to your PostgreSQL password, save and close,
   - create the database `diabetes_db`, all tables, and the first administrator,
   - train the machine-learning model.
3. Double-click **`run.bat`**. The browser opens at **http://127.0.0.1:5000**.

**First login:** username `admin`, password `Admin@12345` (change it from the sidebar, "Password").

Mac/Linux: run `./setup.sh` then `./run.sh`.

## 3. How to use
1. **Patients -> Register patient** (gets a code such as `SHC-00001`).
2. Open the patient -> **New assessment**: enter age, glucose (mg/dL or mmol/L), diastolic BP, BMI (or weight + height), family history, and any reported symptoms.
3. You get the risk level, probability, advice for the health worker, and an urgent-referral alert if danger signs (persistent vomiting, severe stomach pain, rapid breathing/confusion) are ticked. The result is saved automatically.
4. **Prediction records**, **Reports** (summary by date range, CSV download, print) and **Model information** (accuracy, precision, recall, specificity, F1, confusion matrix for all three algorithms).
5. **User accounts** (administrator only): add health workers, reset passwords, disable accounts.

## 3b. Mobile app (installable on a phone)
The system now works as a **mobile app** (a Progressive Web App). On a phone the screens change automatically: a bottom menu
(Home, Patients, Records, Reports, More), large touch buttons, and lists shown as cards. Sample phone screens are in `docs/mobile_screens/`.

**Step 1 - let the phone reach the PC (same Wi-Fi, or your phone's hotspot)**
1. In `.env` set `HOST=0.0.0.0`, then start the system with `run.bat`.
2. Allow it through the Windows firewall (choose **Private networks**). If Windows did not ask, run once in PowerShell as administrator:
   `New-NetFirewallRule -DisplayName "Diabetes System" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow`
3. Find the PC address: run `ipconfig` and note the **IPv4 Address**, e.g. `192.168.1.15`.

**Step 2 - open it on the phone**
Open Chrome (Android) or Safari (iPhone) and go to `http://192.168.1.15:5000` (use your own address). Log in as usual.
It already works as a mobile-friendly web page at this point.

**Step 3 - install it as an app icon (optional)**
- **iPhone (Safari):** Share button -> **Add to Home Screen**. It opens full screen like an app.
- **Android (Chrome):** Chrome only offers "Install app" for secure (https) or localhost addresses. For a plain `http://` address on your own network:
  1. In Chrome type `chrome://flags` and search for **Insecure origins treated as secure**.
  2. Add `http://192.168.1.15:5000` (your address), set it to **Enabled**, and tap **Relaunch**.
  3. Open the address again, tap the **three dots menu -> Install app** (or **More -> Install app on this phone** inside the system).
  Without these steps, **Add to Home screen** still creates a shortcut icon.

Notes:
- The PC must stay on with `run.bat` running; the phone is the screen. Patient data stays on the PC and is never stored on the phone.
- If the connection drops, the app shows an "offline" message and does not save anything.
- Use this only on a trusted network, because the connection is not encrypted (http). For use over the internet, host the system behind HTTPS.
- A packaged Android file (APK) is not included. It can be made later from this app with a tool such as PWABuilder or Capacitor once the system is hosted over HTTPS.

## 3c. Hosting online (Railway)
See `docs/RAILWAY_DEPLOY.md` for the step-by-step guide (GitHub -> Railway -> PostgreSQL -> variables -> domain).

## 4. Important - training data
The model is first trained on a **synthetic practice dataset** (`data/synthetic_diabetes.csv`) so the system works immediately.
It is **not real patient data**, so its accuracy figures must not be reported as research results.
For your study:
1. Download the Pima Indians Diabetes dataset (or get ethically-approved anonymised Suam records).
2. Save it as `data\diabetes.csv` (Pima column names are accepted automatically; custom columns: `age, glucose, blood_pressure, bmi, family_history, outcome`).
3. Run `venv\Scripts\python ml\train_model.py`, then restart `run.bat`.
   The Model information page will then show your real results.

## 5. REST API (all under `/api`, JSON, login via session cookie)
| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/auth/login`, `/auth/logout`, `/auth/change-password` | Authentication |
| GET | `/auth/me` | Current user |
| GET/POST | `/users`, PATCH `/users/<id>` | User accounts (admin) |
| GET/POST | `/patients?q=` | Search / register patients |
| GET/PUT | `/patients/<id>` | View / edit patient |
| POST | `/predictions` | Validate -> predict -> save measurement, symptoms, result |
| GET | `/predictions?patient_id=&risk=&limit=` , `/predictions/<id>` | Saved results |
| GET | `/reports/summary?from=&to=` , `/reports/export.csv` | Reports |
| GET | `/model/info`, `/symptoms`, `/health` | Model details, symptom list, health check |

Example body for `POST /api/predictions`:
```json
{"patient_id": 1, "age": 52, "glucose": 160, "glucose_unit": "mg/dL", "glucose_type": "random",
 "systolic_bp": 138, "diastolic_bp": 88, "weight_kg": 90, "height_cm": 170,
 "family_history": true, "symptoms": ["increased_thirst"]}
```

## 6. Database tables (PostgreSQL)
`users`, `patients`, `measurements`, `reported_symptoms`, `predictions` (see `app/schema.sql`).
One patient has many measurements/predictions; each prediction links to one measurement and the user who made it.

## 7. Tests
`venv\Scripts\python -m pytest -v` runs automated versions of the Appendix III test cases (login, validation, prediction,
saving, retrieval, unauthorised access, reports, model-unavailable, symptoms). They use a temporary SQLite file, so no database setup is needed.

## 8. Troubleshooting
- *"password authentication failed"* - the password in `.env` (`DATABASE_URL`) is wrong. Fix it and run `venv\Scripts\python scripts\init_db.py`.
- *"connection refused"* - PostgreSQL is not running (Windows: Services -> postgresql-x64-xx -> Start).
- *Port 5000 in use* - change `PORT` in `.env`, and update the address you open.
- *"prediction model is not available"* - run `venv\Scripts\python ml\train_model.py`.
- To reach the system from other PCs on the clinic network, set `HOST=0.0.0.0` in `.env` (use HTTPS/firewall rules if exposed beyond a trusted LAN).

## 9. Notes on differences from the proposal
- **PostgreSQL** is used instead of MySQL, as requested.
- The proposal's PHP front end + Flask model API are combined into one Flask application (API + web pages), which is simpler to install and run on one PC. The model is still separate from the interface (`app/ml_service.py`, `ml/`), so it can be retrained without changing the application.
- The system supports decision-making only; it does not diagnose or recommend treatment.
