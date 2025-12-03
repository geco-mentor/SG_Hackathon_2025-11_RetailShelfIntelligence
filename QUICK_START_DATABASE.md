# Quick Start: Database Setup

Fast reference guide to set up the RetailShelf database on a new machine.

## TL;DR

```bash
cd /path/to/RetailShelf/svc-api
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 main.py  # Initializes database automatically
python3 seed_database.py  # Optional: Load demo data
```

## Prerequisites Checklist

- [ ] Python 3.11 or higher installed
- [ ] Git installed
- [ ] RetailShelf repository cloned

## Step-by-Step Setup

### 1. Navigate to API Directory

```bash
cd /path/to/RetailShelf/svc-api
```

### 2. Create Virtual Environment

**macOS/Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Start API Service (Auto-initializes Database)

```bash
python3 main.py
```

**Expected Output:**
```
Running migrations...
Database initialized successfully
INFO:     Uvicorn running on http://0.0.0.0:8000
```

**Database Created:** `/svc-api/metadata.db`

### 5. Seed Demo Data (Optional)

```bash
python3 seed_database.py
```

**Expected Output:**
```
📦 Seeding stores...
  ✅ SG001: Singapore Orchard
  ✅ SG002: Singapore Marina
📷 Seeding scans...
👥 Seeding users...
✅ Database seeded successfully!
```

## Verification

### Check Database File Exists

```bash
ls -lh svc-api/metadata.db
```

### Query Database

```bash
sqlite3 svc-api/metadata.db "SELECT COUNT(*) FROM stores;"
```

Expected: `2` (if seeded)

### Test API Health

```bash
curl http://localhost:8000/health
```

Expected:
```json
{"status":"healthy","service":"svc-api"}
```

### View API Documentation

Open browser: http://localhost:8000/docs

## Demo Login Credentials

After seeding, use these credentials:

**Store Staff:**
```
Email: staff.sg001@retail.com
Password: password123
```

**Store Manager:**
```
Email: manager.sg001@retail.com
Password: password123
```

**Regional Manager:**
```
Email: regional.apac@retail.com
Password: password123
```

## Database Tables

After initialization, you'll have these tables:

### Core Tables (15)
- `products` - Product master data
- `shelves` - Physical shelf definitions
- `planograms` - Shelf layout configurations
- `store_planogram_map` - Store-to-planogram mappings
- `pricing` - Product pricing history
- `users` - User accounts and roles
- `stores` - Store master data
- `scans` - Shelf scan records
- `violations` - Detected compliance issues
- `actions` - Staff action items
- `detections` - CV detection results
- `recommendations` - AI recommendations
- `sales_transactions` - Sales records
- `sales_line_items` - Transaction line items
- `daily_sales_summary` - Daily sales aggregates

### Views (5)
- `v_daily_actions` - Daily action metrics
- `v_store_compliance` - Store compliance scores
- `hourly_sales_summary` - Hourly sales data
- `product_sales_performance` - Product sales metrics
- `store_revenue_comparison` - Store revenue comparison

## Common Commands

### Inspect Database

```bash
# Open SQLite shell
sqlite3 svc-api/metadata.db

# List all tables
.tables

# Show table schema
.schema products

# Query data
SELECT * FROM stores;

# Exit
.quit
```

### Backup Database

```bash
cp svc-api/metadata.db svc-api/metadata.db.backup.$(date +%Y%m%d)
```

### Reset Database

```bash
# Stop API service first (Ctrl+C)
rm svc-api/metadata.db
python3 main.py  # Recreates database
python3 seed_database.py  # Re-seed data
```

### Export Database

```bash
sqlite3 svc-api/metadata.db .dump > backup.sql
```

### Import Database

```bash
sqlite3 svc-api/metadata.db < backup.sql
```

## Troubleshooting

### Error: "No module named 'fastapi'"

**Solution:**
```bash
source venv/bin/activate  # Activate virtual environment
pip install -r requirements.txt
```

### Error: "Database is locked"

**Solution:**
```bash
# Find Python processes
ps aux | grep python

# Kill stale processes
kill <PID>

# Restart API
python3 main.py
```

### Error: "Migration failed"

**Solution:**
```bash
# Delete database
rm svc-api/metadata.db

# Restart API (recreates database)
python3 main.py
```

### Database file missing

**Check location:**
```bash
ls -la svc-api/metadata.db
```

**Verify you're in the right directory:**
```bash
pwd  # Should show: /path/to/RetailShelf/svc-api
```

### Empty tables after seeding

**Re-run seed script:**
```bash
python3 seed_database.py
```

### Can't connect to API

**Check if API is running:**
```bash
lsof -i :8000
```

**Expected output:**
```
COMMAND   PID USER   FD   TYPE DEVICE SIZE/OFF NODE NAME
python3  1234 user    5u  IPv4  ...      0t0  TCP *:8000 (LISTEN)
```

## Migration Files

All migrations are in `/svc-api/database/migrations/`:

```
001_init_schema_sqlite.sql          - Core product/shelf tables
002_create_users_table.sql          - User authentication
003_create_analytics_tables.sql     - Operational tables
004_create_detections_recommendations.sql - CV/AI tables
005_create_planogram_tables.sql     - Planogram config
006_add_shelf_id.sql                - Shelf relationships
007_add_product_dimensions.sql      - Product dimensions
007_add_sales_tables.sql            - Sales analytics
```

## File Structure

```
RetailShelf/
├── svc-api/
│   ├── database/
│   │   ├── db.py                   # Database initialization
│   │   └── migrations/             # SQL migration files
│   ├── metadata.db                 # SQLite database (created)
│   ├── seed_database.py            # Seed script
│   ├── main.py                     # API entry point
│   ├── requirements.txt            # Python dependencies
│   └── venv/                       # Virtual environment
```

## Next Steps

1. **Explore API**: Visit http://localhost:8000/docs
2. **Test endpoints**: Try `/api/stores`, `/api/scans`, etc.
3. **Load more data**: Create your own seed scripts
4. **Start other services**:
   ```bash
   # In separate terminals:
   cd ../svc-cv && python3 main.py      # Computer Vision service
   cd ../app-staff-web && npm run dev   # Staff web dashboard
   cd ../app-mobile && npx expo start   # Mobile app
   ```

## Additional Documentation

For detailed information, see:
- [DATABASE_SETUP.md](DATABASE_SETUP.md) - Complete database documentation
- [README.md](README.md) - Project overview
- API Docs: http://localhost:8000/docs

## Quick Reference Card

| Task | Command |
|------|---------|
| Start API | `python3 main.py` |
| Seed data | `python3 seed_database.py` |
| Check health | `curl http://localhost:8000/health` |
| Backup DB | `cp metadata.db metadata.db.backup` |
| Reset DB | `rm metadata.db && python3 main.py` |
| Inspect DB | `sqlite3 metadata.db` |
| View tables | `.tables` (in sqlite3 shell) |
| Exit sqlite3 | `.quit` |

## Support

For issues or questions:
- Check [DATABASE_SETUP.md](DATABASE_SETUP.md) for detailed documentation
- Review migration files in `/svc-api/database/migrations/`
- Check API logs for error messages
- Verify all prerequisites are installed
