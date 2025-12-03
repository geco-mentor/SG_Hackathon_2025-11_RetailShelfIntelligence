# RetailShelf Intelligence Platform - System Architecture Documentation

## Table of Contents

1. [System Overview](#system-overview)
2. [Architecture Layers](#architecture-layers)
3. [Service Descriptions](#service-descriptions)
4. [Technology Stack](#technology-stack)
5. [Data Flow & Communication](#data-flow--communication)
6. [API Reference](#api-reference)
7. [Database Schema](#database-schema)
8. [Authentication & Authorization](#authentication--authorization)
9. [Key Workflows](#key-workflows)
10. [Deployment & Infrastructure](#deployment--infrastructure)

---

## System Overview

RetailShelf Intelligence Platform is a comprehensive retail shelf management system that uses computer vision and AI to automate planogram compliance checking, product detection, and shelf analytics.

### Core Capabilities

- **Automated Shelf Auditing:** Mobile image capture with real-time quality feedback
- **AI-Powered Detection:** YOLOv8 + GPT-4 Vision for product recognition
- **Planogram Compliance:** Automated checking against expected layouts (integrated POG matching)
- **Task Management:** Action items generated from compliance violations
- **Analytics Dashboard:** Real-time KPIs, trends, and store performance metrics
- **Multi-Store Support:** Regional and store-level management

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Client Layer                         │
│  Mobile App (React Native)    Web Dashboard (React)        │
└────────────────┬────────────────────────┬───────────────────┘
                 │                        │
┌────────────────▼────────────────────────▼───────────────────┐
│               API Service (svc-api:8000)                    │
│   Orchestration • Auth • Metadata • POG • File Serving      │
└────┬────────────────────────────────────────────────────────┘
     │
┌────▼─────────────┐
│  svc-cv:8001     │
│  Vision Service  │
└──────────────────┘
     │
     │
┌────▼─────────────┐              ┌─────────────────┐  ┌─────┐
│  OpenAI GPT-4V   │              │ SQLite Database │  │Files│
└──────────────────┘              └─────────────────┘  └─────┘
```

---

## Architecture Layers

### 1. Client Layer

**Mobile Application (app-mobile)**
- React Native 0.81.5 with Expo 54.0.23
- Camera-based shelf image capture
- Real-time quality assessment (blur, brightness, glare)
- Offline upload queue
- JWT authentication
- History and scan results viewer

**Web Dashboard (app-staff-web)**
- React 18.2.0 SPA with Vite build tool
- Role-based dashboards (Store Manager, Regional Manager)
- KPI visualization (Recharts)
- Capture logs with advanced filtering
- Action management and bulk operations
- Multi-store analytics

### 2. API Service Layer

**svc-api (Port 8000)**
- FastAPI-based orchestration service
- Coordinates image processing pipeline
- Authentication & authorization (JWT)
- Product catalog & metadata management
- Scan, violation, detection storage
- Action lifecycle management
- Analytics computation
- POG (Planogram) matching engine
- Static file serving for uploaded images
- Error handling and logging

### 3. Computer Vision Layer

**svc-cv (Port 8001)**
- Computer Vision microservice
- YOLOv8 object detection
- GPT-4 Vision API integration
- EasyOCR price reading
- Image quality assessment

### 4. Infrastructure Layer

**SQLite Database**
- Primary data store (development)
- Product catalog, planograms, users
- Scan history and violations
- Action tracking
- File: svc-api/metadata.db

**File Storage**
- `/data/uploads/` directory
- Shelf images in JPG/PNG format
- Static file serving via FastAPI

**ML Models**
- YOLOv8 weights (auto-downloaded)
- EasyOCR models
- Cached in `/app/models/` or `cv_models` volume

---

## Service Descriptions

### svc-api (Consolidated API Service)

**Responsibilities:**
- Image upload endpoint with multipart form handling
- **Synchronous processing pipeline** (immediate results):
  1. CV detection → svc-cv (HTTP call)
  2. POG validation → internal POG matcher (Hungarian algorithm)
  3. Violation detection → internal rule engine
  4. Database persistence → internal database module
- JWT token generation & validation
- Product catalog management
- User authentication & authorization
- Scan, violation, detection storage
- Action lifecycle management
- Analytics computation
- Static file serving (`/images/{filename}`)
- Returns complete results in single request (~1.5-2 seconds)

**Key Endpoints:**
- `POST /api/v1/images/upload` - Upload shelf image
- `POST /api/v1/images/check-quality` - Real-time quality check
- `POST /auth/login` - User authentication
- `POST /auth/refresh` - Token refresh
- `GET /auth/me` - Current user info
- `GET /meta/products` - Product catalog
- `POST /meta/products/bulk` - Bulk product upload
- `GET /scans` - List scans with filters
- `GET /violations` - Violation history
- `GET /actions` - Action items
- `PATCH /actions/{action_id}` - Update action status
- `GET /analytics/kpis` - Dashboard KPIs
- `GET /analytics/trends` - Trend data
- `GET /stores` - List accessible stores

**Dependencies:**
- svc-cv (HTTP calls via httpx for detection only)
- SQLite database (internal)
- File system (image storage)

**Configuration:**
```python
CV_SERVICE_URL = "http://svc-cv:8001"
SQLITE_PATH = "/data/metadata.db"
UPLOAD_DIR = "/data/uploads"
SECRET_KEY = "your-secret-key"
# Note: Processing is synchronous - no queue/async workers
```

---

### svc-cv (Computer Vision Service)

**Responsibilities:**
- Product detection using YOLOv8
- Enhanced detection with GPT-4 Vision API
- OCR for price tag reading (EasyOCR)
- Image quality assessment:
  - Blur detection (Laplacian variance)
  - Brightness analysis (mean luminosity)
  - Glare detection (bright spot identification)
- Planogram compliance validation:
  - Missing product detection
  - Excess product detection
  - Sequential order verification
  - Price mismatch identification
  - Compliance score calculation

**Key Architecture: YOLO + VLM Hybrid**

The CV service uses an optimal hybrid approach:

```
Image → YOLO (detect bboxes) → VLM (identify each product) → OCR (fallback)
```

**Why this architecture?**
- **YOLO's strength**: Complete, accurate bounding box detection (100% recall)
- **VLM's strength**: Accurate product identification from images
- **OCR's role**: Reliable fallback for text-based matching

**Performance:**
- Detection Recall: 100% ✅
- SKU Accuracy: High ✅
- Latency (12 products): ~1.5s
- Cost per image: $0.12

For detailed CV architecture, see [ARCHITECTURE.md](./ARCHITECTURE.md)

**POG Module (Integrated):**
- Planogram matching using Hungarian algorithm
- Detection-to-slot assignment with IoU scoring
- Violation detection (missing, misplaced, unexpected)
- Rule engine for action generation
- Configuration: `/svc-api/config/pog_config.yml`

**Database Module (Integrated):**
- SQLite connection management
- Context manager pattern for transactions
- Schema: products, planograms, users, scans, violations, detections, actions
- Migrations in `/svc-api/database/migrations/`

---

## Technology Stack

### Mobile App (app-mobile)

| Category | Technology | Version | Purpose |
|----------|-----------|---------|---------|
| Framework | React Native | 0.81.5 | Cross-platform mobile development |
| Platform | Expo | 54.0.23 | Development and build tooling |
| Language | TypeScript | - | Type-safe JavaScript |
| Navigation | @react-navigation | 7.1.8 | Screen routing and navigation |
| Camera | expo-camera | 17.0.9 | Camera access and image capture |
| Camera | react-native-vision-camera | 4.7.2 | Advanced camera controls |
| HTTP | axios | 1.6.0 | API requests |
| Storage | @react-native-async-storage | 2.2.0 | Local key-value storage |
| Date | date-fns | 3.0.0 | Date formatting and manipulation |

### Web Dashboard (app-staff-web)

| Category | Technology | Version | Purpose |
|----------|-----------|---------|---------|
| Framework | React | 18.2.0 | UI library |
| Build Tool | Vite | 5.0.8 | Fast dev server and bundler |
| Routing | react-router-dom | 6.20.0 | SPA routing |
| HTTP | axios | 1.6.2 | API requests |
| Charts | recharts | 3.4.1 | Analytics visualizations |
| Icons | lucide-react | 0.553.0 | Icon library |

### svc-api (API Gateway)

| Category | Technology | Version | Purpose |
|----------|-----------|---------|---------|
| Framework | FastAPI | 0.109.0 | High-performance async web framework |
| Server | Uvicorn | 0.27.0 | ASGI server |
| Validation | Pydantic | 2.5.3 | Data validation and settings |
| Auth | python-jose | 3.3.0 | JWT encoding/decoding |
| Auth | passlib | 1.7.4 | Password hashing (bcrypt) |
| Auth | bcrypt | 4.1.2 | Password hashing |
| HTTP Client | httpx | 0.26.0 | Async HTTP client (for CV service calls) |
| Database | sqlite3 | Built-in | SQLite database |
| POG Matching | numpy | >=1.24.0 | Array operations |
| POG Matching | scipy | >=1.10.0 | Hungarian algorithm (linear_sum_assignment) |
| Configuration | pyyaml | 6.0.1 | POG config parsing |

### svc-cv (Computer Vision)

| Category | Technology | Version | Purpose |
|----------|-----------|---------|---------|
| Framework | FastAPI | 0.115.0 | Web framework |
| CV Framework | Ultralytics | 8.3.0 | YOLOv8 object detection |
| Image Processing | opencv-python | 4.10.0.84 | Image manipulation |
| OCR | easyocr | 1.7.1 | Text extraction from images |
| AI | openai | >=1.12.0 | GPT-4 Vision API |
| Arrays | numpy | 1.26.4 | Numerical operations |


---

## Data Flow & Communication

### Image Upload Pipeline (Synchronous - All Steps in Single Request)

```
Mobile App
    │ POST /api/v1/images/upload
    │ FormData: file, category, timestamp
    │ Header: Authorization: Bearer token
    │ (Processing happens synchronously - returns when complete)
    ▼
┌─────────────────────────────────────────────────────────────┐
│ svc-api (Port 8000)                                         │
│ 1. Validate JWT token (internal auth module)               │
│ 2. Save image to /data/uploads/                            │
└────┬────────────────────────────────────────────────────────┘
     │
     │ Step 1: CV Detection
     │ POST /predict (HTTP call to svc-cv)
     ▼
┌─────────────────────────────────────────────────────────────┐
│ svc-cv (Port 8001)                                          │
│ 1. YOLO bbox detection                                      │
│ 2. VLM product identification                               │
│ 3. OCR fallback (if needed)                                 │
│ 4. Quality metrics calculation                              │
│ Returns: {detections, quality}                              │
└────┬────────────────────────────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────────────────────────────────┐
│ svc-api (Port 8000)                                         │
│ Step 2: POG Validation (internal POG matcher)               │
│ - Fetch planogram from database                             │
│ - Fetch top SKUs from database                              │
│ - Run Hungarian algorithm for detection-to-slot matching    │
│ - Detect violations (missing, misplaced, unexpected)        │
│ Returns: {matched_slots, unmatched_slots, violations}       │
└────┬────────────────────────────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────────────────────────────────┐
│ svc-api (Port 8000)                                         │
│ Step 3: Action Generation (internal rule engine)            │
│ - Convert violations to action items                        │
│ - Assign priorities (high, medium, low)                     │
│ - Calculate due times                                       │
│ Returns: {actions}                                          │
└────┬────────────────────────────────────────────────────────┘
     │
     ▼
┌─────────────────────────────────────────────────────────────┐
│ svc-api (Port 8000)                                         │
│ Step 4: Database Persistence (internal database module)     │
│ - INSERT INTO scans                                         │
│ - INSERT INTO violations                                    │
│ - INSERT INTO detections                                    │
│ - INSERT INTO recommendations                               │
│ - INSERT INTO actions                                       │
└────┬────────────────────────────────────────────────────────┘
     │
     ▼
Mobile App receives complete response:
{
  success: true,
  scan_id: "scan_123",
  detections_count: 15,
  violations_count: 3,
  compliance_score: 80.0
}

Total processing time: ~1.5-2 seconds
(No queuing - all processing happens synchronously)
```

### Authentication Flow

```
Client App → POST /auth/login
            {email, password}
              ↓
svc-api validates:
1. Query user from database (internal)
2. Verify password (bcrypt)
3. Generate access_token (1h)
4. Generate refresh_token (7d)
              ↓
Returns: {
  access_token,
  refresh_token,
  user: {user_id, email, role, store_ids}
}
              ↓
Client stores tokens in
AsyncStorage/localStorage
              ↓
All requests include:
Header: Authorization: Bearer <access_token>
              ↓
On 401 error:
1. POST /auth/refresh
2. Get new access_token
3. Retry request
```

---

## API Reference

### svc-api Endpoints

#### Image Upload
```http
POST /api/v1/images/upload
Content-Type: multipart/form-data
Authorization: Bearer <access_token>

Form Data:
- file: binary (JPEG/PNG image)
- photos: string (category, e.g., "Cereals")
- timestamp: string (ISO 8601 format)

Response 200:
{
  "success": true,
  "scan_id": "20250115_143020_SG001",
  "detections_count": 15,
  "violations_count": 3,
  "compliance_score": 80.0
}
```

#### Quality Check
```http
POST /api/v1/images/check-quality
Content-Type: multipart/form-data

Form Data:
- file: binary (JPEG/PNG image)

Response 200:
{
  "blur_score": 0.15,
  "brightness": 0.85,
  "glare_score": 0.05,
  "status": "good"
}
```

#### Authentication

**Login:**
```http
POST /auth/login
Content-Type: application/json

{
  "email": "manager@retail.com",
  "password": "password123"
}

Response 200:
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",
  "token_type": "bearer",
  "user": {
    "user_id": "USR123",
    "email": "manager@retail.com",
    "role": "store_manager",
    "store_ids": ["SG001", "SG002"]
  }
}
```

**Refresh Token:**
```http
POST /auth/refresh
Authorization: Bearer <refresh_token>

Response 200:
{
  "access_token": "eyJ...",
  "token_type": "bearer"
}
```

#### Analytics

**Dashboard KPIs:**
```http
GET /analytics/kpis?store_id=SG001&from=2025-01-01&to=2025-01-31
Authorization: Bearer <access_token>

Response 200:
{
  "total_actions": 150,
  "pending_actions": 45,
  "completed_actions": 105,
  "compliance_score": 87.5
}
```

**Trends:**
```http
GET /analytics/trends?store_id=SG001&days=7

Response 200:
[
  {
    "date": "2025-01-15",
    "completed": 10,
    "pending": 5,
    "total": 15
  }
]
```

---

## Database Schema

### Core Tables

#### users
```sql
CREATE TABLE users (
    user_id VARCHAR(20) PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL, -- store_staff, store_manager, regional_manager
    store_ids TEXT, -- JSON: ["SG001", "SG002"]
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### scans
```sql
CREATE TABLE scans (
    scan_id VARCHAR(100) PRIMARY KEY,
    store_id VARCHAR(20) REFERENCES stores(store_id),
    category VARCHAR(100),
    timestamp TIMESTAMP NOT NULL,
    image_url VARCHAR(500),
    total_violations INTEGER DEFAULT 0,
    compliance_score DECIMAL(5, 2),
    quality_blur DECIMAL(5, 2),
    quality_brightness DECIMAL(5, 2),
    quality_glare DECIMAL(5, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### violations
```sql
CREATE TABLE violations (
    violation_id VARCHAR(100) PRIMARY KEY,
    scan_id VARCHAR(100) REFERENCES scans(scan_id) ON DELETE CASCADE,
    type VARCHAR(50) NOT NULL, -- missing_product, excess_quantity, out_of_order, price_mismatch
    severity VARCHAR(20), -- high, medium, low
    sku VARCHAR(50),
    message TEXT,
    details TEXT, -- JSON
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

#### actions
```sql
CREATE TABLE actions (
    action_id VARCHAR(100) PRIMARY KEY,
    scan_id VARCHAR(100) REFERENCES scans(scan_id),
    store_id VARCHAR(20) REFERENCES stores(store_id),
    action_type VARCHAR(50) NOT NULL,
    status VARCHAR(20) DEFAULT 'OPEN', -- OPEN, IN_PROGRESS, DONE
    priority VARCHAR(20), -- high, medium, low
    due_by TIMESTAMP,
    assigned_to VARCHAR(20) REFERENCES users(user_id),
    completed_by VARCHAR(20) REFERENCES users(user_id),
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

For complete schema, see inline documentation in [svc-api/models.py](../svc-api/models.py)

---

## Authentication & Authorization

### JWT Token Structure

**Access Token (1 hour expiry):**
```json
{
  "user_id": "USR86316F1F",
  "email": "manager@retail.com",
  "role": "store_manager",
  "store_ids": ["SG001", "SG002"],
  "exp": 1737138398,
  "iat": 1737134798,
  "type": "access"
}
```

**Refresh Token (7 days expiry):**
```json
{
  "user_id": "USR86316F1F",
  "exp": 1737739598,
  "iat": 1737134798,
  "type": "refresh"
}
```

### Roles & Permissions

| Role | Permissions | Store Access | Dashboard Features |
|------|-------------|-------------|-------------------|
| **store_staff** | Upload images, View scans, Update actions | Only assigned stores | Overview, Actions, Trends tabs |
| **store_manager** | All staff permissions + Analytics + Manage actions | Only assigned stores | All tabs including Store Performance |
| **regional_manager** | All permissions + Cross-store analytics | All stores | All tabs including Store Performance |

**Mobile Dashboard Access:**
- **store_staff**: Can view Overview, Actions, and Action Trends tabs. Store Performance tab is hidden and API call is not made.
- **store_manager** & **regional_manager**: Can view all tabs including Store Performance for cross-store comparisons.

---

## Key Workflows

### 1. Real-Time Image Quality Feedback

```
1. User opens camera screen
   ↓
2. Every 2 seconds, capture frame
   ↓
3. POST /api/v1/images/check-quality
   ↓
4. svc-cv analyzes:
   - Blur: Laplacian variance
   - Brightness: Mean luminosity
   - Glare: Bright spot detection
   ↓
5. Mobile app displays feedback:
   ✓ Blur: Good
   ⚠ Brightness: Too dark
   ✓ Glare: Good
```

### 2. Planogram Compliance Checking

```
1. Detections from YOLO+VLM:
   [{sku: "K001", bbox: [...], conf: 0.95}, ...]
   ↓
2. Fetch expected planogram from database
   ↓
3. Check missing products:
   Expected: K001 (3), K002 (2)
   Detected: K001 (2), K002 (2)
   Violation: K001 insufficient_quantity
   ↓
4. Check sequential order:
   Expected: K001, K002, K003
   Detected: K001, K003, K002
   Violation: out_of_order
   ↓
5. Check price mismatches:
   K001 expected $4.99, detected $5.49
   Violation: price_mismatch
   ↓
6. Calculate compliance score:
   (1 - violations/expected) * 100
   ↓
7. Generate recommendations:
   - Restock K001 (priority: high)
   - Reorder products (priority: medium)
   - Update price tag (priority: high)
```

### 3. Action Management

```
1. Recommendations generated → Create actions
   ↓
2. Staff views "My Actions" dashboard
   ↓
3. Staff clicks "Start" → Status: IN_PROGRESS
   ↓
4. Staff completes task → Status: DONE
   ↓
5. Dashboard KPIs update in real-time
```

---

## Deployment & Infrastructure

### Current Deployment (Development)

**Active Services:**
```
svc-api (port 8000)    # Consolidated API service (auth, metadata, POG, orchestration)
svc-cv (port 8001)     # Computer vision service
```

**Storage:**
```
/data/uploads/           # Shelf images
svc-api/metadata.db      # SQLite database
/svc-cv/models/          # ML model cache (YOLO, VLM)
```

**Deployment Options:**
- Docker Compose (infra/docker-compose.yml) - recommended
- Manual service startup for development

### Startup Sequence

```
1. Start svc-cv (loads YOLO + VLM models)
   ↓
2. Start svc-api (initializes database, POG services)
   ↓
3. System ready - accepts upload requests
```

### Health Checks

```bash
# API Health
curl http://localhost:8000/health

# CV Service
curl http://localhost:8001/health
```

---

## Performance Considerations

### Image Processing Optimization

1. **YOLO + VLM Hybrid:**
   - 100% detection recall
   - ~1.5s latency for 12 products
   - $0.12 per image (cost-effective)

2. **Image Compression:**
   - Mobile compresses to 80% JPEG quality
   - Reduces upload time from 3s → 1s

3. **Synchronous Processing:**
   - No queue overhead
   - Immediate results
   - Simple architecture
   - Good for development/demo

4. **Product Catalog Access:**
   - Loaded from svc-api database on each request
   - Future: Could cache in svc-cv for faster lookups

### Database Optimization

1. **Indexes:**
   - All foreign keys indexed
   - Composite indexes on (store_id, timestamp)
   - (store_id, status) for actions

2. **Connection Pooling:**
   - SQLAlchemy pool_size=10
   - Max overflow=20

---

## Security Considerations

1. **Authentication:**
   - Bcrypt password hashing (cost=12)
   - JWT tokens with HS256
   - Separate access/refresh tokens

2. **Authorization:**
   - Role-based access control
   - Store-level data isolation
   - Token validation on all endpoints

3. **File Upload:**
   - Max size: 10MB
   - Allowed: .jpg, .jpeg, .png only
   - UUID-based filenames

4. **Production:**
   - HTTPS/TLS required
   - Rate limiting recommended
   - Environment variable secrets

---

## Future Enhancements

1. **Async Processing:** Add Redis + Celery for queue-based processing at scale
2. **Real-time Updates:** WebSocket for live progress tracking
3. **Advanced Analytics:** Predictive forecasting, anomaly detection
4. **Database:** Migrate to PostgreSQL for multi-user production use
5. **Scalability:** Horizontal scaling, load balancers
6. **ML Improvements:** Fine-tuned models, 3D planogram visualization
7. **Mobile:** Offline-first architecture, AR overlay, voice commands

---

## Architecture Evolution

### Before Consolidation (6 Services)
- svc-api: Orchestration only
- svc-cv: Computer vision
- svc-meta: Metadata & auth
- svc-pog: POG matching
- svc-rules: Business rules
- dashboard: Streamlit analytics

### After Consolidation (2 Services)
- **svc-api (Port 8000):** Consolidated service containing:
  - Orchestration
  - Authentication & authorization
  - Metadata management
  - POG matching (Hungarian algorithm)
  - Business rules engine
  - Database operations
- **svc-cv (Port 8001):** Computer vision only

### Benefits
- Simpler deployment (2 services vs 6)
- Reduced network overhead (eliminated HTTP hops)
- Easier maintenance
- Lower infrastructure costs
- Faster processing (direct function calls)

---

## Note: Docker Compose Configuration

A complete **Docker Compose setup** exists in `infra/docker-compose.yml` with:
- svc-api and svc-cv containerized
- Development and production overlays
- Volume mounts for data persistence
- Network configuration

**Current deployment options:**
- ✅ Docker Compose (recommended)
- ✅ Manual service startup (development)

---

*Last Updated: 2025-11-18*
*Updated to reflect consolidated 2-service architecture and removal of svc-meta folder*
*For CV Architecture details, see [ARCHITECTURE.md](./ARCHITECTURE.md)*
*For Architecture Diagram, see [architecture-diagram.md](./architecture-diagram.md)*
