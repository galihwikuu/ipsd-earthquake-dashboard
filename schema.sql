-- 1. Clean Fact Table (Level Event)
CREATE TABLE IF NOT EXISTS earthquake_events (
    event_id VARCHAR(64) PRIMARY KEY,
    event_time_utc TIMESTAMPTZ NOT NULL,
    event_date_utc DATE NOT NULL,
    event_hour_utc SMALLINT NOT NULL,
    day_of_week VARCHAR(15) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    depth_km DOUBLE PRECISION NOT NULL,
    magnitude DOUBLE PRECISION NOT NULL,
    magnitude_type VARCHAR(16),
    magnitude_category VARCHAR(20) NOT NULL, -- Minor, Light, Moderate, Strong
    depth_category VARCHAR(20) NOT NULL,     -- Shallow, Intermediate, Deep
    place_raw TEXT,
    region_extracted VARCHAR(120) NOT NULL,
    event_type VARCHAR(32),
    tsunami_flag SMALLINT DEFAULT 0,         -- 0 atau 1
    alert_level VARCHAR(20),                 -- green, yellow, orange, red, atau 'none'
    significance INTEGER,
    run_id VARCHAR(64) NOT NULL,
    ingested_at_utc TIMESTAMPTZ DEFAULT NOW()
);

-- Index untuk mempercepat filter di Streamlit
CREATE INDEX IF NOT EXISTS idx_eq_time_utc ON earthquake_events (event_time_utc);
CREATE INDEX IF NOT EXISTS idx_eq_region ON earthquake_events (region_extracted);
CREATE INDEX IF NOT EXISTS idx_eq_mag_cat ON earthquake_events (magnitude_category);
CREATE INDEX IF NOT EXISTS idx_eq_depth_cat ON earthquake_events (depth_category);

-- 2. Quarantine Table (Untuk mencatat record yang gagal quality gate)
CREATE TABLE IF NOT EXISTS earthquake_quarantine (
    quarantine_id BIGSERIAL PRIMARY KEY,
    run_id VARCHAR(64) NOT NULL,
    raw_event_id VARCHAR(64),
    rejection_reason TEXT NOT NULL,
    raw_payload JSONB,
    quarantined_at_utc TIMESTAMPTZ DEFAULT NOW()
);

-- 3. Summary Tables (Multidimensi)
CREATE TABLE IF NOT EXISTS summary_by_magnitude (
    magnitude_category VARCHAR(20) PRIMARY KEY,
    event_count INTEGER NOT NULL,
    avg_magnitude DOUBLE PRECISION,
    max_magnitude DOUBLE PRECISION,
    avg_depth_km DOUBLE PRECISION,
    tsunami_count INTEGER DEFAULT 0,
    updated_at_utc TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS summary_by_depth (
    depth_category VARCHAR(20) PRIMARY KEY,
    event_count INTEGER NOT NULL,
    avg_magnitude DOUBLE PRECISION,
    avg_depth_km DOUBLE PRECISION,
    tsunami_count INTEGER DEFAULT 0,
    updated_at_utc TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS summary_daily_trend (
    event_date_utc DATE PRIMARY KEY,
    event_count INTEGER NOT NULL,
    avg_magnitude DOUBLE PRECISION,
    max_magnitude DOUBLE PRECISION,
    tsunami_count INTEGER DEFAULT 0,
    updated_at_utc TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS summary_by_region (
    region_extracted VARCHAR(120) PRIMARY KEY,
    event_count INTEGER NOT NULL,
    avg_magnitude DOUBLE PRECISION,
    max_magnitude DOUBLE PRECISION,
    avg_depth_km DOUBLE PRECISION,
    tsunami_count INTEGER DEFAULT 0,
    updated_at_utc TIMESTAMPTZ DEFAULT NOW()
);

-- 4. Run Audit Log Table
CREATE TABLE IF NOT EXISTS pipeline_run_audit (
    run_id VARCHAR(64) PRIMARY KEY,
    window_start_utc TIMESTAMPTZ NOT NULL,
    window_end_utc TIMESTAMPTZ NOT NULL,
    raw_count INTEGER NOT NULL,
    clean_count INTEGER NOT NULL,
    rejected_count INTEGER NOT NULL,
    execution_duration_sec DOUBLE PRECISION NOT NULL,
    status VARCHAR(20) NOT NULL,             -- SUCCESS / FAILED
    error_message TEXT,
    executed_at_utc TIMESTAMPTZ DEFAULT NOW()
);