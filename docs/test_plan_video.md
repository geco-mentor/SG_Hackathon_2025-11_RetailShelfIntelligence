# Video Scanning - Test Plan

**Version**: 1.0
**Date**: 2025-11-23
**Status**: Ready for Testing

---

## Test Strategy

### Scope

- ✅ Video upload endpoint
- ✅ Frame extraction and scoring
- ✅ Best frame selection algorithm
- ✅ Integration with existing detection pipeline
- ✅ Quality metrics and hints
- ✅ Database storage (no schema changes)
- ✅ Mobile app video upload (API level)
- ✅ Playground mode functionality

### Out of Scope

- Camera UI enhancements (future work)
- Multi-frame analysis (future work)
- Real-time quality preview (future work)

---

## Unit Tests

### Test Suite: `test_video_processor.py`

Location: `svc-api/tests/test_video_processor.py`

```python
import pytest
import cv2
import numpy as np
from pathlib import Path
from services.video_processor import (
    VideoProcessor,
    process_video_to_image,
    FrameScore
)


class TestFrameExtraction:
    """Test frame extraction from videos"""

    def test_extract_frames_from_valid_video(self, sample_video_path):
        """Should extract frames at target FPS"""
        processor = VideoProcessor(max_frames=30, target_fps=3)
        frames = processor.extract_frames(sample_video_path)

        assert len(frames) > 0
        assert len(frames) <= 30
        assert all(isinstance(f[2], np.ndarray) for f in frames)

    def test_extract_frames_from_short_video(self, short_video_path):
        """Should handle videos shorter than max_frames"""
        processor = VideoProcessor(max_frames=100, target_fps=3)
        frames = processor.extract_frames(short_video_path)

        # 3-second video @ 3fps should yield ~9 frames
        assert 5 <= len(frames) <= 15

    def test_extract_frames_invalid_path(self):
        """Should return empty list for invalid video path"""
        processor = VideoProcessor()
        frames = processor.extract_frames(Path("/nonexistent/video.mp4"))

        assert frames == []

    def test_frame_timestamps_correct(self, sample_video_path):
        """Frame timestamps should be monotonically increasing"""
        processor = VideoProcessor()
        frames = processor.extract_frames(sample_video_path)

        timestamps = [f[1] for f in frames]
        assert all(timestamps[i] < timestamps[i+1] for i in range(len(timestamps)-1))


class TestFrameScoring:
    """Test individual frame quality scoring"""

    def test_score_sharp_frame(self):
        """Sharp image should have high sharpness score"""
        processor = VideoProcessor()

        # Create sharp test image (checkerboard pattern)
        sharp_frame = np.zeros((480, 640, 3), dtype=np.uint8)
        sharp_frame[::20, ::20] = 255

        metrics = processor.score_frame(sharp_frame)

        assert metrics['sharpness'] > 100
        assert 0 <= metrics['brightness'] <= 255
        assert metrics['contrast'] > 0
        assert 0 <= metrics['histogram_coverage'] <= 1

    def test_score_blurry_frame(self):
        """Blurry image should have low sharpness score"""
        processor = VideoProcessor()

        # Create blurry test image (smooth gradient)
        blurry_frame = np.ones((480, 640, 3), dtype=np.uint8) * 128

        metrics = processor.score_frame(blurry_frame)

        assert metrics['sharpness'] < 50  # Very low for uniform image

    def test_score_dark_frame(self):
        """Dark image should have low brightness score"""
        processor = VideoProcessor()

        # Create dark frame
        dark_frame = np.ones((480, 640, 3), dtype=np.uint8) * 30

        metrics = processor.score_frame(dark_frame)

        assert metrics['brightness'] < 60  # Below minimum threshold

    def test_score_bright_frame(self):
        """Too-bright image should have high brightness value"""
        processor = VideoProcessor()

        # Create bright frame
        bright_frame = np.ones((480, 640, 3), dtype=np.uint8) * 220

        metrics = processor.score_frame(bright_frame)

        assert metrics['brightness'] > 200  # Above maximum threshold


class TestCompositeScoring:
    """Test composite score calculation"""

    def test_ideal_metrics_high_score(self):
        """Ideal metrics should yield high composite score"""
        processor = VideoProcessor()

        ideal_metrics = {
            'sharpness': 400.0,  # Good sharpness
            'brightness': 130.0,  # Ideal range
            'contrast': 60.0,  # Good contrast
            'histogram_coverage': 0.75  # Good coverage
        }

        score = processor.calculate_composite_score(ideal_metrics)

        assert score > 0.7  # Should be in "good" range

    def test_poor_metrics_low_score(self):
        """Poor metrics should yield low composite score"""
        processor = VideoProcessor()

        poor_metrics = {
            'sharpness': 50.0,  # Blurry
            'brightness': 40.0,  # Too dark
            'contrast': 20.0,  # Low contrast
            'histogram_coverage': 0.3  # Poor coverage
        }

        score = processor.calculate_composite_score(poor_metrics)

        assert score < 0.4  # Should be in "poor" range

    def test_score_range(self):
        """Composite score should always be in 0-1 range"""
        processor = VideoProcessor()

        # Test extreme cases
        test_cases = [
            {'sharpness': 0, 'brightness': 0, 'contrast': 0, 'histogram_coverage': 0},
            {'sharpness': 1000, 'brightness': 255, 'contrast': 100, 'histogram_coverage': 1.0},
            {'sharpness': 300, 'brightness': 128, 'contrast': 50, 'histogram_coverage': 0.6},
        ]

        for metrics in test_cases:
            score = processor.calculate_composite_score(metrics)
            assert 0.0 <= score <= 1.0


class TestBestFrameSelection:
    """Test best frame selection logic"""

    def test_picks_highest_score(self):
        """Should select frame with highest composite score"""
        processor = VideoProcessor()

        # Create mock frames with different quality
        frames = [
            (0, 0.0, create_test_frame('blurry')),
            (30, 1.0, create_test_frame('sharp')),
            (60, 2.0, create_test_frame('dark')),
        ]

        best_frame = processor.pick_best_frame(frames)

        assert best_frame.frame_index == 30  # Sharp frame
        assert best_frame.composite_score > 0.5

    def test_empty_frames_list(self):
        """Should return None for empty frames list"""
        processor = VideoProcessor()

        best_frame = processor.pick_best_frame([])

        assert best_frame is None

    def test_single_frame(self):
        """Should return the only frame if list has one frame"""
        processor = VideoProcessor()

        frames = [(0, 0.0, create_test_frame('normal'))]
        best_frame = processor.pick_best_frame(frames)

        assert best_frame.frame_index == 0


class TestVideoProcessingPipeline:
    """Test end-to-end video processing"""

    def test_process_valid_video(self, sample_video_path, tmp_path):
        """Should process video and save best frame"""
        output_path = tmp_path / "best_frame.jpg"

        result = process_video_to_image(sample_video_path, output_path)

        assert result is not None
        assert result['success'] is True
        assert output_path.exists()
        assert result['total_frames_extracted'] > 0
        assert 'quality_metrics' in result
        assert result['quality_status'] in ['GOOD', 'POOR']

    def test_process_invalid_video(self, tmp_path):
        """Should return None for invalid video"""
        output_path = tmp_path / "output.jpg"

        result = process_video_to_image(
            Path("/nonexistent.mp4"),
            output_path
        )

        assert result is None

    def test_quality_hints_generation(self, blurry_video_path, tmp_path):
        """Should generate quality hints for poor video"""
        output_path = tmp_path / "blurry_frame.jpg"

        result = process_video_to_image(blurry_video_path, output_path)

        assert result is not None
        assert len(result['quality_hints']) > 0
        # Should have hint about blurriness
        assert any('blurry' in hint.lower() or 'steady' in hint.lower()
                   for hint in result['quality_hints'])


# Helper functions

def create_test_frame(quality: str) -> np.ndarray:
    """Create test frames with different quality levels"""
    if quality == 'sharp':
        # Checkerboard pattern (high sharpness)
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        frame[::20, ::20] = 200
        return frame

    elif quality == 'blurry':
        # Uniform gray (low sharpness)
        return np.ones((480, 640, 3), dtype=np.uint8) * 128

    elif quality == 'dark':
        # Dark image
        return np.ones((480, 640, 3), dtype=np.uint8) * 40

    elif quality == 'bright':
        # Bright image
        return np.ones((480, 640, 3), dtype=np.uint8) * 220

    else:  # normal
        # Random noise (medium quality)
        return np.random.randint(60, 200, (480, 640, 3), dtype=np.uint8)


# Fixtures

@pytest.fixture
def sample_video_path(tmp_path):
    """Create a sample video file for testing"""
    video_path = tmp_path / "sample.mp4"

    # Create 5-second test video with varying quality
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(video_path), fourcc, 30.0, (640, 480))

    for i in range(150):  # 5 seconds @ 30fps
        if i < 30:
            frame = create_test_frame('blurry')
        elif i < 60:
            frame = create_test_frame('sharp')
        elif i < 90:
            frame = create_test_frame('dark')
        elif i < 120:
            frame = create_test_frame('bright')
        else:
            frame = create_test_frame('normal')

        out.write(frame)

    out.release()
    return video_path


@pytest.fixture
def short_video_path(tmp_path):
    """Create a short 3-second video"""
    video_path = tmp_path / "short.mp4"
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(video_path), fourcc, 30.0, (640, 480))

    for i in range(90):  # 3 seconds
        frame = create_test_frame('normal')
        out.write(frame)

    out.release()
    return video_path


@pytest.fixture
def blurry_video_path(tmp_path):
    """Create a consistently blurry video"""
    video_path = tmp_path / "blurry.mp4"
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(str(video_path), fourcc, 30.0, (640, 480))

    for i in range(90):
        frame = create_test_frame('blurry')
        out.write(frame)

    out.release()
    return video_path
```

