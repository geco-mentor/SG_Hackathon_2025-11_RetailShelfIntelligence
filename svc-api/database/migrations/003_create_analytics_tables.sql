-- Migration 003: Create analytics tables for dashboard
-- Purpose: Add persistent storage for stores, scans, violations, and actions

-- ============================================
-- 1. STORES TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS stores (
    store_id VARCHAR(100) PRIMARY KEY,
    store_name VARCHAR(200) NOT NULL,
    location VARCHAR(200),
    region VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stores_region ON stores(region);
CREATE INDEX IF NOT EXISTS idx_stores_active ON stores(is_active);

-- ============================================
-- 2. SCANS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS scans (
    scan_id VARCHAR(100) PRIMARY KEY,
    store_id VARCHAR(100) NOT NULL,
    aisle VARCHAR(50),
    category VARCHAR(50),
    timestamp TIMESTAMP NOT NULL,
    image_url TEXT,
    thumbnail_url TEXT,
    quality_status VARCHAR(20),
    quality_metrics TEXT,  -- JSON as TEXT for SQLite compatibility
    quality_hints TEXT,    -- JSON as TEXT
    total_detections INTEGER DEFAULT 0,
    total_violations INTEGER DEFAULT 0,
    processing_status VARCHAR(20) DEFAULT 'COMPLETED',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (store_id) REFERENCES stores(store_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_scans_store ON scans(store_id);
CREATE INDEX IF NOT EXISTS idx_scans_timestamp ON scans(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_scans_category ON scans(category);
CREATE INDEX IF NOT EXISTS idx_scans_quality ON scans(quality_status);

-- ============================================
-- 3. VIOLATIONS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS violations (
    violation_id VARCHAR(100) PRIMARY KEY,
    scan_id VARCHAR(100) NOT NULL,
    violation_type VARCHAR(50) NOT NULL,
    sku_id VARCHAR(100),
    slot_id VARCHAR(100),
    severity VARCHAR(20) DEFAULT 'medium',
    product_name VARCHAR(200),
    brand VARCHAR(100),
    details TEXT,  -- JSON as TEXT
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scan_id) REFERENCES scans(scan_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_violations_scan ON violations(scan_id);
CREATE INDEX IF NOT EXISTS idx_violations_type ON violations(violation_type);
CREATE INDEX IF NOT EXISTS idx_violations_severity ON violations(severity);
CREATE INDEX IF NOT EXISTS idx_violations_sku ON violations(sku_id);

-- ============================================
-- 4. ACTIONS TABLE
-- ============================================
CREATE TABLE IF NOT EXISTS actions (
    action_id VARCHAR(100) PRIMARY KEY,
    scan_id VARCHAR(100) NOT NULL,
    store_id VARCHAR(100) NOT NULL,
    aisle VARCHAR(50),
    action_type VARCHAR(50) NOT NULL,
    priority VARCHAR(20) NOT NULL DEFAULT 'Medium',
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN',
    sku_id VARCHAR(100),
    slot_id VARCHAR(100),
    description TEXT,
    details TEXT,  -- JSON as TEXT
    qty_estimate INTEGER,
    needed INTEGER,
    from_slot VARCHAR(100),
    to_slot VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    due_by TIMESTAMP,
    completed_at TIMESTAMP,
    completed_by VARCHAR(200),
    FOREIGN KEY (scan_id) REFERENCES scans(scan_id) ON DELETE CASCADE,
    FOREIGN KEY (store_id) REFERENCES stores(store_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_actions_scan ON actions(scan_id);
CREATE INDEX IF NOT EXISTS idx_actions_store ON actions(store_id);
CREATE INDEX IF NOT EXISTS idx_actions_type ON actions(action_type);
CREATE INDEX IF NOT EXISTS idx_actions_status ON actions(status);
CREATE INDEX IF NOT EXISTS idx_actions_priority ON actions(priority);
CREATE INDEX IF NOT EXISTS idx_actions_created ON actions(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_actions_due ON actions(due_by);

-- ============================================
-- 5. CREATE VIEWS FOR ANALYTICS
-- ============================================

-- View: Daily action summary
CREATE VIEW IF NOT EXISTS v_daily_actions AS
SELECT
    DATE(created_at) as date,
    store_id,
    COUNT(*) as total_actions,
    SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as completed,
    SUM(CASE WHEN status IN ('OPEN', 'IN_PROGRESS') THEN 1 ELSE 0 END) as pending
FROM actions
GROUP BY DATE(created_at), store_id;

-- View: Store compliance scores
CREATE VIEW IF NOT EXISTS v_store_compliance AS
SELECT
    s.store_id,
    st.store_name,
    COUNT(DISTINCT s.scan_id) as total_scans,
    SUM(s.total_violations) as total_violations,
    CAST((COUNT(DISTINCT s.scan_id) - COUNT(DISTINCT CASE WHEN s.total_violations > 0 THEN s.scan_id END)) AS FLOAT) /
        COUNT(DISTINCT s.scan_id) * 100 as compliance_score
FROM scans s
JOIN stores st ON s.store_id = st.store_id
GROUP BY s.store_id, st.store_name;
