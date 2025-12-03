# CV Service - Testing Guide

Complete guide to testing the CV inference service with simulated and real shelf images.

## 🚀 Quick Start

### 1. Start the CV Service

```bash
cd svc-cv
./start.sh
```

Wait for the server to start. You'll see:
```
✅ Starting server on http://localhost:8002
📚 API docs at http://localhost:8002/docs
```

### 2. Create Test Images

```bash
# In another terminal
cd svc-cv
python3 create_test_image.py
```

This creates:
- `test-shelf-simulated.jpg` - Simulated retail shelf
- `test-shelf-real.jpg` - Downloaded real image (if available)

### 3. Run Tests

```bash
# Test with simulated image
python3 test_with_image.py test-shelf-simulated.jpg

# Or with real image
python3 test_with_image.py test-shelf-real.jpg

# Or with any other image
python3 test_with_image.py /path/to/your/shelf.jpg
```

## 📸 Testing Options

### Option 1: Simulated Shelf Image

**Best for**: Quick testing, understanding the output format

```bash
# Create simulated shelf
python3 create_test_image.py

# Test it
python3 test_with_image.py test-shelf-simulated.jpg
```

**What you'll see:**
- 15 simulated products (Red "Alpha" and Blue "Beta")
- Arranged in 3 shelves
- Price tags on each product
- Quality metrics

### Option 2: Use Existing Test Image

If you already have a shelf image from your mobile app:

```bash
# Test with uploaded image
python3 test_with_image.py ../app-mobile/shelf-photo.jpg

# Or from the data directory
python3 test_with_image.py ../data/test-shelf.jpg
```

### Option 3: Use URL

```bash
# Test with image URL
python3 test_with_image.py https://example.com/shelf.jpg
```

### Option 4: Interactive API Docs

Open http://localhost:8002/docs in your browser:

1. Click on `POST /predict`
2. Click "Try it out"
3. Enter test data:
```json
{
  "scan_id": "TEST_001",
  "store_id": "SG001",
  "category": "Snacks",
  "image_url": "test-shelf-simulated.jpg"
}
```
4. Click "Execute"
5. See the response below

## 🧪 Understanding the Output

### Example Response

```
============================================================
✅ PREDICTION SUCCESSFUL
============================================================

📊 Quality Check:
  Status: ✅ PASS
  Metrics:
    - brightness: 0.785
    - blur_score: 156.234
    - coverage: 0.425

🎯 Detections (15 found):
  1. SKU: SKU_SN_001
     Confidence: 91.23%
     BBox: [0.094, 0.125, 0.125, 0.208]
     Class: person (ID: 0)

  2. SKU: SKU_SN_002
     Confidence: 88.45%
     BBox: [0.250, 0.125, 0.125, 0.208]
     Class: bicycle (ID: 1)

  ... (more detections)

⚡ Performance:
  Total Latency: 245.3ms

📈 Metrics:
  Detections: 15
  Avg Confidence: 85.67%
  Min Confidence: 72.10%
  Max Confidence: 94.20%
```

### Quality Check Interpretation

**✅ Quality PASS** means:
- Brightness is between 0.25 and 0.90
- Blur score is above 2.0
- Coverage is above 0.10

**❌ Quality FAIL** with issues like:
- `low_brightness` - Image too dark, turn on flash
- `high_brightness` - Image too bright, reduce lighting
- `blurry` - Image not sharp, hold camera steady
- `low_coverage` - Not enough products detected

### Detection Fields

- **sku**: Product SKU (mapped from YOLO class)
- **conf**: Confidence score (0-1)
- **bbox**: Normalized [x, y, w, h] coordinates (0-1 range)
- **class_id**: YOLO class index
- **class_name**: YOLO class name (e.g., "person", "bottle")

## 🔍 Testing Different Scenarios

### Test 1: Good Quality Image

```bash
# Bright, sharp, lots of products
python3 test_with_image.py test-shelf-simulated.jpg
```

Expected: `quality.ok = true`, multiple detections

### Test 2: Dark Image

Create a dark test image:
```python
import cv2
import numpy as np

img = np.ones((480, 640, 3), dtype=np.uint8) * 50  # Very dark
cv2.imwrite("test-dark.jpg", img)
```

```bash
python3 test_with_image.py test-dark.jpg
```

Expected: `quality.ok = false`, issue: `low_brightness`

### Test 3: Blurry Image

```python
import cv2

img = cv2.imread("test-shelf-simulated.jpg")
blurred = cv2.GaussianBlur(img, (51, 51), 0)  # Heavy blur
cv2.imwrite("test-blurry.jpg", blurred)
```

```bash
python3 test_with_image.py test-blurry.jpg
```

Expected: `quality.ok = false`, issue: `blurry`

### Test 4: Empty Shelf

