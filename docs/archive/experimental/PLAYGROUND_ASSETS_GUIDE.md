# Playground Assets Setup Guide

## Quick Setup

The Media Playground screen is now ready! To add sample assets:

### 1. Asset Requirements

Place your sample assets in:
```
app-mobile/assets/samples/
```

**Recommended assets:**
- **Images**: 3-5 shelf photos (JPG/PNG format)
  - `cereal_sample_1.jpg` - Well-stocked cereal shelf
  - `cereal_sample_2.jpg` - Cereal shelf with issues
  - `snacks_sample_1.jpg` - Snacks section
  - `beverages_sample_1.jpg` - Beverage shelf

- **Videos** (optional): 2-3 short shelf scans (MP4 format, 3-10 seconds)
  - `shelf_video_1.mp4` - Pan across cereal shelf
  - `shelf_video_2.mp4` - Snacks section scan

- **Video Thumbnails**: One thumbnail per video (JPG/PNG format)
  - `video_thumb_1.jpg` - Thumbnail for shelf_video_1.mp4
  - `video_thumb_2.jpg` - Thumbnail for shelf_video_2.mp4

### 2. Update PlaygroundScreen.tsx

After adding assets, uncomment and update the `SAMPLE_MEDIA` array in:
```
app-mobile/src/screens/PlaygroundScreen.tsx
```

Replace the current empty array (lines 41-54) with:

```typescript
const SAMPLE_MEDIA: SampleMedia[] = [
  {
    id: 'cereal-1',
    type: 'image',
    title: 'Cereal Aisle - Good',
    description: 'Well-stocked cereal shelf with minor issues',
    thumbnailSource: require('../../assets/samples/cereal_sample_1.jpg'),
    category: 'Cereals',
    expectedViolations: 2,
    expectedProducts: 12,
  },
  {
    id: 'cereal-2',
    type: 'image',
    title: 'Cereal Aisle - Issues',
    description: 'Multiple out-of-stock and misplaced items',
    thumbnailSource: require('../../assets/samples/cereal_sample_2.jpg'),
    category: 'Cereals',
    expectedViolations: 5,
    expectedProducts: 8,
  },
  {
    id: 'snacks-1',
    type: 'image',
    title: 'Snacks Section',
    description: 'Chips and snacks with planogram violations',
    thumbnailSource: require('../../assets/samples/snacks_sample_1.jpg'),
    category: 'Snacks',
    expectedViolations: 3,
    expectedProducts: 10,
  },
  // Add videos if you have them:
  {
    id: 'video-1',
    type: 'video',
    title: 'Cereal Shelf Video',
    description: '5-second pan across cereal shelf',
    thumbnailSource: require('../../assets/samples/video_thumb_1.jpg'),
    fileSource: require('../../assets/samples/shelf_video_1.mp4'),
    category: 'Cereals',
    expectedViolations: 4,
    expectedProducts: 15,
  },
];
```

### 3. Restart Expo

After adding assets and updating the code:

```bash
cd app-mobile
npx expo start --clear
```

The `--clear` flag ensures Expo bundles the new assets.

---

## Current Status

✅ **Completed:**
- PlaygroundScreen created and added to navigation
- Empty state with helpful message
- "Go to Capture Shelf" button as fallback
- Instructions for adding assets

⏳ **To Do:**
- Add sample assets to `app-mobile/assets/samples/`
- Update SAMPLE_MEDIA array with actual require() paths
- Restart Expo to bundle assets

---

## Testing After Setup

1. **Open the app** and log in
2. **Open hamburger menu** (top-left)
3. **Tap "Media Playground"**
4. You should see your sample images/videos
5. **Tap any sample** to upload and test the detection pipeline

---

## Asset Size Recommendations

- **Images**: 1280x720 to 1920x1080 pixels (don't need to be huge)
- **Videos**: 720p or 1080p, 3-10 seconds, under 10MB each
- **Format**: JPG for images, MP4 for videos (H.264 codec)

---

## Alternative: Use Existing Scan Data

If you don't have sample assets, you can still demo the system by:
1. Using the "Capture Shelf" screen to take photos
2. Viewing results in "Upload History"
3. Checking "My Actions" to see detected issues
