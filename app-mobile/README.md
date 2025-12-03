# Retail Shelf Mobile App

React Native mobile application for store staff to capture shelf images with automatic tagging and offline support.

## Quick Start

```bash
npm install
npm start
# Scan QR code with Expo Go app on your phone
```

## Features

- 📷 Camera with grid overlay for shelf alignment
- 🔦 Torch toggle for low-light conditions
- 📍 Quick aisle location setting
- 🏷️ Auto-tagging: store_id, aisle, timestamp
- 📱 Offline support with automatic sync
- 📋 Upload history with status tracking
- ⚙️ Settings for store configuration

## Setup

1. **Install dependencies:**
   ```bash
   npm install
   ```

2. **Configure Store ID:**
   - Open app → Settings tab
   - Enter your Store ID (e.g., SG001)
   - Save configuration

3. **Configure API URL** (for local testing):
   - Edit `src/config/api.ts`
   - Set BASE_URL to your computer's local IP
   - Example: `http://192.168.1.100:8000`

## Usage

### Capture Shelf Image

1. Open Camera tab
2. Set aisle location (tap 📍 button)
3. Enable flash if needed (tap 🔦)
4. Frame shelf using grid overlay
5. Tap capture button
6. Review image → Upload

### Offline Mode

- Images save locally when offline
- Badge shows pending upload count
- Auto-sync when connection restored
- Manual sync in History tab

## API Integration

Uploads to `POST /api/v1/images/upload`:

**Request:**
```
file: [image]
store_id: "SG001"
aisle: "A1"
timestamp: "2025-11-11T16:45:00Z"
```

**Response:**
```json
{
  "success": true,
  "scan_id": "SCAN20251111164500ab12",
  "message": "Upload successful ✅"
}
```

## Development

```bash
# Start dev server
npm start

# Run on iOS simulator
npm run ios

# Run on Android emulator
npm run android
```

## Docker

```bash
docker build -t retail-shelf-mobile .
docker run -p 19000:19000 -p 19001:19001 -p 19002:19002 retail-shelf-mobile
```

## Documentation

See [MOBILE_APP_README.md](MOBILE_APP_README.md) for detailed documentation.

## Troubleshooting

- **Camera permission denied**: Check app permissions in device settings
- **Cannot connect to API**: Use local IP address, not localhost
- **Images not uploading**: Verify Store ID is set in Settings
