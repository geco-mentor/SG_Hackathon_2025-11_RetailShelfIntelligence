# Phase 2: svc-meta → svc-api Migration Guide

## ✅ Completed Steps

### 1. Database Module
- ✅ Created `/svc-api/database/` directory
- ✅ Copied `database.py` → `database/db.py`
- ✅ Created `database/__init__.py`
- ✅ Copied all SQL migrations to `database/migrations/`

### 2. Models
- ✅ Merged all Pydantic models from svc-meta into `svc-api/models.py`
- ✅ Added 275 lines of metadata models (Product, Shelf, Planogram, Pricing, User, Auth models)

### 3. Authentication
- ✅ Merged `auth_utils.py` into `svc-api/auth.py`
- ✅ Added `hash_password()`, `verify_password()`, `create_access_token()`, `create_refresh_token()`
- ✅ Updated requirements.txt with `bcrypt==4.1.2`

---

## 📋 Remaining Work

### Step 1: Create Authentication Router

**File:** `/svc-api/routers/auth.py`

**Endpoints to copy from `svc-meta/main_sqlite.py` lines 394-593:**
- `POST /auth/login` (lines 394-465)
- `POST /auth/refresh` (lines 468-528)
- `GET /auth/me` (lines 531-592)

**Template:**
```python
"""
Authentication Router
Handles login, token refresh, and user information
"""
import json
from fastapi import APIRouter, HTTPException, Query, Depends
from database import Database, get_db
from models import LoginRequest, LoginResponse, RefreshTokenRequest, User
from auth import verify_password, create_access_token, create_refresh_token, decode_token

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest, db: Database = Depends(get_db)):
    # Copy implementation from svc-meta/main_sqlite.py lines 395-465
    pass

@router.post("/refresh")
async def refresh_token(request: RefreshTokenRequest, db: Database = Depends(get_db)):
    # Copy implementation from svc-meta/main_sqlite.py lines 469-528
    pass

@router.get("/me", response_model=User)
async def get_current_user(authorization: str = Query(None, alias="Authorization"), db: Database = Depends(get_db)):
    # Copy implementation from svc-meta/main_sqlite.py lines 532-592
    pass
```

### Step 2: Create Metadata Router

**File:** `/svc-api/routers/metadata.py`

**Endpoints to copy:**
- Products: lines 74-187
  - `GET /meta/products` - List products with filters
  - `POST /meta/products` - Create product
  - `POST /meta/products/bulk` - Bulk upload CSV

- Shelves: lines 189-207
  - `POST /meta/shelves` - Create shelf

- Planograms: lines 209-249
  - `GET /meta/planograms/{planogram_id}` - Get planogram
  - `POST /meta/planograms` - Create planogram

- Store-Planogram Mapping: lines 251-338
  - `GET /meta/store-planogram` - Get active planogram for store/category
  - `POST /meta/store-planogram` - Create mapping
  - `GET /meta/store-categories` - Get categories for store

- Pricing: lines 340-392
  - `GET /meta/pricing` - Get pricing with filters
  - `POST /meta/pricing` - Create pricing

### Step 3: Create Scans Router

**File:** `/svc-api/routers/scans.py`

**Endpoints to copy:**
- `GET /scans` (lines 659-761) - List scans with filters
- `GET /scans/{scan_id}` (lines 763-858) - Get scan detail
- `POST /scans` (lines 860-903) - Create scan
- `POST /violations` (lines 1325-1371) - Create violation
- `POST /detections` (lines 1373-1418) - Create detection
- `POST /recommendations` (lines 1420-1464) - Create recommendation

### Step 4: Create Actions Router

**File:** `/svc-api/routers/actions.py`

**Endpoints to copy:**
- `GET /actions` (lines 905-978) - List actions with filters
- `PATCH /actions/{action_id}` (lines 980-1034) - Update action
- `GET /actions/daily` (lines 1036-1163) - Actions by day aggregation
- `GET /actions/by-type` (lines 1165-1232) - Actions by type aggregation
- `GET /actions/compliance` (lines 1234-1323) - Compliance metrics
- `POST /actions` (lines 1466-1520) - Create action

### Step 5: Create Analytics Router

**File:** `/svc-api/routers/analytics.py`

**Endpoints to copy from svc-meta (lines 1522-1896):**
- `GET /analytics/kpis` - KPI summary
- `GET /analytics/trends` - Trends over time
- `GET /analytics/actions-by-type` - Action type distribution
- `GET /analytics/compliance` - Compliance scores
- `GET /analytics/store-performance` - Store comparison

### Step 6: Create Stores Router

**File:** `/svc-api/routers/stores.py`

**Endpoint to copy:**
- `GET /api/stores` (lines 599-657) - List stores

### Step 7: Update main.py