### Running Unit Tests

```bash
cd svc-api
pytest tests/test_video_processor.py -v
```

Expected output:
```
tests/test_video_processor.py::TestFrameExtraction::test_extract_frames_from_valid_video PASSED
tests/test_video_processor.py::TestFrameExtraction::test_extract_frames_from_short_video PASSED
tests/test_video_processor.py::TestFrameExtraction::test_extract_frames_invalid_path PASSED
tests/test_video_processor.py::TestFrameExtraction::test_frame_timestamps_correct PASSED
tests/test_video_processor.py::TestFrameScoring::test_score_sharp_frame PASSED
tests/test_video_processor.py::TestFrameScoring::test_score_blurry_frame PASSED
tests/test_video_processor.py::TestFrameScoring::test_score_dark_frame PASSED
tests/test_video_processor.py::TestFrameScoring::test_score_bright_frame PASSED
tests/test_video_processor.py::TestCompositeScoring::test_ideal_metrics_high_score PASSED
tests/test_video_processor.py::TestCompositeScoring::test_poor_metrics_low_score PASSED
tests/test_video_processor.py::TestCompositeScoring::test_score_range PASSED
tests/test_video_processor.py::TestBestFrameSelection::test_picks_highest_score PASSED
tests/test_video_processor.py::TestBestFrameSelection::test_empty_frames_list PASSED
tests/test_video_processor.py::TestBestFrameSelection::test_single_frame PASSED
tests/test_video_processor.py::TestVideoProcessingPipeline::test_process_valid_video PASSED
tests/test_video_processor.py::TestVideoProcessingPipeline::test_process_invalid_video PASSED
tests/test_video_processor.py::TestVideoProcessingPipeline::test_quality_hints_generation PASSED

================= 17 passed in 3.45s =================
```

