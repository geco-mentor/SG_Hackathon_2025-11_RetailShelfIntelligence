# Phase 2 Implementation Plan: Accuracy Improvements & Inventory Integration

## Overview
Phase 2 builds on the foundation from Phase 1, focusing on improving accuracy through ML-based depth estimation, advanced calibration techniques, and real-time inventory integration.

**Timeline:** 3-4 weeks
**Status:** Ready to Begin

---

## Phase 2 Goals

### Primary Objectives
1. **Monocular Depth Estimation** - ML model for accurate 3D scene understanding
2. **Advanced Calibration** - Multi-product calibration for better accuracy
3. **Inventory System Integration** - Connect to warehouse stock levels
4. **Dimension Refinement** - Measure actual products and update database
5. **Performance Optimization** - Caching and async processing

### Success Metrics
- Depth estimation accuracy > 85%
- Calibration error < 2cm
- Restock recommendations match manual counts 90%+
- End-to-end scan processing < 5 seconds
- Inventory sync latency < 1 second

---

## Component Breakdown

## 1. Monocular Depth Estimation (Week 1-2)

### Goal
Use ML models to estimate 3D depth from 2D shelf images for accurate product counting and dimension measurement.

### Implementation Tasks

#### Task 1.1: Research & Select Depth Model
**Options to evaluate:**
1. **Depth Anything V2** (Recommended)
   - State-of-the-art monocular depth estimation
   - Fast inference (30-50ms on GPU)
   - Works well on indoor retail scenes
   - Pre-trained weights available

2. **MiDaS v3.1**
   - Robust depth estimation
   - Good for retail environments
   - Slightly slower than Depth Anything

3. **ZoeDepth**
   - Zero-shot depth estimation
   - Metric depth output (actual distances in meters)

**Decision Criteria:**
- Inference speed (target: <100ms)
- Accuracy on shelf scenes
- Memory footprint
- Ease of integration

**Deliverable:** Model selection document with benchmarks

---

#### Task 1.2: Integrate Depth Model into CV Service
**File:** `/svc-cv/depth_estimator.py`

```python
"""
Monocular Depth Estimation for Shelf Analysis
Uses Depth Anything V2 for 3D scene understanding
"""
import torch
import numpy as np
import cv2
from typing import Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class DepthEstimator:
    """Monocular depth estimation for shelf scenes"""

    def __init__(self, model_name: str = 'depth_anything_v2_vits'):
        """
        Initialize depth estimator

        Args:
            model_name: Model variant (vits, vitb, vitl)
        """
        self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
        self.model = self._load_model(model_name)
        logger.info(f"DepthEstimator initialized on {self.device}")

    def _load_model(self, model_name: str):
        """Load pre-trained depth model"""
        # TODO: Download and load Depth Anything V2
        # from depth_anything_v2.dpt import DepthAnythingV2
        # model = DepthAnythingV2(...)
        # model.load_state_dict(torch.load(...))
        # model.eval()
        # return model.to(self.device)
        pass

    def estimate_depth(
        self,
        image: np.ndarray
    ) -> Tuple[np.ndarray, float]:
        """
        Estimate depth map from RGB image

        Args:
            image: Input RGB image (H, W, 3)

        Returns:
            depth_map: Depth map (H, W) - normalized 0-1
            max_depth_m: Estimated max depth in meters
        """
        # Preprocess image
        input_tensor = self._preprocess(image)

        # Run inference
        with torch.no_grad():
            depth_map = self.model(input_tensor)

        # Post-process
        depth_map = depth_map.cpu().numpy().squeeze()

        # Estimate actual depth scale (shelf depth typically 30-40cm)
        max_depth_m = self._estimate_depth_scale(depth_map, image)

        return depth_map, max_depth_m

    def count_product_depth(
        self,
        depth_map: np.ndarray,
        bbox: list,
        product_depth_cm: float = 7.0
    ) -> int:
        """
        Count how many products are stacked in depth

        Args:
            depth_map: Depth map from estimate_depth
            bbox: Product bbox [x, y, w, h] normalized
            product_depth_cm: Expected product depth in cm

        Returns:
            Estimated number of products in depth (1-4)
        """
        h, w = depth_map.shape

        # Convert normalized bbox to pixels
        x1 = int(bbox[0] * w)
        y1 = int(bbox[1] * h)
        x2 = int((bbox[0] + bbox[2]) * w)
        y2 = int((bbox[1] + bbox[3]) * h)

        # Extract depth region
        depth_region = depth_map[y1:y2, x1:x2]

        if depth_region.size == 0:
            return 1

        # Analyze depth variation
        depth_range = depth_region.max() - depth_region.min()

        # Convert depth range to estimate count
        # Typical shelf depth is 30-40cm, product depth is 7cm
        estimated_depth_cm = depth_range * 35.0  # Assume 35cm shelf depth
        count = max(1, int(estimated_depth_cm / product_depth_cm))

        return min(count, 4)  # Cap at 4 rows deep
```

