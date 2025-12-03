# Performance Optimizations for VLM-First Architecture

## Issue: Timeout on Image Upload (60 seconds)

### Root Cause
The Smart Hybrid pipeline was taking ~23 seconds:
- VLM API call: ~11 seconds
- OCR processing (EasyOCR on CPU): ~12 seconds

This exceeded typical HTTP client timeouts (60s) when combined with network latency.

## Optimizations Applied

### 1. Conditional OCR Execution

**Before:**
```python
# OCR always runs for price tags
if self.ocr_reader is not None:
    price_tags = self._run_ocr(image, detections)
```

**After:**
```python
# OCR only runs when needed
if detection_method == 'yolo':
    # Run OCR for YOLO path (needs text matching)
    price_tags = self._run_ocr(image, detections)
elif detection_method == 'vlm':
    # Skip OCR - VLM already identified products
    logger.info("Skipping OCR (VLM path - prices not critical)")
```

**Impact:**
- VLM path: ~11s (VLM only) vs ~23s (VLM + OCR)
- **52% faster** for successful VLM detections
- Price tags are not critical for product identification

### 2. Increased Server Timeout

**[main.py](main.py:299)**
```python
# Increase timeout for VLM processing
uvicorn.run(app, host=host, port=port, timeout_keep_alive=120)
```

This prevents the server from closing connections during long VLM calls.

### 3. Configuration Flag

**[config.yml](config.yml:37)**
```yaml
ocr:
  enabled: true
  enable_price_detection: false  # Disable for faster responses
```

You can re-enable price detection if needed by setting to `true`.

## Performance Comparison

| Scenario | Before | After | Improvement |
|----------|---------|-------|-------------|
| VLM success | ~23s | ~11s | 52% faster |
| YOLO fallback | ~15s | ~15s | No change |
| API timeout risk | High | Low | Much safer |

## Expected Latency Breakdown

### VLM Path (Optimized)
```
Quality check:        ~50ms
VLM API call:         ~10s (network + GPT-4o processing)
Response formatting:  ~50ms
─────────────────────────
Total:                ~11s ✅
```

### YOLO Fallback Path
```
Quality check:        ~50ms
VLM attempt:          ~10s (fails)
YOLO detection:       ~300ms
OCR per product:      ~100ms × N products
Response formatting:  ~50ms
─────────────────────────
Total:                ~15-20s (depends on product count)
```

## Monitoring Logs

### Where Are the Logs?

When the service is running in the background, logs go to:
```bash
/tmp/svc-cv-new.log
```

### How to Monitor in Real-Time

**Option 1: Tail the log file**
```bash
tail -f /tmp/svc-cv-new.log
```

**Option 2: Grep for specific events**
```bash
# Watch for VLM decisions
tail -f /tmp/svc-cv-new.log | grep "VLM\|detection_method"

# Watch for errors
tail -f /tmp/svc-cv-new.log | grep "ERROR\|WARN"

# Watch for scan processing
tail -f /tmp/svc-cv-new.log | grep "Processing scan"
```

**Option 3: Check last N lines**
```bash
tail -50 /tmp/svc-cv-new.log
```

### What to Look For

#### Successful VLM Detection
```
INFO - Attempting VLM-first detection...
INFO - HTTP Request: POST https://api.openai.com/v1/chat/completions "HTTP/1.1 200 OK"
INFO - VLM detected 4 products (avg confidence: 0.88)
INFO - ✅ VLM succeeded: 4 products, avg conf: 0.88
INFO - Skipping OCR (VLM path - prices not critical)
INFO - Inference completed via vlm: 4 detections in 11234.5ms
```

#### YOLO Fallback
```
INFO - Attempting VLM-first detection...
WARNING - VLM results below threshold (conf: 0.52 < 0.65, count: 1 < 2)
INFO - Running YOLO + OCR fallback...
INFO - ✅ YOLO detected 12 products
INFO - Inference completed via yolo: 12 detections in 15678.2ms
```

#### Errors
```
ERROR - VLM full shelf inference failed: Connection timeout
INFO - Running YOLO + OCR fallback...
```

## Troubleshooting

### Still Getting Timeouts?

1. **Check client-side timeout settings:**
   - Browser fetch: default 60s
   - Axios: configurable via `timeout` option
   - Increase client timeout to 30s or more

2. **Monitor actual latency:**
   ```bash
   tail -f /tmp/svc-cv-new.log | grep "Inference completed"
   ```

3. **Disable OCR completely for testing:**
   ```yaml
   # config.yml
   ocr:
     enabled: false  # Disable entirely
   ```

### VLM Not Being Used?

Check logs for:
```bash
tail -f /tmp/svc-cv-new.log | grep "VLM\|OPENAI"
```

If you see:
```
ERROR - Failed to load VLM: OPENAI_API_KEY not found
```

Make sure `.env` file exists and is loaded:
```bash
# Check .env exists
ls -la svc-cv/.env

# Verify API key is set
grep OPENAI_API_KEY svc-cv/.env
```

### Logs Not Appearing?

The service might be running from a different process:
```bash
# Find all CV service processes
ps aux | grep "python.*main.py" | grep svc-cv

# Check which one is bound to port 8002
lsof -ti:8002

# Kill old process and restart
kill -9 $(lsof -ti:8002)
cd svc-cv && nohup python3 main.py > /tmp/svc-cv-new.log 2>&1 &
```

## Production Recommendations

### 1. Use Async Client Calls
On the frontend, use longer timeouts:
```javascript
const response = await fetch('/api/cv/predict', {
  method: 'POST',
  body: formData,
  timeout: 30000  // 30 second timeout
});
```

### 2. Add Progress Indicators
Show users that processing is happening:
```javascript
// Start progress indicator
showLoadingSpinner("Analyzing shelf...");

// Make API call
const result = await scanShelf(image);

// Hide progress
hideLoadingSpinner();
```

### 3. Consider Async Processing
For very large images or slow VLM responses:
- Return scan_id immediately
- Process in background
- Poll for results or use WebSocket

### 4. Enable GPU (Production)
If deploying to a GPU instance:
```yaml
# config.yml
cv:
  yolo:
    device: cuda  # Use GPU

ocr:
  gpu: true  # Use GPU for OCR
```

Expected latency with GPU:
- YOLO: ~50ms (vs 300ms CPU)
- OCR: ~30ms per product (vs 100ms CPU)
- Total VLM path: ~11s (unchanged, VLM is API call)
- Total YOLO path: ~3-5s (vs 15-20s CPU)

## Summary

The optimizations reduce VLM-path latency by **52%** (23s → 11s) by:
1. Skipping unnecessary OCR when VLM succeeds
2. Increasing server timeout
3. Making OCR configurable

Monitor logs at `/tmp/svc-cv-new.log` to see the pipeline in action.
