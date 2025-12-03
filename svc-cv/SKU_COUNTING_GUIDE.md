# SKU Counting & Detection Investigation Guide

## Overview

This guide explains how product counting works in the CV service and how to troubleshoot cases where products (like Wix with 4 units) aren't being fully detected.

## Changes Made

### 1. Added SKU Count Aggregation

**Files Modified:**
- `models.py`: Added `sku_counts` field to `PredictResponse`
- `main.py`: Added SKU counting logic and enhanced logging
- `test_with_image.py`: Added SKU count display in test output

**What it does:**
- Aggregates all detections by SKU ID
- Returns `sku_counts` dictionary: `{"SKU_ID": count}`
- Only counts identified products (excludes "UNKNOWN")

**Example Response:**
```json
{
  "scan_id": "SCAN_123",
  "detections": [
    {"sku": "12620098", "bbox": [0.1, 0.2, 0.15, 0.3], ...},
    {"sku": "12620098", "bbox": [0.3, 0.2, 0.15, 0.3], ...},
    {"sku": "13220512", "bbox": [0.5, 0.2, 0.15, 0.3], ...}
  ],
  "sku_counts": {
    "12620098": 2,
    "13220512": 1
  }
}
```

## How Detection Works

### Detection Modes

The system has two detection modes (configured in `config.yml`):

#### 1. VLM Mode (Current: `detection_method: vlm`)
- VLM (GPT-4 Vision) analyzes the **full shelf image** at once
- VLM is instructed to detect **each product instance separately**
- See prompt in `vlm_inference.py:88-89`: "If multiple identical boxes appear, list each as a separate entry with different bounding boxes"
- Returns complete products with bboxes + SKU identification

**Advantages:**
- Single API call for entire shelf
- Better at identifying products from packaging/text
- Handles overlapping products well

**Limitations:**
- May miss products if VLM doesn't detect them visually
- Response token limits (8192 tokens max)
- Can be slower for many products

#### 2. YOLO+VLM Mode (`detection_method: yolo+vlm`)
- YOLO detects **all bounding boxes** first (fast, good recall)
- VLM identifies products within **each detected bbox**
- Two-stage pipeline: bbox detection → product identification

**Advantages:**
- YOLO is very good at finding all product boxes
- More reliable bbox detection

**Limitations:**
- Multiple VLM API calls (one per product)
- Limited by `max_identifications_per_image` (default: 25)
- Edge filtering may remove some boxes

## Why Wix Products Might Not Show All 4 Units

### Possible Causes:

#### 1. **VLM Visual Detection Limits** (VLM Mode)
- VLM might not visually detect all 4 instances in the image
- Products may be:
  - Partially occluded by other items
  - In shadows or poor lighting
  - Too similar in appearance (hard to distinguish boundaries)
  - Outside VLM's visual attention area

**Fix:** Check the VLM response in logs for what it actually detected

#### 2. **YOLO Bbox Detection Misses** (YOLO+VLM Mode)
- YOLO confidence threshold: `conf_min: 0.40` (in config.yml)
- Products with low confidence scores get filtered out
- Overlapping or tightly packed products may merge into single bbox

**Fix:** Lower `conf_min` to 0.25 or check YOLO raw output

#### 3. **Edge Filtering** (Currently Disabled)
- Products at image edges are filtered out
- Currently disabled: `edge_filter.enabled: false`
- If enabled, products within 2% of edge are excluded

**Fix:** Already disabled, not the issue

#### 4. **VLM Call Limits** (YOLO+VLM Mode Only)
- Max identifications per image: 25 products
- If YOLO detects 30 boxes, only top 25 by confidence are identified
- Remaining 5 boxes are skipped

**Fix:** Increase `max_identifications_per_image` in config.yml

#### 5. **VLM Token Response Limits** (VLM Mode)
- GPT-4o has max_tokens limit (currently: 8192)
- For many products, response may be truncated
- Last few products might not be included in JSON response

**Fix:** Check logs for truncated JSON responses

## Debugging Steps

### 1. Check Current Configuration

```bash
cat svc-cv/config.yml | grep -A 10 "detection_method"
```

Current settings:
- `detection_method: vlm` (VLM analyzes full shelf)
- `max_identifications_per_image: 25`
- `edge_filter.enabled: false`
- `conf_min: 0.40`

### 2. Run Test with Logging

```bash
cd svc-cv
python3 test_with_image.py /path/to/shelf_image.jpg
```

Look for:
- SKU counts in output: `📦 SKU Counts`
- How many Wix products detected: `12620098: X units`

