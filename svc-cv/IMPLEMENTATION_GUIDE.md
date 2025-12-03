# VLM + OCR Implementation Guide

## Current Status

✅ Configured [config.yml](config.yml) with VLM settings
✅ Installed `openai` package
✅ Created [vlm_inference.py](vlm_inference.py) - GPT-4 Vision integration
✅ Created [product_matcher.py](product_matcher.py) - OCR-based matching

## Remaining Tasks

### 1. Modify inference.py

The [inference.py](inference.py) file needs to be updated to use the new detection pipeline:

**Current Flow:**
1. YOLO detects boxes
2. Maps YOLO class ID → hardcoded SKU

**New Flow:**
1. YOLO detects boxes (bounding boxes only)
2. For each box:
   - **Primary**: Use VLM to identify product (crop region, send to GPT-4 Vision)
   - **Fallback**: Use OCR + ProductMatcher if VLM fails
3. Return detections with actual SKUs

**Key Changes Needed:**

```python
# In InferenceEngine.__init__:
- Remove self.class_to_sku (hardcoded mapping)
+ Add self.vlm_engine = VLMInference(config['vlm']) if detection_method == 'vlm'
+ Add self.product_matcher = ProductMatcher(product_catalog)
+ Fetch product_catalog from svc-meta on startup

# In InferenceEngine.predict:
- Don't use class_to_sku mapping
+ For each YOLO detection bbox:
+   1. Try VLM: sku = vlm_engine.identify_products_in_region(image, bbox, catalog)
+   2. If VLM fails, try OCR:
+        - ocr_text = ocr_reader.readtext(cropped_region)
+        - sku = product_matcher.match_text(ocr_text)
+   3. If both fail, use "UNKNOWN" as SKU
```

### 2. Fetch Product Catalog from svc-meta

Add a helper function in [inference.py](inference.py):

```python
def fetch_product_catalog() -> List[Dict]:
    """Fetch product catalog from svc-meta service"""
    import requests
    try:
        response = requests.get('http://localhost:8001/meta/products', timeout=5)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        logger.error(f"Failed to fetch product catalog: {e}")
        return []
```

Call this in `InferenceEngine.__init__` and pass to ProductMatcher.

### 3. Set Environment Variable

Before starting svc-cv, export the API key:

```bash
export OPENAI_API_KEY="your-openai-api-key-here"
```

### 4. Restart svc-cv

```bash
# Stop existing service
lsof -ti:8002 | xargs kill -9

# Start with API key
cd /Users/abinayavelusamy/Documents/AI\ Hackathon/RetailShelf/svc-cv
source venv/bin/activate
export OPENAI_API_KEY="your-key-here"
python3 main.py
```

## Architecture

```
┌─────────────┐
│ Shelf Image │
└──────┬──────┘
       │
       ▼
┌──────────────────┐
│ YOLO Detection   │  ← Bounding boxes only (no SKU classification)
│ (Generic boxes)  │
└─────────┬────────┘
          │
          ▼
    For each box:
          │
          ├─────────────────────────┐
          │                         │
          ▼                         ▼
┌──────────────────┐      ┌─────────────────┐
│ GPT-4 Vision     │      │ OCR + Matcher   │
│ (Primary)        │ FAIL │ (Fallback)      │
│ Crop → Identify  │─────→│ Read → Match    │
└─────────┬────────┘      └────────┬────────┘
          │                        │
          └────────┬───────────────┘
                   │
                   ▼
           ┌──────────────┐
           │ SKU Detected │
           └──────────────┘
```

## Benefits

- **Accurate**: GPT-4 Vision can actually read and understand product packaging
- **Robust**: OCR fallback ensures system works even if VLM fails
- **No Training**: No need to retrain YOLO model
- **Flexible**: Easy to add new products to catalog

## Cost Considerations

GPT-4 Vision API costs ~$0.01 per image region. For a shelf with 20 products:
- Cost per scan: ~$0.20
- 100 scans: ~$20

Use OCR fallback when cost is a concern.