```python
import cv2
import numpy as np

img = np.ones((480, 640, 3), dtype=np.uint8) * 200  # Empty gray
cv2.imwrite("test-empty.jpg", img)
```

```bash
python3 test_with_image.py test-empty.jpg
```

Expected: `quality.ok = false`, issue: `low_coverage`

## 🛠 Troubleshooting

### Server Not Starting

**Error**: `Cannot connect to server`

**Solution**:
```bash
cd svc-cv
./start.sh
```

Wait for "✅ Starting server" message.

### Model Download Taking Long

**First time setup**: YOLOv8 downloads ~6MB model

**Solution**: Wait 30-60 seconds for download to complete.

### Out of Memory

**Error**: `RuntimeError: CUDA out of memory`

**Solution**: Edit `config.yml`:
```yaml
cv:
  device: cpu  # Change from 'cuda' to 'cpu'
```

### Image Not Found

**Error**: `Failed to load image`

**Solution**:
- Check file path is correct
- Use absolute path: `/Users/.../image.jpg`
- Or relative path from svc-cv directory

### Low Detection Count

**Issue**: Only 1-2 detections on full shelf

**Explanation**: Using pretrained YOLO (not trained on retail products)

**Solution**: For production, train custom model on retail dataset.

## 📊 Performance Benchmarks

### Expected Latency

| Setup | YOLOv8n | YOLOv8s |
|-------|---------|---------|
| Apple M1 (CPU) | 400-800ms | 800-1200ms |
| Intel i7 (CPU) | 600-1000ms | 1000-1500ms |
| NVIDIA RTX 3080 | 50-150ms | 150-300ms |
| NVIDIA GTX 1060 | 100-250ms | 250-500ms |

### Reducing Latency

Edit `config.yml`:
```yaml
cv:
  imgsz: 480  # Smaller = faster (was 640)
  model_uri: models/yolov8n.pt  # Nano model (fastest)
```

## 🎯 Production Testing

### Test with Real Mobile Upload

1. Take photo on mobile app
2. Upload to server
3. Get image path
4. Test CV service:

```bash
python3 test_with_image.py /path/to/mobile/upload.jpg
```

### Load Testing

```bash
# Install hey (HTTP load testing tool)
brew install hey  # macOS
# or: go install github.com/rakyll/hey@latest

# Run 100 requests with 10 concurrent
hey -n 100 -c 10 -m POST \
  -H "Content-Type: application/json" \
  -d '{"scan_id":"TEST","store_id":"SG001","category":"Snacks","image_url":"test-shelf-simulated.jpg"}' \
  http://localhost:8002/predict
```

## 📝 Common Test Scenarios

### Scenario 1: Integration Test

Test full flow: mobile → API → CV → response

```bash
# 1. Upload image via mobile app
# 2. Get image URL from upload response
# 3. Call CV service
python3 test_with_image.py <uploaded-image-url>
```

### Scenario 2: Quality Gate

Test that poor quality images are rejected:

```bash
# Test various quality levels
python3 test_with_image.py test-dark.jpg       # Should fail
python3 test_with_image.py test-blurry.jpg     # Should fail
python3 test_with_image.py test-empty.jpg      # Should fail
python3 test_with_image.py test-good.jpg       # Should pass
```

### Scenario 3: Performance Test

Measure latency consistency:

```bash
# Run 10 times and check latency
for i in {1..10}; do
  python3 test_with_image.py test-shelf-simulated.jpg | grep "Total Latency"
done
```

## 🎨 Creating Custom Test Images

### Python Script

```python
import cv2
import numpy as np

# Create custom shelf layout
img = np.ones((480, 640, 3), dtype=np.uint8) * 200

# Add products
cv2.rectangle(img, (100, 100), (200, 200), (0, 0, 255), -1)
cv2.putText(img, "$1.50", (105, 195), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

cv2.imwrite("custom-shelf.jpg", img)
```

### Using Real Photos

1. Take photo with phone
2. Transfer to computer
3. Test:

```bash
python3 test_with_image.py /Users/you/Downloads/shelf-photo.jpg
```

## ✅ Quick Validation Checklist

- [ ] Server starts successfully
- [ ] Health endpoint returns `status: "healthy"`
- [ ] Simulated image generates detections
- [ ] Quality check passes for good images
- [ ] Quality check fails for bad images  
- [ ] Latency is under 1200ms (CPU) or 500ms (GPU)
- [ ] Bboxes are normalized [0-1]
- [ ] Detections have confidence scores
- [ ] Logs show per-scan metrics

## 🎉 You're Ready!

Once all tests pass, your CV service is production-ready and can be integrated with other services (svc-api, app-mobile, etc.).

For more details, see:
- [README.md](README.md) - Full documentation
- [SUMMARY.md](SUMMARY.md) - Implementation summary
- [config.yml](config.yml) - Configuration reference
