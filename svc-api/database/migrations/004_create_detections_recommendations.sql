-- Migration 004: Create detections and recommendations tables
-- Purpose: Add tables to store detection results and actionable recommendations

-- ============================================
-- 1. DETECTIONS TABLE
-- ============================================
-- Stores individual product detections from computer vision analysis
CREATE TABLE IF NOT EXISTS detections (
    detection_id VARCHAR(100) PRIMARY KEY,
    scan_id VARCHAR(100) NOT NULL,
    sku_id VARCHAR(100),
    label VARCHAR(200),
    confidence REAL,  -- 0.0 to 1.0
    bbox_x1 REAL,     -- Normalized bounding box coordinates
    bbox_y1 REAL,
    bbox_x2 REAL,
    bbox_y2 REAL,
    slot_id VARCHAR(100),  -- Mapped slot position
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scan_id) REFERENCES scans(scan_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_detections_scan ON detections(scan_id);
CREATE INDEX IF NOT EXISTS idx_detections_sku ON detections(sku_id);
CREATE INDEX IF NOT EXISTS idx_detections_confidence ON detections(confidence);

-- ============================================
-- 2. RECOMMENDATIONS TABLE
-- ============================================
-- Stores actionable recommendations based on violations
CREATE TABLE IF NOT EXISTS recommendations (
    recommendation_id VARCHAR(100) PRIMARY KEY,
    scan_id VARCHAR(100) NOT NULL,
    type VARCHAR(50) NOT NULL,  -- RESTOCK, MOVE, REMOVE, ADD_FACINGS, etc.
    priority VARCHAR(20) NOT NULL DEFAULT 'medium',  -- high, medium, low
    sku_id VARCHAR(100),
    product_name VARCHAR(200),
    action VARCHAR(500),  -- Human-readable action description
    details TEXT,  -- JSON with additional context
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scan_id) REFERENCES scans(scan_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_recommendations_scan ON recommendations(scan_id);
CREATE INDEX IF NOT EXISTS idx_recommendations_type ON recommendations(type);
CREATE INDEX IF NOT EXISTS idx_recommendations_priority ON recommendations(priority);
