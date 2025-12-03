# Starting ReSI Services in VSCode

## Quick Start - Copy-Paste into Separate VSCode Terminals

Open 4 terminal tabs in VSCode (Ctrl/Cmd + `) and run each command in a separate tab:

### Terminal 1: API Service
```bash
cd svc-api && python3 main.py
```
**Runs on**: http://localhost:8001

### Terminal 2: CV Service
```bash
cd svc-cv && python3 main.py
```
**Runs on**: http://localhost:8002

### Terminal 3: Web Dashboard
```bash
cd app-staff-web && npm run dev
```
**Runs on**: http://localhost:5173

### Terminal 4: Mobile App
```bash
cd app-mobile && npx expo start
```
**Runs on**: Expo DevTools (check terminal output)

---

## Alternative: Using Helper Scripts

Or use the helper scripts in separate terminals:

```bash
# Terminal 1
./start-api.sh

# Terminal 2
./start-cv.sh

# Terminal 3
./start-web.sh

# Terminal 4
./start-mobile.sh
```

---

## Verification

Once all services are running, verify:

1. **API Health**: http://localhost:8001/health
2. **CV Health**: http://localhost:8002/health
3. **Web Dashboard**: http://localhost:5173
4. **API Docs**: http://localhost:8001/docs

---

## Stopping Services

In each terminal tab, press `Ctrl+C` to stop the service.

---

## Troubleshooting

### "Package.json not found" error
- Make sure you're running from the project root directory
- Use the exact commands above (they use relative paths)

### Port already in use
```bash
# Find and kill process on port 8001
lsof -ti:8001 | xargs kill -9

# Or for port 8002
lsof -ti:8002 | xargs kill -9
```

### Python module not found
```bash
cd svc-api
pip install -r requirements.txt
```

### Node modules missing
```bash
cd app-staff-web
npm install

cd ../app-mobile
npm install
```
