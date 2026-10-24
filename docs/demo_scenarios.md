# Synthetic Demo Scenarios

**All scenarios below are SYNTHETIC and for demo purposes only.
They are NOT real patient records and are NOT clinically validated.**

Use them via the patient kiosk form to demonstrate each pathway.

---

## 1. Emergency safety rule fires

- Name: DEMO-EMERG-01
- Age: 58
- Main complaint: "chest pain since morning"
- Vitals: SpO₂ 82, pulse 130, SBP 88, temp 36.8, RR 28
- Expected: **EMERGENCY**. Staff alert created. No token generated.

## 2. Routine eligible case (requires trained model)

- Name: DEMO-ROUTINE-01
- Age: 24
- Main complaint: "mild cough for 3 days"
- Vitals: SpO₂ 98, pulse 76, SBP 118, temp 37.0, RR 16
- Requires: rules configured + model trained.
- Expected: **ROUTINE**. Token issued.

## 3. Missing vital signs

- Name: DEMO-MISSING-01
- Age: 40
- Main complaint: "headache"
- Vitals: all blank.
- Expected: **UNCERTAIN**.

## 4. Invalid vital signs

- Name: DEMO-INVALID-01
- Age: 30
- Vitals: pulse `abc`, SpO₂ 20, SBP 80, DBP 100
- Expected: **UNCERTAIN**. Data-quality flags list all rejections.

## 5. Unclear complaint

- Name: DEMO-UNCLEAR-01
- Complaint: "…"
- Expected: **UNCERTAIN**.

## 6. Condition worsens while waiting

- Complete any routine case, then use the "My condition is getting worse"
  button on the result screen. Enter "cannot breathe" and severity "worse".
- Expected: Queue Guardian alert appears on the dashboard immediately.

## 7. ML low urgency but rule fires

- Requires a trained model AND configured rules.
- Complaint: "chest pain" (ML might predict low urgency).
- Vitals: SpO₂ 82.
- Expected: **EMERGENCY** — the safety engine overrides ML.