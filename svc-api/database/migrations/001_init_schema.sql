-- Retail Shelf Intelligence - Metadata Schema Migration
-- Version: 001
-- Description: Initial schema with products, shelves, planograms, store mappings, and pricing

-- Enable UUID extension for future use
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Products table
CREATE TABLE IF NOT EXISTS products (
    sku_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    brand TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('Snacks', 'Beverages', 'Dairy', 'Eggs')),
    pack_size TEXT,
    barcode TEXT,
    is_top_sku BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Shelves table (physical shelf definitions)
CREATE TABLE IF NOT EXISTS shelves (
    shelf_id TEXT PRIMARY KEY,
    category TEXT NOT NULL CHECK (category IN ('Snacks', 'Beverages', 'Dairy', 'Eggs')),
    aisle TEXT,
    rows INT NOT NULL CHECK (rows > 0 AND rows <= 20),
    columns INT NOT NULL CHECK (columns > 0 AND columns <= 50),
    width_cm INT CHECK (width_cm > 0),
    height_cm INT CHECK (height_cm > 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Planograms table (shelf layouts)
CREATE TABLE IF NOT EXISTS planograms (
    planogram_id TEXT PRIMARY KEY,
    shelf_id TEXT NOT NULL REFERENCES shelves(shelf_id) ON DELETE CASCADE,
    rows INT NOT NULL CHECK (rows > 0),
    columns INT NOT NULL CHECK (columns > 0),
    slots JSONB NOT NULL,  -- array of {slot_id, expected_sku, expected_facings, position{x,y,w,h}}
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Store to planogram mapping
CREATE TABLE IF NOT EXISTS store_planogram_map (
    store_id TEXT NOT NULL,
    category TEXT NOT NULL CHECK (category IN ('Snacks', 'Beverages', 'Dairy', 'Eggs')),
    planogram_id TEXT NOT NULL REFERENCES planograms(planogram_id) ON DELETE CASCADE,
    effective_from DATE NOT NULL DEFAULT CURRENT_DATE,
    effective_to DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (store_id, category, effective_from)
);

-- Pricing table
CREATE TABLE IF NOT EXISTS pricing (
    sku_id TEXT REFERENCES products(sku_id) ON DELETE CASCADE,
    price NUMERIC(8,2) NOT NULL CHECK (price >= 0),
    currency TEXT NOT NULL DEFAULT 'SGD',
    effective_from DATE NOT NULL,
    effective_to DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (sku_id, effective_from),
    CHECK (effective_to IS NULL OR effective_to >= effective_from)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand);
CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);
CREATE INDEX IF NOT EXISTS idx_products_is_top_sku ON products(is_top_sku) WHERE is_top_sku = TRUE;

CREATE INDEX IF NOT EXISTS idx_shelves_category ON shelves(category);

CREATE INDEX IF NOT EXISTS idx_planograms_shelf ON planograms(shelf_id);
CREATE INDEX IF NOT EXISTS idx_planograms_slots ON planograms USING GIN (slots);

CREATE INDEX IF NOT EXISTS idx_spm_store_cat ON store_planogram_map(store_id, category);
CREATE INDEX IF NOT EXISTS idx_spm_planogram ON store_planogram_map(planogram_id);
CREATE INDEX IF NOT EXISTS idx_spm_dates ON store_planogram_map(effective_from, effective_to);

CREATE INDEX IF NOT EXISTS idx_pricing_sku ON pricing(sku_id);
CREATE INDEX IF NOT EXISTS idx_pricing_dates ON pricing(effective_from, effective_to);

-- Trigger function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply triggers to all tables
CREATE TRIGGER update_products_updated_at BEFORE UPDATE ON products
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_shelves_updated_at BEFORE UPDATE ON shelves
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_planograms_updated_at BEFORE UPDATE ON planograms
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_store_planogram_map_updated_at BEFORE UPDATE ON store_planogram_map
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_pricing_updated_at BEFORE UPDATE ON pricing
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Comments for documentation
COMMENT ON TABLE products IS 'Product master data with SKU information';
COMMENT ON TABLE shelves IS 'Physical shelf definitions with dimensions';
COMMENT ON TABLE planograms IS 'Shelf layouts with expected product positions';
COMMENT ON TABLE store_planogram_map IS 'Maps stores to planograms by category';
COMMENT ON TABLE pricing IS 'Product pricing with effective date ranges';

COMMENT ON COLUMN planograms.slots IS 'JSONB array of slot definitions: [{slot_id, expected_sku, expected_facings, position:{x,y,w,h}}]';
