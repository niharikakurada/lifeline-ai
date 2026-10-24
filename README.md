# LIFE-LINE AI — AI-Powered Smart OPD Triage Assistant (Prototype)

> **Hackathon prototype.** This software supports — but does not replace — clinical staff.
> It is **not** a medical diagnosis, it is **not** clinically validated, and it uses
> **placeholder** triage thresholds until the organizers supply the official rubric.

---

## 1. What This Project Does

A laptop-based kiosk + nurse dashboard that:

- Guides patients through symptom and vital-sign entry.
- Applies a **mandatory Python safety-rule engine** (independent of any ML model).
- Detects emergency warning signs and immediately alerts staff.
- Routes uncertain cases to nurse review — never silently to routine.
- Issues race-safe OPD tokens and printable receipts for routine cases.
- Provides a **Queue Guardian** so waiting patients can signal deterioration.
- Provides an evaluation dashboard for a trained ML model (optional).

Routing outcomes:

1. **EMERGENCY** — a configured safety rule fired. Alert staff immediately; no token needed.
2. **UNCERTAIN** — missing/invalid data, unconfigured rules, unclear complaint, or no ML.
3. **ROUTINE** — only when everything is configured AND ML says low urgency.

---

## 2. Requirements

- Python 3.10 – 3.12 (Python 3.11 recommended)
- A modern browser (Chrome / Edge / Firefox / Safari)
- Optional: microphone for voice (falls back to typing if unsupported)

No paid APIs, no cloud services, no physical hardware required.

---

## 3. Installation (Windows)

```powershell
# 1. Create a folder and open it in VS Code
# 2. Create the venv with Python 3.11
py -3.11 -m venv .venv

# 3. Allow PowerShell to run activation scripts (once)
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force

# 4. Activate the venv
.\.venv\Scripts\Activate.ps1

# 5. Upgrade pip and install requirements
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 6. Create .env from the template and edit it
Copy-Item .env.example .env
# Open .env and set SECRET_KEY and STAFF_PASSWORD

# 7. Run
python app.py
```

## 3b. Installation (Linux / macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edit .env
python app.py
```

The first run auto-creates:

- `life_line.db` (SQLite database)
- `config/triage_rules.json` (copied from the example)
- `config/department_mapping.json` (copied from the example)

Open:

- Patient kiosk: http://127.0.0.1:5000/
- Staff dashboard: http://127.0.0.1:5000/staff/login
- Evaluation: http://127.0.0.1:5000/evaluation/
- Health: http://127.0.0.1:5000/healthz
- Config status: http://127.0.0.1:5000/config-status

Default staff login (change in `.env`):

- username: `nurse`
- password: `<whatever you set>`

---

## 4. Adding the Official Triage Rubric

1. Replace `config/triage_rules.json` with the official version.
   Set each `critical_rules[i].threshold` to the official number.
   Set `routine_eligibility.configured = true` only when the organizers confirm
   which cases may be sent to routine OPD.
2. Restart the app.
3. Visit `/config-status` — it must show:
   - `unconfigured_critical_rules: []`
   - `routine_eligibility_configured: true`

Until then, every case is routed to **UNCERTAIN** (nurse review). This is intentional.

---

## 5. Adding the Organizer Dataset & Training

Place the CSV at `ml/datasets/opd.csv`. Then:

```bash
python -m ml.data_import --csv ml/datasets/opd.csv --out ml/datasets/clean.csv
python -m ml.train_model  --csv ml/datasets/clean.csv --out-dir ml/models
python -m ml.evaluate_model --csv ml/datasets/clean.csv --model ml/models/triage_model.joblib
```

If the CSV uses different column names, provide a mapping JSON:

```json
{
  "complaint": "chief_complaint",
  "age": "patient_age",
  "sex": "gender",
  "systolic_bp": "bp_systolic",
  "diastolic_bp": "bp_diastolic",
  "pulse": "heart_rate",
  "temperature_c": "temp_c",
  "respiratory_rate": "rr",
  "spo2": "o2_sat",
  "triage_label": "acuity",
  "department_label": "dept",
  "emergency_flag": "is_emergency"
}
```

Then:

```bash
python -m ml.data_import --csv ml/datasets/opd.csv --out ml/datasets/clean.csv --mapping mapping.json
```

**We never fabricate training data.** If no dataset is provided, the app
runs in demo mode: ML is unavailable, and all cases go to UNCERTAIN.

---

## 6. Running Tests

```bash
python -m pytest -v
```

Covers:

- Input validation (implausible values, missing data, cross-field checks).
- Safety rules (unconfigured thresholds, keyword rules, emergency overrides).
- Routing (EMERGENCY > UNCERTAIN > ROUTINE, ML cannot override emergency).
- Token uniqueness and race safety under 20 concurrent workers.
- Queue Guardian alert firing.

---

## 7. Demo Mode vs. Real Model Mode

| Aspect | Demo Mode | Real Model Mode |
|---|---|---|
| ML model file present | No | Yes (`ml/models/triage_model.joblib`) |
| `is_available()` | False | True |
| Routing outcome | EMERGENCY / UNCERTAIN only | EMERGENCY / UNCERTAIN / ROUTINE |
| Dataset required | No | Yes |
| Clinical validity | **None** | Depends on data & rubric |

---

## 8. Synthetic Demo Scenarios

See `docs/demo_scenarios.md` for seven labelled synthetic cases.

None of these are real patient records. All are labelled **SYNTHETIC**.

---

## 9. Privacy & Security

- Parameterized SQL only; no string concatenation of user input.
- Secrets via `.env`; `.env` is gitignored.
- Staff dashboard requires login (demo credential in `.env`).
- Receipts contain no symptoms, vitals, or history.
- Recommended retention: delete `life_line.db` between demos.
- Production deployment requires security, privacy, clinical, and regulatory review.

---

## 10. Known Limitations

- Placeholder clinical rules until organizers supply the rubric.
- Speech support depends on the browser; text entry always works.
- No physical printer / vital-sign device integration (adapter interfaces reserved).
- No RBAC beyond a single demo staff login.
- No scheduled data retention (manual deletion expected).
- The ML model is a **baseline** (TF-IDF + Logistic Regression); clinical validation is out of scope.

---

## 11. Future Physical Kiosk Integration (Adapters Reserved)

Documented placeholder interfaces (in code comments):

- Touchscreen kiosk: web app is already responsive.
- Microphone / speakers: `static/js/voice.js` uses Web Speech API.
- Thermal receipt printer: `templates/token_receipt.html` + `static/css/print.css`.
- Vital-sign devices: add `integrations/vitals_adapter.py` that writes to the
  `vitals` table via `database/db.py`.
- Hospital registration systems: add `integrations/his_adapter.py` that pushes
  visit rows via a pluggable interface.

**None of these are currently connected.**

---

## 12. Project Structure

```
life_line_ai/
├── app.py                  Flask entry point
├── config.py               Central config (reads .env)
├── requirements.txt
├── .env.example
├── triage/                 Safety engine, validation, routing
├── tokens/                 Token + receipt services
├── queue_guardian/         Reassessment service
├── ml/                     Data import, training, evaluation
├── database/               Schema + DB helpers
├── routes/                 Flask blueprints
├── templates/              Jinja2 HTML
├── static/                 CSS + JS
├── config/                 triage_rules.json (placeholder until organizers supply)
├── tests/                  pytest suite
└── docs/                   demo scenarios
```