**Dependencies to add:**
```bash
pip install depth-anything-v2
pip install timm  # Required by depth models
```

**Deliverable:** Working depth estimation module with product depth counting

---

#### Task 1.3: Integrate Depth Counting with VLM
**Strategy:** Use both VLM visual clues AND depth map analysis for robust counting

```python
def enhanced_depth_count(
    vlm_depth: int,
    ml_depth: int,
    confidence_threshold: float = 0.7
) -> int:
    """
    Combine VLM and ML depth estimates

    Args:
        vlm_depth: VLM estimated depth count
        ml_depth: ML model estimated depth count
        confidence_threshold: How much to trust ML vs VLM

    Returns:
        Final depth count estimate
    """
    # If both agree, high confidence
    if vlm_depth == ml_depth:
        return vlm_depth

    # If ML sees more depth than VLM, trust ML (VLM is conservative)
    if ml_depth > vlm_depth:
        return ml_depth

    # If VLM sees more than ML, average them
    return int((vlm_depth + ml_depth) / 2)
```

**Deliverable:** Enhanced depth counting combining VLM + ML

---

## 2. Advanced Calibration System (Week 2)

### Goal
Improve calibration accuracy using multiple reference products and statistical validation.

### Implementation Tasks

#### Task 2.1: Multi-Product Calibration
**File:** `/svc-api/services/dimensions.py` (enhance existing)

```python
def calibrate_from_multiple_products(
    self,
    detections: List[Dict[str, Any]],
    image_width_px: int,
    image_height_px: int,
    min_products: int = 3
) -> ShelfCalibration:
    """
    Calibrate using multiple products for better accuracy

    Strategy:
    1. Calculate calibration from top 5 products
    2. Remove outliers (>20% deviation from median)
    3. Average remaining calibrations
    4. Calculate confidence score based on variance
    """
    calibrations = []

    # Try calibration with each suitable product
    for detection in detections:
        sku = detection.get('sku')
        if sku not in self.product_dims_cache:
            continue

        cal = self.calibrate_from_reference_product(
            detection, image_width_px, image_height_px
        )

        if cal:
            calibrations.append({
                'px_per_cm_x': cal.pixels_per_cm_x,
                'px_per_cm_y': cal.pixels_per_cm_y,
                'sku': sku
            })

    if len(calibrations) < min_products:
        logger.warning(f"Only {len(calibrations)} products for calibration")
        return self.calibrate_from_best_detection(detections, image_width_px, image_height_px)

    # Calculate median
    px_x_values = [c['px_per_cm_x'] for c in calibrations]
    px_y_values = [c['px_per_cm_y'] for c in calibrations]

    median_x = np.median(px_x_values)
    median_y = np.median(px_y_values)

    # Remove outliers (>20% from median)
    filtered_cals = [
        c for c in calibrations
        if abs(c['px_per_cm_x'] - median_x) / median_x < 0.2
        and abs(c['px_per_cm_y'] - median_y) / median_y < 0.2
    ]

    # Average remaining
    final_px_x = np.mean([c['px_per_cm_x'] for c in filtered_cals])
    final_px_y = np.mean([c['px_per_cm_y'] for c in filtered_cals])

    # Calculate confidence
    std_x = np.std([c['px_per_cm_x'] for c in filtered_cals])
    confidence = 1.0 - min(std_x / final_px_x, 0.5)  # 0.5-1.0

    logger.info(f"Multi-product calibration: {len(filtered_cals)} products, "
               f"confidence={confidence:.2f}")

    return ShelfCalibration(
        pixels_per_cm_x=final_px_x,
        pixels_per_cm_y=final_px_y,
        image_width_px=image_width_px,
        image_height_px=image_height_px,
        shelf_width_cm=image_width_px / final_px_x,
        shelf_height_cm=image_height_px / final_px_y,
        calibration_method='multi_product',
        reference_sku=f"{len(filtered_cals)}_products"
    )
```

