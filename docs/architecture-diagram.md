# RetailShelf Intelligence Platform - Architecture Diagram

## System Architecture Overview

```mermaid
graph TB
    subgraph "Client Layer"
        Mobile["📱 Mobile App<br/>React Native + Expo<br/>Port: 19000-19002"]
        Web["🖥️ Web Dashboard<br/>React + Vite<br/>Port: 5173"]
    end

    subgraph "API Service Layer"
        API["🚀 svc-api<br/>FastAPI + Uvicorn<br/>Port: 8000<br/>---<br/>• Image Upload & Orchestration<br/>• Auth & JWT (internal)<br/>• Metadata & Products (internal)<br/>• POG Matching (internal)<br/>• Rule Engine (internal)<br/>• Database Operations (internal)<br/>• Analytics API<br/>• Static Files"]
    end

    subgraph "Computer Vision Layer"
        CV["🔍 svc-cv<br/>FastAPI + Python<br/>Port: 8001<br/>---<br/>• YOLOv8 Detection<br/>• GPT-4 Vision API<br/>• EasyOCR<br/>• Quality Checks"]
    end

    subgraph "Infrastructure Layer"
        DB[(("🗄️ Database<br/>PostgreSQL/SQLite<br/>Port: 5432<br/>---<br/>• Products<br/>• Planograms<br/>• Users<br/>• Scans<br/>• Violations<br/>• Actions"))]

        Storage[("📁 File Storage<br/>/data/uploads<br/>---<br/>• Shelf Images<br/>• Static Assets")]

        Models[("🤖 ML Models<br/>/app/models<br/>---<br/>• YOLOv8 Weights<br/>• EasyOCR Models")]
    end

    subgraph "External Services"
        OpenAI["🧠 OpenAI API<br/>GPT-4 Vision<br/>---<br/>• Enhanced Detection<br/>• Visual Analysis"]
    end

    %% Client to API
    Mobile -->|"POST /api/v1/images/upload<br/>Bearer Token"| API
    Mobile -->|"POST /auth/login<br/>GET /scans"| API
    Web -->|"GET /analytics/kpis<br/>GET /actions<br/>Bearer Token"| API

    %% API to CV (Synchronous Processing)
    API -->|"1. POST /predict<br/>{scan_id, image_url}"| CV

    %% Internal Processing (within svc-api)
    API -.->|"2. POG Matching (internal)<br/>Hungarian algorithm"| API
    API -.->|"3. Rule Engine (internal)<br/>Violation detection"| API
    API -.->|"4. Database (internal)<br/>INSERT scans, violations, actions"| API

    %% CV Service to OpenAI
    CV -->|"Vision API Call<br/>Image Analysis"| OpenAI

    %% Data Layer Connections
    API -.->|"SQL Queries"| DB
    API -.->|"Save Images"| Storage
    CV -.->|"Load Models"| Models

    %% Styling
    classDef clientStyle fill:#e1f5ff,stroke:#01579b,stroke-width:2px
    classDef apiStyle fill:#fff3e0,stroke:#e65100,stroke-width:2px
    classDef processStyle fill:#f3e5f5,stroke:#4a148c,stroke-width:2px
    classDef infraStyle fill:#fce4ec,stroke:#880e4f,stroke-width:2px
    classDef externalStyle fill:#fff9c4,stroke:#f57f17,stroke-width:2px

    class Mobile,Web clientStyle
    class API apiStyle
    class CV processStyle
    class DB,Storage,Models infraStyle
    class OpenAI externalStyle
```

## Data Flow Sequences

### 1. Image Upload & Processing Flow

```mermaid
sequenceDiagram
    participant M as 📱 Mobile App
    participant A as 🚀 svc-api
    participant CV as 🔍 svc-cv
    participant DB as 🗄️ Database
    participant AI as 🧠 OpenAI

    M->>M: Capture shelf image
    M->>A: POST /api/v1/images/upload<br/>FormData: file, category, timestamp<br/>Header: Bearer token

    A->>A: Validate JWT token (internal auth module)
    A->>A: Save image to /data/uploads/

    Note over A: Step 1: CV Detection
    A->>CV: POST /predict<br/>{scan_id, store_id, category, image_url}
    CV->>AI: Vision API call<br/>Image analysis
    AI-->>CV: Enhanced detections
    CV->>CV: YOLOv8 object detection
    CV->>CV: EasyOCR price reading
    CV-->>A: {detections, quality_metrics}

    Note over A: Step 2: POG Validation (Internal)
    A->>DB: Fetch planogram for store
    DB-->>A: Planogram slots
    A->>DB: Fetch top SKUs
    DB-->>A: Top SKU list
    A->>A: Run Hungarian algorithm<br/>Match detections to slots
    A->>A: Detect violations<br/>(missing, misplaced, unexpected)

    Note over A: Step 3: Rule Engine (Internal)
    A->>A: Convert violations to actions<br/>Assign priorities, due times

    Note over A: Step 4: Database Persistence (Internal)
    A->>DB: INSERT INTO scans
    A->>DB: INSERT INTO violations
    A->>DB: INSERT INTO detections
    A->>DB: INSERT INTO recommendations
    A->>DB: INSERT INTO actions

    A-->>M: {success, scan_id, violations_count}<br/>200 OK
    M->>M: Show success & navigate to history
```

