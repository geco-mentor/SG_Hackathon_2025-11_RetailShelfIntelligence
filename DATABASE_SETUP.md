# Database Setup Documentation

## Overview

The RetailShelf Intelligence Platform uses **SQLite** as its database engine. The database (`metadata.db`) contains all operational data including products, stores, scans, violations, actions, analytics, and sales data.

**Database Location**: `/svc-api/metadata.db`

## Database Architecture

### Tables (20 total)
1. **products** - Product master data
2. **shelves** - Physical shelf definitions
3. **planograms** - Shelf layouts with expected positions
4. **store_planogram_map** - Maps stores to planograms
5. **pricing** - Product pricing with effective dates
6. **users** - User authentication and authorization
7. **stores** - Store master data
8. **scans** - Shelf scan records
9. **violations** - Detected compliance violations
10. **actions** - Staff action items
11. **detections** - Individual product detections from CV
12. **recommendations** - Actionable recommendations
13. **sales_transactions** - Sales transaction records
14. **sales_line_items** - Individual items in transactions
15. **daily_sales_summary** - Pre-aggregated daily sales

### Views (5 total)
- **v_daily_actions** - Daily action counts by store
- **v_store_compliance** - Store compliance metrics
- **hourly_sales_summary** - Hourly sales aggregates
- **product_sales_performance** - Product sales metrics
- **store_revenue_comparison** - Store revenue comparison

### Triggers (5 total)
- **update_products_updated_at**
- **update_shelves_updated_at**
- **update_planograms_updated_at**
- **update_store_planogram_map_updated_at**
- **update_pricing_updated_at**

## Complete Database Setup

### Prerequisites

1. **Python 3.11+** installed
2. **SQLite** (comes with Python)
3. Clone the RetailShelf repository

### Setup Steps

#### Step 1: Navigate to API Service Directory

```bash
cd /path/to/RetailShelf/svc-api
```

#### Step 2: Create Virtual Environment (Recommended)

```bash
python3 -m venv venv
source venv/bin/activate  # On macOS/Linux
# or
venv\Scripts\activate     # On Windows
```

#### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

#### Step 4: Initialize Database

The database is automatically initialized when you start the API service for the first time:

```bash
python3 main.py
```

This will:
- Create `metadata.db` if it doesn't exist
- Run all migration files in order
- Set up tables, indexes, triggers, and views

#### Step 5: Seed Database with Demo Data (Optional)

```bash
python3 seed_database.py
```

This populates:
- Demo stores (SG001, SG002, etc.)
- Sample scans with detections
- Sample violations and actions
- Demo users (staff, managers)

## Migration Files

All migrations are located in `/svc-api/database/migrations/` and are executed in alphabetical order.

---

## Migration 001: Initial Schema (SQLite)

**File**: `001_init_schema_sqlite.sql`

**Purpose**: Core product and shelf management tables

### Products Table

```sql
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

CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand);
CREATE INDEX IF NOT EXISTS idx_products_barcode ON products(barcode);

CREATE TRIGGER IF NOT EXISTS update_products_updated_at
AFTER UPDATE ON products
FOR EACH ROW
BEGIN
    UPDATE products SET updated_at = CURRENT_TIMESTAMP WHERE sku_id = NEW.sku_id;
END;
```

### Shelves Table

```sql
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

CREATE INDEX IF NOT EXISTS idx_shelves_category ON shelves(category);

CREATE TRIGGER IF NOT EXISTS update_shelves_updated_at
AFTER UPDATE ON shelves
FOR EACH ROW
BEGIN
    UPDATE shelves SET updated_at = CURRENT_TIMESTAMP WHERE shelf_id = NEW.shelf_id;
END;
```

### Pricing Table

```sql
CREATE TABLE IF NOT EXISTS pricing (
    sku_id TEXT,
    price REAL NOT NULL CHECK (price >= 0),
    currency TEXT NOT NULL DEFAULT 'SGD',
    effective_from DATE NOT NULL,
    effective_to DATE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (sku_id, effective_from),
    CHECK (effective_to IS NULL OR effective_to >= effective_from),
    FOREIGN KEY (sku_id) REFERENCES products(sku_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_pricing_sku ON pricing(sku_id);
CREATE INDEX IF NOT EXISTS idx_pricing_dates ON pricing(effective_from, effective_to);

CREATE TRIGGER IF NOT EXISTS update_pricing_updated_at
AFTER UPDATE ON pricing
FOR EACH ROW
BEGIN
    UPDATE pricing SET updated_at = CURRENT_TIMESTAMP
    WHERE sku_id = NEW.sku_id AND effective_from = NEW.effective_from;
END;
```

