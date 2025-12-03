-- Migration 010: Add Violation Status and Deduplication Support
-- Adds status tracking and deduplication capabilities for violations
-- Created: 2025-11-19

-- ============================================================
-- Step 1: Add status and resolution tracking columns
-- ============================================================

-- Add status column (OPEN, RESOLVED, DUPLICATE)
ALTER TABLE violations ADD COLUMN status VARCHAR(20) DEFAULT 'OPEN';

-- Add timestamp for when violation was resolved
ALTER TABLE violations ADD COLUMN resolved_at TIMESTAMP NULL;

-- Add user who resolved the violation
ALTER TABLE violations ADD COLUMN resolved_by VARCHAR(100) NULL;

-- Add parent violation ID for duplicate tracking
ALTER TABLE violations ADD COLUMN parent_violation_id VARCHAR(100) NULL;

-- Add foreign key constraint for parent violation
-- Note: SQLite doesn't support adding foreign keys to existing tables
-- This will be enforced at application level

-- ============================================================
-- Step 2: Create indexes for performance
-- ============================================================

-- Index on status for fast filtering
CREATE INDEX IF NOT EXISTS idx_violations_status ON violations(status);

-- Index on store and SKU for deduplication checks
CREATE INDEX IF NOT EXISTS idx_violations_store_sku ON violations(scan_id, sku_id, violation_type);

-- Index on parent_violation_id for tracking duplicates
CREATE INDEX IF NOT EXISTS idx_violations_parent ON violations(parent_violation_id);

-- Index on resolved timestamp for analytics
CREATE INDEX IF NOT EXISTS idx_violations_resolved_at ON violations(resolved_at);

-- ============================================================
-- Step 3: Set existing violations to OPEN status
-- ============================================================

-- All existing violations should be marked as OPEN
UPDATE violations SET status = 'OPEN' WHERE status IS NULL;

-- ============================================================
-- Step 4: Create helper view for open violations
-- ============================================================

DROP VIEW IF EXISTS v_open_violations_summary;

CREATE VIEW v_open_violations_summary AS
SELECT
    s.store_id,
    s.shelf_id,
    v.sku_id,
    v.violation_type,
    v.severity,
    v.brand,
    v.product_name,
    COUNT(*) as occurrence_count,
    MIN(v.created_at) as first_detected,
    MAX(v.created_at) as last_detected,
    MAX(v.violation_id) as latest_violation_id
FROM violations v
JOIN scans s ON v.scan_id = s.scan_id
WHERE v.status = 'OPEN'
GROUP BY s.store_id, s.shelf_id, v.sku_id, v.violation_type, v.severity, v.brand
ORDER BY last_detected DESC;

-- ============================================================
-- Step 5: Create deduplication helper view
-- ============================================================

DROP VIEW IF EXISTS v_violation_dedup_candidates;

CREATE VIEW v_violation_dedup_candidates AS
WITH recent_scans AS (
    SELECT
        s.scan_id,
        s.store_id,
        s.shelf_id,
        s.timestamp,
        v.violation_id,
        v.sku_id,
        v.slot_id,
        v.violation_type,
        v.status,
        v.parent_violation_id,
        v.created_at,
        -- Rank violations within same store/shelf/sku/type
        ROW_NUMBER() OVER (
            PARTITION BY s.store_id, s.shelf_id, v.sku_id, v.violation_type
            ORDER BY v.created_at ASC
        ) as violation_sequence
    FROM violations v
    JOIN scans s ON v.scan_id = s.scan_id
    WHERE v.created_at >= datetime('now', '-24 hours')
)
SELECT
    violation_id,
    scan_id,
    store_id,
    shelf_id,
    sku_id,
    violation_type,
    status,
    parent_violation_id,
    violation_sequence,
    CASE
        WHEN violation_sequence = 1 THEN 'PARENT'
        ELSE 'DUPLICATE_CANDIDATE'
    END as dedup_category
FROM recent_scans
ORDER BY store_id, shelf_id, sku_id, violation_type, created_at;

-- ============================================================
-- Migration complete
-- ============================================================
