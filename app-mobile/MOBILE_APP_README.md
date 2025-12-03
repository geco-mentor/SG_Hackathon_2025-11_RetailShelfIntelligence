# Retail Shelf Intelligence - Mobile App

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

## Installation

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
Edit `src/config/api.ts` or set environment variable:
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

## Customization

### Change API URL
Edit `src/config/api.ts`:
```typescript
export const API_CONFIG = {
  BASE_URL: 'http://your-api-url:8000',
};
```

### Modify Grid Overlay
Edit `CameraScreen.tsx` - `renderGridOverlay()` function

### Add More Metadata Fields
1. Add input in `CameraScreen.tsx`
2. Include in upload request in `src/services/api.ts`
3. Update API endpoint to accept new fields

## Testing

### Test Image Upload
```bash
# Start API service first
cd ../svc-api
uvicorn main:app --reload

# In app, configure API URL to your local IP
# Capture and upload an image
# Check /data/uploads/ folder for the file
```

### Test Offline Mode
1. Turn on airplane mode on device
2. Capture image
3. Verify it saves to pending
4. Turn off airplane mode
5. Sync from History tab

## Troubleshooting

### Camera Permission Denied
- iOS: Settings > [Your App] > Camera (enable)
- Android: Settings > Apps > [Your App] > Permissions > Camera

### Cannot Connect to API
1. Verify API is running: `curl http://localhost:8000/health`
2. Use your computer's local IP, not `localhost`
3. Ensure device is on same network
4. Check firewall settings

### Images Not Uploading
1. Check API connection in Settings
2. Verify Store ID is set
3. Check network connectivity
4. View logs in terminal for errors

### App Won't Start
```bash
# Clear cache
expo start -c

# Reinstall dependencies
rm -rf node_modules
npm install
```

## Production Build

### iOS
```bash
expo build:ios
```

### Android
```bash
expo build:android
```

## Environment Variables

Create `.env` file:
```
API_URL=http://your-production-api.com
```

## Performance Tips

1. **Image Quality**: Adjust quality in `CameraScreen.tsx`:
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

## Future Enhancements

- [ ] Barcode scanning for product identification
- [ ] Multiple image upload at once
- [ ] Image preview before upload
- [ ] User authentication
- [ ] Push notifications for analysis results
- [ ] Offline analytics caching
- [ ] GPS location tagging
- [ ] Multi-language support

## Support

For issues:
- Check logs in Expo Dev Tools
- Verify API service is running
- Test network connectivity
- Check camera permissions

## License

MIT