### 2. Authentication Flow

```mermaid
sequenceDiagram
    participant C as 📱 Client App
    participant A as 🚀 svc-api
    participant DB as 🗄️ Database
    participant S as 💾 Storage

    Note over C,S: Initial Login
    C->>A: POST /auth/login<br/>{email, password}
    A->>DB: SELECT * FROM users<br/>WHERE email = ?
    DB-->>A: User record
    A->>A: Verify password (bcrypt)
    A->>A: Generate access_token (1h exp)<br/>Generate refresh_token (7d exp)
    A-->>C: {access_token, refresh_token, user}
    C->>S: Store tokens in AsyncStorage/localStorage

    Note over C,S: Authenticated Request
    C->>A: GET /scans<br/>Header: Authorization: Bearer <access_token>
    A->>A: Decode & verify JWT
    A->>A: Check permissions (role, store_ids)
    A->>DB: SELECT * FROM scans WHERE...
    DB-->>A: Scan records
    A-->>C: {scans[]}

    Note over C,S: Token Expired
    C->>A: GET /analytics/kpis<br/>Header: Bearer <expired_token>
    A-->>C: 401 Unauthorized
    C->>S: Retrieve refresh_token
    C->>A: POST /auth/refresh<br/>Header: Bearer <refresh_token>
    A->>A: Verify refresh token
    A->>DB: Get user by user_id
    A->>A: Generate new access_token
    A-->>C: {access_token}
    C->>S: Update stored access_token
    C->>A: Retry GET /analytics/kpis<br/>Header: Bearer <new_token>
    A-->>C: {kpis}
```

### 3. Analytics Query Flow

```mermaid
sequenceDiagram
    participant W as 🖥️ Web Dashboard
    participant A as 🚀 svc-api
    participant DB as 🗄️ Database

    W->>A: GET /analytics/kpis<br/>?store_id=SG001&from=2025-01-01&to=2025-01-31
    A->>DB: Query total_actions<br/>COUNT(*) FROM actions WHERE...
    DB-->>A: 150
    A->>DB: Query pending_actions<br/>COUNT(*) WHERE status IN ('OPEN','IN_PROGRESS')
    DB-->>A: 45
    A->>DB: Query completed_actions<br/>COUNT(*) WHERE status='DONE'
    DB-->>A: 105
    A->>DB: Query compliance_score<br/>ROUND(SUM(CASE...) * 100.0 / COUNT(*))
    DB-->>A: 87.5
    A-->>W: {total: 150, pending: 45, completed: 105, compliance: 87.5}

    W->>A: GET /analytics/trends?days=7
    A->>DB: SELECT DATE(created_at), COUNT(*)<br/>GROUP BY DATE(created_at)
    DB-->>A: [{date, completed, pending}, ...]
    A-->>W: Trend data for charts

    W->>A: GET /analytics/store-performance
    A->>DB: SELECT store_id, COUNT(scans),<br/>SUM(violations), compliance%<br/>FROM stores JOIN scans
    DB-->>A: [{store_id, scans, violations, compliance}, ...]
    A-->>W: Multi-store comparison data
```

## Technology Stack Summary

| Layer | Service | Tech Stack | Port |
|-------|---------|-----------|------|
| **Client** | Mobile App | React Native 0.81.5, Expo 54.0.23, TypeScript, Axios, AsyncStorage | 19000-19002 |
| **Client** | Web Dashboard | React 18.2.0, Vite 5.0.8, React Router 6.20.0, Recharts 3.4.1, Axios | 5173 |
| **API Service** | svc-api | Python 3.x, FastAPI 0.109.0, Uvicorn 0.27.0, HTTPx 0.26.0, JWT Auth, NumPy, SciPy (Synchronous Processing, POG Matching, Database Operations) | 8000 |
| **Computer Vision** | svc-cv | Python 3.x, FastAPI 0.115.0, YOLOv8 (Ultralytics 8.3.0), OpenCV 4.10.0, EasyOCR 1.7.1, OpenAI SDK | 8001 |
| **Infrastructure** | Database | SQLite | - |

