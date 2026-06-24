import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "running_coach.db")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_database():
    conn = get_connection()
    c = conn.cursor()

    # ── Activities ───────────────────────────────────────────────────────────
    c.execute("""
    CREATE TABLE IF NOT EXISTS activities (
        id                      INTEGER PRIMARY KEY AUTOINCREMENT,
        garmin_activity_id      TEXT UNIQUE NOT NULL,
        date                    TEXT NOT NULL,
        name                    TEXT,
        activity_type           TEXT,

        -- Core metrics
        distance_km             REAL,
        duration_seconds        REAL,
        moving_duration_seconds REAL,
        avg_pace_sec_per_km     REAL,
        best_pace_sec_per_km    REAL,

        -- Heart rate
        avg_hr                  REAL,
        max_hr                  REAL,
        min_hr                  REAL,

        -- Cadence
        avg_cadence             REAL,
        max_cadence             REAL,

        -- Elevation
        elevation_gain_m        REAL,
        elevation_loss_m        REAL,

        -- Power
        avg_power               REAL,
        max_power               REAL,
        normalized_power        REAL,

        -- Training load
        aerobic_training_effect     REAL,
        anaerobic_training_effect   REAL,
        training_load               REAL,
        recovery_time_hours         REAL,

        -- Conditions
        avg_temperature         REAL,
        calories                REAL,

        -- Derived metrics (calculated on insert)
        aerobic_decoupling_pct  REAL,   -- Pa:HR first vs second half
        intensity_zone          TEXT,   -- easy / moderate / hard
        equivalent_10km_pace    REAL,   -- for sub-60 tracker

        -- Raw JSON (full Garmin response stored for reprocessing)
        raw_activity_json       TEXT,
        raw_details_json        TEXT,

        created_at              TEXT DEFAULT (datetime('now'))
    )
    """)

    # ── Splits (per km) ──────────────────────────────────────────────────────
    c.execute("""
    CREATE TABLE IF NOT EXISTS splits (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        garmin_activity_id  TEXT NOT NULL,
        lap_index           INTEGER NOT NULL,

        distance_m          REAL,
        duration_seconds    REAL,
        pace_sec_per_km     REAL,
        avg_hr              REAL,
        max_hr              REAL,
        avg_cadence         REAL,
        avg_power           REAL,
        normalized_power    REAL,
        stride_length_cm    REAL,
        elevation_gain_m    REAL,
        elevation_loss_m    REAL,
        avg_temperature     REAL,

        FOREIGN KEY (garmin_activity_id) REFERENCES activities(garmin_activity_id)
    )
    """)

    # ── HR Zone Distribution (per activity) ──────────────────────────────────
    c.execute("""
    CREATE TABLE IF NOT EXISTS hr_zones (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        garmin_activity_id  TEXT NOT NULL,

        zone1_seconds       REAL DEFAULT 0,
        zone2_seconds       REAL DEFAULT 0,
        zone3_seconds       REAL DEFAULT 0,
        zone4_seconds       REAL DEFAULT 0,
        zone5_seconds       REAL DEFAULT 0,

        zone1_pct           REAL DEFAULT 0,
        zone2_pct           REAL DEFAULT 0,
        zone3_pct           REAL DEFAULT 0,
        zone4_pct           REAL DEFAULT 0,
        zone5_pct           REAL DEFAULT 0,

        FOREIGN KEY (garmin_activity_id) REFERENCES activities(garmin_activity_id)
    )
    """)

    # ── Sleep ─────────────────────────────────────────────────────────────────
    c.execute("""
    CREATE TABLE IF NOT EXISTS sleep (
        id                      INTEGER PRIMARY KEY AUTOINCREMENT,
        date                    TEXT UNIQUE NOT NULL,

        total_sleep_seconds     REAL,
        deep_sleep_seconds      REAL,
        light_sleep_seconds     REAL,
        rem_sleep_seconds       REAL,
        awake_seconds           REAL,

        sleep_score             INTEGER,
        sleep_score_qualifier   TEXT,   -- EXCELLENT / GOOD / FAIR / POOR
        sleep_stress_avg        REAL,
        awake_count             INTEGER,
        restless_moments        INTEGER,

        avg_respiration         REAL,
        low_respiration         REAL,
        high_respiration        REAL,

        sleep_start_local       TEXT,
        sleep_end_local         TEXT,

        raw_sleep_json          TEXT,
        created_at              TEXT DEFAULT (datetime('now'))
    )
    """)

    # ── HRV ──────────────────────────────────────────────────────────────────
    c.execute("""
    CREATE TABLE IF NOT EXISTS hrv (
        id                  INTEGER PRIMARY KEY AUTOINCREMENT,
        date                TEXT UNIQUE NOT NULL,

        overnight_avg_ms    REAL,
        five_min_high_ms    REAL,
        baseline_low        REAL,
        baseline_high       REAL,
        hrv_status          TEXT,

        raw_hrv_json        TEXT,
        created_at          TEXT DEFAULT (datetime('now'))
    )
    """)

    # ── Body Battery ─────────────────────────────────────────────────────────
    c.execute("""
    CREATE TABLE IF NOT EXISTS body_battery (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        date            TEXT UNIQUE NOT NULL,

        wakeup_level    INTEGER,
        peak_level      INTEGER,
        end_level       INTEGER,
        charged         INTEGER,
        drained         INTEGER,

        raw_bb_json     TEXT,
        created_at      TEXT DEFAULT (datetime('now'))
    )
    """)

    # ── Resting HR (daily) ───────────────────────────────────────────────────
    c.execute("""
    CREATE TABLE IF NOT EXISTS resting_hr (
        id              INTEGER PRIMARY KEY AUTOINCREMENT,
        date            TEXT UNIQUE NOT NULL,
        resting_hr      REAL,
        seven_day_avg   REAL,
        created_at      TEXT DEFAULT (datetime('now'))
    )
    """)

    # ── Weekly summaries (calculated every Sunday) ───────────────────────────
    c.execute("""
    CREATE TABLE IF NOT EXISTS weekly_summaries (
        id                      INTEGER PRIMARY KEY AUTOINCREMENT,
        week_start_date         TEXT UNIQUE NOT NULL,

        total_distance_km       REAL,
        total_duration_seconds  REAL,
        num_runs                INTEGER,
        avg_hr                  REAL,
        avg_cadence             REAL,
        easy_pct                REAL,
        hard_pct                REAL,

        acute_load              REAL,   -- 7-day
        chronic_load            REAL,   -- 28-day
        ac_ratio                REAL,

        avg_sleep_score         REAL,
        avg_hrv                 REAL,
        avg_resting_hr          REAL,
        avg_body_battery_wakeup REAL,

        notes                   TEXT,   -- Coach analysis summary
        created_at              TEXT DEFAULT (datetime('now'))
    )
    """)

    conn.commit()
    conn.close()
    print("✅ Database initialised successfully")
    print(f"   Location: {DB_PATH}")

if __name__ == "__main__":
    init_database()