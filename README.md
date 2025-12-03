# RetailShelf Intelligence Platform

AI-powered retail compliance and shelf analytics platform for real-time product detection, planogram compliance, and inventory management.

## Overview

RetailShelf helps retail stores maintain perfect shelf conditions through computer vision, automated compliance checking, and actionable insights. The platform includes:

- **Mobile App** (React Native/Expo) - Staff capture shelf photos/videos for instant analysis
- **Web Dashboard** (React/Vite) - Store managers and regional teams view analytics and manage actions
- **Computer Vision Service** (Python/FastAPI) - YOLO-based product detection with depth estimation
- **API Service** (Python/FastAPI) - Main orchestration, business logic, and data management

## Architecture

```
RetailShelf/
├── app-mobile/          # React Native mobile app for store staff
├── app-staff-web/       # React web dashboard for managers
├── svc-api/            # Main FastAPI backend (port 8000)
├── svc-cv/             # Computer Vision service (port 8002)
├── infra/              # Docker Compose & infrastructure
├── data/               # Shared data directory
├── docs/               # Documentation
└── scripts/            # Utility scripts and tests
```

## Services

| Service | Port | Description | Tech Stack |
|---------|------|-------------|------------|
| **svc-api** | 8000 | Main REST API, authentication, business logic | FastAPI, SQLite, JWT |
| **svc-cv** | 8002 | Computer vision & product detection | YOLO, OpenCV, OpenAI VLM |
| **app-staff-web** | 3000 (Docker)<br/>5173 (Dev) | Manager web dashboard | React, Vite, Recharts |
| **app-mobile** | 19000 | React Native mobile app | Expo, React Native |

## Database

**SQLite** - Single-file database (`svc-api/metadata.db`)
- Users, stores, products
- Scans, detections, actions
- Sales data, analytics
- Planogram compliance records

## Quick Start

### Prerequisites

- **Docker & Docker Compose** (recommended)
- OR manually: Node.js 18+, Python 3.11+, OpenAI API key

### Option 1: Docker (Recommended)

1. **Clone and configure environment:**
   ```bash
   git clone <repository>
   cd RetailShelf
   
   # Copy environment template and add your OpenAI API key
   cp .env.example .env
   # Edit .env and set OPENAI_API_KEY=sk-proj-your-key-here
   ```

2. **Start all services:**
   ```bash
   cd infra
   docker-compose up -d
   ```

3. **Access the applications:**
   - API: http://localhost:8000
   - CV Service: http://localhost:8002  
   - Web Dashboard: http://localhost:3000
   - Mobile App: http://localhost:19000

### Option 2: Local Development

1. **API Service:**
   ```bash
   cd svc-api
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   python main.py  # Runs on port 8000
   ```

2. **CV Service:**
   ```bash
   cd svc-cv
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   
   # Add OpenAI API key to .env
   echo "OPENAI_API_KEY=sk-proj-your-key-here" > .env
   
   python main.py  # Runs on port 8002
   ```

3. **Web Dashboard:**
   ```bash
   cd app-staff-web
   npm install
   npm run dev  # Runs on port 5173
   ```

4. **Mobile App:**
   ```bash
   cd app-mobile
   npm install
   npx expo start  # Runs on port 19000
   ```

## Features

### Core Functionality
- ✅ **Image/Video Scanning** - Upload shelf photos or videos for analysis
- ✅ **Product Detection** - YOLO-based detection with OpenAI VLM fallback
- ✅ **Quality Checking** - Automatic blur, lighting, and coverage detection
- ✅ **Planogram Compliance** - Compare actual shelf layout to ideal planogram
- ✅ **Depth Estimation** - Count products by depth (front-to-back stacking)
- ✅ **Action Management** - Generate and track corrective actions
- ✅ **Multi-Role Auth** - Staff, Store Manager, Regional Manager, Brand Manager

### Analytics & Insights
- ✅ **Sales Analytics** - Revenue tracking, transaction analysis
- ✅ **Shelf Position Analysis** - Performance by shelf location (eye-level vs. top/bottom)
- ✅ **Compliance Scoring** - Real-time compliance metrics by category/aisle
- ✅ **Violation Tracking** - Out-of-stock, misplaced, damaged product detection
- ✅ **AI Chatbot** - Natural language insights about store performance
- ✅ **Brand Analytics** - Dedicated dashboard for CPG brand managers

## API Endpoints

### Authentication
- `POST /api/v1/auth/login` - User login (returns JWT)
- `POST /api/v1/auth/refresh` - Refresh access token

### Scans & Detection
- `POST /api/v1/scans/upload` - Upload image/video for analysis
- `GET /api/v1/scans` - List all scans
- `GET /api/v1/scans/{id}` - Get scan details with detections

### Analytics
- `GET /api/v1/analytics/dashboard` - Main dashboard KPIs
- `GET /api/v1/analytics/sales` - Sales and revenue analytics
- `GET /api/v1/analytics/shelf` - Shelf position performance
- `GET /api/v1/analytics/brand` - Brand-specific analytics

### Actions
- `GET /api/v1/actions` - List recommended actions
- `PATCH /api/v1/actions/{id}` - Mark action as completed

Full API documentation: http://localhost:8000/docs

## Environment Variables

Create `.env` file in project root (see `.env.example`):

```bash
# Required
OPENAI_API_KEY=sk-proj-your-key-here

# Service URLs (for local development)
CV_SERVICE_URL=http://localhost:8002
API_SERVICE_URL=http://localhost:8000

# Database
SQLITE_PATH=./svc-api/metadata.db
```

