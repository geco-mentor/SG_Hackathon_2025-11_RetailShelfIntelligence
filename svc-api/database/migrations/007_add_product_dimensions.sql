-- Migration 007: Add product physical dimensions for shelf space calculations
-- Purpose: Enable auto-calculation of shelf capacity and restock recommendations

-- Add dimension columns to products table
ALTER TABLE products
ADD COLUMN width_cm NUMERIC(6,2) CHECK (width_cm > 0),
ADD COLUMN height_cm NUMERIC(6,2) CHECK (height_cm > 0),
ADD COLUMN depth_cm NUMERIC(6,2) CHECK (depth_cm > 0),
ADD COLUMN weight_g NUMERIC(8,2) CHECK (weight_g > 0),
ADD COLUMN dimension_source TEXT CHECK (dimension_source IN ('manual', 'measured', 'manufacturer', 'estimated')),
ADD COLUMN dimension_updated_at TIMESTAMP;

-- Add comments
COMMENT ON COLUMN products.width_cm IS 'Product width in centimeters (package width)';
COMMENT ON COLUMN products.height_cm IS 'Product height in centimeters (package height)';
COMMENT ON COLUMN products.depth_cm IS 'Product depth in centimeters (package depth)';
COMMENT ON COLUMN products.weight_g IS 'Product weight in grams';
COMMENT ON COLUMN products.dimension_source IS 'Source of dimension data: manual, measured, manufacturer, estimated';
COMMENT ON COLUMN products.dimension_updated_at IS 'When dimensions were last updated';

-- Create index for querying products with dimensions
CREATE INDEX IF NOT EXISTS idx_products_dimensions ON products(width_cm, height_cm, depth_cm)
WHERE width_cm IS NOT NULL AND height_cm IS NOT NULL AND depth_cm IS NOT NULL;
