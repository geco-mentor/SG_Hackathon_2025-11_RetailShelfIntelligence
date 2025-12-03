# CV Inference Service (svc-cv)

Production-ready computer vision microservice for retail shelf detection using YOLOv8.

## Features

✅ **YOLOv8 Detection** - Fast and accurate object detection
✅ **Config-Driven** - All parameters loaded from `config.yml`
✅ **Quality Checks** - Brightness, blur, and coverage validation
✅ **Optional OCR** - Price tag detection with EasyOCR
✅ **Normalized Coordinates** - All bboxes in [0-1] range
✅ **Production-Ready** - Error handling, logging, metrics
✅ **Fast** - <500ms on GPU, <1200ms on CPU

## Quick Start

### 1. Setup Environment

```bash
cd svc-cv
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Start Service

```bash
python3 main.py
```

Server runs on http://localhost:8002

### 3. Test

```bash
./test_predict.sh
```

## API Endpoints

### POST /predict

Run inference on shelf image.

**Request**:
```json
{
  "scan_id": "SCN123",
  "store_id": "SG001",
  "category": "Snacks",
  "image_url": "path/to/image.jpg"
}
```

**Response**:
```json
{
  "scan_id": "SCN123",
  "quality": {
    "ok": true,
    "issues": [],
    "metrics": {
      "brightness": 0.65,
      "blur_score": 45.2,
      "coverage": 0.35
    }
  },
  "detections": [
    {
      "sku": "SKU_SN_001",
      "conf": 0.91,
      "bbox": [0.12, 0.18, 0.10, 0.16],
      "class_id": 0,
      "class_name": "person"
    }
  ],
  "price_tags": [],
  "latency_ms": 245.3,
  "metrics": {
    "latency_ms": 245.3,
    "num_detections": 5,
    "confidence_avg": 0.85,
    "confidence_min": 0.72,
    "confidence_max": 0.94
  }
}
```

### GET /health

Health check endpoint.

**Response**:
```json
{
  "status": "healthy",
  "service": "svc-cv",
  "model_loaded": true,
  "device": "cpu"
}
```

## Configuration

Edit `config.yml` to customize:

```yaml
cv:
  model_uri: models/yolov8n.pt  # Path to YOLO model
  imgsz: 640                     # Input image size
  conf_min: 0.70                 # Min confidence threshold
  iou_nms: 0.50                  # NMS IoU threshold
  device: cpu                    # 'cpu' or 'cuda'
  
  class_to_sku:                  # Map YOLO classes to SKUs
    0: "SKU_SN_001"
    1: "SKU_SN_002"

quality:
  min_brightness: 0.25           # 0-1 scale
  max_blur: 2.0                  # Laplacian variance
  min_coverage: 0.10             # Min detection coverage
  max_brightness: 0.90

ocr:
  enabled: false                 # Enable EasyOCR
  languages: ['en']
  gpu: false
  confidence_min: 0.5
```

## Quality Checks

The service performs automatic quality checks:

- **Low Brightness**: Image too dark (<0.25)
- **High Brightness**: Image too bright (>0.90)
- **Blurry**: Laplacian variance <2.0
- **Low Coverage**: Detections cover <10% of image

When `quality.ok = false`, issues array contains guidance:
```json
{
  "quality": {
    "ok": false,
    "issues": ["low_brightness", "blurry"],
    "metrics": {
      "brightness": 0.18,
      "blur_score": 1.2,
      "coverage": 0.05
    }
  }
}
```

## Using Custom Models

### Train Your Own YOLO Model

```bash
# Train on your dataset
from ultralytics import YOLO

model = YOLO('yolov8n.pt')
model.train(data='shelf_dataset.yaml', epochs=100)

# Export
model.export(format='pt')
```

Update `config.yml`:
```yaml
cv:
  model_uri: models/snacks/v1/best.pt
```

### Class to SKU Mapping

Map YOLO class indices to your SKU IDs:

```yaml
cv:
  class_to_sku:
    0: "SKU_SN_001"  # Alpha Chips
    1: "SKU_SN_002"  # Beta Chips
    2: "SKU_DA_001"  # Fresh Milk
```

## Performance

### CPU (Apple Silicon M1)
- YOLOv8n: ~400-800ms per image
- YOLOv8s: ~800-1200ms per image

### GPU (NVIDIA RTX 3080)
- YOLOv8n: ~50-150ms per image
- YOLOv8s: ~150-300ms per image

### Optimization Tips

1. **Use Smaller Models**: YOLOv8n is faster than YOLOv8s/m/l
2. **Reduce Image Size**: Set `imgsz: 480` or `imgsz: 512`
3. **Batch Processing**: Process multiple images together
4. **GPU**: Use CUDA for 10x speedup

## Error Handling

The service handles errors gracefully:

- **Image Not Found**: Returns 400 with error message
- **Corrupted Image**: Returns 400 with error message
- **Model Error**: Returns 500 with error message
- **Timeout**: Configure request timeout in client

All errors are logged with details.

## Logging

Logs include:
- Request processing (scan_id, store_id, category)
- Detection counts and latencies
- Quality check results
- Per-scan metrics (if enabled)

Example log:
```
2025-11-12 10:30:45 - INFO - Processing scan SCN123 for SG001/Snacks
2025-11-12 10:30:45 - INFO - Inference completed: 5 detections in 245.3ms
2025-11-12 10:30:45 - INFO - METRICS | scan_id=SCN123 | detections=5 | latency_ms=245.3 | conf_avg=0.850
2025-11-12 10:30:45 - INFO - ✅ Scan SCN123: 5 detections, quality=OK, 245.3ms
```

## Docker Deployment

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8002
CMD ["python3", "main.py"]
```

Build and run:
```bash
docker build -t svc-cv .
docker run -p 8002:8002 svc-cv
```

## Integration Example

```python
import requests

response = requests.post(
    "http://localhost:8002/predict",
    json={
        "scan_id": "SCN123",
        "store_id": "SG001",
        "category": "Snacks",
        "image_url": "path/to/shelf.jpg"
    }
)

result = response.json()

if result['quality']['ok']:
    print(f"✅ Quality passed: {len(result['detections'])} detections")
    for det in result['detections']:
        print(f"  {det['sku']}: {det['conf']:.2f}")
else:
    print(f"⚠️ Quality issues: {result['quality']['issues']}")
```

## Troubleshooting

### Model Not Loading
- Check `model_uri` path in `config.yml`
- Ensure YOLO model file exists
- Check logs for error details

### Slow Inference
- Use smaller model (yolov8n vs yolov8x)
- Reduce `imgsz` in config
- Enable GPU if available

### Quality Always Failing
- Adjust thresholds in `config.yml`
- Check `quality.metrics` in response
- Test with known good images

## License

MIT
