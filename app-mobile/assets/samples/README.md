# Sample Media Assets

This directory contains sample shelf images and videos for the Media Playground feature.

## Required Assets

Add the following files to enable the Playground Mode:

### Sample Images (JPG/PNG format)
- `cereal_sample_1.jpg` - Well-stocked cereal shelf with minor issues
- `cereal_sample_2.jpg` - Cereal shelf with multiple violations
- `snacks_sample_1.jpg` - Snacks section with planogram issues

### Sample Videos (MP4 format, 3-5 seconds each)
- `shelf_video_1.mp4` - Pan across cereal shelf
- `shelf_video_2.mp4` - Quick scan of snacks section

### Video Thumbnails (JPG format)
- `video_thumb_1.jpg` - Thumbnail for shelf_video_1.mp4
- `video_thumb_2.jpg` - Thumbnail for shelf_video_2.mp4

## How to Add Samples

1. **Take or find sample photos/videos** of retail shelves with products clearly visible
2. **Name them** according to the list above
3. **Copy them** into this directory
4. **Update** `PlaygroundScreen.tsx` if you add more samples
5. **Rebuild the app** to bundle the assets

## Image Guidelines

- **Resolution**: 1280x720 or higher
- **Format**: JPG or PNG (JPG preferred for smaller size)
- **Content**: Clear, well-lit shelf photos showing multiple products
- **Angle**: Straight-on view of the shelf

## Video Guidelines

- **Duration**: 3-5 seconds
- **Resolution**: 720p or 1080p
- **Format**: MP4 (H.264 codec)
- **FPS**: 30fps or 24fps
- **Content**: Smooth pan or static shot of shelf
- **File Size**: Keep under 10MB for faster upload

## Testing

After adding samples, test in the app:
1. Open the app
2. Navigate to "Playground" tab
3. Tap on a sample
4. Verify it uploads and processes correctly
5. Check scan results in History tab