**Deliverable:** Multi-product calibration with outlier rejection

---

#### Task 2.2: Calibration Validation & Refinement
**Add validation checks:**

```python
def validate_calibration(
    self,
    calibration: ShelfCalibration,
    detections: List[Dict]
) -> Tuple[bool, float]:
    """
    Validate calibration accuracy

    Returns:
        is_valid: Whether calibration passes validation
        error_cm: Average error in centimeters
    """
    errors = []

    for detection in detections:
        sku = detection.get('sku')
        if sku not in self.product_dims_cache:
            continue

        expected = self.product_dims_cache[sku]

        # Calculate measured dimensions
        bbox = detection['bbox']
        measured_width = (bbox[2] * calibration.image_width_px) / calibration.pixels_per_cm_x
        measured_height = (bbox[3] * calibration.image_height_px) / calibration.pixels_per_cm_y

        # Calculate errors
        width_error = abs(measured_width - expected.width_cm)
        height_error = abs(measured_height - expected.height_cm)

        errors.extend([width_error, height_error])

    avg_error = np.mean(errors) if errors else 0.0
    is_valid = avg_error < 2.0  # Less than 2cm error acceptable

    return is_valid, avg_error
```

**Deliverable:** Calibration validation with error metrics

---

## 3. Inventory System Integration (Week 2-3)

### Goal
Connect shelf analytics to warehouse inventory for accurate restock recommendations.

### Implementation Tasks

#### Task 3.1: Create Inventory Database Schema
**File:** `/svc-api/database/migrations/008_create_inventory_tables.sql`

```sql
-- Store inventory table
CREATE TABLE IF NOT EXISTS store_inventory (
    store_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    quantity_on_hand INT NOT NULL CHECK (quantity_on_hand >= 0),
    quantity_reserved INT DEFAULT 0 CHECK (quantity_reserved >= 0),
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (store_id, sku_id)
);

-- Warehouse inventory table
CREATE TABLE IF NOT EXISTS warehouse_inventory (
    warehouse_id TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    quantity_available INT NOT NULL CHECK (quantity_available >= 0),
    reorder_point INT DEFAULT 50,
    reorder_quantity INT DEFAULT 100,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (warehouse_id, sku_id)
);

-- Store-Warehouse mapping
CREATE TABLE IF NOT EXISTS store_warehouse_map (
    store_id TEXT NOT NULL,
    warehouse_id TEXT NOT NULL,
    priority INT DEFAULT 1,
    PRIMARY KEY (store_id, warehouse_id)
);

-- Indexes
CREATE INDEX idx_store_inventory_sku ON store_inventory(sku_id);
CREATE INDEX idx_warehouse_inventory_sku ON warehouse_inventory(sku_id);
```

**Deliverable:** Inventory database schema

---

#### Task 3.2: Inventory Service Module
**File:** `/svc-api/services/inventory.py`

