# Media Playground Mode

**Purpose**: Enable judges and testers to demo the ReSI app without physical shelves

**Version**: 1.0
**Date**: 2025-11-23

---

## Overview

The Media Playground is a special screen in the mobile app that allows users to test the system with pre-loaded sample images and videos. This is essential for hackathon judging and product demonstrations where physical retail shelves are not available.

---

## Features

### Sample Media Library

The playground includes curated samples representing common shelf scenarios:

| Sample | Type | Description | Expected Results |
|--------|------|-------------|------------------|
| **Cereal Aisle - Good** | Image | Well-stocked shelf with minor issues | 12 products, 2 violations |
| **Cereal Aisle - Issues** | Image | Multiple out-of-stock and misplaced items | 8 products, 5 violations |
| **Snacks Section** | Image | Chips with planogram violations | 10 products, 3 violations |
| **Cereal Shelf Video** | Video | 5-second pan across cereal shelf | 15 products, 4 violations |
| **Snacks Shelf Video** | Video | Quick scan of snacks section | 12 products, 2 violations |

### One-Tap Testing

1. User taps any sample
2. App uploads it to the backend
3. System processes (image analysis or video → frame extraction)
4. Results appear immediately
5. User can view details in Scan History

---

## Usage Instructions

### For Judges/Testers

1. **Open the App**
   - Launch ReSI Mobile App
   - Log in with test credentials

2. **Navigate to Playground**
   - Tap the "Playground" tab in bottom navigation
   - Or access from menu: "Media Playground"

3. **Select a Sample**
   - Browse sample images and videos
   - Tap any sample to test

4. **Wait for Processing**
   - Image: ~5-10 seconds
   - Video: ~10-15 seconds
   - Progress indicator shows status

5. **View Results**
   - Results screen shows:
     - Detected products
     - Violations found
     - Compliance score
     - Recommended actions
   - Tap "View Details" for full scan report

6. **Check History**
   - Navigate to "History" tab
   - See all processed samples
   - Compare results across different samples

### For Developers

#### Adding Sample Media

1. **Prepare Assets**
   ```bash
   cd app-mobile/assets/samples/
   ```

2. **Add Images** (JPG/PNG, 1280x720+)
   - `cereal_sample_1.jpg`
   - `cereal_sample_2.jpg`
   - `snacks_sample_1.jpg`
   - etc.

3. **Add Videos** (MP4, H.264, 3-5 seconds)
   - `shelf_video_1.mp4`
   - `shelf_video_2.mp4`

4. **Add Video Thumbnails** (JPG)
   - `video_thumb_1.jpg`
   - `video_thumb_2.jpg`

5. **Update PlaygroundScreen.tsx**
   ```typescript
   const SAMPLE_MEDIA: SampleMedia[] = [
     {
       id: 'cereal-1',
       type: 'image',
       title: 'Cereal Aisle - Good',
       description: 'Well-stocked cereal shelf',
       thumbnailSource: require('../../assets/samples/cereal_sample_1.jpg'),
       category: 'Cereals',
       expectedViolations: 2,
       expectedProducts: 12,
     },
     // ... more samples
   ];
   ```

6. **Rebuild App**
   ```bash
   cd app-mobile
   npx expo start --clear
   ```

#### Enabling Actual Uploads

The current implementation shows instructional alerts. To enable real uploads:

1. **Uncomment Upload Code** in `PlaygroundScreen.tsx` (lines ~70-90):
   ```typescript
   const timestamp = new Date().toISOString();
   const result = sample.type === 'image'
     ? await ApiService.uploadImage(
         sample.thumbnailSource,
         sample.category,
         timestamp,
         'PLAYGROUND_DEMO'
       )
     : await ApiService.uploadVideo(
         sample.fileSource,
         sample.category,
         timestamp,
         'PLAYGROUND_DEMO'
       );
   ```

2. **Handle Asset URIs**

   React Native requires converting asset references to file URIs:

   ```typescript
   import * as FileSystem from 'expo-file-system';
   import { Asset } from 'expo-asset';

   async function getAssetUri(assetModule: any): Promise<string> {
     const asset = Asset.fromModule(assetModule);
     await asset.downloadAsync();
     return asset.localUri || asset.uri;
   }

   // Usage:
   const uri = await getAssetUri(sample.thumbnailSource);
   const result = await ApiService.uploadImage(uri, ...);
   ```