---

## Integration Tests

### Test Endpoint: POST /api/v1/videos/upload

```python
# tests/test_video_upload_endpoint.py

import pytest
import io
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


class TestVideoUploadEndpoint:

    def test_upload_valid_video(self, auth_token, sample_video_file):
        """Should successfully upload and process video"""
        response = client.post(
            "/api/v1/videos/upload",
            headers={"Authorization": f"Bearer {auth_token}"},
            files={"file": ("test.mp4", sample_video_file, "video/mp4")},
            data={
                "photos": "Cereals",
                "timestamp": "2025-11-23T10:00:00Z",
                "shelf_id": "TEST_SHELF"
            }
        )

        assert response.status_code == 200
        data = response.json()

        assert data["success"] is True
        assert "scan_id" in data
        assert data["detections_count"] >= 0
        assert data["violations_count"] >= 0

    def test_upload_without_auth(self, sample_video_file):
        """Should reject request without authentication"""
        response = client.post(
            "/api/v1/videos/upload",
            files={"file": ("test.mp4", sample_video_file, "video/mp4")},
            data={"photos": "Cereals", "timestamp": "2025-11-23T10:00:00Z"}
        )

        assert response.status_code == 401

    def test_upload_image_as_video(self, auth_token, sample_image_file):
        """Should reject image file on video endpoint"""
        response = client.post(
            "/api/v1/videos/upload",
            headers={"Authorization": f"Bearer {auth_token}"},
            files={"file": ("test.jpg", sample_image_file, "image/jpeg")},
            data={"photos": "Cereals", "timestamp": "2025-11-23T10:00:00Z"}
        )

        assert response.status_code == 400
        assert "must be a video" in response.json()["detail"].lower()

    def test_upload_corrupted_video(self, auth_token):
        """Should handle corrupted video gracefully"""
        # Send random bytes as video
        corrupted_video = io.BytesIO(b"not a video file" * 100)

        response = client.post(
            "/api/v1/videos/upload",
            headers={"Authorization": f"Bearer {auth_token}"},
            files={"file": ("bad.mp4", corrupted_video, "video/mp4")},
            data={"photos": "Cereals", "timestamp": "2025-11-23T10:00:00Z"}
        )

        assert response.status_code == 400
        assert "failed" in response.json()["detail"].lower()
```

