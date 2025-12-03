# CV Pipeline Architecture Comparison

## Old Architecture: Sequential YOLO → VLM → OCR

```
┌─────────────────────────────────────────────────────────────┐
│                      Shelf Image                             │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │   YOLO Detection       │  ← Always runs first
        │  (Find bounding boxes) │     ~200-300ms
        └────────────┬───────────┘
                     │
        ┌────────────┴──────────┐
        │ 12 bboxes detected    │
        └────────────┬──────────┘
                     │
                     ▼
        ┌────────────────────────────┐
        │   For EACH bbox:           │
        │   ├─ VLM API call          │  ← 12 API calls!
        │   ├─ If VLM fails:         │     ~100ms each
        │   │   └─ Run OCR           │     = 1200ms
        │   │       └─ Match text    │
        │   └─ Extract SKU           │
        └────────────┬───────────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │   12 products with     │
        │   SKU identifications  │
        └────────────────────────┘

Total Time: ~1500ms (YOLO + 12 VLM calls + OCR)
Cost: 12 VLM API calls per image
Problem: Redundant work, expensive, slow
```

---

## New Architecture: Smart Hybrid (VLM-first with fallback)

### Path A: VLM Success (70-80% of images)

```
┌─────────────────────────────────────────────────────────────┐
│                      Shelf Image                             │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
        ┌──────────────────────────────┐
        │   VLM Full Shelf Analysis    │  ← Single API call
        │   (Detect + Identify All)    │     ~600-800ms
        │                              │
        │   Returns:                   │
        │   - All product bboxes       │
        │   - SKU identifications      │
        │   - Confidence scores        │
        └────────────┬─────────────────┘
                     │
        ┌────────────┴──────────────────┐
        │ Confidence Check:              │
        │ ✅ Avg confidence: 0.82 > 0.65 │
        │ ✅ Detections: 12 > 2          │
        └────────────┬──────────────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │   12 products ready    │  ← Done!
        │   detection_method=vlm │
        └────────────┬───────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │   Run OCR for prices   │  ← Separate task
        │   (Price tags only)    │     ~200ms
        └────────────────────────┘

Total Time: ~800ms (VLM + OCR)
Cost: 1 VLM API call per image
Improvement: 47% faster, 92% cheaper
```

### Path B: VLM Fallback (20-30% of images - poor quality)

```
┌─────────────────────────────────────────────────────────────┐
│                      Shelf Image                             │
│                  (blurry, dark, etc.)                       │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
        ┌──────────────────────────────┐
        │   VLM Full Shelf Analysis    │  ← Attempts first
        │                              │     ~600ms
        │   Returns:                   │
        │   - 1 product found          │
        │   - Low confidence: 0.52     │
        └────────────┬─────────────────┘
                     │
        ┌────────────┴──────────────────┐
        │ Confidence Check:              │
        │ ❌ Avg confidence: 0.52 < 0.65 │
        │ ❌ Detections: 1 < 2           │
        │                                │
        │ → Fallback to YOLO             │
        └────────────┬──────────────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │   YOLO Detection       │  ← Fallback path
        │  (Find bounding boxes) │     ~300ms
        └────────────┬───────────┘
                     │
                     ▼
        ┌────────────────────────────┐
        │   For EACH bbox:           │
        │   └─ Run OCR + Match text  │  ← Local processing
        └────────────┬───────────────┘     ~300ms
                     │
                     ▼
        ┌────────────────────────┐
        │   12 products ready    │
        │   detection_method=yolo│
        └────────────────────────┘

Total Time: ~1200ms (VLM attempt + YOLO + OCR)
Cost: 1 VLM API call (failed) + local processing
Note: Same as old architecture, but tried VLM first
```

---

## Decision Logic

```
                    ┌─────────────┐
                    │ New Image   │
                    └──────┬──────┘
                           │
                           ▼
              ┌────────────────────────┐
              │ VLM Available?         │
              └────┬───────────────┬───┘
                   │               │
              YES  │               │ NO
                   ▼               ▼
        ┌──────────────────┐  ┌──────────────┐
        │ Try VLM First    │  │ Use YOLO     │
        └────┬─────────────┘  └──────────────┘
             │
             ▼
        ┌──────────────────────────┐
        │ VLM Results Good?        │
        │ - Avg conf > 0.65?       │
        │ - Min 2 detections?      │
        └────┬───────────────┬─────┘
             │               │
        YES  │               │ NO
             ▼               ▼
    ┌────────────┐    ┌──────────────┐
    │ Use VLM    │    │ Fallback     │
    │ Results    │    │ to YOLO      │
    └────────────┘    └──────────────┘
```

---

## Key Improvements

### 1. Speed
- **Good images:** 47% faster (800ms vs 1500ms)
- **Bad images:** Same speed (1200ms), but tried modern approach first

### 2. Cost
- **Old:** 12 VLM API calls × $0.01 = $0.12 per image
- **New (VLM path):** 1 VLM API call × $0.01 = $0.01 per image
- **Savings:** 92% cost reduction on VLM-path images

### 3. Accuracy
- **VLM advantages:**
  - Better brand recognition
  - Understands packaging context
  - Handles partial occlusions
  - Recognizes products at angles

- **YOLO advantages:**
  - Fast generic detection
  - Works offline
  - Consistent on clear images
  - No API costs

### 4. Reliability
- Graceful degradation: VLM → YOLO → OCR
- No single point of failure
- Works even without API key (YOLO fallback)

---

## Configuration

Tune the decision thresholds in [config.yml](config.yml):

```yaml
vlm:
  # Higher = more selective (more YOLO fallbacks)
  min_avg_confidence: 0.65

  # Lower = more permissive (more VLM usage)
  min_detections: 2
```

### Tuning Guide

**Your images are mostly high quality?**
- Lower `min_avg_confidence` to 0.55
- Save more on API costs

**Your images vary in quality?**
- Keep defaults (0.65, 2)
- Balanced approach

**Your images are mostly poor quality?**
- Raise `min_avg_confidence` to 0.75
- Reduce wasted VLM calls

---

## Monitoring

Check `metrics.detection_method` in API responses:

```json
{
  "metrics": {
    "detection_method": "vlm",  // or "yolo"
    "latency_ms": 823,
    "confidence_avg": 0.84
  }
}
```

**Healthy metrics:**
- 70-80% VLM usage
- 20-30% YOLO fallback
- Average latency < 1000ms

**If you see too much YOLO:**
- Image quality issues
- Lighting problems
- VLM thresholds too strict
- Consider lowering `min_avg_confidence`
