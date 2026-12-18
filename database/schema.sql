PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS visits (
    visit_id            TEXT PRIMARY KEY,
    patient_name        TEXT,
    patient_age         INTEGER,
    patient_sex         TEXT,
    patient_type        TEXT,
    main_complaint      TEXT,
    medical_history     TEXT,
    medications         TEXT,
    created_at          TEXT NOT NULL,
    route               TEXT,
    triage_level        TEXT,
    recommended_dept    TEXT,
    data_quality_flags  TEXT,
  
    reasons             TEXT,
    is_demo             INTEGER DEFAULT 0,
    reporter_mode       TEXT NOT NULL DEFAULT 'patient',
    attendant_name      TEXT,
    attendant_relationship TEXT,
    attendant_phone     TEXT,
cannot_communicate    INTEGER NOT NULL DEFAULT 0,
concern_category_id   TEXT,
concern_category_name TEXT);


CREATE TABLE IF NOT EXISTS vitals (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id            TEXT NOT NULL,
    systolic_bp         REAL,
    diastolic_bp        REAL,
    pulse               REAL,
    temperature_c       REAL,
    respiratory_rate    REAL,
    spo2                REAL,
    recorded_at         TEXT NOT NULL,
    invalid_fields      TEXT,
    FOREIGN KEY (visit_id) REFERENCES visits(visit_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id            TEXT NOT NULL,
    severity            TEXT NOT NULL,
    title               TEXT NOT NULL,
    reasons             TEXT,
    status              TEXT NOT NULL DEFAULT 'OPEN',
    created_at          TEXT NOT NULL,
    acknowledged_at     TEXT,
    reviewed_at         TEXT,
    resolved_at         TEXT,
    staff_notes         TEXT,
    nurse_outcome       TEXT,
    FOREIGN KEY (visit_id) REFERENCES visits(visit_id)
);

CREATE TABLE IF NOT EXISTS tokens (
    token_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    token_number        TEXT UNIQUE NOT NULL,
    visit_id            TEXT NOT NULL,
    queue_category      TEXT NOT NULL,
    department          TEXT,
    assigned_doctor     TEXT,
room_number         TEXT,
floor_number        TEXT,
    status              TEXT NOT NULL DEFAULT 'WAITING',
    created_at          TEXT NOT NULL,
    FOREIGN KEY (visit_id) REFERENCES visits(visit_id)
);

CREATE TABLE IF NOT EXISTS reassessments (
    reassessment_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    visit_id            TEXT NOT NULL,
    reported_change     TEXT,
    new_symptoms        TEXT,
    severity            TEXT,
    triggers_alert      INTEGER DEFAULT 0,
    created_at          TEXT NOT NULL,
    status              TEXT NOT NULL DEFAULT 'NEW',
    FOREIGN KEY (visit_id) REFERENCES visits(visit_id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type          TEXT NOT NULL,
    visit_id            TEXT,
    details             TEXT,
    created_at          TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status);
CREATE INDEX IF NOT EXISTS idx_tokens_status ON tokens(status);
CREATE INDEX IF NOT EXISTS idx_reassess_status ON reassessments(status);
CREATE INDEX IF NOT EXISTS idx_visits_created ON visits(created_at);