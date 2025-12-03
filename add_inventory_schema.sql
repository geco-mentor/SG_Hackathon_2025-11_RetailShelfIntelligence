-- Migration: Add Inventory Tables to retail_shelf.db
-- Purpose: Add inventory management tables from metadata.db schema
-- Date: 2025-11-18

-- 1. Store Inventory Table
CREATE TABLE IF NOT EXISTS store_inventory (
    store_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    quantity_on_hand INTEGER NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
    quantity_reserved INTEGER NOT NULL DEFAULT 0 CHECK (quantity_reserved >= 0),
    min_stock_level INTEGER DEFAULT 10,
    max_stock_level INTEGER DEFAULT 100,
    last_counted_at TEXT,
    last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (store_id, sku_id)
);

CREATE INDEX IF NOT EXISTS idx_store_inv_sku ON store_inventory(sku_id);
CREATE INDEX IF NOT EXISTS idx_store_inv_store ON store_inventory(store_id);

-- 2. Warehouse Inventory Table
CREATE TABLE IF NOT EXISTS warehouse_inventory (
    warehouse_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    quantity_available INTEGER NOT NULL DEFAULT 0 CHECK (quantity_available >= 0),
    reorder_point INTEGER DEFAULT 50,
    reorder_quantity INTEGER DEFAULT 100,
    location TEXT,
    last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (warehouse_id, sku_id)
);

CREATE INDEX IF NOT EXISTS idx_warehouse_inv_sku ON warehouse_inventory(sku_id);
CREATE INDEX IF NOT EXISTS idx_warehouse_inv_warehouse ON warehouse_inventory(warehouse_id);

-- 3. Inventory Transactions Table
CREATE TABLE IF NOT EXISTS inventory_transactions (
    transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
    transaction_type TEXT NOT NULL CHECK (transaction_type IN ('restock', 'sale', 'adjustment', 'transfer', 'count')),
    store_id TEXT,
    warehouse_id TEXT,
    sku_id TEXT NOT NULL,
    quantity_change INTEGER NOT NULL,
    quantity_before INTEGER NOT NULL,
    quantity_after INTEGER NOT NULL,
    reference_id TEXT,
    notes TEXT,
    created_by TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_inv_trans_store_sku ON inventory_transactions(store_id, sku_id);
CREATE INDEX IF NOT EXISTS idx_inv_trans_created ON inventory_transactions(created_at);

-- 4. Store-Warehouse Mapping Table
CREATE TABLE IF NOT EXISTS store_warehouse_map (
    store_id TEXT NOT NULL,
    warehouse_id TEXT NOT NULL,
    priority INTEGER DEFAULT 1,
    distance_km REAL,
    avg_delivery_hours INTEGER,
    is_active INTEGER DEFAULT 1,
    PRIMARY KEY (store_id, warehouse_id)
);

CREATE INDEX IF NOT EXISTS idx_swmap_store ON store_warehouse_map(store_id);
CREATE INDEX IF NOT EXISTS idx_swmap_warehouse ON store_warehouse_map(warehouse_id);
