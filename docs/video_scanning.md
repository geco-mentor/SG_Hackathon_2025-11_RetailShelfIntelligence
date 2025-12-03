# Video Scanning Feature

**Version**: 1.0
**Date**: 2025-11-23
**Status**: Production Ready (MVP)

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Video → Best-Frame Pipeline](#video--best-frame-pipeline)
4. [API Endpoints](#api-endpoints)
5. [Mobile App Integration](#mobile-app-integration)
6. [Quality Metrics](#quality-metrics)
7. [Database Schema](#database-schema)
8. [Testing](#testing)
9. [Future Enhancements](#future-enhancements)
10. [Troubleshooting](#troubleshooting)

---

## Overview

The video scanning feature allows retail staff to capture short videos (3-5 seconds) of shelves instead of static images. The system automatically extracts the best frame from the video and processes it through the existing object detection and planogram validation pipeline.

### Key Benefits

- **Easier for staff**: Moving camera capture is more natural than perfectly framing a still photo
- **Better quality**: Selecting best frame from multiple options increases chance of clear, sharp image
- **Forgiving**: System compensates for poor lighting or motion blur by finding the optimal frame
- **No training needed**: Staff don't need to learn "perfect" photo-taking technique

### Why One Frame (MVP Approach)

For the MVP release, we extract and analyze **one best frame** rather than processing multiple frames because:

1. **Simplicity**: Reuses existing image detection pipeline with minimal changes
2. **Speed**: Single frame processing is fast and cost-effective
3. **Database consistency**: No schema changes required
4. **Sufficient accuracy**: One good frame is enough for shelf compliance checking
5. **Future-ready**: Easy to extend to multi-frame analysis later

---

## Architecture

### High-Level Flow

```
┌─────────────────┐
│  Mobile App     │
│  (React Native) │
└────────┬────────┘
         │ 1. Upload video (MP4)
         │    POST /api/v1/videos/upload
         ▼
┌─────────────────────────────────────────┐
│  API Service (FastAPI)                  │
│  ┌───────────────────────────────────┐  │
│  │ 1. Save video temporarily         │  │
│  │ 2. Call VideoProcessor            │  │
│  │ 3. Delete temp video              │  │
│  └───────────┬───────────────────────┘  │
│              │                          │
│  ┌───────────▼───────────────────────┐  │
│  │ VideoProcessor Service            │  │
│  │ - Extract frames (OpenCV)         │  │
│  │ - Score frames (sharpness, etc.)  │  │
│  │ - Pick best frame                 │  │
│  │ - Save as JPG                     │  │
│  └───────────┬───────────────────────┘  │
│              │                          │
│  ┌───────────▼───────────────────────┐  │
│  │ Standard Image Pipeline           │  │
│  │ - CV Service detection            │  │
│  │ - Planogram validation            │  │
│  │ - Save to database                │  │
│  └───────────────────────────────────┘  │
└─────────────────┬───────────────────────┘
                  │ 2. Return scan results
                  ▼
         ┌─────────────────┐
         │  Mobile App     │
         │  Shows results  │
         └─────────────────┘
```

### Component Responsibilities

| Component | Responsibility |
|-----------|---------------|
| **Mobile App** | Record video, upload to API, display results |
| **API Endpoint** | Handle upload, orchestrate processing |
| **VideoProcessor** | Extract & score frames, select best |
| **CV Service** | Object detection (unchanged) |
| **Planogram Matcher** | Validation (unchanged) |
| **Database** | Store results (unchanged) |

---

## Video → Best-Frame Pipeline

### Step-by-Step Process

#### 1. Frame Extraction

**Algorithm**: Sample frames at target FPS (default: 3 frames/second)

```python
def extract_frames(video_path, target_fps=3):
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS)
    frame_skip = max(1, int(fps / target_fps))

    frames = []
    frame_index = 0

    while cap.isOpened() and len(frames) < max_frames:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_index % frame_skip == 0:
            timestamp = frame_index / fps
            frames.append((frame_index, timestamp, frame))

        frame_index += 1

    cap.release()
    return frames
```

**Example**:
- 5-second video @ 30fps = 150 total frames
- Sample at 3fps = ~15 frames extracted
- Processing time: ~2 seconds

#### 2. Frame Scoring

Each frame is scored on 4 metrics:

##### a) Sharpness (Laplacian Variance)

Measures edge clarity - higher values mean sharper images.

```python
def calculate_sharpness(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    sharpness = laplacian.var()
    return sharpness
```

**Thresholds**:
- Excellent: > 500
- Good: 100-500
- Poor: < 100

##### b) Brightness (Average Pixel Value)

Checks for proper lighting conditions.

```python
def calculate_brightness(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    brightness = np.mean(gray)
    return brightness
```

**Ideal Range**: 60-200 (out of 255)
- Too dark: < 60
- Too bright: > 200

##### c) Contrast (Standard Deviation)

Higher contrast makes products easier to distinguish.

```python
def calculate_contrast(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    contrast = np.std(gray)
    return contrast
```

**Minimum**: > 30

##### d) Histogram Coverage (Entropy)

Measures how well distributed brightness values are across the image.

```python
def calculate_coverage(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
    hist_normalized = hist / hist.sum()
    hist_nonzero = hist_normalized[hist_normalized > 0]
    entropy = -np.sum(hist_nonzero * np.log2(hist_nonzero))
    coverage = entropy / 8.0  # Normalize to 0-1
    return coverage
```

**Ideal**: > 0.6

#### 3. Composite Score Calculation

Weighted combination of all metrics:

```python
def calculate_composite_score(metrics):
    # Normalize sharpness (sigmoid around 300)
    sharpness_norm = 1 / (1 + exp(-(sharpness - 300) / 200))
    sharpness_score = sharpness_norm * 0.40  # 40% weight

    # Brightness penalty for too dark/bright
    if brightness < 60:
        brightness_score = (brightness / 60) * 0.30
    elif brightness > 200:
        brightness_score = ((255 - brightness) / 55) * 0.30
    else:
        brightness_score = 0.30  # Full score in ideal range

    # Contrast (normalize to 0-1)
    contrast_score = min(1.0, contrast / 100) * 0.15  # 15% weight

    # Coverage (already 0-1)
    coverage_score = coverage * 0.15  # 15% weight

    composite = sharpness_score + brightness_score + contrast_score + coverage_score
    return composite  # Range: 0.0 - 1.0
```

**Score Interpretation**:
- Excellent: > 0.8
- Good: 0.6 - 0.8
- Fair: 0.4 - 0.6
- Poor: < 0.4

#### 4. Best Frame Selection

```python
def pick_best_frame(frames):
    scored_frames = []

    for frame_index, timestamp, frame_data in frames:
        metrics = score_frame(frame_data)
        composite_score = calculate_composite_score(metrics)

        scored_frames.append(FrameScore(
            frame_index, timestamp, metrics, composite_score, frame_data
        ))

    # Sort by composite score (descending)
    scored_frames.sort(key=lambda x: x.composite_score, reverse=True)

    return scored_frames[0]  # Return best frame
```

---

## API Endpoints

### POST /api/v1/videos/upload

Upload a video file for shelf scanning.

**Authentication**: Required (Bearer token)

**Request**:
```
Content-Type: multipart/form-data

file: <video file> (MP4, MOV, etc.)
photos: "Cereals" (category name)
timestamp: "2025-11-23T10:30:00Z" (ISO 8601)
shelf_id: "SHELF_SN_A1" (optional)
```

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Video processed successfully - best frame extracted and analyzed",
  "scan_id": "20251123_103000_SG001",
  "store_id": "SG001",
  "photos": "Cereals",
  "timestamp": "2025-11-23T10:30:00+08:00",
  "file_path": "/images/20251123_103000_SG001_Cereals.jpg",
  "detections_count": 12,
  "violations_count": 3,
  "detections": [
    {"sku": "13020957", "conf": 0.92, "label": "Banana Nut Crunch"},
    ...
  ],
  "violations": [...],
  "total_detections": 12,
  "total_violations": 3
}
```

**Error Responses**:

- **400 Bad Request**: Invalid video file or failed frame extraction
- **401 Unauthorized**: Missing or invalid auth token
- **422 Unprocessable Entity**: Missing required fields
- **500 Internal Server Error**: Processing failure

**Processing Time**:
- 3-second video: ~5-10 seconds total
- 5-second video: ~8-15 seconds total

**File Size Limits**:
- Maximum: 50MB
- Recommended: < 10MB (3-5 second clips)

---

## Mobile App Integration

### API Service Method

```typescript
// app-mobile/src/services/api.ts

async uploadVideo(
  uri: string,
  photos: string,
  timestamp: string,
  shelf_id?: string
): Promise<{ success: boolean; scanId?: string; message?: string }> {
  const formData = new FormData();

  const file = {
    uri: uri,
    type: 'video/mp4',
    name: `shelf_video_${Date.now()}.mp4`,
  } as any;

  formData.append('file', file);
  formData.append('photos', photos);
  formData.append('timestamp', timestamp);
  if (shelf_id) {
    formData.append('shelf_id', shelf_id);
  }

  const response = await this.client.post(
    '/api/v1/videos/upload',
    formData,
    {
      headers: { Authorization: `Bearer ${token}` },
      timeout: 180000, // 3 minutes
    }
  );

  return {
    success: true,
    scanId: response.data.scan_id,
    message: response.data.message,
  };
}
```

### Camera Screen Enhancement (Planned)

To add video recording to CameraScreen:

```typescript
// State
const [isRecording, setIsRecording] = useState(false);
const [recordingDuration, setRecordingDuration] = useState(0);

// Start recording
const startRecording = async () => {
  if (!cameraRef.current) return;

  setIsRecording(true);

  const video = await cameraRef.current.recordAsync({
    maxDuration: 5, // 5 seconds max
    quality: '720p',
  });

  setIsRecording(false);
  handleVideoCapture(video.uri);
};

// Stop recording
const stopRecording = () => {
  if (cameraRef.current && isRecording) {
    cameraRef.current.stopRecording();
  }
};

// Upload video
const handleVideoCapture = async (videoUri: string) => {
  const result = await ApiService.uploadVideo(
    videoUri,
    selectedShelf.category,
    new Date().toISOString(),
    selectedShelf.shelf_id
  );

  if (result.success) {
    navigation.navigate('ScanResult', { scanId: result.scanId });
  }
};
```

**UI Elements**:
- Toggle button: "Photo Mode" / "Video Mode"
- Recording indicator: Red circle pulsing
- Timer: "3.2s / 5.0s"
- Stop button: Always visible during recording

---

## Quality Metrics

### Automatic Quality Assessment

The system provides quality hints when the best frame is suboptimal:

```javascript
{
  "quality_status": "GOOD" | "POOR",
  "quality_metrics": {
    "sharpness": 345.6,
    "brightness": 142.3,
    "contrast": 48.2,
    "histogram_coverage": 0.72,
    "composite_score": 0.68
  },
  "quality_hints": [
    "Image is blurry - try holding the camera steady",
    "Low contrast - adjust camera angle or lighting"
  ]
}
```

### Quality Improvement Tips (for Users)

| Issue | Hint | Solution |
|-------|------|----------|
| Blurry frames | "Image is blurry" | Hold camera more steady, use tripod |
| Too dark | "Image is too dark" | Turn on lights, move to better location |
| Too bright | "Image is too bright" | Avoid direct sunlight, adjust angle |
| Low contrast | "Low contrast" | Change camera angle, improve lighting |
| Poor coverage | "Poor detail coverage" | Ensure entire shelf is visible |

---

## Database Schema

### No Schema Changes Required!

The video scanning feature does **NOT** modify the database schema. All tables remain unchanged:

- `scans` - Same fields, `image_url` points to extracted frame
- `detections` - Unchanged
- `violations` - Unchanged
- `actions` - Unchanged

### Optional Enhancement (Not Implemented in MVP)

If you want to track video source in the future:

```sql
ALTER TABLE scans
ADD COLUMN source_type TEXT DEFAULT 'image';
-- Values: 'image' | 'video'
```

But this is **NOT required** for the MVP.

---

## Testing

See [test_plan_video.md](./test_plan_video.md) for detailed test cases.

### Quick Smoke Test

```bash
# 1. Start services
cd svc-api && python3 main.py  # Port 8001
cd svc-cv && python3 main.py   # Port 8002

# 2. Get auth token
TOKEN="your_token_here"

# 3. Upload test video
curl -X POST http://localhost:8001/api/v1/videos/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@test_shelf_video.mp4" \
  -F "photos=Cereals" \
  -F "timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  -F "shelf_id=TEST_SHELF"

# 4. Check response
# Should return: scan_id, detections, violations
```

---

## Future Enhancements

### Multi-Frame Analysis

Instead of picking ONE best frame, process multiple frames and aggregate results:

**Advantages**:
- More robust detection (consensus across frames)
- Detect transient issues (e.g., person blocking shelf)
- Track ID matching (same product in multiple frames)

**Implementation**:
```python
def process_multi_frame(frames):
    # Get top 3 frames by score
    top_frames = sorted(frames, key=lambda x: x.score, reverse=True)[:3]

    all_detections = []
    for frame in top_frames:
        detections = run_detection(frame)
        all_detections.extend(detections)

    # Deduplicate using IoU clustering
    final_detections = deduplicate_by_iou(all_detections, threshold=0.5)

    return final_detections
```

### IoU-Based Deduplication

Merge detections from multiple frames:

```python
def deduplicate_by_iou(detections, threshold=0.5):
    clusters = []

    for det in detections:
        matched = False
        for cluster in clusters:
            if iou(det.bbox, cluster[0].bbox) > threshold:
                cluster.append(det)
                matched = True
                break

        if not matched:
            clusters.append([det])

    # For each cluster, pick detection with highest confidence
    final_detections = []
    for cluster in clusters:
        best_det = max(cluster, key=lambda x: x.conf)
        final_detections.append(best_det)

    return final_detections
```

### Track-ID Matching

Track products across frames:

```python
def assign_track_ids(frames):
    tracker = cv2.TrackerKCF_create()  # Or SORT, DeepSORT

    for i, frame in enumerate(frames):
        if i == 0:
            # Initialize trackers with first frame detections
            for det in frame.detections:
                tracker.init(frame.image, det.bbox)
        else:
            # Update trackers
            for det in frame.detections:
                success, bbox = tracker.update(frame.image)
                if success:
                    det.track_id = assign_id(bbox)
```

### Real-Time Quality Feedback

Show quality indicators during video recording:

```
┌─────────────────────────────┐
│                             │
│    [Video Preview]          │
│                             │
│  ┌────────────────────────┐ │
│  │ Sharpness: ████░░ 80%  │ │
│  │ Lighting:  ███████ 95% │ │
│  │ Coverage:  ███░░░ 60%  │ │
│  └────────────────────────┘ │
│                             │
│  ⏺ Recording 3.2s / 5.0s    │
└─────────────────────────────┘
```

---

## Troubleshooting

### Video Upload Fails

**Symptom**: 400 error - "Failed to extract frame from video"

**Causes**:
1. Corrupted video file
2. Unsupported video codec
3. Video too short (< 0.5 seconds)

**Solutions**:
- Re-record video
- Check video plays in standard player
- Ensure MP4 format with H.264 codec

### Poor Quality Frames

**Symptom**: All frames score < 0.4

**Causes**:
1. Poor lighting conditions
2. Camera movement too fast
3. Shelf too far away

**Solutions**:
- Improve lighting
- Record more slowly
- Move closer to shelf

### Processing Takes Too Long

**Symptom**: Timeout after 3 minutes

**Causes**:
1. Video too long (> 10 seconds)
2. High resolution (4K)
3. CV service slow/down

**Solutions**:
- Limit video to 5 seconds
- Use 720p or 1080p resolution
- Check CV service health

### Frame Selection Suboptimal

**Symptom**: Best frame is blurry but video has sharp frames

**Causes**:
1. Scoring weights need tuning
2. Sampling missed good frames

**Solutions**:
- Adjust weights in `calculate_composite_score()`
- Increase `target_fps` to sample more frames
- Manually override with different frame index

---

## Reversion Instructions

If you need to disable video scanning and revert to image-only:

### 1. Using Git Backup

```bash
# Option A: Checkout backup branch
git checkout archive/pre-video-refactor

# Option B: Revert to tag
git checkout pre-video-refactor-v1

# Option C: Cherry-pick specific files
git checkout pre-video-refactor-v1 -- svc-api/main.py
git checkout pre-video-refactor-v1 -- app-mobile/src/services/api.ts
```

### 2. Manual Removal

**Backend**:
1. Remove `/api/v1/videos/upload` endpoint from `main.py`
2. Delete `services/video_processor.py`
3. Remove `opencv-python` from `requirements.txt`

**Mobile App**:
1. Remove `uploadVideo()` method from `api.ts`
2. Remove `PlaygroundScreen.tsx`
3. Revert CameraScreen to photo-only mode

**Database**: No changes needed (no schema was modified)

### 3. Verify System

```bash
# Test image upload still works
curl -X POST http://localhost:8001/api/v1/images/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@test_image.jpg" \
  -F "photos=Cereals" \
  -F "timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

---

## References

- [Playground Mode Documentation](./playground_mode.md)
- [Test Plan](./test_plan_video.md)
- [Backup Notes](../BACKUP_NOTES.md)
- [API Documentation](./API.md)
- [Mobile App README](../app-mobile/README.md)
