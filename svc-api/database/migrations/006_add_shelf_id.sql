-- Migration 006: Add shelf_id to planograms and scans tables
-- This creates a direct relationship between planograms and shelves

-- Step 1: Add shelf_id column to planograms table
ALTER TABLE planograms ADD COLUMN shelf_id TEXT;

-- Step 2: Add shelf_id column to scans table
ALTER TABLE scans ADD COLUMN shelf_id TEXT;

-- Step 3: Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_planograms_shelf ON planograms(shelf_id);
CREATE INDEX IF NOT EXISTS idx_scans_shelf ON scans(shelf_id);

-- Step 4: Populate shelf_id in existing planograms by matching category
-- This matches planogram to shelf based on the category in the planogram name
UPDATE planograms
SET shelf_id = (
    SELECT s.shelf_id
    FROM shelves s
    JOIN store_planogram_map spm ON s.category = spm.category
    WHERE spm.planogram_id = planograms.planogram_id
    LIMIT 1
)
WHERE shelf_id IS NULL;

-- Step 5: Populate shelf_id in existing scans
-- Match scans to shelves based on store_id + category
UPDATE scans
SET shelf_id = (
    SELECT s.shelf_id
    FROM shelves s
    WHERE s.category = scans.category
    LIMIT 1
)
WHERE shelf_id IS NULL;

-- Note: Foreign key constraints are not added to maintain backward compatibility
-- The application layer will enforce referential integrity