3. **Update Sample Definitions**:
   ```typescript
   {
     id: 'cereal-1',
     type: 'image',
     thumbnailSource: require('../../assets/samples/cereal_sample_1.jpg'),
     fileSource: require('../../assets/samples/cereal_sample_1.jpg'), // Same for images
     // ... rest
   }
   ```

---

## Screen Layout

```
┌────────────────────────────────────┐
│ < Media Playground                 │
│ Test the system with sample media  │
├────────────────────────────────────┤
│ ℹ️  Tap any sample to upload and   │
│    analyze. Results in History.    │
├────────────────────────────────────┤
│ 🏪 Store: SG001                    │
├────────────────────────────────────┤
│                                    │
│ Sample Images                      │
│                                    │
│ ┌────────┐  ┌────────┐            │
│ │ [IMG]  │  │ [IMG]  │            │
│ │ Cereal │  │ Cereal │            │
│ │ - Good │  │ -Issue │            │
│ │ 📦 12  │  │ 📦 8   │            │
│ │ ⚠️  2   │  │ ⚠️  5   │            │
│ └────────┘  └────────┘            │
│                                    │
│ ┌────────┐  ┌────────┐            │
│ │ [IMG]  │  │ [IMG]  │            │
│ │ Snacks │  │ Bever. │            │
│ │ Sec.   │  │ Aisle  │            │
│ │ 📦 10  │  │ 📦 14  │            │
│ │ ⚠️  3   │  │ ⚠️  1   │            │
│ └────────┘  └────────┘            │
│                                    │
│ Sample Videos                      │
│                                    │
│ ┌────────┐  ┌────────┐            │
│ │ [VID]  │  │ [VID]  │            │
│ │ ▶️      │  │ ▶️      │            │
│ │ Cereal │  │ Snacks │            │
│ │ Shelf  │  │ Shelf  │            │
│ │ 📦 15  │  │ 📦 12  │            │
│ │ ⚠️  4   │  │ ⚠️  2   │            │
│ └────────┘  └────────┘            │
│                                    │
│ ┌──────────────────────────────┐  │
│ │ How to Enable Sample Media:  │  │
│ │                              │  │
│ │ 1. Add files to assets/      │  │
│ │ 2. Update PlaygroundScreen   │  │
│ │ 3. Rebuild app               │  │
│ └──────────────────────────────┘  │
│                                    │
└────────────────────────────────────┘
```

---

## Demo Script (For Judges)

### Quick Demo (2 minutes)

**Narrator**: "Let me show you how ReSI helps retail staff maintain shelf compliance."

1. **Open Playground**
   - "This is our Media Playground - perfect for testing without physical shelves."

2. **Select Sample**
   - "Let's analyze this cereal shelf with some violations."
   - Tap "Cereal Aisle - Issues"

3. **Processing**
   - "The system uses computer vision to detect all products..."
   - Wait for results (10 seconds)

4. **Show Results**
   - "Here we see 8 products detected and 5 violations found."
   - "Red boxes show out-of-stock items, yellow shows misplacements."

5. **Navigate to Actions**
   - "Staff get clear, actionable tasks to fix these issues."
   - Show action list: "Restock Banana Nut Crunch in slot A3"

6. **Show Video**
   - "We also support video - just pan across the shelf."
   - Tap "Cereal Shelf Video"
   - "System picks the best frame automatically."

**Total time**: ~2 minutes

### Comprehensive Demo (5 minutes)

Include above plus:

1. **Show Dashboard**
   - "Managers get analytics across all stores."
   - Navigate to Dashboard tab
   - Show compliance trends

2. **Compare Scenarios**
   - Process "Cereal - Good" sample
   - Compare with "Cereal - Issues" sample
   - "Notice how compliance score changes from 85% to 60%"

3. **Explain ROI**
   - "This reduces manual audits by 70%"
   - "Saves 4 hours per store per week"
   - "Increases sales by ensuring products are always in stock"

---

## Customization

### Creating Your Own Samples

#### Best Practices

**Images**:
- Resolution: 1280x720 or higher
- Format: JPG (compressed) or PNG
- Size: < 2MB per image
- Content: Clear shelf view, multiple products
- Angle: Straight-on, not tilted

**Videos**:
- Duration: 3-5 seconds
- Resolution: 720p or 1080p
- Format: MP4 (H.264 codec)
- FPS: 24-30fps
- Size: < 10MB
- Motion: Smooth pan or static

