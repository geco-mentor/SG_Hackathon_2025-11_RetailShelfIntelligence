# Mobile App Demo Guide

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

### Part 5: Settings & Configuration (20 seconds)

1. **Go to Settings Tab**

2. **Show Configuration**
   - Current Store: SG001
   - API URL: http://localhost:8000
   - Status: 🟢 Online

3. **Test Connection**
   - Tap "Test Connection" button
   - Show "Checking..." → "🟢 Online"

4. **Show Help Section**
   - Quick usage instructions
   - Point out simplicity: "4 simple steps"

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

## Common Demo Questions

### Q: What if the staff forgets to sync offline images?
**A:** The app shows a visible pending badge count and manual sync button in History tab.

### Q: Can multiple staff use the same device?
**A:** Yes, just change Store ID in Settings. Future: Add user authentication.

### Q: What image formats are supported?
**A:** JPEG (default), PNG. Configurable quality (currently 80%).

### Q: How long are images stored locally?
**A:** Until successfully uploaded. After upload, they can be cleared.

### Q: What happens if upload fails?
**A:** Image stays in pending queue, can retry from History tab.

## API Response Example

When image is uploaded, API returns:

```json
{
  "success": true,
  "message": "Upload successful",
  "scan_id": "SCAN20251111164500ab12",
  "store_id": "SG001",
  "aisle": "B2",
  "timestamp": "2025-11-11T16:45:00Z",
  "file_path": "/data/uploads/SCAN20251111164500ab12_SG001_B2.jpg"
}
```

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

## Performance Metrics

- **Capture to Upload:** ~5-10 seconds (with network)
- **Offline Save:** <1 second
- **Image Size:** ~500KB-2MB (depends on quality setting)
- **Sync Time:** ~3-5 seconds per image

## Troubleshooting During Demo

### Camera Won't Open
- Check permissions in device settings
- Restart app
- Try different device

### Cannot Connect to API
- Verify API is running: `docker-compose ps`
- Check API URL uses local IP, not localhost
- Ensure device on same network
- Test: `curl http://YOUR_IP:8000/health`

### Upload Fails
- Check API logs: `docker-compose logs svc-api`
- Verify `/data/uploads` directory exists
- Check disk space

### App Crashes
- Check Expo logs in terminal
- Verify all dependencies installed: `npm install`
- Clear cache: `expo start -c`

## Next Steps After Demo

1. **Show Dashboard** - View uploaded images in analytics dashboard
2. **CV Service** - Explain how images feed into computer vision
3. **Rules Engine** - Show compliance checking
4. **Full Workflow** - Camera → API → CV → Rules → Dashboard

## Production Considerations

- Add user authentication (JWT)
- Implement image compression
- Add batch upload capability
- GPS location tagging
- Barcode scanning integration
- Push notifications for results
- Analytics caching for offline viewing