## Default Test Users

```
Store Staff:
  Email: staff.sg001@retail.com
  Password: password123
  Access: Single store (SG001)

Store Manager:
  Email: manager@retail.com
  Password: password123
  Access: Multiple stores (SG001, SG002)

Regional Manager:
  Email: regional@retail.com
  Password: password123
  Access: All stores in region

Brand Manager:
  Email: brand.kelloggs@retail.com
  Password: password123
  Access: Brand-specific analytics across all stores
```

## Development Scripts

Located in `scripts/` directory:

```bash
# Database tools
scripts/tools/inspect_database.py      # View database schema and data
scripts/tools/export_database_to_csv.py # Export data to CSV

# Testing
scripts/tests/test_api_live.py         # Test API endpoints
scripts/tests/test_sales_api.sh        # Test sales analytics

# Migrations
scripts/migrations/migrate_inventory_data.py
```

## Project Structure

```
RetailShelf/
├── app-mobile/                  # Mobile app (React Native/Expo)
│   ├── src/
│   │   ├── screens/            # Login, Camera, Dashboard, etc.
│   │   ├── services/           # API client, upload queue
│   │   └── context/            # Auth, Store context
│   └── assets/                 # Images, icons
│
├── app-staff-web/              # Web dashboard (React/Vite)
│   ├── src/
│   │   ├── pages/              # Dashboard, CaptureLogs, MyActions, etc.
│   │   ├── components/         # Charts, KPI cards, chatbot
│   │   ├── services/           # API client
│   │   └── context/            # Auth, Theme context
│   └── public/                 # Static assets
│
├── svc-api/                    # Main API service (FastAPI)
│   ├── routers/                # API route modules
│   │   ├── auth.py            # Authentication
│   │   ├── scans.py           # Scan upload & retrieval
│   │   ├── actions.py         # Action management
│   │   ├── analytics.py       # Analytics & KPIs
│   │   ├── sales_analytics.py # Sales & revenue
│   │   ├── shelf_analytics.py # Shelf position analysis
│   │   └── brand_analytics.py # Brand manager analytics
│   ├── services/               # Business logic
│   ├── database/               # DB schema & migrations
│   └── metadata.db             # SQLite database
│
├── svc-cv/                     # Computer Vision service (FastAPI)
│   ├── inference.py            # YOLO detection engine
│   ├── quality.py              # Image quality checker
│   ├── planogram_checker.py    # Compliance validation
│   ├── depth_estimator.py      # Depth counting
│   └── models/                 # YOLO model weights
│
├── infra/                      # Infrastructure
│   ├── docker-compose.yml      # Main compose file
│   ├── docker-compose.dev.yml  # Development overrides
│   └── docker-compose.prod.yml # Production overrides
│
├── docs/                       # Documentation
│   ├── archive/                # Historical docs
│   └── guides/                 # Setup guides
│
└── scripts/                    # Utility scripts
    ├── tools/                  # Database tools, generators
    ├── tests/                  # Test scripts
    └── migrations/             # One-time migrations
```

## Technology Stack

### Backend
- **FastAPI** - Modern Python web framework
- **SQLite** - Embedded database (single file, no server required)
- **Pydantic** - Data validation
- **JWT** - Authentication tokens
- **bcrypt** - Password hashing

### Computer Vision
- **YOLOv8** (Ultralytics) - Object detection
- **OpenCV** - Image processing
- **OpenAI GPT-4 Vision** - Fallback detection & OCR
- **EasyOCR** - Price tag reading
- **MiDaS** - Depth estimation

### Frontend Web
- **React 18** - UI library
- **Vite** - Build tool & dev server
- **Recharts** - Analytics charts
- **Lucide React** - Icon library
- **React Router** - Client-side routing

### Frontend Mobile
- **React Native** - Mobile framework
- **Expo** - Development platform
- **Expo Camera** - Camera access
- **React Navigation** - Mobile navigation
- **AsyncStorage** - Local storage

### DevOps
- **Docker** - Containerization
- **Docker Compose** - Multi-container orchestration
- **Nginx** - Web server (for app-staff-web in production)

## Security Notes

⚠️ **IMPORTANT SECURITY REQUIREMENTS:**

1. **Never commit `.env` files** - They contain sensitive API keys
2. **Rotate OpenAI API key** if previously exposed in git history
3. **Use HTTPS in production** - Never expose services over HTTP in production
4. **Change default passwords** - Test user passwords should be changed immediately
5. **Set up firewall rules** - Restrict access to database ports

## Troubleshooting

### Port 8002 already in use
```bash
# Find and kill process using port 8002
lsof -ti:8002 | xargs kill -9
```

### Docker build fails
```bash
# Clean Docker cache and rebuild
docker-compose down
docker system prune -a
docker-compose build --no-cache
docker-compose up
```

### OpenAI API rate limits
- The CV service uses OpenAI VLM API as fallback for difficult detections
- Rate limits may cause some scans to fail
- Consider implementing retry logic or caching

### Database locked errors
- SQLite doesn't handle concurrent writes well
- For production with high concurrency, consider PostgreSQL migration
- Current implementation is optimized for single-store usage

## Contributing

1. Create feature branch from `dev`
2. Make changes with clear commit messages
3. Test locally (both API and CV services)
4. Submit PR to `dev` branch
5. Ensure all tests pass

## License

Proprietary - Internal use only

## Support

For questions or issues:
- Check `/docs` directory for detailed guides
- Review API docs at http://localhost:8000/docs
- Contact development team

---

🤖 This README was generated and updated by Claude Code
