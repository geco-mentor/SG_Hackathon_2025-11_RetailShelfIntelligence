# Setup Guide - Retail Shelf Intelligence

## Issue: Docker Compose Not Available

You're seeing this error because either:
1. Docker Desktop is not running
2. Docker Compose is not installed

## Quick Fix

### Option 1: Start Docker Desktop (Recommended)

1. **Open Docker Desktop application** from your Applications folder
2. **Wait for it to fully start** (you'll see the Docker icon in the menu bar)
3. **Verify it's running:**
   ```bash
   docker info
   ```
4. **Then try again:**
   ```bash
   cd infra
   docker compose up -d
   ```

### Option 2: Install Docker Compose

If Docker Desktop is running but `docker compose` doesn't work:

```bash
# Install using Homebrew
brew install docker-compose

# Verify installation
docker-compose --version
```

### Option 3: Run Services Individually (Without Docker)

You can run each service manually without Docker:

#### 1. Start CV Service

```bash
cd svc-cv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

#### 2. Start API Service (New Terminal)

```bash
cd svc-api
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
mkdir -p ../data/uploads
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

#### 3. Start Mobile App (New Terminal)

```bash
cd app-mobile
npm install
npm start
```

#### 4. Start Web Dashboard (New Terminal)

```bash
cd app-staff-web
npm install
npm run dev
```

## For Mobile App Development Only

If you just want to develop and test the mobile app:

### Minimal Setup (Just API Service)

```bash
# Terminal 1: Start API
cd svc-api
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Create upload directory
mkdir -p ../data/uploads

# Start API
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

```bash
# Terminal 2: Start Mobile App
cd app-mobile
npm install
npm start
```

### Configure Mobile App for Local API

1. **Find your computer's local IP address:**
   ```bash
   ifconfig | grep "inet " | grep -v 127.0.0.1 | head -1 | awk '{print $2}'
   ```
   Look for something like `192.168.1.100`

2. **Edit mobile app config:**
   ```bash
   # Edit app-mobile/src/config/api.ts
   # Update BASE_URL to your local IP
   export const API_CONFIG = {
     BASE_URL: 'http://192.168.1.100:8000',  // Replace with your IP
   };
   ```

## Testing Mobile App Upload

Once API is running, test the upload endpoint:

```bash
# Test API is accessible
curl http://localhost:8000/health

# Create a test image
curl -X POST "http://localhost:8000/api/v1/images/upload" \
  -F "file=@test.jpg" \
  -F "store_id=TEST001" \
  -F "aisle=A1" \
  -F "timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

## Verify Everything Works

1. **API Running:**
   ```bash
   curl http://localhost:8000/health
   # Should return: {"status":"healthy",...}
   ```

2. **Mobile App Started:**
   - You should see a QR code in the terminal
   - Scan it with Expo Go app on your phone

3. **Test Upload from Mobile:**
   - Open app on phone
   - Go to Settings → Enter Store ID: `TEST001`
   - Go to Camera → Capture image
   - Upload and check for success message

## Troubleshooting

### Docker Desktop Won't Start

1. Restart your Mac
2. Reinstall Docker Desktop from https://www.docker.com/products/docker-desktop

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

### Mobile App Won't Connect to API

1. **Use local IP, not localhost:**
   - ❌ `http://localhost:8000`
   - ✅ `http://192.168.1.100:8000`

2. **Ensure both on same WiFi network**

3. **Check firewall settings** (allow incoming on port 8000)

4. **Test from phone's browser:**
   - Open Safari/Chrome on phone
   - Visit `http://YOUR_IP:8000/health`
   - Should see JSON response

## Recommended Development Flow

For mobile app development, I recommend this minimal setup:

```bash
# Terminal 1: API Service
cd svc-api && python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
mkdir -p ../data/uploads
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Mobile App
cd app-mobile
npm install
npm start
```

This gives you everything needed to develop and test the mobile app features!

## Next Steps After Setup

1. ✅ Verify API at http://localhost:8000/docs
2. ✅ Configure Store ID in mobile app
3. ✅ Test camera capture
4. ✅ Test upload (online mode)
5. ✅ Test offline mode (airplane mode)
6. ✅ Test sync from History tab

## Need Help?

Check the detailed guides:
- [Mobile App Guide](app-mobile/MOBILE_APP_README.md)
- [Demo Guide](MOBILE_APP_DEMO.md)
- [Main README](README.md)
