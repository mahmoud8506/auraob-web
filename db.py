"""AuraOB web — database schema and queries.

Table and column names follow the Android app's Room schema so the same rows can
be moved between the phone and the server without a translation layer.
"""
import os
import sys
import sqlite3

def base_dir():
    """The folder the program lives in: next to the exe when frozen."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def res_dir():
    """The folder the bundled read-only files are in (static, the seed database)."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", base_dir())
    return base_dir()


HERE = base_dir()
DB_PATH = os.environ.get("AURAOB_DB", os.path.join(HERE, "data", "clinic.db"))


def ensure_database():
    """First run: put the sample database beside the program, once."""
    if os.path.exists(DB_PATH):
        return
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    seed = os.path.join(res_dir(), "data", "clinic.db")
    if os.path.exists(seed):
        import shutil
        shutil.copy2(seed, DB_PATH)

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS clinic_settings (
  id INTEGER PRIMARY KEY,
  clinic_name TEXT NOT NULL DEFAULT '',
  doctor_name TEXT NOT NULL DEFAULT '',
  phone TEXT DEFAULT '',
  credentials TEXT DEFAULT '',
  currency TEXT DEFAULT 'EGP',
  logo_b64 TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS clinic_list (
  name TEXT PRIMARY KEY,
  sort_order INTEGER DEFAULT 0,
  banner_b64 TEXT DEFAULT '',
  address TEXT DEFAULT '',
  phone TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS doctors (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  clinic_name TEXT NOT NULL DEFAULT '',
  name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS doctor_profile (
  id INTEGER PRIMARY KEY,
  title TEXT DEFAULT '',
  degrees TEXT DEFAULT '',
  specialty TEXT DEFAULT '',
  subspecialty TEXT DEFAULT '',
  qualifications TEXT DEFAULT '',
  license TEXT DEFAULT '',
  bio TEXT DEFAULT '',
  services TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS staff_users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE,
  display_name TEXT NOT NULL,
  role TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  password_salt TEXT NOT NULL,
  is_active INTEGER DEFAULT 1,
  must_change_password INTEGER DEFAULT 0,
  created_at_millis INTEGER DEFAULT 0,
  updated_at_millis INTEGER DEFAULT 0,
  last_login_millis INTEGER DEFAULT 0,
  language TEXT DEFAULT 'en'
);

CREATE TABLE IF NOT EXISTS patients (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_number TEXT NOT NULL,
  full_name TEXT NOT NULL,
  phone TEXT DEFAULT '',
  age INTEGER DEFAULT 0,
  blood_type TEXT DEFAULT 'Unknown',
  gravidity INTEGER DEFAULT 0,
  parity INTEGER DEFAULT 0,
  abortions INTEGER DEFAULT 0,
  allergies TEXT DEFAULT '',
  chronic_conditions TEXT DEFAULT '',
  emergency_contact TEXT DEFAULT '',
  general_notes TEXT DEFAULT '',
  address TEXT DEFAULT '',
  clinic_name TEXT DEFAULT '',
  created_at_millis INTEGER DEFAULT 0,
  updated_at_millis INTEGER DEFAULT 0,
  password_hash TEXT DEFAULT '',
  password_salt TEXT DEFAULT '',
  password_enc TEXT DEFAULT '',
  marital_status TEXT DEFAULT '',
  card_front_b64 TEXT DEFAULT '',
  card_back_b64 TEXT DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_patients_name ON patients(full_name);
CREATE INDEX IF NOT EXISTS idx_patients_phone ON patients(phone);

CREATE TABLE IF NOT EXISTS service_records (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL,
  service_type TEXT NOT NULL,
  episode_label TEXT DEFAULT '',
  status TEXT DEFAULT 'ACTIVE',
  visit_date_millis INTEGER DEFAULT 0,
  next_follow_up_millis INTEGER,
  periodic_interval_days INTEGER DEFAULT 0,
  reminder_enabled INTEGER DEFAULT 1,
  chief_complaint TEXT DEFAULT '',
  diagnosis TEXT DEFAULT '',
  ultrasound_findings TEXT DEFAULT '',
  pap_smear_lab_notes TEXT DEFAULT '',
  lmp_millis INTEGER,
  edd_millis INTEGER,
  fetal_heart_rate_bpm TEXT DEFAULT '',
  blood_pressure TEXT DEFAULT '',
  maternal_weight_kg TEXT DEFAULT '',
  risk_level TEXT DEFAULT 'Low Risk',
  cycle_day TEXT DEFAULT '',
  follicle_size_mm TEXT DEFAULT '',
  endometrial_thickness_mm TEXT DEFAULT '',
  stimulation_protocol TEXT DEFAULT '',
  trigger_shot_notes TEXT DEFAULT '',
  icsi_protocol TEXT DEFAULT '',
  hormone_levels TEXT DEFAULT '',
  oocytes_retrieved TEXT DEFAULT '',
  embryo_grade_and_count TEXT DEFAULT '',
  transfer_and_beta_notes TEXT DEFAULT '',
  prescription_plan TEXT DEFAULT '',
  clinical_notes TEXT DEFAULT '',
  updated_at_millis INTEGER DEFAULT 0,
  FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_sr_patient ON service_records(patient_id);

CREATE TABLE IF NOT EXISTS visits (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL,
  service_record_id INTEGER,
  service_type TEXT NOT NULL,
  service_label TEXT DEFAULT '',
  visit_date_millis INTEGER DEFAULT 0,
  visit_type TEXT DEFAULT 'Follow-up',
  price TEXT DEFAULT '',
  history_notes TEXT DEFAULT '',
  investigations_results TEXT DEFAULT '',
  medications_notes TEXT DEFAULT '',
  chief_complaint TEXT DEFAULT '',
  gestational_age TEXT DEFAULT '',
  body_weight_kg TEXT DEFAULT '',
  pulse_bpm TEXT DEFAULT '',
  blood_pressure TEXT DEFAULT '',
  fetal_heart_rate_bpm TEXT DEFAULT '',
  clinical_examination TEXT DEFAULT '',
  ultrasound_findings TEXT DEFAULT '',
  diagnosis TEXT DEFAULT '',
  requested_investigations TEXT DEFAULT '',
  treatments TEXT DEFAULT '',
  vitals_or_metrics TEXT DEFAULT '',
  medical_notes TEXT DEFAULT '',
  prescription TEXT DEFAULT '',
  next_visit_date_millis INTEGER,
  next_visit_time_minutes INTEGER,
  screening_notes TEXT DEFAULT '',
  vaccinations_notes TEXT DEFAULT '',
  interventions_notes TEXT DEFAULT '',
  created_at_millis INTEGER DEFAULT 0,
  FOREIGN KEY (patient_id) REFERENCES patients(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_visits_patient ON visits(patient_id);
CREATE INDEX IF NOT EXISTS idx_visits_date ON visits(visit_date_millis);

CREATE TABLE IF NOT EXISTS appointments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER,
  service_type TEXT DEFAULT 'PREGNANCY_FOLLOWUP',
  title TEXT DEFAULT '',
  appointment_time_millis INTEGER DEFAULT 0,
  reminder_lead_minutes INTEGER DEFAULT 120,
  is_periodic_alert INTEGER DEFAULT 0,
  periodic_interval_days INTEGER DEFAULT 0,
  status TEXT DEFAULT 'SCHEDULED',
  reminder_sent INTEGER DEFAULT 0,
  notes TEXT DEFAULT '',
  created_at_millis INTEGER DEFAULT 0,
  clinic_name TEXT DEFAULT '',
  doctor_name TEXT DEFAULT '',
  source TEXT DEFAULT 'CLINIC',
  arrived_at_millis INTEGER,
  queue_order INTEGER,
  patient_status TEXT DEFAULT 'IN_HOME',
  booking_source TEXT DEFAULT 'PHONE',
  booking_ref TEXT DEFAULT '',
  arrival_number INTEGER DEFAULT 0,
  visit_type TEXT DEFAULT '',
  visit_price INTEGER DEFAULT 0,
  consultation_started_millis INTEGER,
  consultation_ended_millis INTEGER,
  rescheduled_at_millis INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_appt_time ON appointments(appointment_time_millis);

CREATE TABLE IF NOT EXISTS appointment_fee_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  appointment_id INTEGER NOT NULL,
  label TEXT DEFAULT '',
  amount INTEGER DEFAULT 0,
  created_at_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS clinic_expenses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  category TEXT DEFAULT 'Medical Supplies',
  price REAL DEFAULT 0,
  quantity REAL DEFAULT 1,
  low_stock_threshold REAL DEFAULT 0,
  unit_label TEXT DEFAULT 'pcs',
  expense_date_millis INTEGER DEFAULT 0,
  notes TEXT DEFAULT '',
  created_at_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS stock_items (
  name TEXT PRIMARY KEY,
  display_name TEXT DEFAULT '',
  min_level INTEGER DEFAULT 0,
  in_qty INTEGER DEFAULT 0,
  in_snap INTEGER DEFAULT 0,
  listed INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS stock_moves (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_name TEXT NOT NULL,
  qty INTEGER DEFAULT 0,
  ts INTEGER DEFAULT 0,
  reason TEXT DEFAULT '',
  item_label TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS stock_reasons (
  name TEXT PRIMARY KEY,
  label TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS doctor_events (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  kind TEXT DEFAULT '',
  start_ms INTEGER DEFAULT 0,
  notes TEXT DEFAULT '',
  remind_min INTEGER DEFAULT 0,
  done INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS visit_fees (
  clinic TEXT NOT NULL,
  type TEXT NOT NULL,
  fees TEXT DEFAULT '',
  PRIMARY KEY (clinic, type)
);

CREATE TABLE IF NOT EXISTS visit_type_lists (
  service TEXT PRIMARY KEY,
  types TEXT DEFAULT '',
  extras TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS protocol_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_key TEXT NOT NULL,
  week INTEGER NOT NULL,
  section TEXT DEFAULT '',
  english_text TEXT NOT NULL,
  arabic_text TEXT DEFAULT '',
  urgency TEXT DEFAULT 'ROUTINE',
  why TEXT DEFAULT '',
  normal TEXT DEFAULT '',
  sort_order INTEGER DEFAULT 0,
  is_custom INTEGER DEFAULT 0,
  is_stage_only INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_pi_week ON protocol_items(week);

CREATE TABLE IF NOT EXISTS protocol_weeks (
  week INTEGER PRIMARY KEY,
  name TEXT DEFAULT '',
  is_custom INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS booking_requests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  full_name TEXT NOT NULL,
  phone TEXT DEFAULT '',
  age INTEGER DEFAULT 0,
  service_type TEXT DEFAULT 'PREGNANCY_FOLLOWUP',
  clinic_name TEXT DEFAULT '',
  preferred_day_millis INTEGER DEFAULT 0,
  period TEXT DEFAULT 'ANY',
  requested_time_millis INTEGER DEFAULT 0,
  note TEXT DEFAULT '',
  status TEXT DEFAULT 'PENDING',
  patient_id INTEGER DEFAULT 0,
  appointment_id INTEGER DEFAULT 0,
  created_at_millis INTEGER DEFAULT 0,
  handled_at_millis INTEGER DEFAULT 0,
  attendance_confirmed_millis INTEGER DEFAULT 0,
  reference_number TEXT DEFAULT '',
  file_number TEXT DEFAULT '',
  source TEXT DEFAULT 'APP',
  paid_amount INTEGER DEFAULT 0,
  arrived_at_millis INTEGER DEFAULT 0,
  visit_started_at_millis INTEGER DEFAULT 0,
  visit_done_at_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS patient_accounts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  phone TEXT NOT NULL,
  full_name TEXT DEFAULT '',
  password_hash TEXT DEFAULT '',
  password_salt TEXT DEFAULT '',
  is_active INTEGER DEFAULT 1,
  created_at_millis INTEGER DEFAULT 0,
  last_login_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS patient_notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  phone TEXT NOT NULL,
  title TEXT DEFAULT '',
  body TEXT DEFAULT '',
  booking_request_id INTEGER DEFAULT 0,
  is_read INTEGER DEFAULT 0,
  created_at_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS occasions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  start_millis INTEGER DEFAULT 0,
  end_millis INTEGER DEFAULT 0,
  image_b64 TEXT DEFAULT '',
  is_enabled INTEGER DEFAULT 1,
  created_at_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS edd_history (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER DEFAULT 0,
  patient_name TEXT DEFAULT '',
  lmp_millis INTEGER DEFAULT 0,
  cycle_days INTEGER DEFAULT 28,
  edd_millis INTEGER DEFAULT 0,
  ga_label TEXT DEFAULT '',
  scan_based INTEGER DEFAULT 0,
  scan_date_millis INTEGER DEFAULT 0,
  ga_at_scan_days INTEGER DEFAULT 0,
  created_at_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS patient_links (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL,
  token TEXT DEFAULT '',
  short_code TEXT DEFAULT '',
  created_at_millis INTEGER DEFAULT 0,
  updated_at_millis INTEGER DEFAULT 0,
  is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS rosheta_drafts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER DEFAULT 0,
  patient_name TEXT DEFAULT '',
  condition TEXT DEFAULT '',
  items_json TEXT DEFAULT '[]',
  advice TEXT DEFAULT '',
  next_follow_up_millis INTEGER DEFAULT 0,
  created_at_millis INTEGER DEFAULT 0,
  updated_at_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS waitlist_entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL,
  clinic_name TEXT DEFAULT '',
  date_key INTEGER NOT NULL,
  note TEXT DEFAULT '',
  status TEXT DEFAULT 'WAITING',
  created_at_millis INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS icsi_cycle_data (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  service_record_id INTEGER NOT NULL,
  cycle_category TEXT DEFAULT 'COS',
  protocol_type TEXT DEFAULT '',
  start_date TEXT DEFAULT '',
  lmp_date TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS app_data (
  key TEXT PRIMARY KEY,
  value TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS protocol_overrides (
  key TEXT PRIMARY KEY,
  value TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS clinic_hours_default (
  weekday INTEGER PRIMARY KEY,
  is_open INTEGER DEFAULT 1,
  open_minutes INTEGER DEFAULT 540,
  close_minutes INTEGER DEFAULT 1020,
  slot_minutes INTEGER DEFAULT 30
);

CREATE TABLE IF NOT EXISTS clinic_hours_date (
  date_key INTEGER PRIMARY KEY,
  is_open INTEGER DEFAULT 1,
  open_minutes INTEGER DEFAULT 540,
  close_minutes INTEGER DEFAULT 1020,
  note TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS clinic_services (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  price REAL DEFAULT 0,
  duration_minutes INTEGER DEFAULT 30,
  active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts INTEGER DEFAULT 0,
  actor TEXT DEFAULT '',
  action TEXT DEFAULT '',
  entity TEXT DEFAULT '',
  entity_id TEXT DEFAULT '',
  detail TEXT DEFAULT ''
);
"""


def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init():
    con = connect()
    con.executescript(SCHEMA)
    con.executescript(EXTRA_SCHEMA)
    con.commit()
    con.close()


def q(sql, args=(), one=False):
    con = connect()
    try:
        cur = con.execute(sql, args)
        rows = [dict(r) for r in cur.fetchall()]
        return (rows[0] if rows else None) if one else rows
    finally:
        con.close()


def x(sql, args=()):
    con = connect()
    try:
        cur = con.execute(sql, args)
        con.commit()
        return cur.lastrowid
    finally:
        con.close()

EXTRA_SCHEMA = """
CREATE TABLE IF NOT EXISTS drugs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  form TEXT DEFAULT '',
  strength TEXT DEFAULT '',
  category TEXT DEFAULT '',
  default_dose TEXT DEFAULT '',
  notes TEXT DEFAULT '',
  active INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS icsi_cycles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  patient_id INTEGER NOT NULL,
  service_record_id INTEGER,
  cycle_label TEXT DEFAULT '',
  start_millis INTEGER DEFAULT 0,
  stage TEXT DEFAULT 'STIMULATION',
  notes TEXT DEFAULT ''
);
"""