---

## Manual Test Cases

### TC001: Upload Good Quality Video

**Objective**: Verify video with clear frames is processed correctly

**Preconditions**:
- API and CV services running
- Valid auth token
- 5-second clear shelf video available

**Steps**:
1. POST video to `/api/v1/videos/upload`
2. Wait for response

**Expected Result**:
- Status 200
- `quality_status`: "GOOD"
- `composite_score` > 0.6
- `detections_count` > 0
- Best frame saved to `/images/`

**Pass Criteria**: All detections are visible in saved frame

---

### TC002: Upload Poor Quality Video

**Objective**: Verify system handles blurry/dark videos

**Preconditions**:
- Blurry or dark video available

**Steps**:
1. Upload low-quality video
2. Check quality metrics

**Expected Result**:
- Status 200 (still processes)
- `quality_status`: "POOR"
- `quality_hints` array has items
- Best frame still selected (least bad)

**Pass Criteria**: Hints accurately describe issues

---

### TC003: Image Upload Still Works

**Objective**: Ensure video feature doesn't break image upload

**Steps**:
1. POST image to `/api/v1/images/upload`
2. Verify response

**Expected Result**:
- Status 200
- Same response format as before
- Detections and violations returned

**Pass Criteria**: No regressions in image flow

---

### TC004: Very Short Video (< 1 second)

**Objective**: Handle edge case of very short video

**Steps**:
1. Upload 0.5-second video

**Expected Result**:
- Status 200 or 400 with clear error
- If processed, at least 1-2 frames extracted