### 3. Check Service Logs

```bash
# In svc-cv service logs, look for:
grep "VLM detected" api.log
grep "SKU_ID=count" api.log
grep "Wix" api.log
```

Look for:
- `📋 VLM Raw Response:` - shows exactly what VLM returned
- SKU count summary in scan completion log

### 4. Inspect VLM Response

Enable DEBUG logging in `config.yml`:
```yaml
logging:
  level: DEBUG
```

Restart service and check logs for:
- `📋 VLM Raw Response:` - full JSON array from VLM
- Count how many Wix entries are in the array

### 5. Test Different Detection Modes

Try switching to YOLO+VLM mode in `config.yml`:
```yaml
cv:
  detection_method: yolo+vlm
```

This might detect more products if YOLO finds boxes that VLM missed.

### 6. Analyze Bounding Boxes Visually

Create a debug script to draw bboxes on the image:

```python
import cv2
import json

# Load image and detection results
image = cv2.imread("shelf_image.jpg")
detections = json.load(open("detections.json"))

# Draw each detection
for det in detections:
    bbox = det['bbox']  # [x, y, w, h] normalized
    h, w = image.shape[:2]
    x1 = int(bbox[0] * w)
    y1 = int(bbox[1] * h)
    x2 = int((bbox[0] + bbox[2]) * w)
    y2 = int((bbox[1] + bbox[3]) * h)

    # Draw rectangle
    color = (0, 255, 0) if det['sku'] == '12620098' else (255, 0, 0)
    cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)

    # Label
    label = f"{det['sku']} ({det['conf']:.2f})"
    cv2.putText(image, label, (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

cv2.imwrite("debug_output.jpg", image)
```

### 7. Adjust VLM Prompt (Advanced)

If VLM consistently misses products, you can enhance the prompt in `vlm_inference.py:78-147`:

- Line 88-89: Already instructs to count duplicates
- Line 143: Reminds to scan ALL rows
- Line 144: Explicitly mentions counting duplicates

Try adding product-specific hints:
```python
# In the prompt, after line 108 (VARIANT IDENTIFICATION):
- "Wix": Original (12620098) - brown/tan box with "Wix" branding
```

## Testing SKU Counting

### Manual Test
```bash
cd svc-cv
python3 test_with_image.py ../test_images/shelf_with_wix.jpg
```

Expected output:
```
📦 SKU Counts (X unique products):
  - 12620098: 4 units  # Wix should show 4 if all detected
  - 13220512: 2 units
  - ...
```

### API Test
```bash
curl -X POST http://localhost:8002/predict \
  -H "Content-Type: application/json" \
  -d '{
    "scan_id": "TEST_001",
    "store_id": "SG001",
    "category": "Cereals",
    "image_url": "/path/to/image.jpg"
  }' | jq '.sku_counts'
```

Expected response:
```json
{
  "12620098": 4,
  "13220512": 2
}
```

## Configuration Tuning for Better Detection

### Option 1: Lower YOLO Confidence (YOLO+VLM Mode)
```yaml
cv:
  detection_method: yolo+vlm
  yolo:
    conf_min: 0.25  # Lower from 0.40 to detect more products
```

### Option 2: Increase VLM Call Limit (YOLO+VLM Mode)
```yaml
cv:
  vlm:
    max_identifications_per_image: 50  # Increase from 25
```

### Option 3: Increase VLM Token Limit (VLM Mode)
```yaml
cv:
  vlm:
    max_tokens: 16384  # Increase from 8192 (if model supports)
```

### Option 4: Disable Bbox Refinement for Speed
```yaml
cv:
  vlm:
    enable_bbox_refinement: false  # Skip second-pass refinement
```

## Next Steps

1. **Run test** with current config and check SKU counts
2. **Check logs** to see VLM's raw response
3. **Try YOLO+VLM mode** if VLM mode misses products
4. **Adjust thresholds** based on results
5. **Visualize bboxes** to understand detection gaps

## Files Modified

- `svc-cv/models.py`: Added `SKUCount` model and `sku_counts` field
- `svc-cv/main.py`: SKU counting logic + enhanced logging
- `svc-cv/test_with_image.py`: Display SKU counts in test output
- `svc-cv/SKU_COUNTING_GUIDE.md`: This guide

## Related Files

- `svc-cv/inference.py`: Main detection pipeline
- `svc-cv/vlm_inference.py`: VLM prompts and detection logic
- `svc-cv/config.yml`: Detection configuration
