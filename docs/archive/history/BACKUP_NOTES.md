# Backup Notes - Pre-Video Refactor

**Created**: 2025-11-23
**Purpose**: Complete system backup before implementing video scanning capabilities

---

## Backup Identifiers

- **Branch**: `archive/pre-video-refactor`
- **Tag**: `pre-video-refactor-v1`
- **Commit**: `de1ba18` (Pre-video-refactor snapshot)

---

## Current System State

### What the System Does (Image-Only Scanning)

The ReSI (Retail Shelf Intelligence) platform currently supports:

1. **Mobile App (React Native/Expo)**
   - Staff login with role-based authentication
   - Store selection and context management
   - **Image-only** shelf scanning via camera
   - Real-time scan results with violations and actions
   - History tracking and action management
   - Dashboard with compliance metrics

2. **Staff Web Dashboard (React)**
   - Multi-role support (Store Staff, Store Manager, Regional Manager)
   - Comprehensive analytics and KPIs
   - Scan logs and detail views
   - Store configuration management
   - Brand manager portal
   - Sales analytics integration
   - AI-powered chatbot for insights

3. **API Service (Python/FastAPI)**
   - JWT-based authentication
   - Image upload and storage
   - Integration with CV service for object detection
   - Planogram matching and compliance scoring
   - Violation tracking and action generation
   - Analytics endpoints for dashboard
   - Brand analytics and sales data

4. **Computer Vision Service (Python/OpenCV)**
   - Object detection using YOLOv5 and custom models
   - Planogram matching algorithm
   - Compliance calculation
   - Out-of-stock detection
   - Depth analysis for shelf positioning

### Database Schema (SQLite)

Current tables:
- `users` - User authentication and roles
- `stores` - Store information
- `scans` - Scan records (image-based only)
- `detections` - Object detection results
- `planogram_templates` - Expected shelf layouts
- `violations` - Compliance violations
- `actions` - Required corrective actions
- `sales_data` - Product sales information
- `brand_contracts` - Brand/retailer agreements

### Technology Stack

- **Mobile**: React Native, Expo, TypeScript
- **Web**: React, Vite, Recharts
- **API**: FastAPI, Python 3.11+, SQLAlchemy
- **CV**: OpenCV, YOLOv5, PyTorch
- **Database**: SQLite (local), PostgreSQL-ready
- **Auth**: JWT tokens, bcrypt

---

## How to Revert to This Backup

### Option 1: Using the Branch

```bash
# Save any current work
git stash

# Switch to backup branch
git checkout archive/pre-video-refactor

# Create a new branch from backup if needed
git checkout -b restore-from-backup
```

### Option 2: Using the Tag

```bash
# View tag details
git show pre-video-refactor-v1

# Create a new branch from the tag
git checkout -b restore-from-backup pre-video-refactor-v1

# Or hard reset current branch to tag (DESTRUCTIVE)
git reset --hard pre-video-refactor-v1
```

### Option 3: Cherry-pick Specific Files

```bash
# Restore specific files from backup
git checkout pre-video-refactor-v1 -- path/to/file

# Examples:
git checkout pre-video-refactor-v1 -- svc-api/routers/scans.py
git checkout pre-video-refactor-v1 -- app-mobile/src/screens/CameraScreen.tsx
```

---

## Git Commands Reference

### Backup Creation Commands

```bash
# Check current status
git status

# Stage all changes
git add -A

# Commit current state
git commit -m "Pre-video-refactor snapshot: Complete state before video scanning implementation"

# Create backup branch
git branch archive/pre-video-refactor

# Create version tag
git tag pre-video-refactor-v1

# Verify branch and tag creation
git branch
git tag

# Push to remote (when ready)
git push origin archive/pre-video-refactor
git push origin pre-video-refactor-v1
```

### Inspection Commands

```bash
# View all branches
git branch -a

# View all tags
git tag -l

# Compare current state with backup
git diff pre-video-refactor-v1

# View backup commit details
git show pre-video-refactor-v1

# View file list at backup point
git ls-tree -r pre-video-refactor-v1 --name-only
```

