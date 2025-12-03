# Mobile App Connection Guide

## Current Setup Status
- ✅ API Service: Running on http://192.168.15.64:8000
- ✅ Expo Server: Running on port 8081
- ✅ Mobile App Config: Correctly set to http://192.168.15.64:8000

## Connection Methods

### Method 1: Scan QR Code (Recommended)
1. Look at the terminal window where Expo is running
2. You should see a QR code displayed
3. Open **Expo Go** app on your phone
4. Tap **Scan QR Code**
5. Point camera at the QR code

### Method 2: Manual URL Entry
1. Open **Expo Go** app on your phone
2. Tap **Enter URL manually**
3. Enter: `exp://192.168.15.64:8081`
4. Tap **Connect**

### Method 3: Same Device (Web Browser)
Open: http://localhost:8081

## Troubleshooting "Could Not Connect to Server"

### Step 1: Verify WiFi Network
- **CRITICAL**: Your phone MUST be on the same WiFi network as your Mac
- Check your Mac's WiFi network name
- Check your phone's WiFi network name
- They must match exactly

### Step 2: Test API from Your Phone's Browser
1. Open Safari/Chrome on your phone
2. Navigate to: `http://192.168.15.64:8000/health`
3. You should see: `{"status":"healthy","service":"svc-api",...}`

If this fails:
- Your phone is on a different network
- Your router has AP isolation enabled (check router settings)
- macOS firewall is blocking (see Step 3)

### Step 3: Check macOS Firewall
1. Go to **System Settings** → **Network** → **Firewall**
2. If firewall is ON, click **Options**
3. Make sure **Block all incoming connections** is OFF
4. Add Python to allowed apps if needed

### Step 4: Verify Services are Running
Run these commands:
```bash
# Check API is running
lsof -i :8000

# Check Expo is running
lsof -i :8081
```

### Step 5: Check for Connection Attempts in Logs
Watch the API terminal for incoming requests. When you try to login from mobile, you should see log entries.

## Demo Login Credentials
Once connected, use these credentials:

- **Staff**:
  - Email: `staff.sg001@retail.com`
  - Password: `password123`

- **Manager**:
  - Email: `manager.sg001@retail.com`
  - Password: `password123`

- **Regional Manager**:
  - Email: `regional.apac@retail.com`
  - Password: `password123`

## Common Issues

### "Could not connect to development server"
- Expo app can't reach port 8081
- Check WiFi connection
- Try using IP address instead of exp:// URL

### "Network request failed" on Login Screen
- App loaded but can't reach API on port 8000
- API configuration in app is wrong
- API service is not running
- Firewall is blocking port 8000

### "This is taking much longer than expected"
- API is slow or not responding
- Check API logs for errors
- Network latency issues

## Quick Diagnostic Test

From your phone's browser, test these URLs:

1. **API Health**: http://192.168.15.64:8000/health
   - Should return JSON with "status": "healthy"

2. **API Docs**: http://192.168.15.64:8000/docs
   - Should show FastAPI Swagger documentation

3. **Expo Web**: http://192.168.15.64:8081
   - Should show the web version of the app

If ANY of these fail, your phone cannot reach your Mac on the network.

## Network Isolation Issues

Some WiFi networks have "AP Isolation" or "Client Isolation" enabled:
- Guest WiFi networks often have this
- Corporate WiFi often has this
- Some home routers have this

**Solution**:
- Connect both devices to a regular WiFi network (not guest)
- Disable AP Isolation in router settings
- Use a personal hotspot from your phone and connect Mac to it

## Still Having Issues?

### Create a Hotspot Test:
1. Enable Personal Hotspot on your phone
2. Connect your Mac to your phone's hotspot
3. Get the new IP address: `ipconfig getifaddr en0`
4. Update the API config in the mobile app to use the new IP
5. Restart Expo server
6. Try connecting again

This will tell us if the issue is network/router related.