#### Capturing Your Own Samples

1. **Setup**
   - Find well-lit retail shelf
   - Ensure products are visible
   - Clean camera lens

2. **Capture Image**
   - Hold phone horizontally
   - Frame entire shelf section
   - Ensure good lighting (no glare)
   - Take multiple shots

3. **Capture Video**
   - Start at left edge of shelf
   - Pan slowly to right (3 seconds)
   - Keep camera steady
   - Stop recording

4. **Transfer to Assets**
   ```bash
   # Copy to project
   cp ~/Downloads/my_shelf.jpg app-mobile/assets/samples/
   cp ~/Downloads/my_shelf_video.mp4 app-mobile/assets/samples/
   ```

5. **Generate Thumbnail** (for videos)
   ```bash
   ffmpeg -i my_shelf_video.mp4 -ss 00:00:02 -vframes 1 my_shelf_video_thumb.jpg
   ```

---

## Troubleshooting

### Sample Not Appearing

**Cause**: Asset not bundled with app

**Solution**:
1. Verify file exists in `assets/samples/`
2. Check require() path matches filename
3. Rebuild app: `expo start --clear`

### Upload Fails

**Cause**: Asset URI not properly resolved

**Solution**:
1. Implement `getAssetUri()` helper (see above)
2. Ensure asset is loaded before upload
3. Check network connectivity

### Poor Detection Results

**Cause**: Sample image quality too low

**Solution**:
1. Use higher resolution images
2. Ensure good lighting in sample
3. Capture shelf straight-on (not angled)

### Video Not Processing

**Cause**: Unsupported video format

**Solution**:
1. Convert to MP4 with H.264:
   ```bash
   ffmpeg -i input.mov -c:v libx264 -crf 23 output.mp4
   ```
2. Keep duration under 10 seconds
3. Use 720p or 1080p resolution

---

## Future Enhancements

### Live Camera Preview with Quality Feedback

Show real-time quality indicators while user frames the shot:

```
┌────────────────────────────────────┐
│         [Camera Preview]           │
│                                    │
│  Quality Indicators:               │
│  ✅ Sharpness: Good                │
│  ⚠️  Lighting: Too Dark            │
│  ✅ Coverage: Good                 │
│                                    │
│  💡 Tip: Move to brighter area     │
│                                    │
│  [Capture Photo] [Record Video]   │
└────────────────────────────────────┘
```

### Sample Categories

Organize samples by scenario:

- ✅ **Best Practices** - Perfect shelf examples
- ⚠️ **Common Issues** - Typical violations
- ❌ **Critical Problems** - Severe compliance issues

### Interactive Tutorial

Guide new users through the playground:

1. "Welcome! Let's try the Playground"
2. "Tap this sample to analyze it"
3. "Great! Now view the violations"
4. "Here's how to complete an action"

### Batch Processing

Allow users to upload multiple samples at once:

```
┌────────────────────────────────────┐
│ Process All Samples                │
│                                    │
│ [⬜] Cereal - Good                 │
│ [⬜] Cereal - Issues                │
│ [⬜] Snacks Section                 │
│ [⬜] Video 1                        │
│ [⬜] Video 2                        │
│                                    │
│ [Select All] [Process Selected]   │
└────────────────────────────────────┘
```

---

## Integration with App Navigation

### Adding Playground to Tab Bar

In `App.tsx`:

```typescript
<Tab.Navigator>
  <Tab.Screen
    name="Camera"
    component={CameraScreen}
    options={{
      tabBarIcon: ({ color, size }) => (
        <Ionicons name="camera" size={size} color={color} />
      ),
    }}
  />
  <Tab.Screen
    name="Playground"
    component={PlaygroundScreen}
    options={{
      tabBarIcon: ({ color, size }) => (
        <Ionicons name="play-circle" size={size} color={color} />
      ),
    }}
  />
  <Tab.Screen
    name="History"
    component={HistoryScreen}
    options={{
      tabBarIcon: ({ color, size }) => (
        <Ionicons name="time" size={size} color={color} />
      ),
    }}
  />
  {/* ... more tabs */}
</Tab.Navigator>
```

---

## References

- [Video Scanning Documentation](./video_scanning.md)
- [Sample Assets README](../app-mobile/assets/samples/README.md)
- [API Documentation](./API.md)
- [Mobile App Setup](../app-mobile/README.md)
