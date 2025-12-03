-- Migration 008: Brand Analytics Schema
-- Adds brand analytics capabilities for Brand Manager Dashboard
-- Created: 2025-01-19

-- ============================================================
-- Step 1: Add brand_id to products table for standardization
-- ============================================================

-- Skip if brand_id column already exists (from previous migration run)
-- ALTER TABLE products ADD COLUMN brand_id TEXT;

-- Create index on brand column for faster lookups
CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand);
CREATE INDEX IF NOT EXISTS idx_products_brand_id ON products(brand_id);

-- ============================================================
-- Step 2: Create brand_metadata table
-- ============================================================

CREATE TABLE IF NOT EXISTS brand_metadata (
    brand_id TEXT PRIMARY KEY,
    brand_name TEXT NOT NULL UNIQUE,
    manufacturer TEXT,
    category TEXT,
    target_share_of_shelf REAL DEFAULT 0.0,
    target_compliance REAL DEFAULT 95.0,
    target_oos_rate REAL DEFAULT 5.0,
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

-- ============================================================
-- Step 3: Backfill brand_id and brand_metadata from products.brand
-- ============================================================

-- Generate brand_id from brand name (uppercase, replace spaces with underscores)
UPDATE products
SET brand_id = UPPER(REPLACE(REPLACE(brand, ' ', '_'), '-', '_'))
WHERE brand IS NOT NULL;

-- Populate brand_metadata table with unique brands from products
INSERT OR IGNORE INTO brand_metadata (brand_id, brand_name, category)
SELECT DISTINCT
    UPPER(REPLACE(REPLACE(brand, ' ', '_'), '-', '_')) as brand_id,
    brand as brand_name,
    category
FROM products
WHERE brand IS NOT NULL AND brand != '';

-- ============================================================
-- Step 4: Create daily_brand_summary materialized table
-- ============================================================

CREATE TABLE IF NOT EXISTS daily_brand_summary (
    summary_id TEXT PRIMARY KEY,
    date TEXT NOT NULL,
    store_id TEXT NOT NULL,
    brand_id TEXT NOT NULL,
    brand_name TEXT NOT NULL,

    -- Facings metrics
    expected_facings INTEGER DEFAULT 0,
    actual_facings INTEGER DEFAULT 0,
    facing_loss INTEGER DEFAULT 0,

    -- Share of shelf
    total_shelf_facings INTEGER DEFAULT 0,
    share_of_shelf REAL DEFAULT 0.0,

    -- Compliance
    compliant_positions INTEGER DEFAULT 0,
    total_positions INTEGER DEFAULT 0,
    compliance_score REAL DEFAULT 0.0,

    -- OOS metrics
    oos_instances INTEGER DEFAULT 0,
    total_checks INTEGER DEFAULT 0,
    oos_rate REAL DEFAULT 0.0,

    -- Sales metrics
    revenue REAL DEFAULT 0.0,
    units_sold INTEGER DEFAULT 0,
    transaction_count INTEGER DEFAULT 0,

    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (store_id) REFERENCES stores(store_id),
    FOREIGN KEY (brand_id) REFERENCES brand_metadata(brand_id),
    UNIQUE(date, store_id, brand_id)
);

CREATE INDEX IF NOT EXISTS idx_daily_brand_summary_date ON daily_brand_summary(date);
CREATE INDEX IF NOT EXISTS idx_daily_brand_summary_store ON daily_brand_summary(store_id);
CREATE INDEX IF NOT EXISTS idx_daily_brand_summary_brand ON daily_brand_summary(brand_id);

-- ============================================================
-- Step 5: Create v_brand_facings_daily view
-- ============================================================

DROP VIEW IF EXISTS v_brand_facings_daily;

CREATE VIEW v_brand_facings_daily AS
SELECT
    date(s.timestamp) as scan_date,
    s.store_id,
    p.brand_id,
    p.brand as brand_name,
    p.sku_id,
    p.name as product_name,
    p.category,

    -- Expected facings from planogram (via store_planogram_map)
    COALESCE(
        (SELECT SUM(json_extract(value, '$.facings'))
         FROM store_planogram_map spm
         JOIN planograms pl ON spm.planogram_id = pl.planogram_id
         CROSS JOIN json_each(pl.slots) value
         WHERE spm.store_id = s.store_id
         AND spm.category = p.category
         AND date(s.timestamp) BETWEEN spm.effective_from AND COALESCE(spm.effective_to, '9999-12-31')
         AND json_extract(value.value, '$.expected_sku') = p.sku_id),
        0
    ) as expected_facings,

    -- Actual facings from detections
    COUNT(d.detection_id) as actual_facings,

    -- Facing loss
    COALESCE(
        (SELECT SUM(json_extract(value, '$.facings'))
         FROM store_planogram_map spm
         JOIN planograms pl ON spm.planogram_id = pl.planogram_id
         CROSS JOIN json_each(pl.slots) value
         WHERE spm.store_id = s.store_id
         AND spm.category = p.category
         AND date(s.timestamp) BETWEEN spm.effective_from AND COALESCE(spm.effective_to, '9999-12-31')
         AND json_extract(value.value, '$.expected_sku') = p.sku_id),
        0
    ) - COUNT(d.detection_id) as facing_loss,

    s.scan_id,
    s.timestamp

FROM scans s
JOIN detections d ON s.scan_id = d.scan_id
JOIN products p ON d.sku_id = p.sku_id
WHERE p.brand IS NOT NULL
GROUP BY date(s.timestamp), s.store_id, p.brand_id, p.sku_id, s.scan_id
ORDER BY scan_date DESC, s.store_id, p.brand_id;

-- ============================================================
-- Step 6: Create v_brand_share_of_shelf view
-- ============================================================

DROP VIEW IF EXISTS v_brand_share_of_shelf;

CREATE VIEW v_brand_share_of_shelf AS
SELECT
    date(s.timestamp) as scan_date,
    s.store_id,
    p.brand_id,
    p.brand as brand_name,

    -- Brand facings
    COUNT(d.detection_id) as brand_facings,

    -- Total facings in store (all brands)
    (SELECT COUNT(*) FROM detections d2 WHERE d2.scan_id = s.scan_id) as total_facings,

    -- Share of shelf percentage
    ROUND(
        (COUNT(d.detection_id) * 100.0) /
        NULLIF((SELECT COUNT(*) FROM detections d2 WHERE d2.scan_id = s.scan_id), 0),
        2
    ) as share_of_shelf_pct,

    s.scan_id,
    s.timestamp

FROM scans s
JOIN detections d ON s.scan_id = d.scan_id
JOIN products p ON d.sku_id = p.sku_id
WHERE p.brand IS NOT NULL
GROUP BY date(s.timestamp), s.store_id, p.brand_id, s.scan_id
ORDER BY scan_date DESC, share_of_shelf_pct DESC;

-- ============================================================
-- Step 7: Create v_brand_oos view (Out-of-Stock tracking)
-- ============================================================

DROP VIEW IF EXISTS v_brand_oos;

CREATE VIEW v_brand_oos AS
SELECT
    date(s.timestamp) as scan_date,
    s.store_id,
    p.brand_id,
    p.brand as brand_name,

    -- Total SKUs for brand in store (detected at least once)
    COUNT(DISTINCT p.sku_id) as total_skus,

    -- SKUs with zero facings in this scan (shelf OOS)
    SUM(CASE WHEN NOT EXISTS (
        SELECT 1 FROM detections d2
        WHERE d2.scan_id = s.scan_id
        AND d2.sku_id = p.sku_id
    ) THEN 1 ELSE 0 END) as shelf_oos_skus,

    -- SKUs with zero inventory (inventory OOS)
    SUM(CASE WHEN COALESCE(inv.quantity_on_hand, 0) = 0
        THEN 1 ELSE 0 END) as inventory_oos_skus,

    -- Combined OOS (either shelf or inventory)
    SUM(CASE WHEN
        NOT EXISTS (
            SELECT 1 FROM detections d2
            WHERE d2.scan_id = s.scan_id
            AND d2.sku_id = p.sku_id
        )
        OR COALESCE(inv.quantity_on_hand, 0) = 0
    THEN 1 ELSE 0 END) as total_oos_skus,

    -- OOS Rate percentage
    ROUND(
        (SUM(CASE WHEN
            NOT EXISTS (
                SELECT 1 FROM detections d2
                WHERE d2.scan_id = s.scan_id
                AND d2.sku_id = p.sku_id
            )
            OR COALESCE(inv.quantity_on_hand, 0) = 0
        THEN 1 ELSE 0 END) * 100.0) /
        NULLIF(COUNT(DISTINCT p.sku_id), 0),
        2
    ) as oos_rate_pct,

    s.scan_id,
    s.timestamp

FROM scans s
CROSS JOIN (SELECT DISTINCT sku_id, brand_id, brand FROM products WHERE brand IS NOT NULL) p
LEFT JOIN detections d ON s.scan_id = d.scan_id AND d.sku_id = p.sku_id
LEFT JOIN store_inventory inv ON s.store_id = inv.store_id AND p.sku_id = inv.sku_id
GROUP BY date(s.timestamp), s.store_id, p.brand_id, s.scan_id
ORDER BY scan_date DESC, oos_rate_pct DESC;

-- ============================================================
-- Step 8: Create v_brand_price_accuracy view
-- ============================================================

DROP VIEW IF EXISTS v_brand_price_accuracy;

CREATE VIEW v_brand_price_accuracy AS
SELECT
    date(s.timestamp) as scan_date,
    s.store_id,
    p.brand_id,
    p.brand as brand_name,
    p.sku_id,
    p.name as product_name,

    -- Expected price from planogram (via store_planogram_map)
    COALESCE(
        (SELECT json_extract(value.value, '$.expected_price')
         FROM store_planogram_map spm
         JOIN planograms pl ON spm.planogram_id = pl.planogram_id
         CROSS JOIN json_each(pl.slots) value
         WHERE spm.store_id = s.store_id
         AND spm.category = p.category
         AND date(s.timestamp) BETWEEN spm.effective_from AND COALESCE(spm.effective_to, '9999-12-31')
         AND json_extract(value.value, '$.expected_sku') = p.sku_id
         LIMIT 1),
        p.price
    ) as expected_price,

    -- Actual detected price (if available from CV)
    p.price as current_price,

    -- Price variance
    p.price - COALESCE(
        (SELECT json_extract(value.value, '$.expected_price')
         FROM store_planogram_map spm
         JOIN planograms pl ON spm.planogram_id = pl.planogram_id
         CROSS JOIN json_each(pl.slots) value
         WHERE spm.store_id = s.store_id
         AND spm.category = p.category
         AND date(s.timestamp) BETWEEN spm.effective_from AND COALESCE(spm.effective_to, '9999-12-31')
         AND json_extract(value.value, '$.expected_sku') = p.sku_id
         LIMIT 1),
        p.price
    ) as price_variance,

    -- Price accuracy (1 if exact match, 0 if mismatch)
    CASE
        WHEN p.price = COALESCE(
            (SELECT json_extract(value.value, '$.expected_price')
             FROM store_planogram_map spm
             JOIN planograms pl ON spm.planogram_id = pl.planogram_id
             CROSS JOIN json_each(pl.slots) value
             WHERE spm.store_id = s.store_id
             AND spm.category = p.category
             AND date(s.timestamp) BETWEEN spm.effective_from AND COALESCE(spm.effective_to, '9999-12-31')
             AND json_extract(value.value, '$.expected_sku') = p.sku_id
             LIMIT 1),
            p.price
        ) THEN 1.0
        ELSE 0.0
    END as is_accurate,

    s.scan_id,
    s.timestamp

FROM scans s
JOIN detections d ON s.scan_id = d.scan_id
JOIN products p ON d.sku_id = p.sku_id
WHERE p.brand IS NOT NULL
GROUP BY date(s.timestamp), s.store_id, p.brand_id, p.sku_id, s.scan_id
ORDER BY scan_date DESC, s.store_id;

-- ============================================================
-- Step 9: Create v_brand_compliance view
-- ============================================================

DROP VIEW IF EXISTS v_brand_compliance;

CREATE VIEW v_brand_compliance AS
SELECT
    date(s.timestamp) as scan_date,
    s.store_id,
    p.brand_id,
    p.brand as brand_name,

    -- Total detections for brand
    COUNT(d.detection_id) as total_detections,

    -- Total violations for brand in this scan
    COALESCE((
        SELECT COUNT(*)
        FROM violations v
        WHERE v.scan_id = s.scan_id
        AND v.brand = p.brand
        AND v.status = 'OPEN'
    ), 0) as total_violations,

    -- Compliant detections (no violations)
    COUNT(d.detection_id) - COALESCE((
        SELECT COUNT(*)
        FROM violations v
        WHERE v.scan_id = s.scan_id
        AND v.brand = p.brand
        AND v.status = 'OPEN'
    ), 0) as compliant_detections,

    -- Compliance score percentage (detections without violations / total detections)
    ROUND(
        ((COUNT(d.detection_id) - COALESCE((
            SELECT COUNT(*)
            FROM violations v
            WHERE v.scan_id = s.scan_id
            AND v.brand = p.brand
            AND v.status = 'OPEN'
        ), 0)) * 100.0) /
        NULLIF(COUNT(d.detection_id), 0),
        2
    ) as compliance_score_pct,

    s.scan_id,
    s.timestamp

FROM scans s
JOIN detections d ON s.scan_id = d.scan_id
JOIN products p ON d.sku_id = p.sku_id
WHERE p.brand IS NOT NULL
GROUP BY date(s.timestamp), s.store_id, p.brand_id, s.scan_id
ORDER BY scan_date DESC, compliance_score_pct ASC;

-- ============================================================
-- Step 10: Create v_brand_sales view
-- ============================================================

DROP VIEW IF EXISTS v_brand_sales;

CREATE VIEW v_brand_sales AS
SELECT
    dss.date as sale_date,
    dss.store_id,
    p.brand_id,
    p.brand as brand_name,
    p.category,

    -- Sales metrics
    SUM(dss.total_revenue) as revenue,
    SUM(dss.quantity_sold) as units_sold,
    SUM(dss.transaction_count) as transaction_count,

    -- Average transaction value
    ROUND(
        SUM(dss.total_revenue) / NULLIF(SUM(dss.transaction_count), 0),
        2
    ) as avg_transaction_value,

    -- Average price per unit
    ROUND(
        SUM(dss.total_revenue) / NULLIF(SUM(dss.quantity_sold), 0),
        2
    ) as avg_price_per_unit,

    -- SKU count
    COUNT(DISTINCT dss.sku_id) as sku_count

FROM daily_sales_summary dss
JOIN products p ON dss.sku_id = p.sku_id
WHERE p.brand IS NOT NULL
GROUP BY dss.date, dss.store_id, p.brand_id
ORDER BY sale_date DESC, revenue DESC;

-- ============================================================
-- Step 11: Create v_brand_store_ranking view
-- ============================================================

DROP VIEW IF EXISTS v_brand_store_ranking;

CREATE VIEW v_brand_store_ranking AS
WITH brand_store_metrics AS (
    SELECT
        s.store_id,
        st.store_name,
        st.location as city,
        st.region,
        p.brand_id,
        p.brand as brand_name,

        -- Latest compliance score
        COALESCE(
            (SELECT compliance_score_pct
             FROM v_brand_compliance bc
             WHERE bc.store_id = s.store_id
             AND bc.brand_id = p.brand_id
             ORDER BY bc.scan_date DESC LIMIT 1),
            0
        ) as compliance_score,

        -- Latest OOS rate
        COALESCE(
            (SELECT oos_rate_pct
             FROM v_brand_oos bo
             WHERE bo.store_id = s.store_id
             AND bo.brand_id = p.brand_id
             ORDER BY bo.scan_date DESC LIMIT 1),
            0
        ) as oos_rate,

        -- Latest share of shelf
        COALESCE(
            (SELECT share_of_shelf_pct
             FROM v_brand_share_of_shelf bss
             WHERE bss.store_id = s.store_id
             AND bss.brand_id = p.brand_id
             ORDER BY bss.scan_date DESC LIMIT 1),
            0
        ) as share_of_shelf,

        -- Last 7 days revenue
        COALESCE(
            (SELECT SUM(revenue)
             FROM v_brand_sales bs
             WHERE bs.store_id = s.store_id
             AND bs.brand_id = p.brand_id
             AND bs.sale_date >= date('now', '-7 days')),
            0
        ) as revenue_7d

    FROM stores st
    CROSS JOIN (SELECT DISTINCT brand_id, brand FROM products WHERE brand IS NOT NULL) p
    LEFT JOIN scans s ON st.store_id = s.store_id
    GROUP BY st.store_id, p.brand_id
),
brand_store_with_data_check AS (
    SELECT
        *,
        -- Check if store has any actual data for this brand
        CASE WHEN EXISTS (
            SELECT 1 FROM v_brand_compliance bc
            WHERE bc.store_id = brand_store_metrics.store_id
            AND bc.brand_id = brand_store_metrics.brand_id
        ) OR EXISTS (
            SELECT 1 FROM v_brand_sales bs
            WHERE bs.store_id = brand_store_metrics.store_id
            AND bs.brand_id = brand_store_metrics.brand_id
        ) OR EXISTS (
            SELECT 1 FROM v_brand_share_of_shelf bss
            WHERE bss.store_id = brand_store_metrics.store_id
            AND bss.brand_id = brand_store_metrics.brand_id
        ) THEN 1 ELSE 0 END as has_data
    FROM brand_store_metrics
)
SELECT
    store_id,
    store_name,
    city,
    region,
    brand_id,
    brand_name,
    compliance_score,
    oos_rate,
    share_of_shelf,
    revenue_7d,

    -- Rankings (1 = best)
    RANK() OVER (PARTITION BY brand_id ORDER BY compliance_score DESC) as compliance_rank,
    RANK() OVER (PARTITION BY brand_id ORDER BY oos_rate ASC) as oos_rank,
    RANK() OVER (PARTITION BY brand_id ORDER BY share_of_shelf DESC) as share_rank,
    RANK() OVER (PARTITION BY brand_id ORDER BY revenue_7d DESC) as revenue_rank,

    -- Overall composite score (weighted average of normalized metrics)
    -- Only calculate score if store has data, otherwise NULL
    CASE WHEN has_data = 1 THEN
        ROUND(
            (compliance_score * 0.3) +
            ((100 - oos_rate) * 0.3) +
            (share_of_shelf * 0.2) +
            (CASE
                WHEN (SELECT MAX(revenue_7d) FROM brand_store_with_data_check bsm2 WHERE bsm2.brand_id = brand_store_with_data_check.brand_id AND bsm2.has_data = 1) > 0
                THEN (revenue_7d * 100.0 / (SELECT MAX(revenue_7d) FROM brand_store_with_data_check bsm2 WHERE bsm2.brand_id = brand_store_with_data_check.brand_id AND bsm2.has_data = 1)) * 0.2
                ELSE 0
             END),
            2
        )
    ELSE NULL END as overall_score

FROM brand_store_with_data_check
WHERE has_data = 1
ORDER BY brand_id, overall_score DESC;

-- ============================================================
-- Step 12: Create additional indexes for performance
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_detections_scan_sku ON detections(scan_id, sku_id);
CREATE INDEX IF NOT EXISTS idx_scans_store_timestamp ON scans(store_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_daily_sales_date_store_sku ON daily_sales_summary(date, store_id, sku_id);
CREATE INDEX IF NOT EXISTS idx_violations_brand ON violations(brand);

-- ============================================================
-- Migration complete
-- ============================================================
