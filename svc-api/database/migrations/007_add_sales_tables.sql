-- Migration 007: Add Sales and Revenue Tracking Tables
-- Purpose: Enable sales transaction recording and revenue analytics for store managers

-- ============================================================================
-- Sales Transactions Table
-- ============================================================================
-- Records header-level information for each sale transaction
CREATE TABLE IF NOT EXISTS sales_transactions (
    transaction_id TEXT PRIMARY KEY,
    store_id TEXT NOT NULL,
    timestamp DATETIME NOT NULL,
    total_amount REAL NOT NULL,
    currency TEXT DEFAULT 'SGD',
    payment_method TEXT,  -- cash, card, ewallet
    customer_id TEXT,      -- Optional customer ID for loyalty tracking
    staff_id TEXT,         -- Employee who processed the sale
    discount_amount REAL DEFAULT 0,
    tax_amount REAL DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (store_id) REFERENCES stores(store_id),
    FOREIGN KEY (staff_id) REFERENCES users(user_id)
);

-- ============================================================================
-- Sales Line Items Table
-- ============================================================================
-- Records individual products sold within each transaction
CREATE TABLE IF NOT EXISTS sales_line_items (
    line_item_id TEXT PRIMARY KEY,
    transaction_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    line_total REAL NOT NULL,
    discount_amount REAL DEFAULT 0,
    discount_reason TEXT,  -- promotion, clearance, loyalty, etc.
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (transaction_id) REFERENCES sales_transactions(transaction_id),
    FOREIGN KEY (sku_id) REFERENCES products(sku_id)
);

-- ============================================================================
-- Daily Sales Summary Table
-- ============================================================================
-- Pre-aggregated daily metrics for fast analytics queries
CREATE TABLE IF NOT EXISTS daily_sales_summary (
    summary_id TEXT PRIMARY KEY,
    date DATE NOT NULL,
    store_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    quantity_sold INTEGER NOT NULL DEFAULT 0,
    total_revenue REAL NOT NULL DEFAULT 0,
    total_discount REAL NOT NULL DEFAULT 0,
    transaction_count INTEGER NOT NULL DEFAULT 0,
    avg_transaction_value REAL,
    units_returned INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(date, store_id, sku_id),
    FOREIGN KEY (store_id) REFERENCES stores(store_id),
    FOREIGN KEY (sku_id) REFERENCES products(sku_id)
);

-- ============================================================================
-- Performance Indexes
-- ============================================================================
-- Optimize common query patterns for analytics

-- Sales transactions indexes
CREATE INDEX IF NOT EXISTS idx_sales_txn_store_date
    ON sales_transactions(store_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_sales_txn_date
    ON sales_transactions(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_sales_txn_staff
    ON sales_transactions(staff_id, timestamp);

-- Sales line items indexes
CREATE INDEX IF NOT EXISTS idx_sales_items_txn
    ON sales_line_items(transaction_id);
CREATE INDEX IF NOT EXISTS idx_sales_items_sku
    ON sales_line_items(sku_id, transaction_id);

-- Daily summary indexes
CREATE INDEX IF NOT EXISTS idx_daily_summary_date_store
    ON daily_sales_summary(date DESC, store_id);
CREATE INDEX IF NOT EXISTS idx_daily_summary_sku
    ON daily_sales_summary(sku_id, date DESC);
CREATE INDEX IF NOT EXISTS idx_daily_summary_date
    ON daily_sales_summary(date DESC);

-- ============================================================================
-- Views for Common Analytics Queries
-- ============================================================================

-- Hourly sales aggregation view
CREATE VIEW IF NOT EXISTS hourly_sales_summary AS
SELECT
    strftime('%Y-%m-%d', timestamp) as date,
    strftime('%H', timestamp) as hour,
    store_id,
    COUNT(DISTINCT transaction_id) as transaction_count,
    SUM(total_amount) as total_revenue,
    AVG(total_amount) as avg_transaction_value,
    SUM(discount_amount) as total_discounts
FROM sales_transactions
GROUP BY date, hour, store_id;

-- Product performance view (combines sales with product details)
CREATE VIEW IF NOT EXISTS product_sales_performance AS
SELECT
    p.sku_id,
    p.product_name,
    p.brand,
    p.category,
    p.subcategory,
    dss.date,
    dss.store_id,
    dss.quantity_sold,
    dss.total_revenue,
    dss.transaction_count,
    dss.avg_transaction_value,
    (dss.total_revenue / NULLIF(dss.quantity_sold, 0)) as avg_price_per_unit
FROM daily_sales_summary dss
JOIN products p ON dss.sku_id = p.sku_id;

-- Store revenue comparison view
CREATE VIEW IF NOT EXISTS store_revenue_comparison AS
SELECT
    s.store_id,
    s.store_name,
    s.city,
    s.country,
    strftime('%Y-%m-%d', st.timestamp) as date,
    COUNT(DISTINCT st.transaction_id) as transaction_count,
    SUM(st.total_amount) as total_revenue,
    AVG(st.total_amount) as avg_transaction_value,
    SUM(st.discount_amount) as total_discounts
FROM sales_transactions st
JOIN stores s ON st.store_id = s.store_id
GROUP BY s.store_id, date;

-- ============================================================================
-- Migration Complete
-- ============================================================================