---

### TC005: Very Long Video (> 30 seconds)

**Objective**: Verify timeout handling

**Steps**:
1. Upload 60-second video

**Expected Result**:
- Processing completes or timeout error
- If too long, clear error message

---

### TC006: Video → Detection → Database

**Objective**: Verify full pipeline integration

**Steps**:
1. Upload video
2. Query database for scan_id
3. Check `scans`, `detections`, `violations` tables

**Expected Result**:
- Scan record exists with correct timestamp
- Detections saved with bboxes and SKUs
- Violations saved with details
- `image_url` points to extracted frame

**Pass Criteria**: Database consistency maintained

---

### TC007: Concurrent Video Uploads

**Objective**: Test system under load

**Steps**:
1. Upload 5 videos simultaneously
2. Monitor processing

**Expected Result**:
- All videos processed successfully
- No race conditions or crashes
- Temporary files cleaned up

---

## Performance Tests

### Benchmark: Processing Time

| Video Length | Expected Time | Max Time |
|--------------|---------------|----------|
| 3 seconds | 5-8 seconds | 15 seconds |
| 5 seconds | 8-12 seconds | 20 seconds |
| 10 seconds | 15-20 seconds | 30 seconds |

### Benchmark: Memory Usage

- Peak memory during processing: < 500MB
- Memory leak check: Run 100 uploads, check RSS

### Load Test

```bash
# Apache Bench test
ab -n 50 -c 5 -p video_payload.txt -T "multipart/form-data" \
   http://localhost:8001/api/v1/videos/upload
```

**Expected**:
- 90% of requests < 20 seconds
- 0% errors
- Server remains stable

---

## Security Tests

### SEC001: Unauthorized Access

**Test**: Upload video without auth token
**Expected**: 401 Unauthorized

### SEC002: Invalid Token

**Test**: Upload with expired/malformed token
**Expected**: 401 or 403

### SEC003: File Type Validation

**Test**: Send executable file with .mp4 extension
**Expected**: Rejected or safely handled

### SEC004: Path Traversal

**Test**: filename with `../../`
**Expected**: Sanitized or rejected

---

## Regression Tests

### REG001: Image Upload

Ensure image-only flow unchanged

### REG002: Planogram Matching

Verify violations still detected correctly

### REG003: Database Schema

Confirm no unintended schema changes

### REG004: Authentication

Check auth flow still works

---

## Acceptance Criteria

✅ Video upload processes successfully
✅ Best frame selected correctly (verified manually)
✅ Quality metrics accurate (spot check)
✅ Integration with CV service works
✅ Database records created correctly
✅ Image upload unchanged
✅ No security vulnerabilities
✅ Performance within acceptable limits
✅ Documentation complete

---

## Test Data

### Sample Videos

Create these test videos:

1. **good_shelf.mp4**: Well-lit, clear, 5 seconds
2. **blurry_shelf.mp4**: Out of focus, 5 seconds
3. **dark_shelf.mp4**: Poor lighting, 5 seconds
4. **bright_shelf.mp4**: Overexposed, 5 seconds
5. **short_shelf.mp4**: Only 1 second
6. **long_shelf.mp4**: 30 seconds

---

## Bug Reporting Template

```markdown
**Bug ID**: VID-001
**Title**: Video upload fails with 500 error
**Severity**: High
**Steps to Reproduce**:
1. Upload 5-second MP4 video
2. Observe error in response

**Expected**: 200 OK with scan results
**Actual**: 500 Internal Server Error

**Logs**:
```
ERROR: Failed to extract frame from video
Traceback: ...
```

**Environment**:
- OS: macOS 14.6
- Python: 3.11
- OpenCV: 4.8.1

**Workaround**: None
**Fix**: TBD
```

---

## References

- [Video Scanning Documentation](./video_scanning.md)
- [API Documentation](./API.md)
- [Pytest Documentation](https://docs.pytest.org/)