## Key Features by Service

### 📱 Mobile App (app-mobile)
- **Camera Integration:** Real-time preview with quality feedback (blur, brightness, glare)
- **Image Capture:** High-quality shelf photography with category selection
- **Offline Support:** Upload queue for network-resilient operations
- **History View:** Browse past scans with filtering
- **Authentication:** JWT-based secure login

### 🖥️ Web Dashboard (app-staff-web)
- **Dashboard:** KPI cards (compliance score, pending actions, trends)
- **Capture Logs:** Filterable scan history (store, date range, category)
- **My Actions:** Task management (view, update, bulk operations)
- **Analytics:** Interactive charts (compliance distribution, action trends, store performance)
- **Role-Based Access:** Store Staff → assigned stores only, Regional Manager → all stores

### 🚀 svc-api (Consolidated API Service)
- **Synchronous Processing:** Immediate processing of uploaded images (no queue)
- **Orchestration:** Coordinates CV detection → internal POG matching → internal rule engine → database
- **Authentication & Authorization:** JWT generation, validation, and refresh (internal module)
- **Metadata Management:** Product catalog, planograms, store mappings (internal)
- **POG Matching:** Hungarian algorithm for detection-to-slot assignment (internal)
- **Rule Engine:** Violation-to-action conversion with priorities (internal)
- **Database Operations:** SQLite connection management, CRUD operations (internal)
- **Analytics Engine:** Real-time KPI calculation and trend analysis
- **File Management:** Static file serving for uploaded images
- **Error Handling:** Comprehensive exception handling and logging

### 🔍 svc-cv (Computer Vision Service)
- **Object Detection:** YOLOv8-based product recognition
- **Enhanced Detection:** GPT-4 Vision API for complex scenarios
- **OCR:** Price tag reading with EasyOCR
- **Quality Assessment:** Blur detection (Laplacian), brightness analysis, glare detection

## Database Schema Highlights

```
📊 Core Tables:
├── products (sku_id, name, brand, category, price, barcode)
├── planograms (planogram_id, shelf_id, slots[JSON])
├── store_planogram_map (store_id, planogram_id, effective_from/to)
├── users (user_id, email, password_hash, role, store_ids[JSON])
├── scans (scan_id, store_id, category, image_url, total_violations)
├── violations (violation_id, scan_id, type, severity, details[JSON])
├── detections (detection_id, scan_id, sku_id, bbox, confidence)
├── recommendations (recommendation_id, scan_id, type, priority)
├── actions (action_id, scan_id, store_id, status, priority, due_by)
└── stores (store_id, store_name, location, region)
```

## Deployment Architecture

```mermaid
graph LR
    subgraph "Current Deployment"
        A[svc-api:8000<br/>Consolidated]
        B[svc-cv:8001<br/>Vision]
        E[(SQLite DB)]
    end

    V2[Volume: cv_models]
    V3[Volume: /data shared]

    B -.-> V2
    A -.-> V3
    B -.-> V3
    A -.-> E

    A --> B
```

### Current Services Running

- **svc-api (Port 8000):** Consolidated API service
  - Orchestration
  - Authentication & authorization
  - Metadata & product management
  - POG matching (Hungarian algorithm)
  - Rule engine
  - Database operations (SQLite)
  - Analytics computation
  - Static file serving
- **svc-cv (Port 8001):** Computer vision service
  - YOLO + VLM detection pipeline
  - Image quality assessment

### Shared Storage

1. **cv_models:** ML model cache (YOLOv8, EasyOCR models)
2. **/data/uploads:** Uploaded shelf images
3. **/data/metadata.db:** SQLite database file

### Processing Flow
**Synchronous** - All processing happens immediately in the upload request:
1. Upload → Save image
2. CV Detection (YOLO + VLM) - HTTP call to svc-cv
3. POG Matching (internal) - Hungarian algorithm
4. Rule Engine (internal) - Violation to action conversion
5. Database Save (internal) - SQLite operations
6. Response (total ~1.5-2 seconds)

---

## Architecture Evolution

**Before Consolidation (6 services):**
- svc-api, svc-cv, svc-meta, svc-pog, svc-rules, dashboard

**After Consolidation (2 services):**
- svc-api (consolidated), svc-cv

**Benefits:**
- Simpler deployment
- Reduced network overhead
- Faster processing (direct function calls)
- Easier maintenance

---

*Last Updated: 2025-11-17*
*Updated to reflect consolidated 2-service architecture*