---

## Environment Assumptions

### Development Environment

- **OS**: macOS (Darwin 24.6.0)
- **Python**: 3.11+ (tested with 3.11 and 3.12)
- **Node**: v18+ (for React Native and Web)
- **Expo**: Latest SDK
- **Database**: SQLite (development), PostgreSQL-compatible

### Required Services

1. **API Service** (svc-api): Port 8001
2. **CV Service** (svc-cv): Port 8002
3. **Web Dashboard** (app-staff-web): Port 5173 (Vite dev server)
4. **Mobile App** (app-mobile): Expo dev server

### Environment Variables

**svc-api/.env**:
```
DATABASE_URL=sqlite:///./metadata.db
SECRET_KEY=<jwt-secret>
CV_SERVICE_URL=http://localhost:8002
OPENAI_API_KEY=<key-for-chatbot>
```

**svc-cv/.env**:
```
DETECTION_CONFIDENCE=0.25
IOU_THRESHOLD=0.45
```

### Database Location

- Primary: `svc-api/metadata.db`
- Backup: `retail_shelf.db` (root level)

---

## What Will Change (Video Refactor Scope)

The upcoming video refactor will add:

1. **Video upload capability** to mobile app
2. **Frame extraction and scoring** in backend
3. **Best-frame selection** algorithm
4. **New API endpoint**: POST /api/scans/video
5. **Media Playground** screen for demo/testing
6. **Sample media assets** for judges

**What will NOT change**:
- Database schema (minimal changes if any)
- Existing image upload flow
- Detection and planogram algorithms
- Authentication system
- Dashboard and analytics

---

## Important Files to Monitor

Files that will be modified in the video refactor:

### Backend
- `svc-api/routers/scans.py` - New video upload endpoint
- `svc-api/requirements.txt` - Add opencv-python, moviepy
- `svc-api/services/video_processor.py` - NEW FILE

### Mobile App
- `app-mobile/src/screens/CameraScreen.tsx` - Add video recording
- `app-mobile/src/screens/PlaygroundScreen.tsx` - NEW FILE
- `app-mobile/src/services/api.ts` - Add video upload method
- `app-mobile/package.json` - Add expo-av, expo-media-library
- `app-mobile/app.json` - Update navigation

### Documentation
- `docs/video_scanning.md` - NEW FILE
- `docs/playground_mode.md` - NEW FILE
- `docs/test_plan_video.md` - NEW FILE

---

## Support & Troubleshooting

### If Restoration Fails

1. **Check git history**: `git log --oneline --graph`
2. **Verify tag exists**: `git tag | grep pre-video`
3. **Force checkout**: `git checkout -f pre-video-refactor-v1`
4. **Contact**: Check repository issues or documentation

### Database Restoration

If database needs restoration:
```bash
# Copy backup database
cp retail_shelf.db svc-api/metadata.db

# Or restore from export
python export_database_to_csv.py --restore
```

---

## Testing Post-Restoration

After reverting to backup, verify:

1. **API Service**: `cd svc-api && python3 main.py`
2. **CV Service**: `cd svc-cv && python3 main.py`
3. **Web App**: `cd app-staff-web && npm run dev`
4. **Mobile App**: `cd app-mobile && npx expo start`

Test image upload flow:
```bash
# Login and capture test
curl -X POST http://localhost:8001/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "staff.sg001@retail.com", "password": "password123"}'

# Upload test image (with token)
curl -X POST http://localhost:8001/api/scans/upload \
  -H "Authorization: Bearer <token>" \
  -F "file=@test_image.jpg" \
  -F "store_id=SG001" \
  -F "aisle=Aisle 1" \
  -F "category=Cereal"
```

---

## Notes

- This backup represents a **stable, working state** of the system
- All features are **image-based** scanning only
- Database is in a **clean state** with seed data
- All services are **tested and operational**
- **No video capabilities** exist at this point

For questions or issues, refer to the main README.md or repository documentation.
