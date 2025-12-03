# Retail Shelf Intelligence - Complete Documentation

Complete documentation for the AI-powered retail shelf monitoring system.

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Quick Start Guide](#quick-start-guide)
3. [Architecture](#architecture)
4. [Setup & Installation](#setup--installation)
5. [Mobile App Guide](#mobile-app-guide)
6. [API Services](#api-services)
7. [Demo Guide](#demo-guide)
8. [Troubleshooting](#troubleshooting)
9. [Development Guide](#development-guide)

---

# Project Overview

A comprehensive monorepo for AI-powered retail shelf monitoring, product detection, and compliance checking.

## Services

| Service | Port | Description |
|---------|------|-------------|
| **svc-api** | 8000 | Consolidated API service (auth, metadata, POG, orchestration) |
| **svc-cv** | 8001 | Computer vision & product detection |
| **app-mobile** | 19000-19002 | React Native mobile app (dev) |
| **app-staff-web** | 5173 | React web dashboard |

---

# Quick Start Guide

Get the Retail Shelf Intelligence MVP running in 3 steps!

## Option A: Docker Setup (Full System)

### 1. Start All Services

```bash
# Copy environment configuration
cp .env.example .env

# Start services
cd infra
docker-compose up --build
```

Or using Make:
```bash
cd infra
make build
make up
```

### 2. Access the Dashboard

Open your browser: **http://localhost:8501**

### 3. Test the APIs

**API Health Check:**
```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "svc-api",
  "timestamp": "2024-01-01T00:00:00",
  "version": "0.1.0"
}
```

## Option B: Manual Setup (Mobile App Only)

Perfect for mobile app development without Docker.

### Terminal 1: Start API Server

```bash
cd svc-api
python simple_server.py
```

You should see:
```
✅ Server running on http://0.0.0.0:8000
```

### Terminal 2: Get Your Local IP

```bash
ifconfig | grep "inet " | grep -v 127.0.0.1 | head -1 | awk '{print $2}'
```

Example output: `192.168.1.100` ← **Write this down!**

### Terminal 3: Configure & Start Mobile App

```bash
cd app-mobile

# 1. Install dependencies
npm install

# 2. Update API URL
# Open: src/config/api.ts
# Change line to your IP:
# BASE_URL: 'http://192.168.1.100:8000',

# 3. Start app
npm start
```

### On Your Phone

1. Install **Expo Go** from App Store
2. Scan QR code from terminal
3. App opens → Go to **Settings** tab
4. Enter Store ID: `SG001`
5. Tap **Save Store ID**
6. Go to **Camera** tab
7. Capture image → Upload
8. Success! ✅

---

# Architecture

```
RetailShelf/
├── app-mobile/          # React Native mobile app
├── app-staff-web/       # React web dashboard
├── svc-api/            # Consolidated FastAPI service (auth, metadata, POG, orchestration)
├── svc-cv/             # Computer Vision service (YOLO/detection)
├── infra/              # Docker Compose & infrastructure
└── data/               # Shared data directory
```

## Data Directory Structure

```
data/
├── uploads/          # Uploaded shelf images
├── models/           # ML model weights and configs
├── planograms/       # Planogram configurations
├── reports/          # Generated reports and exports
└── backups/          # Database backups
```

---

# Setup & Installation

## Prerequisites

- Docker & Docker Compose
- Python 3.9+
- Node.js 18+
- Make (optional, for convenience)

## Option A: Docker Setup

### Building Services

```bash
cd infra

# Build all services
docker-compose build

# Or rebuild without cache
docker-compose build --no-cache
```

### Starting Services

```bash
# Start in foreground
docker-compose up

# Start in background
docker-compose up -d

# Development mode (hot reload)
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up
```

### Stopping Services

```bash
# Stop services
docker-compose down

# Stop and remove volumes
docker-compose down -v

# Clean everything
make clean
```

## Option B: Manual Setup

### 1. CV Service

```bash
cd svc-cv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

### 2. API Service

```bash
cd svc-api
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
mkdir -p ../data/uploads
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Mobile App

```bash
cd app-mobile
npm install
npm start
```

### 4. Web Dashboard

```bash
cd app-staff-web
npm install
npm run dev
```

---

# Mobile App Guide

React Native mobile application for store staff to capture and upload shelf images for AI-powered analysis.

## Features

### Camera Screen
- **Live Camera View** with grid overlay for proper alignment
- **Torch Toggle** for low-light conditions
- **Aisle Selection** - Quick modal to set current aisle location
- **Auto-tagging** with store ID, aisle, and timestamp
- **Capture, Retake, Upload** workflow

### Offline Support
- Images saved locally when offline
- **Automatic sync** when connection is restored
- Pending upload badge shows count of unsaved images
- **Queue management** with manual sync option

### Upload History
- View all uploaded and pending images
- Status indicators (✅ Uploaded, ⏳ Pending, ❌ Failed)
- Detailed metadata (Store, Aisle, Time, Scan ID)
- Manual sync button for pending uploads
- Pull to refresh

### Settings
- **Store ID Configuration** - Required for tagging images
- **API Status** - Real-time connection testing
- **Help & About** sections

## Mobile App Installation

### Prerequisites
- Node.js 18+ and npm
- Expo CLI: `npm install -g expo-cli`
- iOS Simulator (Mac) or Android Studio (for emulators)
- Physical device with Expo Go app (recommended)

### Setup

1. **Install dependencies:**
```bash
cd app-mobile
npm install
```

2. **Configure API URL:**
Edit `src/config/api.ts`:
```typescript
export const API_CONFIG = {
  BASE_URL: 'http://YOUR_API_URL:8000',
  // or for local testing:
  // BASE_URL: 'http://192.168.1.100:8000'  // Your computer's local IP
};
```

3. **Start the app:**
```bash
npm start
```

4. **Run on device:**
- Scan the QR code with Expo Go app (iOS/Android)
- Press `i` for iOS simulator
- Press `a` for Android emulator

## Usage Guide

### First Time Setup

1. **Open Settings Tab**
2. **Enter Store ID** (e.g., SG001, NY042)
3. **Save** and verify API connection status

### Capturing Shelf Images

1. **Go to Camera Tab**
2. **Set Aisle** location using the Aisle button
3. **Enable Flash** if needed (torch icon)
4. **Frame the shelf** using the grid overlay
5. **Tap Capture** button
6. **Review** the captured image
   - Store, Aisle, and Timestamp are displayed
7. **Retake** if needed, or **Upload** to send to server

### Offline Mode

When offline:
- Images are saved locally automatically
- A "pending" badge shows count of unsaved images
- Images will upload when connection is restored

To manually sync:
1. Go to **History Tab**
2. Tap **"Sync N pending"** button
3. Wait for upload to complete

### Viewing History

1. Go to **History Tab**
2. View all uploads with status
3. **Pull down** to refresh
4. Check **Scan IDs** for successful uploads

## API Integration

### Upload Endpoint

The app uploads to: `POST /api/v1/images/upload`

**Request:**
```
Content-Type: multipart/form-data

file: [image file]
store_id: "SG001"
aisle: "A1"
timestamp: "2025-11-11T16:45:00Z"
```

**Response:**
```json
{
  "success": true,
  "message": "Upload successful",
  "scan_id": "SCAN20251111164500ab12",
  "store_id": "SG001",
  "aisle": "A1",
  "timestamp": "2025-11-11T16:45:00Z",
  "file_path": "/data/uploads/SCAN20251111164500ab12_SG001_A1.jpg"
}
```

## File Structure

```
app-mobile/
├── App.tsx                      # Main app component with navigation
├── app.json                     # Expo configuration
├── package.json                 # Dependencies
├── src/
│   ├── config/
│   │   └── api.ts              # API configuration
│   ├── context/
│   │   └── StoreContext.tsx    # Store ID state management
│   ├── services/
│   │   ├── api.ts              # API service for uploads
│   │   └── storage.ts          # AsyncStorage utilities
│   └── screens/
│       ├── CameraScreen.tsx    # Camera capture screen
│       ├── HistoryScreen.tsx   # Upload history screen
│       └── SettingsScreen.tsx  # Settings & configuration
```

---

# API Services

## API Service (svc-api)

Consolidated FastAPI-based backend service for the Retail Shelf Intelligence system.

### Features
- RESTful API endpoints with full authentication
- Image upload handling with synchronous processing
- POG matching using Hungarian algorithm (internal)
- Rule engine for violation detection (internal)
- Database operations with SQLite (internal)
- Product catalog and metadata management
- Analytics aggregation and KPI computation
- Integration with CV service for detection

### Development
```bash
cd svc-api
pip install -r requirements.txt
uvicorn main:app --reload
```

### API Documentation
Once running, visit:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## CV Service (svc-cv)

Computer Vision service for product detection and quality assessment.

### Features
- YOLO-based product detection
- GPT-4 Vision integration
- EasyOCR price reading
- Image quality assessment
- Preprocessing and analysis

### Development
```bash
cd svc-cv
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

### API Documentation
http://localhost:8001/docs

---

# Demo Guide

Complete walkthrough for demonstrating the Retail Shelf Intelligence mobile app.

## Setup for Demo

### 1. Start Backend Services

```bash
cd infra
docker-compose up -d

# Verify services are running
curl http://localhost:8000/health
```

### 2. Start Mobile App

```bash
cd app-mobile
npm install
npm start
```

### 3. Open on Device

- **Physical Device (Recommended):**
  - Install Expo Go from App Store/Play Store
  - Scan QR code from terminal

- **Simulator:**
  - Press `i` for iOS Simulator
  - Press `a` for Android Emulator

## Demo Flow

### Part 1: Initial Setup (30 seconds)

1. **Open App** - Shows 3 tabs: Camera, History, Settings

2. **Go to Settings Tab**
   - Show empty Store ID field
   - Explain: "Store staff needs to configure their store ID first"

3. **Enter Store ID**
   - Type: `SG001`
   - Tap "Save Store ID"
   - Show success message
   - Point out: API Status shows "🟢 Online"

### Part 2: Capture Image (60 seconds)

1. **Go to Camera Tab**
   - Show live camera view
   - Point out header: "Store: SG001, Aisle: A1"
   - Explain grid overlay: "Helps staff align the shelf properly"

2. **Demonstrate Controls**
   - **Flash Button (💡):** Tap to toggle torch
   - **Aisle Button (📍):** Tap to show aisle modal
     - Change aisle to "B2"
     - Tap Done
     - Show updated header

3. **Capture Shelf Image**
   - Frame a bookshelf or product display
   - Tap large white capture button
   - Wait for preview

4. **Review Screen**
   - Show auto-tagged information:
     ```
     Store: SG001
     Aisle: B2
     Time: Nov 11, 2025, 4:45 PM
     ```
   - Explain: "All metadata automatically added"

5. **Upload**
   - Tap "Upload" button (green)
   - Wait for success message
   - Show alert:
     ```
     Upload Successful ✅
     Scan ID: SCAN20251111164500ab12
     Store: SG001
     Aisle: B2
     ```
   - Tap OK

### Part 3: View History (30 seconds)

1. **Go to History Tab**
   - Show uploaded item
   - Point out:
     - ✅ Uploaded status (green badge)
     - Store, Aisle, Time
     - Scan ID for tracking

2. **Explain Benefits**
   - "Staff can verify their uploads"
   - "Scan IDs for audit trail"
   - "Pull to refresh for latest"

### Part 4: Offline Mode (45 seconds)

1. **Enable Airplane Mode** on device

2. **Go to Camera Tab**
   - Explain: "Now we're offline"
   - Capture another shelf image
   - Set different aisle (e.g., "C3")
   - Tap Upload

3. **Show Offline Behavior**
   - Alert: "Saved Offline - will upload when connection available"
   - Tap OK
   - Point out pending badge: "1 pending"

4. **Go to History Tab**
   - Show new item with ⏳ Pending status (orange badge)
   - Point out "Sync 1 pending" button

5. **Restore Connection**
   - Disable Airplane Mode
   - Tap "Sync 1 pending" button
   - Show sync in progress
   - Alert: "Sync Complete - Successfully uploaded: 1"

6. **Verify Upload**
   - Refresh history
   - Show item now has ✅ Uploaded status
   - Show Scan ID appeared

## Key Points to Emphasize

### For Store Staff
- ✅ **One-tap capture** - No complex menus
- ✅ **Auto-tagging** - No manual data entry
- ✅ **Works offline** - No interruption to workflow
- ✅ **Visual feedback** - Grid helps with alignment
- ✅ **Quick aisle change** - One tap modal

### For Management
- 📊 **Audit trail** - Every image has unique Scan ID
- 🏷️ **Complete metadata** - Store, aisle, timestamp
- 📱 **Offline resilience** - No lost data
- 📋 **Upload history** - Staff accountability
- ⚡ **Fast workflow** - ~30 seconds per shelf

### For IT/Developers
- 🔌 **REST API** - Standard multipart/form-data
- 💾 **Local storage** - AsyncStorage for offline
- 🔄 **Auto-sync** - Background upload queue
- 📱 **Cross-platform** - iOS & Android from one codebase
- 🔧 **Configurable** - API URL, settings

## Verification Steps

### Check Image on Server

```bash
# List uploaded images
ls -lh data/uploads/

# Should show files like:
# SCAN20251111164500ab12_SG001_B2.jpg
```

### Check API Logs

```bash
cd infra
docker-compose logs svc-api | grep "Image uploaded"

# Output:
# Image uploaded: SCAN20251111164500ab12_SG001_B2.jpg | Store: SG001 | Aisle: B2
```

### Test API Directly

```bash
curl http://localhost:8000/api/v1/images/upload \
  -F "file=@test_image.jpg" \
  -F "store_id=SG001" \
  -F "aisle=A1" \
  -F "timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

---

# Troubleshooting

## Docker Issues

### Services not starting

1. Check if ports are available:
```bash
lsof -i :8000
lsof -i :8001
lsof -i :8002
lsof -i :8501
```

2. Check service logs:
```bash
cd infra
docker-compose logs -f [service-name]
```

### Database connection issues

1. Ensure PostgreSQL is healthy:
```bash
docker-compose ps postgres
```

2. Check database logs:
```bash
docker-compose logs postgres
```

### Docker Compose Not Available

1. **Open Docker Desktop** from Applications
2. **Wait for it to start** (whale icon in menu bar)
3. **Verify:**
   ```bash
   docker info
   ```

## Mobile App Issues

### Cannot Connect to API

- ✅ Use local IP, NOT `localhost`
- ✅ Ensure phone and Mac on same WiFi
- ✅ Test in phone's browser: `http://YOUR_IP:8000/health`
- ✅ Check firewall settings

### Camera Permission Denied

- ✅ iOS: Settings → App → Camera → Enable
- ✅ Restart app after granting permission

### Store ID Not Set

- ✅ Go to Settings tab
- ✅ Enter any ID (e.g., `TEST001`)
- ✅ Tap Save

### App Won't Start

```bash
# Clear cache
expo start -c

# Reinstall dependencies
rm -rf node_modules
npm install
```

### Images Not Uploading

1. Check API connection in Settings
2. Verify Store ID is set
3. Check network connectivity
4. View logs in terminal for errors

## API Issues

### Port Already in Use

```bash
# Check what's using the port
lsof -i :8000

# Kill the process or change the port
```

### Python Issues

```bash
# Check Python version (need 3.9+)
python3 --version

# If issues, install via Homebrew
brew install python@3.11
```

### Node/NPM Issues

```bash
# Check versions
node --version  # Need 18+
npm --version

# If issues, install via Homebrew
brew install node@18
```

---

# Development Guide

## Running Individual Services

### API Service
```bash
cd svc-api
pip install -r requirements.txt
uvicorn main:app --reload
```

### CV Service
```bash
cd svc-cv
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

### Rules Service
```bash
cd svc-rules
pip install -r requirements.txt
uvicorn main:app --reload --port 8002
```

### Dashboard
```bash
cd dashboard
pip install -r requirements.txt
streamlit run app.py
```

### Mobile App
```bash
cd app-mobile
npm install
npm start
```

## Development Mode

Start services with hot reload:

```bash
cd infra
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up
```

Or:

```bash
cd infra
make dev
```

## Production Mode

```bash
cd infra
docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Or:

```bash
cd infra
make prod
```

## Database

SQLite database (development):

- Database file: `/data/metadata.db`
- Managed by svc-api
- Migrations in `svc-api/database/migrations/`

Access database:

```bash
sqlite3 data/metadata.db
```

## Access Points

Once all services are running:

- **API Documentation**: http://localhost:8000/docs
- **CV Service Documentation**: http://localhost:8001/docs
- **Mobile App**: http://localhost:19000
- **Web Dashboard**: http://localhost:5173

## Health Checks

```bash
# API Service
curl http://localhost:8000/health

# CV Service
curl http://localhost:8001/health
```

## API Examples

### Upload Image for Analysis

```bash
curl -X POST "http://localhost:8001/api/v1/detect" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@shelf_image.jpg"
```

### Check Compliance

```bash
curl -X POST "http://localhost:8002/api/v1/check-compliance" \
  -H "Content-Type: application/json" \
  -d '{
    "shelf_id": "shelf_001",
    "detections": [],
    "planogram_id": "plan_001"
  }'
```

### Get Analytics

```bash
curl "http://localhost:8000/api/v1/analytics"
```

## Future Enhancements

### Mobile App
- [ ] Barcode scanning for product identification
- [ ] Multiple image upload at once
- [ ] Push notifications for analysis results
- [ ] GPS location tagging
- [ ] Multi-language support

### Backend
- [ ] Async processing with Redis + Celery
- [ ] Real-time updates with WebSockets
- [ ] PostgreSQL for production
- [ ] Advanced ML models
- [ ] Multi-tenant support

### Architecture
- [ ] Horizontal scaling with load balancers
- [ ] Microservices observability (tracing, metrics)
- [ ] Service mesh for advanced routing

## Performance Tips

1. **Image Quality**: Adjust in `CameraScreen.tsx`:
```typescript
const photo = await cameraRef.current.takePictureAsync({
  quality: 0.8,  // 0-1, lower = smaller file
});
```

2. **Batch Uploads**: Modify sync to upload in batches
3. **Compression**: Add image compression before upload

## Security Notes

- Store IDs are stored locally (not encrypted)
- No authentication implemented (add JWT for production)
- Images transmitted over HTTP (use HTTPS in production)

## Performance Metrics

- **Capture to Upload:** ~5-10 seconds (with network)
- **Offline Save:** <1 second
- **Image Size:** ~500KB-2MB (depends on quality setting)
- **Sync Time:** ~3-5 seconds per image

---

## Contributing

1. Create feature branch
2. Make changes
3. Test locally with `make test`
4. Submit pull request

## License

MIT License - See LICENSE file for details

## Support

For issues and questions:
- Create GitHub issue
- Contact: dev@example.com