---

## Migration 002: Users Table

**File**: `002_create_users_table.sql`

**Purpose**: User authentication and role-based access control

**Note**: This migration uses PostgreSQL syntax. For SQLite compatibility, the application handles user data differently.

### Users Table (PostgreSQL Version)

```sql
CREATE TABLE IF NOT EXISTS users (
    user_id VARCHAR(100) PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    name VARCHAR(200) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('store_staff', 'store_manager', 'regional_manager')),
    store_ids TEXT[] DEFAULT '{}',  -- PostgreSQL array type
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
```

### SQLite Adaptation

For SQLite, `store_ids` is stored as JSON TEXT:

```sql
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('store_staff', 'store_manager', 'regional_manager')),
    store_ids TEXT DEFAULT '[]',  -- JSON array as TEXT
    is_active INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

---

## Migration 003: Analytics Tables

**File**: `003_create_analytics_tables.sql`

**Purpose**: Core operational tables for scanning, violations, and actions

### Stores Table

```sql
CREATE TABLE IF NOT EXISTS stores (
    store_id VARCHAR(100) PRIMARY KEY,
    store_name VARCHAR(200) NOT NULL,
    location VARCHAR(200),
    region VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stores_region ON stores(region);
CREATE INDEX IF NOT EXISTS idx_stores_active ON stores(is_active);
```

### Scans Table

```sql
CREATE TABLE IF NOT EXISTS scans (
    scan_id VARCHAR(100) PRIMARY KEY,
    store_id VARCHAR(100) NOT NULL,
    aisle VARCHAR(50),
    category VARCHAR(50),
    timestamp TIMESTAMP NOT NULL,
    image_url TEXT,
    thumbnail_url TEXT,
    quality_status VARCHAR(20) DEFAULT 'GOOD',
    quality_metrics TEXT,  -- JSON
    quality_hints TEXT,    -- JSON
    total_detections INTEGER DEFAULT 0,
    total_violations INTEGER DEFAULT 0,
    processing_status VARCHAR(20) DEFAULT 'PENDING',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (store_id) REFERENCES stores(store_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_scans_store ON scans(store_id);
CREATE INDEX IF NOT EXISTS idx_scans_timestamp ON scans(timestamp);
CREATE INDEX IF NOT EXISTS idx_scans_category ON scans(category);
CREATE INDEX IF NOT EXISTS idx_scans_quality ON scans(quality_status);
```

### Violations Table

```sql
CREATE TABLE IF NOT EXISTS violations (
    violation_id VARCHAR(100) PRIMARY KEY,
    scan_id VARCHAR(100) NOT NULL,
    violation_type VARCHAR(50) NOT NULL,
    sku_id VARCHAR(100),
    slot_id VARCHAR(100),
    severity VARCHAR(20) NOT NULL DEFAULT 'Medium',
    product_name VARCHAR(200),
    brand VARCHAR(100),
    details TEXT,  -- JSON
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (scan_id) REFERENCES scans(scan_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_violations_scan ON violations(scan_id);
CREATE INDEX IF NOT EXISTS idx_violations_type ON violations(violation_type);
CREATE INDEX IF NOT EXISTS idx_violations_severity ON violations(severity);
CREATE INDEX IF NOT EXISTS idx_violations_sku ON violations(sku_id);
```

### Actions Table

```sql
CREATE TABLE IF NOT EXISTS actions (
    action_id VARCHAR(100) PRIMARY KEY,
    scan_id VARCHAR(100) NOT NULL,
    store_id VARCHAR(100) NOT NULL,
    aisle VARCHAR(50),
    action_type VARCHAR(50) NOT NULL,
    priority VARCHAR(20) NOT NULL DEFAULT 'Medium',
    status VARCHAR(20) NOT NULL DEFAULT 'OPEN',
    sku_id VARCHAR(100),
    slot_id VARCHAR(100),
    description TEXT,
    details TEXT,  -- JSON
    qty_estimate INTEGER,
    needed INTEGER,
    from_slot VARCHAR(100),
    to_slot VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    due_by TIMESTAMP,
    completed_at TIMESTAMP,
    completed_by VARCHAR(200),
    FOREIGN KEY (scan_id) REFERENCES scans(scan_id) ON DELETE CASCADE,
    FOREIGN KEY (store_id) REFERENCES stores(store_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_actions_store ON actions(store_id);
CREATE INDEX IF NOT EXISTS idx_actions_scan ON actions(scan_id);
CREATE INDEX IF NOT EXISTS idx_actions_status ON actions(status);
CREATE INDEX IF NOT EXISTS idx_actions_priority ON actions(priority);
CREATE INDEX IF NOT EXISTS idx_actions_type ON actions(action_type);
CREATE INDEX IF NOT EXISTS idx_actions_created ON actions(created_at);
```

### Analytics Views

#### Daily Actions View

```sql
CREATE VIEW IF NOT EXISTS v_daily_actions AS
SELECT
    DATE(created_at) as date,
    store_id,
    COUNT(*) as total_actions,
    SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as completed,
    SUM(CASE WHEN status IN ('OPEN', 'IN_PROGRESS') THEN 1 ELSE 0 END) as pending
FROM actions
GROUP BY DATE(created_at), store_id;
```

#### Store Compliance View

```sql
CREATE VIEW IF NOT EXISTS v_store_compliance AS
SELECT
    s.store_id,
    s.store_name,
    COUNT(DISTINCT sc.scan_id) as total_scans,
    COUNT(DISTINCT v.violation_id) as total_violations,
    ROUND(
        CASE
            WHEN COUNT(DISTINCT v.violation_id) > 0
            THEN (1.0 - (COUNT(DISTINCT v.violation_id) * 1.0 / NULLIF(COUNT(DISTINCT sc.scan_id), 0))) * 100
            ELSE 100.0
        END,
        2
    ) as compliance_score
FROM stores s
LEFT JOIN scans sc ON s.store_id = sc.store_id
LEFT JOIN violations v ON sc.scan_id = v.scan_id
GROUP BY s.store_id, s.store_name;
```

---

## Migration 004: Detections and Recommendations

**File**: `004_create_detections_recommendations.sql`

**Purpose**: Store computer vision detection results and AI recommendations

### Detections Table

```sql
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
```

### Recommendations Table

```sql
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
```

---

## Migration 005: Planogram Tables

**File**: `005_create_planogram_tables.sql`

**Purpose**: Applied manually via `apply_planogram_migrations.py`

**Note**: This migration was applied through Python code rather than SQL. See the application code for planogram table structure.

```sql
-- Tables created programmatically, not via SQL migration
SELECT 1;
```

---

## Migration 006: Add shelf_id to Planograms and Scans

**File**: `006_add_shelf_id.sql`

**Purpose**: Create direct relationship between planograms/scans and shelves

```sql
-- Add shelf_id column to planograms table
ALTER TABLE planograms ADD COLUMN shelf_id TEXT;

-- Add shelf_id column to scans table
ALTER TABLE scans ADD COLUMN shelf_id TEXT;

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_planograms_shelf ON planograms(shelf_id);
CREATE INDEX IF NOT EXISTS idx_scans_shelf ON scans(shelf_id);

-- Populate shelf_id in existing planograms by matching category
UPDATE planograms
SET shelf_id = (
    SELECT s.shelf_id
    FROM shelves s
    JOIN store_planogram_map spm ON s.category = spm.category
    WHERE spm.planogram_id = planograms.planogram_id
    LIMIT 1
)
WHERE shelf_id IS NULL;

-- Populate shelf_id in existing scans
UPDATE scans
SET shelf_id = (
    SELECT s.shelf_id
    FROM shelves s
    WHERE s.category = scans.category
    LIMIT 1
)
WHERE shelf_id IS NULL;
```

---

## Migration 007: Add Product Dimensions

**File**: `007_add_product_dimensions.sql`

**Purpose**: Enable shelf space calculations and capacity planning

**Note**: Uses PostgreSQL COMMENT syntax which is not supported in SQLite

```sql
-- Add dimension columns to products table
ALTER TABLE products
ADD COLUMN width_cm NUMERIC(6,2) CHECK (width_cm > 0),
ADD COLUMN height_cm NUMERIC(6,2) CHECK (height_cm > 0),
ADD COLUMN depth_cm NUMERIC(6,2) CHECK (depth_cm > 0),
ADD COLUMN weight_g NUMERIC(8,2) CHECK (weight_g > 0),
ADD COLUMN dimension_source TEXT CHECK (dimension_source IN ('manual', 'measured', 'manufacturer', 'estimated')),
ADD COLUMN dimension_updated_at TIMESTAMP;

-- Create index for querying products with dimensions
CREATE INDEX IF NOT EXISTS idx_products_dimensions ON products(width_cm, height_cm, depth_cm)
WHERE width_cm IS NOT NULL AND height_cm IS NOT NULL AND depth_cm IS NOT NULL;
```

---

## Migration 007: Sales Tables

**File**: `007_add_sales_tables.sql`

**Purpose**: Track sales transactions and revenue analytics

### Sales Transactions Table

```sql
CREATE TABLE IF NOT EXISTS sales_transactions (
    transaction_id TEXT PRIMARY KEY,
    store_id TEXT NOT NULL,
    timestamp DATETIME NOT NULL,
    total_amount REAL NOT NULL,
    currency TEXT DEFAULT 'SGD',
    payment_method TEXT,
    customer_id TEXT,
    staff_id TEXT,
    discount_amount REAL DEFAULT 0,
    tax_amount REAL DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (store_id) REFERENCES stores(store_id),
    FOREIGN KEY (staff_id) REFERENCES users(user_id)
);

CREATE INDEX IF NOT EXISTS idx_sales_store ON sales_transactions(store_id);
CREATE INDEX IF NOT EXISTS idx_sales_timestamp ON sales_transactions(timestamp);
CREATE INDEX IF NOT EXISTS idx_sales_customer ON sales_transactions(customer_id);
```

### Sales Line Items Table

```sql
CREATE TABLE IF NOT EXISTS sales_line_items (
    line_item_id TEXT PRIMARY KEY,
    transaction_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    product_name TEXT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL,
    line_total REAL NOT NULL,
    discount_amount REAL DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (transaction_id) REFERENCES sales_transactions(transaction_id) ON DELETE CASCADE,
    FOREIGN KEY (sku_id) REFERENCES products(sku_id)
);

CREATE INDEX IF NOT EXISTS idx_line_items_transaction ON sales_line_items(transaction_id);
CREATE INDEX IF NOT EXISTS idx_line_items_sku ON sales_line_items(sku_id);
```

### Daily Sales Summary Table

```sql
CREATE TABLE IF NOT EXISTS daily_sales_summary (
    summary_id TEXT PRIMARY KEY,
    store_id TEXT NOT NULL,
    date DATE NOT NULL,
    total_transactions INTEGER NOT NULL DEFAULT 0,
    total_revenue REAL NOT NULL DEFAULT 0,
    total_items_sold INTEGER NOT NULL DEFAULT 0,
    avg_transaction_value REAL,
    total_discounts REAL DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (store_id, date),
    FOREIGN KEY (store_id) REFERENCES stores(store_id)
);

CREATE INDEX IF NOT EXISTS idx_daily_sales_store ON daily_sales_summary(store_id);
CREATE INDEX IF NOT EXISTS idx_daily_sales_date ON daily_sales_summary(date);
```

### Sales Analytics Views

#### Hourly Sales Summary

```sql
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
```

#### Product Sales Performance

```sql
CREATE VIEW IF NOT EXISTS product_sales_performance AS
SELECT
    sli.sku_id,
    p.name as product_name,
    p.brand,
    p.category,
    COUNT(DISTINCT sli.transaction_id) as times_sold,
    SUM(sli.quantity) as total_quantity_sold,
    SUM(sli.line_total) as total_revenue,
    AVG(sli.unit_price) as avg_price,
    SUM(sli.discount_amount) as total_discounts
FROM sales_line_items sli
LEFT JOIN products p ON sli.sku_id = p.sku_id
GROUP BY sli.sku_id, p.name, p.brand, p.category;
```

#### Store Revenue Comparison

```sql
CREATE VIEW IF NOT EXISTS store_revenue_comparison AS
SELECT
    st.store_id,
    s.store_name,
    s.region,
    COUNT(DISTINCT st.transaction_id) as total_transactions,
    SUM(st.total_amount) as total_revenue,
    AVG(st.total_amount) as avg_transaction_value,
    SUM(st.discount_amount) as total_discounts,
    MIN(st.timestamp) as first_sale,
    MAX(st.timestamp) as last_sale
FROM sales_transactions st
LEFT JOIN stores s ON st.store_id = s.store_id
GROUP BY st.store_id, s.store_name, s.region;
```

---

## Database Initialization Process

The database is initialized automatically by the FastAPI application on startup. Here's the initialization flow:

### 1. Database Module (`database/db.py`)

```python
def init_db():
    """Initialize database with migrations"""
    migrations_dir = Path(__file__).parent / 'migrations'
    migration_files = sorted(migrations_dir.glob('*.sql'))

    for migration_file in migration_files:
        # Read and execute SQL
        with open(migration_file, 'r') as f:
            sql = f.read()

        # Execute migration
        with get_cursor() as cursor:
            cursor.executescript(sql)
```

### 2. Application Startup (`main.py`)

```python
@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    init_db()
    print("Database initialized successfully")
```

---

## Seed Data

### Running Seed Script

```bash
cd svc-api
python3 seed_database.py
```

### What Gets Seeded

1. **Stores**: Demo stores (SG001, SG002, etc.)
2. **Users**: Staff, managers, regional managers with demo credentials
3. **Scans**: Sample shelf scans with timestamps
4. **Detections**: Computer vision detections for each scan
5. **Violations**: Detected compliance issues
6. **Actions**: Staff action items

### Demo User Credentials

After seeding, you can login with:

**Store Staff**:
- Email: `staff.sg001@retail.com`
- Password: `password123`

**Store Manager**:
- Email: `manager.sg001@retail.com`
- Password: `password123`

**Regional Manager**:
- Email: `regional.apac@retail.com`
- Password: `password123`

---

## Database File Location

```
/svc-api/metadata.db
```

To inspect the database directly:

```bash
sqlite3 svc-api/metadata.db

# Common commands:
.tables              # List all tables
.schema products     # Show table schema
SELECT * FROM stores;  # Query data
.quit                # Exit
```

---

## Backup and Restore

### Backup Database

```bash
cp svc-api/metadata.db svc-api/metadata.db.backup
```

### Restore Database

```bash
cp svc-api/metadata.db.backup svc-api/metadata.db
```

### Export to SQL

```bash
sqlite3 svc-api/metadata.db .dump > backup.sql
```

### Import from SQL

```bash
sqlite3 svc-api/metadata.db < backup.sql
```

---

## Troubleshooting

### Database Locked Error

If you see "database is locked":

1. Close all connections to the database
2. Restart the API service
3. Check for stale Python processes: `ps aux | grep python`

### Migration Errors

If migrations fail:

1. Delete `metadata.db`
2. Restart the API service (it will recreate the database)
3. Run seed script to populate demo data

### Missing Tables

If tables are missing:

1. Check that all migration files exist in `/svc-api/database/migrations/`
2. Verify file permissions
3. Delete database and restart to re-run migrations

---

## Database Schema Diagram

```
products ──┐
           ├─→ pricing
           │
           ├─→ sales_line_items ──→ sales_transactions ──→ stores
           │                                               │
shelves ───┤                                               ├─→ scans ──┐
           │                                               │           │
           ├─→ planograms ──→ store_planogram_map ────────┘           ├─→ detections
           │                                                           │
users ─────┴───────────────────────────────────────────────────────────┼─→ violations
                                                                       │
                                                     actions ──────────┘
```

---

## Additional Resources

- **Database Module**: `/svc-api/database/db.py`
- **Migration Files**: `/svc-api/database/migrations/`
- **Seed Script**: `/svc-api/seed_database.py`
- **API Documentation**: http://localhost:8000/docs (when running)

---

## Contact

For issues or questions about database setup, please create an issue in the project repository.
