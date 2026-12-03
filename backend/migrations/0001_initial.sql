-- Reference DDL (PostgreSQL). The app creates the same tables from app/db/models.py on startup.
CREATE TABLE users (id SERIAL PRIMARY KEY, email VARCHAR(255) UNIQUE NOT NULL, password_hash VARCHAR(255) NOT NULL,
  full_name VARCHAR(120) NOT NULL DEFAULT '', language VARCHAR(5) NOT NULL DEFAULT 'en', created_at TIMESTAMPTZ NOT NULL);
CREATE TABLE babies (id SERIAL PRIMARY KEY, name VARCHAR(120) NOT NULL, birth_date DATE NOT NULL,
  gestational_age_weeks DOUBLE PRECISION NOT NULL, sex VARCHAR(10), birth_weight_g INTEGER, notes TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL);
CREATE TABLE baby_caregivers (baby_id INTEGER REFERENCES babies(id) ON DELETE CASCADE,
  user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, role VARCHAR(20) NOT NULL DEFAULT 'parent', PRIMARY KEY (baby_id, user_id));
CREATE TABLE devices (id VARCHAR(64) PRIMARY KEY, baby_id INTEGER REFERENCES babies(id) ON DELETE SET NULL,
  label VARCHAR(120) NOT NULL DEFAULT '', fw_version VARCHAR(32), online BOOLEAN NOT NULL DEFAULT FALSE,
  last_seen_at TIMESTAMPTZ, last_seq INTEGER, interval_s DOUBLE PRECISION NOT NULL DEFAULT 5, created_at TIMESTAMPTZ NOT NULL);
CREATE TABLE readings (id SERIAL PRIMARY KEY, device_id VARCHAR(64) NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
  baby_id INTEGER REFERENCES babies(id) ON DELETE SET NULL, seq INTEGER NOT NULL, ts TIMESTAMPTZ NOT NULL,
  received_at TIMESTAMPTZ NOT NULL, temperature_c DOUBLE PRECISION, heart_rate_bpm INTEGER,
  hr_signal_quality DOUBLE PRECISION NOT NULL, temp_sensor_ok BOOLEAN NOT NULL, hr_sensor_ok BOOLEAN NOT NULL,
  fw_version VARCHAR(32) NOT NULL, quality VARCHAR(15) NOT NULL, temp_status VARCHAR(15) NOT NULL,
  hr_status VARCHAR(15) NOT NULL, gap_before INTEGER NOT NULL DEFAULT 0,
  CONSTRAINT uq_reading_device_seq UNIQUE (device_id, seq));
CREATE INDEX ix_readings_baby_ts ON readings (baby_id, ts);
CREATE TABLE device_status_events (id SERIAL PRIMARY KEY, device_id VARCHAR(64) REFERENCES devices(id) ON DELETE CASCADE,
  status VARCHAR(10) NOT NULL, source VARCHAR(20) NOT NULL, at TIMESTAMPTZ NOT NULL);
CREATE TABLE ingest_errors (id SERIAL PRIMARY KEY, topic VARCHAR(255), payload TEXT, error TEXT, at TIMESTAMPTZ NOT NULL);
CREATE TABLE analyses (id SERIAL PRIMARY KEY, reading_id INTEGER REFERENCES readings(id) ON DELETE CASCADE,
  baby_id INTEGER REFERENCES babies(id) ON DELETE CASCADE, ts TIMESTAMPTZ NOT NULL, quality VARCHAR(15),
  quality_issues JSON, severity VARCHAR(10), rule_ids JSON, rule_group VARCHAR(40), ml_available BOOLEAN,
  ml_score DOUBLE PRECISION, ml_flagged BOOLEAN, ml_raised BOOLEAN, trend JSON, recommendations JSON,
  explanation_en TEXT, explanation_ar TEXT, explanation_source VARCHAR(10));
CREATE INDEX ix_analyses_baby_ts ON analyses (baby_id, ts);
CREATE TABLE alerts (id SERIAL PRIMARY KEY, baby_id INTEGER REFERENCES babies(id) ON DELETE CASCADE, device_id VARCHAR(64),
  analysis_id INTEGER REFERENCES analyses(id) ON DELETE SET NULL, category VARCHAR(20), severity VARCHAR(10),
  state VARCHAR(15), dedup_key VARCHAR(200), title VARCHAR(200), rule_ids JSON, temperature_c DOUBLE PRECISION,
  heart_rate_bpm INTEGER, message_en TEXT, message_ar TEXT, recommendation_en TEXT, recommendation_ar TEXT,
  created_at TIMESTAMPTZ, last_seen_at TIMESTAMPTZ, last_notified_at TIMESTAMPTZ, acknowledged_at TIMESTAMPTZ,
  acknowledged_by INTEGER REFERENCES users(id) ON DELETE SET NULL, resolved_at TIMESTAMPTZ, resolved_reason VARCHAR(40),
  escalation_count INTEGER DEFAULT 0, normal_streak INTEGER DEFAULT 0);
CREATE INDEX ix_alerts_dedup ON alerts (dedup_key);
CREATE TABLE push_tokens (id SERIAL PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  token VARCHAR(512) UNIQUE NOT NULL, platform VARCHAR(10) NOT NULL DEFAULT 'android', created_at TIMESTAMPTZ NOT NULL);
CREATE TABLE audit_log (id SERIAL PRIMARY KEY, at TIMESTAMPTZ NOT NULL, actor VARCHAR(64) NOT NULL,
  action VARCHAR(40) NOT NULL, baby_id INTEGER, data JSON);
CREATE INDEX ix_audit_at ON audit_log (at);
