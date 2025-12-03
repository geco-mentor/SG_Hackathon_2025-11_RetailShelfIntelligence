# Quick Fix: Start All Services

## Issue
- API service needs dependencies installed
- Mobile app pointing to wrong IP/port

## ✅ Fixed Already
- Mobile app config updated to: `http://192.168.18.85:8001`

## 🔧 Steps to Start Services

### 1. Install API Dependencies (One-time setup)

```bash
cd svc-api
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Start Services in VSCode Terminals

Open 4 terminal tabs and run:

**Terminal 1 - API Service:**
```bash
cd svc-api
source venv/bin/activate
python3 main.py
```
✅ Should see: `🚀 Starting Retail Shelf Intelligence API...`
✅ Running on: http://192.168.18.85:8001

**Terminal 2 - CV Service:**
```bash
cd svc-cv
python3 main.py
```
✅ Should see: CV service starting
✅ Running on: http://localhost:8002

**Terminal 3 - Web Dashboard:**
```bash
cd app-staff-web
npm run dev
```
✅ Should see: VITE ready
✅ Running on: http://localhost:5173

**Terminal 4 - Mobile App:**
```bash
cd app-mobile
npx expo start
```
✅ Should see: Metro bundler and QR code

### 3. Verify API is Running

In a new terminal or browser:
```bash
curl http://192.168.18.85:8001/health
```

Should return:
```json
{
  "status": "healthy",
  "service": "svc-api",
  "timestamp": "...",
  "version": "0.1.0"
}
```

### 4. Test Login in Mobile App

Now the mobile app should be able to connect!

**Test credentials:**
- Email: `staff.sg001@retail.com`
- Password: `password123`

---

## 📱 If Mobile App Still Times Out

1. **Check both devices are on same WiFi network**
2. **Verify IP address is correct:**
   ```bash
   ifconfig | grep "inet " | grep -v 127.0.0.1
   ```
   Update `app-mobile/src/config/api.ts` if IP changed

3. **Restart Expo:**
   - Stop the Expo server (Ctrl+C)
   - Run `npx expo start --clear`

4. **Check API is reachable from phone:**
   - Open browser on phone
   - Go to: `http://192.168.18.85:8001/health`
   - Should see JSON response

---

## 🐛 Troubleshooting

### "Module not found" errors
```bash
cd svc-api
source venv/bin/activate
pip install -r requirements.txt
```

### Port already in use
```bash
lsof -ti:8001 | xargs kill -9
lsof -ti:8002 | xargs kill -9
```

### Mobile app can't connect
1. Both devices must be on **same WiFi network**
2. Check firewall isn't blocking port 8001
3. Try using `localhost:8001` if testing on same machine