Add to `svc-api/main.py`:
```python
from database import init_db
from routers import rules_router
from routers.auth import router as auth_router
from routers.metadata import router as metadata_router
from routers.scans import router as scans_router
from routers.actions import router as actions_router
from routers.analytics import router as analytics_router
from routers.stores import router as stores_router

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    print("🚀 Starting Retail Shelf Intelligence API...")
    init_db()
    print("✅ Database initialized")

# Include all routers
app.include_router(rules_router)
app.include_router(auth_router)
app.include_router(metadata_router)
app.include_router(scans_router)
app.include_router(actions_router)
app.include_router(analytics_router)
app.include_router(stores_router)
```

### Step 8: Update routers/__init__.py

```python
from .rules import router as rules_router
from .auth import router as auth_router
from .metadata import router as metadata_router
from .scans import router as scans_router
from .actions import router as actions_router
from .analytics import router as analytics_router
from .stores import router as stores_router

__all__ = [
    'rules_router',
    'auth_router',
    'metadata_router',
    'scans_router',
    'actions_router',
    'analytics_router',
    'stores_router'
]
```

### Step 9: Update Client Applications

#### Mobile App (`app-mobile/src/config/api.ts`):
```typescript
// Remove METADATA_URL
export const API_CONFIG = {
  BASE_URL: 'http://192.168.18.131:8000',
  // METADATA_URL: removed
  TIMEOUT: 180000,
  RETRY_ATTEMPTS: 3,
  RETRY_DELAY: 1000,
};
```

Update API calls to use only `BASE_URL`:
- `/auth/login` → `${BASE_URL}/auth/login`
- `/scans` → `${BASE_URL}/scans`
- `/actions` → `${BASE_URL}/actions`

#### Web App (`app-staff-web/src/services/api.js`):
```javascript
// Remove metadataAPI instance
const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// Single axios instance
export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

// Update all API calls to use single 'api' instance
export const authAPI = {
  login: (credentials) => api.post('/auth/login', credentials),
  refresh: (token) => api.post('/auth/refresh', { refresh_token: token }),
};

export const scansAPI = {
  getScans: (params) => api.get('/scans', { params }),
  getScan: (scanId) => api.get(`/scans/${scanId}`),
};
```

### Step 10: Update svc-pog Configuration

**File:** `svc-pog/config.yml`

Update `meta_service_url`:
```yaml
meta_service_url: http://svc-api:8000
```

Update endpoints in `svc-pog/main.py`:
- `/meta/store-planogram` → `/meta/store-planogram`
- `/meta/top-skus` → `/meta/products?is_top_sku=true`

### Step 11: Update docker-compose.yml

Remove svc-meta service:
```yaml
# Remove entire svc-meta service block

# Update svc-api environment
svc-api:
  environment:
    CV_SERVICE_URL: http://svc-cv:8001
    SQLITE_PATH: /data/metadata.db  # Add this
    # Remove META_SERVICE_URL
  volumes:
    - ../svc-api:/app
    - ../data:/data
  depends_on:
    # Remove svc-meta dependency
```

### Step 12: Update .env.example

Remove META_SERVICE_URL:
```bash
# Service URLs (for inter-service communication)
API_SERVICE_URL=http://svc-api:8000
CV_SERVICE_URL=http://svc-cv:8001
# Remove: META_SERVICE_URL=http://svc-meta:8001
```

Add database path:
```bash
# Database Configuration (SQLite)
SQLITE_PATH=/data/metadata.db
```

### Step 13: Test End-to-End

1. **Build and start services:**
   ```bash
   cd infra
   docker-compose down
   docker-compose up --build -d
   ```

2. **Test authentication:**
   ```bash
   curl -X POST http://localhost:8000/auth/login \
     -H "Content-Type: application/json" \
     -d '{"email": "staff.sg001@retail.com", "password": "password123"}'
   ```

3. **Test metadata endpoints:**
   ```bash
   curl http://localhost:8000/meta/products
   curl http://localhost:8000/meta/planograms/POG_SN_SMALL
   ```

4. **Test scans and actions:**
   ```bash
   curl http://localhost:8000/scans
   curl http://localhost:8000/actions
   ```

5. **Test mobile app login**
6. **Test web app login and dashboard**

---

## Quick Reference: File Locations

### Source Files (svc-meta):
- `main_sqlite.py` - All endpoint implementations
- `database.py` - Database class
- `models.py` - Pydantic models
- `auth_utils.py` - Auth utilities
- `migrations/` - SQL migrations

### Target Files (svc-api):
- `database/db.py` - ✅ Done
- `models.py` - ✅ Done
- `auth.py` - ✅ Done
- `routers/auth.py` - TODO
- `routers/metadata.py` - TODO
- `routers/scans.py` - TODO
- `routers/actions.py` - TODO
- `routers/analytics.py` - TODO
- `routers/stores.py` - TODO
- `main.py` - TODO (add startup event and include routers)

---

## Estimated Time

- Creating routers: 4-6 hours
- Updating clients: 1-2 hours
- Testing: 2-3 hours
- **Total: 7-11 hours**

---

## Notes

- All database access uses the `Database` class with context managers
- All endpoints use `db: Database = Depends(get_db)` for database injection
- Authentication endpoints parse `store_ids` from JSON format in database
- Maintain same endpoint paths for backward compatibility
- Test each router individually before moving to next one
