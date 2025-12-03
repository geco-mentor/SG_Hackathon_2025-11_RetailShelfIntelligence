-- Retail Shelf Intelligence - Metadata Schema Migration (SQLite)
-- Version: 001
-- Description: Initial schema with products, shelves, planograms, store mappings, and pricing

-- Products table
CREATE TABLE IF NOT EXISTS products (
    sku_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    brand TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('Snacks', 'Beverages', 'Dairy', 'Eggs', 'Cereals')),
    pack_size TEXT,
    barcode TEXT,
    is_top_sku INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Shelves table (physical shelf definitions)
CREATE TABLE IF NOT EXISTS shelves (
    shelf_id TEXT PRIMARY KEY,
    category TEXT NOT NULL CHECK (category IN ('Snacks', 'Beverages', 'Dairy', 'Eggs', 'Cereals')),
    aisle TEXT,
    rows INTEGER NOT NULL CHECK (rows > 0 AND rows <= 20),
    columns INTEGER NOT NULL CHECK (columns > 0 AND columns <= 50),
    width_cm INTEGER CHECK (width_cm > 0),
    height_cm INTEGER CHECK (height_cm > 0),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Planograms and store_planogram_map tables are created by migration 005
-- Commented out old schema to avoid conflicts with migration 005
-- See database/migrations/005_create_planogram_tables.sql for new schema

-- Pricing table
CREATE TABLE IF NOT EXISTS pricing (
    sku_id TEXT,
    price REAL NOT NULL CHECK (price >= 0),
    currency TEXT NOT NULL DEFAULT 'SGD',
    effective_from DATE NOT NULL,
    effective_to DATE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (sku_id, effective_from),
    FOREIGN KEY (sku_id) REFERENCES products(sku_id) ON DELETE CASCADE,
    CHECK (effective_to IS NULL OR effective_to >= effective_from)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand);
CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);
CREATE INDEX IF NOT EXISTS idx_products_is_top_sku ON products(is_top_sku) WHERE is_top_sku = 1;

CREATE INDEX IF NOT EXISTS idx_shelves_category ON shelves(category);

-- Commented out: shelf_id doesn't exist in new planograms schema (see migration 005)
-- CREATE INDEX IF NOT EXISTS idx_planograms_shelf ON planograms(shelf_id);

CREATE INDEX IF NOT EXISTS idx_spm_store_cat ON store_planogram_map(store_id, category);
CREATE INDEX IF NOT EXISTS idx_spm_planogram ON store_planogram_map(planogram_id);
CREATE INDEX IF NOT EXISTS idx_spm_dates ON store_planogram_map(effective_from, effective_to);

CREATE INDEX IF NOT EXISTS idx_pricing_sku ON pricing(sku_id);
CREATE INDEX IF NOT EXISTS idx_pricing_dates ON pricing(effective_from, effective_to);

-- Triggers to update updated_at timestamp
CREATE TRIGGER IF NOT EXISTS update_products_updated_at
AFTER UPDATE ON products
FOR EACH ROW
BEGIN
    UPDATE products SET updated_at = CURRENT_TIMESTAMP WHERE sku_id = NEW.sku_id;
END;

CREATE TRIGGER IF NOT EXISTS update_shelves_updated_at
AFTER UPDATE ON shelves
FOR EACH ROW
BEGIN
    UPDATE shelves SET updated_at = CURRENT_TIMESTAMP WHERE shelf_id = NEW.shelf_id;
END;

CREATE TRIGGER IF NOT EXISTS update_planograms_updated_at
AFTER UPDATE ON planograms
FOR EACH ROW
BEGIN
    UPDATE planograms SET updated_at = CURRENT_TIMESTAMP WHERE planogram_id = NEW.planogram_id;
END;

CREATE TRIGGER IF NOT EXISTS update_store_planogram_map_updated_at
AFTER UPDATE ON store_planogram_map
FOR EACH ROW
BEGIN
    UPDATE store_planogram_map
    SET updated_at = CURRENT_TIMESTAMP
    WHERE store_id = NEW.store_id AND category = NEW.category AND effective_from = NEW.effective_from;
END;

CREATE TRIGGER IF NOT EXISTS update_pricing_updated_at
AFTER UPDATE ON pricing
FOR EACH ROW
BEGIN
    UPDATE pricing SET updated_at = CURRENT_TIMESTAMP WHERE sku_id = NEW.sku_id AND effective_from = NEW.effective_from;
END;