```python
"""
Inventory Management Service
Tracks store and warehouse inventory levels
"""
import sqlite3
from typing import Dict, List, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class InventoryLevel:
    """Inventory level for a SKU"""
    sku_id: str
    store_id: str
    on_hand: int
    reserved: int
    available: int  # on_hand - reserved
    warehouse_available: int
    can_restock: bool


class InventoryService:
    """Manages inventory levels and availability"""

    def __init__(self, db_path: str = '/data/metadata.db'):
        self.db_path = db_path

    def get_inventory_level(
        self,
        store_id: str,
        sku_id: str
    ) -> Optional[InventoryLevel]:
        """Get current inventory level for a SKU at a store"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get store inventory
        cursor.execute("""
            SELECT quantity_on_hand, quantity_reserved
            FROM store_inventory
            WHERE store_id = ? AND sku_id = ?
        """, (store_id, sku_id))

        store_row = cursor.fetchone()
        if not store_row:
            conn.close()
            return None

        on_hand, reserved = store_row

        # Get warehouse inventory
        cursor.execute("""
            SELECT SUM(wi.quantity_available)
            FROM warehouse_inventory wi
            JOIN store_warehouse_map swm ON wi.warehouse_id = swm.warehouse_id
            WHERE swm.store_id = ? AND wi.sku_id = ?
        """, (store_id, sku_id))

        warehouse_row = cursor.fetchone()
        warehouse_available = warehouse_row[0] if warehouse_row and warehouse_row[0] else 0

        conn.close()

        available = on_hand - reserved
        can_restock = warehouse_available > 0

        return InventoryLevel(
            sku_id=sku_id,
            store_id=store_id,
            on_hand=on_hand,
            reserved=reserved,
            available=available,
            warehouse_available=warehouse_available,
            can_restock=can_restock
        )

    def check_restock_feasibility(
        self,
        store_id: str,
        restock_recommendations: List[Dict]
    ) -> List[Dict]:
        """
        Check which restock recommendations are feasible based on inventory

        Args:
            store_id: Store ID
            restock_recommendations: List from DimensionAnalyzer

        Returns:
            Enriched recommendations with inventory data
        """
        enriched = []

        for rec in restock_recommendations:
            inventory = self.get_inventory_level(store_id, rec['sku_id'])

            if not inventory:
                rec['feasible'] = False
                rec['reason'] = 'No inventory data'
                enriched.append(rec)
                continue

            # Check if we have enough in backroom
            needed = rec['total_capacity']

            rec['inventory'] = {
                'backroom_available': inventory.available,
                'warehouse_available': inventory.warehouse_available,
                'can_fulfill_from_backroom': inventory.available >= needed,
                'can_fulfill_from_warehouse': inventory.warehouse_available >= needed
            }

            rec['feasible'] = inventory.can_restock
            rec['recommended_action'] = self._get_recommended_action(inventory, needed)

            enriched.append(rec)

        return enriched

    def _get_recommended_action(
        self,
        inventory: InventoryLevel,
        needed: int
    ) -> str:
        """Determine recommended restocking action"""
        if inventory.available >= needed:
            return f"Restock {needed} units from backroom"
        elif inventory.warehouse_available >= needed:
            return f"Request {needed} units from warehouse"
        elif inventory.warehouse_available > 0:
            return f"Partial restock: {inventory.warehouse_available} units available"
        else:
            return "Out of stock - order from supplier"
```

**Deliverable:** Inventory service with feasibility checking

---

#### Task 3.3: Integrate Inventory into Restock Recommendations
**Enhance DimensionAnalyzer:**

```python
def analyze_shelf_capacity_with_inventory(
    self,
    gaps: List[Dict],
    missing_skus: Dict[str, str],
    calibration: ShelfCalibration,
    store_id: str,
    inventory_service: InventoryService,
    shelf_depth_cm: float = 30.0
) -> List[Dict]:
    """
    Generate restock recommendations with inventory feasibility
    """
    # Get basic recommendations
    recommendations = self.analyze_shelf_capacity(
        gaps, missing_skus, calibration, shelf_depth_cm
    )

    # Enrich with inventory data
    enriched = inventory_service.check_restock_feasibility(
        store_id, recommendations
    )

    # Sort by feasibility and priority
    enriched.sort(
        key=lambda r: (
            r['feasible'],  # Feasible first
            {'high': 3, 'medium': 2, 'low': 1}.get(r['confidence'], 0),
            r['total_capacity']
        ),
        reverse=True
    )

    return enriched
```

**Deliverable:** Inventory-aware restock recommendations

---

## 4. Dimension Refinement (Week 3)

### Goal
Measure actual product dimensions and update database with accurate values.

### Implementation Tasks

#### Task 4.1: Product Measurement Tool
**File:** `/svc-meta/migrations/measure_products_from_image.py`

```python
"""
Interactive tool to measure products from shelf images
Uses multiple detections to calculate average dimensions
"""
import cv2
import numpy as np
from services.dimensions import DimensionAnalyzer

def measure_product_from_images(
    sku_id: str,
    images_with_detections: List[Tuple[np.ndarray, List[Dict]]],
    known_reference_sku: str,
    known_reference_dimensions: Tuple[float, float, float]
) -> Tuple[float, float, float]:
    """
    Measure product dimensions from multiple images

    Args:
        sku_id: SKU to measure
        images_with_detections: List of (image, detections) tuples
        known_reference_sku: A product with known dimensions for calibration
        known_reference_dimensions: (width, height, depth) in cm

    Returns:
        Average measured dimensions (width, height, depth) in cm
    """
    analyzer = DimensionAnalyzer()
    measurements = []

    for image, detections in images_with_detections:
        # Find reference product for calibration
        ref_detection = next(
            (d for d in detections if d['sku'] == known_reference_sku),
            None
        )

        if not ref_detection:
            continue

        # Calibrate
        h, w = image.shape[:2]
        calibration = analyzer.calibrate_from_reference_product(
            ref_detection, w, h
        )

        # Find target product
        target_detection = next(
            (d for d in detections if d['sku'] == sku_id),
            None
        )

        if not target_detection:
            continue

        # Measure
        bbox = target_detection['bbox']
        width_cm = (bbox[2] * w) / calibration.pixels_per_cm_x
        height_cm = (bbox[3] * h) / calibration.pixels_per_cm_y
        depth_cm = 7.0  # Default, can't measure from 2D

        measurements.append((width_cm, height_cm, depth_cm))

    # Average measurements
    avg_width = np.mean([m[0] for m in measurements])
    avg_height = np.mean([m[1] for m in measurements])
    avg_depth = np.mean([m[2] for m in measurements])

    return avg_width, avg_height, avg_depth
```

