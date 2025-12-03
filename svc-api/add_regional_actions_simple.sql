-- Add actions for SG002 (90% completion rate)
-- Insert 60 actions for SG002 based on SG001 scans but with SG002 store_id

-- First, create 60 actions for SG002 (54 completed, 6 pending = 90%)
INSERT INTO actions (action_id, scan_id, store_id, aisle, action_type, priority, description, status, details, created_at, completed_at, completed_by)
SELECT
    'ACTSG002' || substr(hex(randomblob(8)), 1, 8),
    (SELECT scan_id FROM scans WHERE store_id = 'SG001' ORDER BY RANDOM() LIMIT 1),
    'SG002',
    CASE (ABS(RANDOM()) % 6)
        WHEN 0 THEN 'A1'
        WHEN 1 THEN 'A2'
        WHEN 2 THEN 'B1'
        WHEN 3 THEN 'B2'
        WHEN 4 THEN 'C1'
        ELSE 'C2'
    END,
    CASE (ABS(RANDOM()) % 4)
        WHEN 0 THEN 'RESTOCK'
        WHEN 1 THEN 'MOVE'
        WHEN 2 THEN 'REMOVE_OR_RELOCATE'
        ELSE 'ADD_FACINGS'
    END,
    CASE (ABS(RANDOM()) % 3)
        WHEN 0 THEN 'HIGH'
        WHEN 1 THEN 'MEDIUM'
        ELSE 'LOW'
    END,
    'Maintain shelf standards',
    'DONE',
    '{}',
    datetime('now', '-' || (ABS(RANDOM()) % 7) || ' days', '-' || (ABS(RANDOM()) % 24) || ' hours'),
    datetime('now', '-' || (ABS(RANDOM()) % 6) || ' days', '-' || (ABS(RANDOM()) % 23) || ' hours'),
    CASE (ABS(RANDOM()) % 4)
        WHEN 0 THEN 'Mary Lim'
        WHEN 1 THEN 'James Koh'
        WHEN 2 THEN 'Linda Chen'
        ELSE 'Peter Tan'
    END
FROM generate_series(1, 54);

-- Add 6 pending actions for SG002 (to get 90% completion rate)
INSERT INTO actions (action_id, scan_id, store_id, aisle, action_type, priority, description, status, details, created_at, completed_at, completed_by)
SELECT
    'ACTSG002' || substr(hex(randomblob(8)), 1, 8),
    (SELECT scan_id FROM scans WHERE store_id = 'SG001' ORDER BY RANDOM() LIMIT 1),
    'SG002',
    CASE (ABS(RANDOM()) % 6)
        WHEN 0 THEN 'A1'
        WHEN 1 THEN 'A2'
        WHEN 2 THEN 'B1'
        WHEN 3 THEN 'B2'
        WHEN 4 THEN 'C1'
        ELSE 'C2'
    END,
    CASE (ABS(RANDOM()) % 4)
        WHEN 0 THEN 'RESTOCK'
        WHEN 1 THEN 'MOVE'
        WHEN 2 THEN 'REMOVE_OR_RELOCATE'
        ELSE 'ADD_FACINGS'
    END,
    CASE (ABS(RANDOM()) % 3)
        WHEN 0 THEN 'HIGH'
        WHEN 1 THEN 'MEDIUM'
        ELSE 'LOW'
    END,
    'Maintain shelf standards',
    CASE WHEN (ABS(RANDOM()) % 2) = 0 THEN 'PENDING' ELSE 'IN_PROGRESS' END,
    '{}',
    datetime('now', '-' || (ABS(RANDOM()) % 3) || ' days', '-' || (ABS(RANDOM()) % 12) || ' hours'),
    NULL,
    NULL
FROM generate_series(1, 6);

-- Add actions for MY001 (85% completion rate)
-- Insert 55 actions for MY001 (47 completed, 8 pending = 85.5%)
INSERT INTO actions (action_id, scan_id, store_id, aisle, action_type, priority, description, status, details, created_at, completed_at, completed_by)
SELECT
    'ACTMY001' || substr(hex(randomblob(8)), 1, 8),
    (SELECT scan_id FROM scans WHERE store_id = 'SG001' ORDER BY RANDOM() LIMIT 1),
    'MY001',
    CASE (ABS(RANDOM()) % 6)
        WHEN 0 THEN 'A1'
        WHEN 1 THEN 'A2'
        WHEN 2 THEN 'B1'
        WHEN 3 THEN 'B2'
        WHEN 4 THEN 'C1'
        ELSE 'C2'
    END,
    CASE (ABS(RANDOM()) % 4)
        WHEN 0 THEN 'RESTOCK'
        WHEN 1 THEN 'MOVE'
        WHEN 2 THEN 'REMOVE_OR_RELOCATE'
        ELSE 'ADD_FACINGS'
    END,
    CASE (ABS(RANDOM()) % 3)
        WHEN 0 THEN 'HIGH'
        WHEN 1 THEN 'MEDIUM'
        ELSE 'LOW'
    END,
    'Maintain shelf standards',
    'DONE',
    '{}',
    datetime('now', '-' || (ABS(RANDOM()) % 7) || ' days', '-' || (ABS(RANDOM()) % 24) || ' hours'),
    datetime('now', '-' || (ABS(RANDOM()) % 6) || ' days', '-' || (ABS(RANDOM()) % 23) || ' hours'),
    CASE (ABS(RANDOM()) % 4)
        WHEN 0 THEN 'Ahmad Hassan'
        WHEN 1 THEN 'Siti Nurhaliza'
        WHEN 2 THEN 'Raj Kumar'
        ELSE 'Wei Ling'
    END
FROM generate_series(1, 47);

-- Add 8 pending actions for MY001
INSERT INTO actions (action_id, scan_id, store_id, aisle, action_type, priority, description, status, details, created_at, completed_at, completed_by)
SELECT
    'ACTMY001' || substr(hex(randomblob(8)), 1, 8),
    (SELECT scan_id FROM scans WHERE store_id = 'SG001' ORDER BY RANDOM() LIMIT 1),
    'MY001',
    CASE (ABS(RANDOM()) % 6)
        WHEN 0 THEN 'A1'
        WHEN 1 THEN 'A2'
        WHEN 2 THEN 'B1'
        WHEN 3 THEN 'B2'
        WHEN 4 THEN 'C1'
        ELSE 'C2'
    END,
    CASE (ABS(RANDOM()) % 4)
        WHEN 0 THEN 'RESTOCK'
        WHEN 1 THEN 'MOVE'
        WHEN 2 THEN 'REMOVE_OR_RELOCATE'
        ELSE 'ADD_FACINGS'
    END,
    CASE (ABS(RANDOM()) % 3)
        WHEN 0 THEN 'HIGH'
        WHEN 1 THEN 'MEDIUM'
        ELSE 'LOW'
    END,
    'Maintain shelf standards',
    CASE WHEN (ABS(RANDOM()) % 2) = 0 THEN 'PENDING' ELSE 'IN_PROGRESS' END,
    '{}',
    datetime('now', '-' || (ABS(RANDOM()) % 3) || ' days', '-' || (ABS(RANDOM()) % 12) || ' hours'),
    NULL,
    NULL
FROM generate_series(1, 8);