**Deliverable:** Tool to measure and update product dimensions

---

#### Task 4.2: Update Product Dimensions
Create script to update dimensions with measured values:

```bash
python measure_and_update_dimensions.py \
  --sku 13220512 \
  --image-dir /data/scans/SG001 \
  --reference-sku 12620098 \
  --reference-dims "19.5,26.0,7.0"
```

**Deliverable:** Updated product dimensions in database

---

## 5. Performance Optimization (Week 3-4)

### Goal
Optimize processing speed and reduce latency for real-time operations.

### Implementation Tasks

#### Task 5.1: Caching System
**File:** `/svc-api/services/cache.py`

```python
"""
Redis-based caching for dimension analysis
"""
import redis
import json
import pickle
from typing import Any, Optional

class DimensionCache:
    """Cache for calibration and dimension results"""

    def __init__(self, redis_host='localhost', redis_port=6379):
        self.redis = redis.Redis(host=redis_host, port=redis_port, decode_responses=False)
        self.ttl = 3600  # 1 hour

    def get_calibration(self, scan_id: str) -> Optional[Any]:
        """Get cached calibration for a scan"""
        key = f"calibration:{scan_id}"
        data = self.redis.get(key)
        return pickle.loads(data) if data else None

    def set_calibration(self, scan_id: str, calibration: Any):
        """Cache calibration result"""
        key = f"calibration:{scan_id}"
        self.redis.setex(key, self.ttl, pickle.dumps(calibration))
```

**Deliverable:** Redis caching for expensive operations

---

#### Task 5.2: Async Processing
**Optimize scan endpoint:**

```python
@router.post("/scans/analyze")
async def analyze_scan_async(
    scan_id: str,
    background_tasks: BackgroundTasks
):
    """
    Async scan analysis
    - Immediate response with scan ID
    - Background processing for depth, calibration, inventory
    """
    # Quick initial analysis
    basic_result = await quick_analyze(scan_id)

    # Schedule background tasks
    background_tasks.add_task(run_depth_estimation, scan_id)
    background_tasks.add_task(run_advanced_calibration, scan_id)
    background_tasks.add_task(check_inventory, scan_id)

    return {
        "scan_id": scan_id,
        "status": "processing",
        "preliminary_results": basic_result
    }
```

**Deliverable:** Async processing pipeline

---

## Implementation Timeline

### Week 1: Depth Estimation
- [ ] Research and select depth model (2 days)
- [ ] Integrate depth estimation module (2 days)
- [ ] Test depth counting accuracy (1 day)

### Week 2: Advanced Calibration & Inventory
- [ ] Multi-product calibration (2 days)
- [ ] Calibration validation (1 day)
- [ ] Inventory database schema (1 day)
- [ ] Inventory service implementation (1 day)

### Week 3: Dimension Refinement & Optimization
- [ ] Measurement tool (2 days)
- [ ] Measure actual products (1 day)
- [ ] Update dimensions in DB (1 day)
- [ ] Caching system (1 day)

### Week 4: Integration & Testing
- [ ] Async processing (2 days)
- [ ] End-to-end integration (2 days)
- [ ] Performance testing (1 day)

---

## Success Criteria

- [ ] Depth estimation accuracy validated (>85% on test set)
- [ ] Calibration error < 2cm average
- [ ] Inventory integration functional with real data
- [ ] All 9 SKUs have measured dimensions (source='measured')
- [ ] Scan processing time < 5 seconds
- [ ] Restock recommendations match manual counts 90%+

---

## Next Steps

1. **Get approval** for Phase 2 scope and timeline
2. **Set up development environment** for depth model testing
3. **Acquire test dataset** with known depths for validation
4. **Begin Task 1.1** - Research and select depth estimation model

Ready to proceed? 🚀
