from fastapi import FastAPI, HTTPException, File, UploadFile, Form, Query, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from datetime import datetime, timedelta
from typing import Optional, List
import os
import shutil
from pathlib import Path
import httpx
import tempfile
import json
import yaml
from collections import defaultdict
import asyncio
from timezone_utils import now_sgt, now_sgt_iso

# Import models and database
from models import (
    Scan, Action, Store, ScanListResponse, ActionListResponse,
    UpdateActionRequest, BulkUpdateActionsRequest,
    Detection, Violation, Recommendation, QualityMetrics, QualityStatus, ScanStatus
)
import mock_db

# Import authentication middleware
from auth import get_current_user, verify_store_access, get_store_filter, CurrentUser

# Import database
from database import init_db, get_db, Database

# Import POG services
from services.pog import PlanogramMatcher, RuleEngine

# Import routers
from routers import rules_router
from routers.auth import router as auth_router
from routers.metadata import router as metadata_router
from routers.scans import router as scans_router
from routers.actions import router as actions_router
from routers.analytics import router as analytics_router
from routers.stores import router as stores_router
from routers.inventory import router as inventory_router
from routers.store_config import router as store_config_router
from routers.admin import router as admin_router
from routers.sales_analytics import router as sales_analytics_router
from routers.chatbot import router as chatbot_router
from routers.brand_analytics import router as brand_analytics_router
from routers.violations import router as violations_router
from routers.shelf_analytics import router as shelf_analytics_router

def calculate_slot_id_spatial(detection_bbox: List[float], planogram_slots: List[dict]) -> Optional[str]:
    """
    Calculate slot_id for a detection using spatial x_range/y_range matching.

    Uses precise planogram slot boundaries to determine which slot contains
    the detection's center point.

    Args:
        detection_bbox: [x, y, w, h] normalized coordinates
        planogram_slots: List of slot dicts with x_range and y_range

    Returns:
        slot_id string (e.g., "ROW1_COL1") or None if no match
    """
    if not planogram_slots or not detection_bbox:
        return None

    try:
        # Calculate detection center point
        det_x, det_y, det_w, det_h = detection_bbox
        center_x = det_x + det_w / 2
        center_y = det_y + det_h / 2

        # Find slots containing the center point
        matching_slots = []
        for slot in planogram_slots:
            x_range = slot.get('x_range', [])
            y_range = slot.get('y_range', [])

            if len(x_range) < 2 or len(y_range) < 2:
                continue

            x_min, x_max = x_range[0], x_range[1]
            y_min, y_max = y_range[0], y_range[1]

            # Check if center point is inside this slot's bounds
            if x_min <= center_x <= x_max and y_min <= center_y <= y_max:
                matching_slots.append(slot)

        # Return first match (or choose by overlap if multiple)
        if matching_slots:
            # If multiple matches (overlap zone), choose slot with largest overlap area
            if len(matching_slots) > 1:
                best_slot = None
                max_overlap = 0.0

                det_x1, det_y1 = det_x, det_y
                det_x2, det_y2 = det_x + det_w, det_y + det_h

                for slot in matching_slots:
                    x_range = slot.get('x_range', [0, 0])
                    y_range = slot.get('y_range', [0, 0])
                    slot_x1, slot_x2 = x_range[0], x_range[1]
                    slot_y1, slot_y2 = y_range[0], y_range[1]

                    # Calculate overlap area
                    x_overlap = max(0, min(det_x2, slot_x2) - max(det_x1, slot_x1))
                    y_overlap = max(0, min(det_y2, slot_y2) - max(det_y1, slot_y1))
                    overlap = x_overlap * y_overlap

                    if overlap > max_overlap:
                        max_overlap = overlap
                        best_slot = slot

                return best_slot.get('slot_id') if best_slot else None
            else:
                return matching_slots[0].get('slot_id')

        # No exact match - find closest slot
        min_distance = float('inf')
        closest_slot = None

        for slot in planogram_slots:
            x_range = slot.get('x_range', [0, 0])
            y_range = slot.get('y_range', [0, 0])

            slot_center_x = (x_range[0] + x_range[1]) / 2
            slot_center_y = (y_range[0] + y_range[1]) / 2

            distance = ((center_x - slot_center_x)**2 + (center_y - slot_center_y)**2)**0.5

            if distance < min_distance:
                min_distance = distance
                closest_slot = slot

        # Only use closest if within reasonable distance (15% of image)
        if closest_slot and min_distance <= 0.15:
            return closest_slot.get('slot_id')

        return None

    except Exception as e:
        print(f"⚠️  Error in spatial slot matching: {e}")
        return None

app = FastAPI(
    title="Retail Shelf Intelligence API",
    description="Main API for shelf analytics and image processing",
    version="0.1.0"
)

# Global POG instances
pog_matcher = None
pog_rule_engine = None
pog_config = None

# Database initialization
@app.on_event("startup")
async def startup_event():
    """Initialize database and POG services on startup"""
    global pog_matcher, pog_rule_engine, pog_config

    print("🚀 Starting Retail Shelf Intelligence API...")
    init_db()
    print("✅ Database initialized")

    # Initialize POG services
    try:
        pog_config_path = Path(__file__).parent / "config" / "pog_config.yml"
        with open(pog_config_path, 'r') as f:
            pog_config = yaml.safe_load(f)

        pog_matcher = PlanogramMatcher(pog_config)
        pog_rule_engine = RuleEngine(pog_config)
        print("✅ POG services initialized")
    except Exception as e:
        print(f"⚠️  Failed to initialize POG services: {e}")
        print("   POG matching will be disabled")

# CORS middleware - MUST be added before routes
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(rules_router)
app.include_router(auth_router)
app.include_router(metadata_router)
app.include_router(scans_router)
app.include_router(actions_router)
app.include_router(analytics_router)
app.include_router(stores_router)
app.include_router(inventory_router)
app.include_router(store_config_router)
app.include_router(admin_router)
app.include_router(sales_analytics_router)
app.include_router(chatbot_router)
app.include_router(brand_analytics_router)
app.include_router(violations_router)
app.include_router(shelf_analytics_router)

class HealthResponse(BaseModel):
    status: str
    service: str
    timestamp: str
    version: str

@app.get("/")
def read_root():
    return {
        "message": "Retail Shelf Intelligence API",
        "version": "0.1.0",
        "docs": "/docs"
    }

@app.get("/health", response_model=HealthResponse)
def health_check():
    return HealthResponse(
        status="healthy",
        service="svc-api",
        timestamp=now_sgt_iso(),
        version="0.1.0"
    )

@app.get("/api/v1/status")
def get_status():
    return {
        "api": "running",
        "database": "connected",
        "cv_service": "available",
        "rules_service": "available"
    }

# Create upload directory (relative path)
UPLOAD_DIR = Path(__file__).parent.parent / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

class ImageUploadResponse(BaseModel):
    success: bool
    message: str
    scan_id: str
    store_id: str
    photos: str  # Category name (was 'aisle')
    timestamp: str
    file_path: str
    detections_count: int = 0
    violations_count: int = 0
    recommendations_count: int = 0
    # Include actual data for test scripts and debugging
    detections: List[dict] = []
    violations: List[dict] = []
    recommendations: List[dict] = []
    total_detections: int = 0
    total_violations: int = 0

@app.post("/api/v1/images/upload", response_model=ImageUploadResponse)
async def upload_image(
    file: UploadFile = File(...),
    photos: str = Form(...),  # Category name like "Cereals" (backward compatibility)
    timestamp: str = Form(...),
    shelf_id: str = Form(None),  # Optional shelf ID (NEW)
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Upload shelf image with metadata - SYNCHRONOUS PROCESSING!

    Expected form data:
    - file: Image file (JPEG/PNG)
    - photos: Category name (e.g., 'Cereals') - kept for backward compatibility
    - timestamp: ISO format timestamp
    - shelf_id: Shelf identifier (e.g., 'SHELF_SN_A1') - optional, recommended for new uploads

    Store is determined from authenticated user's token.
    Processes image immediately and returns complete results.

    Requires authentication.
    """
    print(f"🔵 UPLOAD REQUEST RECEIVED:")
    print(f"  - File: {file.filename if file else 'NONE'}, Type: {file.content_type if file else 'NONE'}")
    print(f"  - Photos (category): {photos}")
    print(f"  - Shelf ID: {shelf_id}")
    print(f"  - Timestamp: {timestamp}")
    print(f"  - User: {current_user.email}, Store IDs: {current_user.store_ids}")

    try:
        # Get store from authenticated user
        # For regional managers (who have access to all stores), use a default store for testing
        # For staff/managers, use their first assigned store
        if current_user.role == "regional_manager":
            # Regional managers can upload to any store, default to SG001 for testing
            store_id = "SG001"
        elif current_user.store_ids:
            store_id = current_user.store_ids[0]  # Use first assigned store
        else:
            raise HTTPException(status_code=400, detail="User has no assigned stores")

        # Validate file type
        if not file.content_type or not file.content_type.startswith('image/'):
            raise HTTPException(status_code=400, detail="File must be an image")

        # Generate scan ID with format: YYYYMMDD_HHmmss_storeId
        # Use client timestamp (from mobile app) converted to SGT
        # to ensure consistent timezone handling across the app
        try:
            # Parse ISO timestamp from client and convert to SGT
            client_dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            # Convert to SGT for consistent storage
            from timezone_utils import to_sgt
            client_dt_sgt = to_sgt(client_dt)
        except Exception as e:
            print(f"⚠️  Failed to parse timestamp '{timestamp}', using server time: {e}")
            client_dt_sgt = now_sgt()

        scan_id = f"{client_dt_sgt.strftime('%Y%m%d')}_{client_dt_sgt.strftime('%H%M%S')}_{store_id}"

        # Create filename
        file_extension = file.filename.split('.')[-1] if file.filename else 'jpg'
        filename = f"{scan_id}_{photos}.{file_extension}"
        file_path = UPLOAD_DIR / filename

        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Log the upload
        print(f"✅ Image uploaded: {filename} | Store: {store_id} | Category: {photos}")

        # Process image SYNCHRONOUSLY
        print(f"📸 Starting synchronous image processing for scan {scan_id}")

        detections = []
        quality_status = QualityStatus.GOOD
        quality_metrics = QualityMetrics(lighting=0.85, blur=0.15, coverage=0.95)
        quality_hints = None

        # Step 1: CV Detection
        print(f"🔍 Step 1: CV Detection")
        try:
            cv_service_url = os.getenv('CV_SERVICE_URL', 'http://localhost:8002')
            async with httpx.AsyncClient(timeout=180.0) as client:
                cv_payload = {
                    "scan_id": scan_id,
                    "store_id": store_id,
                    "category": "Cereals",
                    "image_url": str(file_path)
                }
                cv_response = await client.post(f'{cv_service_url}/predict', json=cv_payload)
                cv_response.raise_for_status()
                cv_data = cv_response.json()

                # Extract detections
                for det in cv_data.get('detections', []):
                    detections.append(Detection(
                        sku=det.get('sku', 'UNKNOWN'),
                        bbox=det.get('bbox', [0, 0, 0, 0]),
                        conf=det.get('conf', 0.0),
                        label=det.get('class_name', det.get('sku', 'UNKNOWN'))
                    ))

                # Extract quality info
                quality_info = cv_data.get('quality', {})
                if not quality_info.get('ok', True):
                    quality_status = QualityStatus.POOR
                    quality_hints = quality_info.get('issues', [])
                    quality_metrics_data = quality_info.get('metrics', {})
                    quality_metrics = QualityMetrics(
                        lighting=quality_metrics_data.get('lighting', 0.85),
                        blur=quality_metrics_data.get('blur', 0.15),
                        coverage=quality_metrics_data.get('coverage', 0.95)
                    )

                print(f"✅ CV detection complete: {len(detections)} products detected")
        except Exception as e:
            print(f"⚠️  CV service error: {str(e)}")
            # Continue with empty detections

        # Step 2: POG Validation
        print(f"📋 Step 2: POG Validation")
        violations = []
        try:
            if pog_matcher is None:
                print("⚠️  POG matcher not initialized, skipping validation")
            else:
                # Fetch planogram from database
                db = get_db()
                planogram_query = """
                    SELECT p.planogram_id, p.slots
                    FROM store_planogram_map spm
                    JOIN planograms p ON spm.planogram_id = p.planogram_id
                    WHERE spm.store_id = ? AND spm.category = ?
                    AND (spm.effective_to IS NULL OR spm.effective_to >= DATE('now'))
                """
                planogram_result = db.execute_query(planogram_query, (store_id, "Cereals"))

                if not planogram_result:
                    print(f"⚠️  No planogram found for store={store_id}, category=Cereals")
                else:
                    planogram_id = planogram_result[0]['planogram_id']
                    slots_json = planogram_result[0]['slots']

                    print(f"  DEBUG: Loaded planogram_id={planogram_id}")

                    # Parse slots JSON
                    slots = json.loads(slots_json) if isinstance(slots_json, str) else slots_json
                    print(f"  DEBUG: Parsed {len(slots)} slots from planogram")

                    # Debug: Show first slot with Banana Nut Crunch
                    for slot in slots:
                        if slot.get('expected_sku') == '13020957':
                            print(f"  DEBUG: Raw slot from DB for 13020957: {slot}")
                            break

                    # Convert position format to bbox format (x, y, w, h) -> bbox
                    for slot in slots:
                        if 'bbox' not in slot:
                            # Try position format first (old planograms)
                            if 'position' in slot and slot['position'] is not None:
                                pos = slot['position']
                                slot['bbox'] = [pos['x'], pos['y'], pos['w'], pos['h']]
                            # Try x_range/y_range format (new grid-based planograms)
                            elif 'x_range' in slot and 'y_range' in slot:
                                x_min, x_max = slot['x_range']
                                y_min, y_max = slot['y_range']
                                # Convert ranges to [x, y, w, h] format
                                x = x_min
                                y = y_min
                                w = x_max - x_min
                                h = y_max - y_min
                                slot['bbox'] = [x, y, w, h]
                        # Add sku key for matcher compatibility (matcher expects 'sku', not 'expected_sku')
                        if 'expected_sku' in slot:
                            slot['sku'] = slot['expected_sku']

                    # Fetch top SKUs from database
                    top_skus_query = """
                        SELECT sku_id
                        FROM products
                        WHERE is_top_sku = 1 AND category = ?
                        ORDER BY name
                        LIMIT 10
                    """
                    top_skus_result = db.execute_query(top_skus_query, ("Cereals",))
                    top_skus = [row['sku_id'] for row in top_skus_result] if top_skus_result else []

                    # Convert detections to dict format
                    detections_dict = [
                        {
                            'sku': det.sku,
                            'conf': det.conf,
                            'bbox': det.bbox
                        }
                        for det in detections
                    ]

                    # Filter slots to only include those with bbox (position data)
                    valid_slots = [slot for slot in slots if 'bbox' in slot]

                    # ALWAYS use CV service planogram checker (disable legacy SKU-based counting)
                    # The CV service provides accurate position-based violations
                    if False:  # Disabled: not valid_slots
                        print(f"⚠️  No valid slots with position data found in planogram")
                        print(f"🔄 Using fallback: SKU-based matching (counts detected vs expected SKUs)")

                        # Fallback: Use SKU-based matching instead of sequential
                        # Fetch all product details from database
                        products_query = "SELECT sku_id, name, brand FROM products"
                        products_result = db.execute_query(products_query, ())
                        products_map = {p['sku_id']: p for p in products_result} if products_result else {}

                        # Count detected SKUs (from VLM)
                        from collections import Counter
                        detected_skus = Counter([det.sku for det in detections])
                        print(f"📊 Detected SKUs: {dict(detected_skus)}")

                        # Count expected SKUs (from planogram)
                        expected_skus = Counter([slot.get('expected_sku') or slot.get('sku', 'UNKNOWN') for slot in slots])
                        print(f"📋 Expected SKUs: {dict(expected_skus)}")

                        # Enrich detections with product names
                        for det in detections:
                            if det.sku in products_map:
                                product = products_map[det.sku]
                                det.label = product['name']
                                print(f"  ✓ Detection: {det.label} (SKU: {det.sku})")
                            else:
                                det.label = f"Product {det.sku}"
                                print(f"  ⚠ Detection: SKU {det.sku} not in products DB")

                        # Detect violations by comparing SKU counts
                        violations_list = []

                        # Check for missing products (expected but not detected)
                        for expected_sku, expected_count in expected_skus.items():
                            detected_count = detected_skus.get(expected_sku, 0)

                            if detected_count < expected_count:
                                # Missing instances of this SKU
                                missing_count = expected_count - detected_count

                                # Get product details
                                product_name = 'Unknown Product'
                                brand = 'Unknown Brand'
                                if expected_sku in products_map:
                                    product = products_map[expected_sku]
                                    product_name = product.get('name', product_name)
                                    brand = product.get('brand', brand)

                                # Find which slot IDs have this SKU
                                slot_ids = [slot.get('slot_id', f'slot_{i+1}') for i, slot in enumerate(slots)
                                           if (slot.get('expected_sku') or slot.get('sku')) == expected_sku]

                                # Create violation for each missing instance
                                for i in range(missing_count):
                                    slot_id = slot_ids[detected_count + i] if (detected_count + i) < len(slot_ids) else f'SLOT_UNKNOWN_{i}'

                                    violations_list.append({
                                        'type': 'out_of_stock',
                                        'slot_id': slot_id,
                                        'expected_sku': expected_sku,
                                        'details': {
                                            'message': f'Expected {expected_count}x, found {detected_count}x',
                                            'expected_product': product_name,
                                            'product_name': product_name,
                                            'brand': brand,
                                            'expected_count': expected_count,
                                            'detected_count': detected_count
                                        }
                                    })
                                    print(f"  ❌ VIOLATION: Missing {product_name} in {slot_id} (expected {expected_count}x, found {detected_count}x)")

                        # Check for unexpected products (detected but not expected)
                        for detected_sku, detected_count in detected_skus.items():
                            expected_count = expected_skus.get(detected_sku, 0)

                            if detected_count > expected_count:
                                # Extra instances of this SKU
                                extra_count = detected_count - expected_count

                                product_name = 'Unknown Product'
                                if detected_sku in products_map:
                                    product_name = products_map[detected_sku].get('name', product_name)

                                violations_list.append({
                                    'type': 'unexpected_product',
                                    'slot_id': f'EXTRA_{detected_sku}',
                                    'found_sku': detected_sku,
                                    'details': {
                                        'message': f'Found {extra_count}x extra instance(s) of {product_name}',
                                        'product_name': product_name,
                                        'expected_count': expected_count,
                                        'detected_count': detected_count
                                    }
                                })
                                print(f"  ⚠ VIOLATION: Extra {product_name} (expected {expected_count}x, found {detected_count}x)")

                        print(f"✅ SKU-based violation detection complete: {len(detections)} detections, {len(violations_list)} violations found")
                    else:
                        # Use CV service's simplified planogram checker (quantity-based, not position-based)
                        print(f"🔄 Using CV service simplified planogram checker")

                        # Fetch all product details from database for enrichment
                        products_query = "SELECT sku_id, name, brand FROM products"
                        products_result = db.execute_query(products_query, ())
                        products_map = {p['sku_id']: p for p in products_result} if products_result else {}

                        # Enrich detections with product names
                        for idx, det in enumerate(detections):
                            if det.sku in products_map:
                                product = products_map[det.sku]
                                det.label = product['name']
                                print(f"  ✓ Detection {idx+1}: {det.label} (SKU: {det.sku})")
                            else:
                                det.label = f"Product {det.sku}"
                                print(f"  ⚠ Detection {idx+1}: SKU {det.sku} not in products DB")

                        # Call CV service's simplified planogram checker
                        try:
                            # Convert slots to expected_products format for CV service
                            expected_products = []
                            for slot in slots:
                                expected_sku = slot.get('expected_sku') or slot.get('sku')
                                if expected_sku:
                                    # Support depth stacking: each slot can hold multiple products in depth
                                    expected_depth = slot.get('expected_depth', 1)  # Default to 1 if not specified
                                    expected_products.append({
                                        'sku_id': expected_sku,  # CV service expects 'sku_id' not 'sku'
                                        'slot_id': slot.get('slot_id'),  # Add slot_id for misplaced detection
                                        'quantity': expected_depth,  # Account for depth stacking
                                        'bbox': slot.get('bbox')
                                    })
                                    if expected_sku == '13020957':  # Debug Banana Nut Crunch
                                        print(f"  DEBUG: Slot for {expected_sku}: expected_depth={expected_depth}, slot_id={slot.get('slot_id')}, slot={slot}")

                            async with httpx.AsyncClient(timeout=30.0) as client:
                                compliance_check_payload = {
                                    'scan_id': scan_id,
                                    'store_id': store_id,
                                    'aisle': 'Cereals',
                                    'detections': detections_dict,
                                    'planogram_data': {
                                        'planogram_id': planogram_id,
                                        'expected_products': expected_products,
                                        'planogram_slots': slots  # Use planogram_slots for position mapping
                                    }
                                }

                                compliance_response = await client.post(
                                    f'{cv_service_url}/planogram/check',
                                    json=compliance_check_payload
                                )
                                compliance_response.raise_for_status()
                                compliance_data = compliance_response.json()

                                # Extract violations and recommendations from CV service
                                violations_list = compliance_data.get('violations', [])
                                cv_recommendations = compliance_data.get('recommendations', [])

                                print(f"✅ CV service planogram check complete: {len(violations_list)} violations, {len(cv_recommendations)} recommendations")

                        except Exception as cv_error:
                            print(f"⚠️  CV service planogram check failed: {str(cv_error)}")
                            violations_list = []
                            cv_recommendations = []

                    # Convert to Violation objects and enrich with product info
                    for viol in violations_list:
                        viol_type = viol.get('type', 'unknown')

                        # CV service uses 'sku_id', legacy code uses 'expected_sku'/'found_sku'
                        # Try to extract SKU from various field names
                        sku = viol.get('sku_id') or viol.get('expected_sku') or viol.get('found_sku', 'UNKNOWN')

                        # Extract product name and brand from CV service violation (if present)
                        product_name_from_cv = viol.get('product_name')
                        brand_from_cv = viol.get('brand')

                        details = viol.get('details', {})

                        # If CV service already provided product_name/brand, use them
                        if product_name_from_cv:
                            details['product_name'] = product_name_from_cv
                        if brand_from_cv:
                            details['brand'] = brand_from_cv

                        # Add both expected and found product names for misplaced violations
                        if viol_type == 'misplaced':
                            expected_sku = viol.get('expected_sku')
                            found_sku = viol.get('found_sku')

                            if found_sku in products_map:
                                product = products_map[found_sku]
                                details['product_name'] = product.get('name', 'Unknown Product')
                                details['brand'] = product.get('brand', 'Unknown Brand')

                            if expected_sku in products_map:
                                expected_product = products_map[expected_sku]
                                details['expected_product_name'] = expected_product.get('name', 'Unknown Product')
                        else:
                            # For other violation types, enrich with product info if not present
                            if 'product_name' not in details or 'brand' not in details:
                                if sku in products_map:
                                    product = products_map[sku]
                                    details['product_name'] = product.get('name', 'Unknown Product')
                                    details['brand'] = product.get('brand', 'Unknown Brand')
                                else:
                                    details['product_name'] = 'Unknown Product'
                                    details['brand'] = 'Unknown Brand'

                        violations.append(Violation(
                            type=viol_type,
                            sku=sku,
                            slot_id=viol.get('slot_id', ''),
                            details=details
                        ))

                    print(f"✅ POG validation complete: {len(violations)} violations found")

        except Exception as e:
            print(f"⚠️  POG validation error: {str(e)}")
            import traceback
            traceback.print_exc()

        # Step 3: Generate Recommendations from Violations
        print(f"💡 Step 3: Generating recommendations from violations")
        recommendations = []

        # Use CV service recommendations if available (they include gap capacity calculations)
        if 'cv_recommendations' in locals() and cv_recommendations:
            print(f"✅ Using {len(cv_recommendations)} recommendations from CV service (with gap capacity)")
            for cv_rec in cv_recommendations:
                # Convert CV service recommendation format to API Recommendation format
                rec_type = cv_rec.get('type', 'restock').upper()
                priority = cv_rec.get('priority', 'medium').capitalize()
                sku_id = cv_rec.get('sku_id', 'UNKNOWN')
                product_name = cv_rec.get('product_name', '')
                action = cv_rec.get('action', '')
                details = cv_rec.get('details', {})

                recommendations.append(Recommendation(
                    type=rec_type,
                    priority=priority,
                    sku_id=sku_id,
                    product_name=product_name,
                    action=action,
                    details=details
                ))
        else:
            # Fallback: Generate recommendations from violations
            print(f"⚠️  No CV service recommendations available, generating from violations")
            for viol in violations:
                rec_type = 'restock'
                priority = 'medium'
                action = ''

                # Map violation type to recommendation
                # Note: matcher.py returns lowercase types: 'missing', 'misplaced', 'unexpected', 'facings_short'
                # Prepare recommendation details for action creation
                rec_details = {
                    'slot_id': viol.slot_id,
                    'violation_type': viol.type
                }

                if viol.type == 'missing' or viol.type == 'out_of_stock':
                    rec_type = 'RESTOCK'
                    priority = 'High'
                    action = f"Restock missing product in {viol.slot_id}"
                    # Add facings info for quantity estimation
                    if isinstance(viol.details, dict):
                        rec_details['expected_facings'] = viol.details.get('expected_facings', 1)
                        rec_details['needed'] = viol.details.get('expected_facings', 1)
                elif viol.type == 'misplaced':
                    rec_type = 'MOVE'
                    priority = 'High'
                    action = f"Move misplaced product to correct slot {viol.slot_id}"
                    # Add from/to slot info
                    rec_details['from_slot'] = viol.slot_id
                    rec_details['to_slot'] = None  # Will be determined by action logic
                elif viol.type == 'unexpected' or viol.type == 'unexpected_product':
                    rec_type = 'REMOVE_OR_RELOCATE'
                    priority = 'Medium'
                    action = f"Remove unexpected product"
                    rec_details['slot_id'] = None  # Unexpected products don't have expected slots
                elif viol.type == 'facings_short':
                    rec_type = 'ADD_FACINGS'
                    priority = 'Medium'
                    action = f"Add more facings for {viol.sku}"
                    # Add shortage info
                    if isinstance(viol.details, dict):
                        rec_details['expected_facings'] = viol.details.get('expected_facings', 1)
                        rec_details['found_facings'] = viol.details.get('found_facings', 0)
                        rec_details['needed'] = viol.details.get('shortage', 1)

                # Get product name from details
                product_name = viol.details.get('product_name', '') if isinstance(viol.details, dict) else ''

                recommendations.append(Recommendation(
                    type=rec_type,
                    priority=priority,
                    sku_id=viol.sku,
                    product_name=product_name,
                    action=action,
                    details=rec_details
                ))

        print(f"✅ Generated {len(recommendations)} recommendations")
        final_violations = violations

        # Step 4: Save to Database
        print(f"💾 Step 4: Saving results to database")
        store_name = next((s.store_name for s in mock_db.STORES if s.store_id == store_id), f"Store {store_id}")

        new_scan = Scan(
            scan_id=scan_id,
            store_id=store_id,
            store_name=store_name,
            aisle=photos,
            category=photos,
            timestamp=client_dt_sgt.isoformat(),  # Store as SGT ISO string
            image_url=f"/images/{filename}",
            thumbnail_url=f"/images/{filename}",
            quality_status=quality_status,
            quality_metrics=quality_metrics,
            quality_hints=quality_hints,
            detections=detections,
            violations=final_violations,
            recommendations=recommendations,
            total_detections=len(detections),
            total_violations=len(final_violations),
            processing_status=ScanStatus.COMPLETED,
            task_id=None,
            progress=100,
            error_message=None
        )

        # Save scan to database
        try:
            db = get_db()

            # Prepare quality_hints
            hints_list = quality_hints if quality_hints else []

            # Save scan
            scan_insert_query = """
                INSERT INTO scans (
                    scan_id, store_id, aisle, category, timestamp,
                    image_url, thumbnail_url, quality_status, quality_metrics,
                    quality_hints, total_detections, total_violations, processing_status, shelf_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            db.execute_query(scan_insert_query, (
                scan_id,
                store_id,
                photos,
                photos,
                client_dt_sgt.isoformat(),  # Store scan timestamp as SGT
                f"/images/{filename}",
                f"/images/{filename}",
                quality_status.value,
                json.dumps(quality_metrics.dict()),
                json.dumps(hints_list),
                len(detections),
                len(final_violations),
                'COMPLETED',
                shelf_id  # Include shelf_id in scan record
            ))
            print(f"✅ Scan saved to database")

            # Save detections
            for idx, detection in enumerate(detections):
                try:
                    detection_id = f"{scan_id}_D{idx+1:03d}"
                    bbox = detection.bbox if detection.bbox else [None, None, None, None]

                    # Convert bbox from [x, y, w, h] to [x1, y1, x2, y2] for database storage
                    if bbox and bbox[0] is not None and bbox[2] is not None:
                        x1, y1, w, h = bbox
                        x2 = x1 + w
                        y2 = y1 + h
                        bbox_db = [x1, y1, x2, y2]
                    else:
                        bbox_db = [None, None, None, None]

                    # Calculate slot_id using spatial matching (if planogram slots available)
                    slot_id = None
                    if bbox and bbox[0] is not None and slots:
                        # Use spatial matching with planogram slot boundaries
                        slot_id = calculate_slot_id_spatial(bbox, slots)

                    # Fallback to sequential slot_N format if spatial matching fails
                    if not slot_id:
                        slot_id = f"slot_{idx+1}"

                    detection_insert_query = """
                        INSERT INTO detections (
                            detection_id, scan_id, sku_id, label, confidence,
                            bbox_x1, bbox_y1, bbox_x2, bbox_y2, slot_id, depth_count
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    # Get depth_count from detection (default to 1 if not provided)
                    depth_count = getattr(detection, 'depth_count', 1)

                    db.execute_query(detection_insert_query, (
                        detection_id,
                        scan_id,
                        detection.sku or 'UNKNOWN',
                        detection.label or detection.sku,
                        detection.conf,
                        bbox_db[0],
                        bbox_db[1],
                        bbox_db[2],
                        bbox_db[3],
                        slot_id,
                        depth_count
                    ))
                except Exception as det_err:
                    print(f"⚠️  Failed to save detection {idx+1}: {str(det_err)}")

            print(f"✅ Saved {len(detections)} detections to database")

            # Save violations with deduplication logic
            open_violation_count = 0
            duplicate_violation_count = 0

            for idx, violation in enumerate(final_violations):
                try:
                    violation_id = f"{scan_id}_V{idx+1:03d}"

                    # Extract slot_id from details if available
                    slot_id = violation.slot_id
                    if not slot_id and isinstance(violation.details, dict):
                        slot_id = violation.details.get('expected_position', f"slot_{idx+1}")
                    if not slot_id:
                        slot_id = f"slot_{idx+1}"

                    # Determine severity based on violation type (matching action priority logic)
                    severity = 'medium'  # Default
                    if isinstance(violation.details, dict):
                        # First check if severity is explicitly set in details
                        severity = violation.details.get('severity', None)

                    # If not explicitly set, map violation type to severity
                    if not severity:
                        violation_type = violation.type.lower()
                        if violation_type in ['missing', 'out_of_stock']:
                            severity = 'high'
                        elif violation_type in ['misplaced', 'unexpected', 'unexpected_product', 'facings_short']:
                            severity = 'medium'
                        else:
                            severity = 'medium'  # Default for unknown types

                    # Get product info
                    product_name = 'Unknown Product'
                    brand = 'Unknown Brand'
                    if isinstance(violation.details, dict):
                        product_name = violation.details.get('product_name', product_name)
                        brand = violation.details.get('brand', brand)

                    # DEDUPLICATION LOGIC
                    # Check if this violation already exists as an open violation within last 24 hours
                    dedup_check_query = """
                        SELECT v.violation_id, v.created_at
                        FROM violations v
                        JOIN scans s ON v.scan_id = s.scan_id
                        WHERE s.store_id = ?
                        AND (s.shelf_id = ? OR ? IS NULL)
                        AND v.sku_id = ?
                        AND v.slot_id = ?
                        AND v.violation_type = ?
                        AND v.status = 'OPEN'
                        AND v.created_at >= datetime('now', '-24 hours')
                        ORDER BY v.created_at DESC
                        LIMIT 1
                    """
                    existing_violation = db.fetch_one(dedup_check_query, (
                        store_id,
                        shelf_id,
                        shelf_id,
                        violation.sku,
                        slot_id,
                        violation.type
                    ))

                    # Determine status and parent violation
                    violation_status = 'OPEN'
                    parent_violation_id = None

                    if existing_violation:
                        # This is a duplicate - same violation detected in recent scan
                        violation_status = 'DUPLICATE'
                        parent_violation_id = existing_violation['violation_id']
                        duplicate_violation_count += 1
                        print(f"🔄 Duplicate violation detected: {violation.type} for SKU {violation.sku} (parent: {parent_violation_id})")
                    else:
                        # This is a new open violation
                        open_violation_count += 1

                    violation_insert_query = """
                        INSERT INTO violations (
                            violation_id, scan_id, violation_type, sku_id,
                            slot_id, severity, product_name, brand, details,
                            status, parent_violation_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    db.execute_query(violation_insert_query, (
                        violation_id,
                        scan_id,
                        violation.type,
                        violation.sku,
                        slot_id,
                        severity,
                        product_name,
                        brand,
                        json.dumps(violation.details) if isinstance(violation.details, dict) else str(violation.details),
                        violation_status,
                        parent_violation_id
                    ))
                except Exception as viol_err:
                    print(f"⚠️  Failed to save violation {idx+1}: {str(viol_err)}")

            print(f"✅ Saved {len(final_violations)} violations to database ({open_violation_count} new, {duplicate_violation_count} duplicates)")

            # Update scan record with only OPEN violations count
            update_scan_violations_query = """
                UPDATE scans
                SET total_violations = ?
                WHERE scan_id = ?
            """
            db.execute_query(update_scan_violations_query, (open_violation_count, scan_id))
            print(f"📊 Updated scan total_violations to {open_violation_count} (excluding {duplicate_violation_count} duplicates)")

            # Save recommendations
            for idx, recommendation in enumerate(recommendations):
                try:
                    recommendation_id = f"{scan_id}_R{idx+1:03d}"

                    recommendation_insert_query = """
                        INSERT INTO recommendations (
                            recommendation_id, scan_id, type, priority, sku_id,
                            product_name, action, details
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    db.execute_query(recommendation_insert_query, (
                        recommendation_id,
                        scan_id,
                        recommendation.type,
                        recommendation.priority,
                        recommendation.sku_id,
                        recommendation.product_name,
                        recommendation.action,
                        json.dumps(recommendation.details) if recommendation.details else None
                    ))
                except Exception as rec_err:
                    print(f"⚠️  Failed to save recommendation {idx+1}: {str(rec_err)}")

            print(f"✅ Saved {len(recommendations)} recommendations to database")

            # Automatically create actions from recommendations
            from datetime import timedelta

            # Get current SGT time for action creation and due_by
            action_created_at = now_sgt()

            for idx, recommendation in enumerate(recommendations):
                try:
                    action_id = f"{scan_id}_A{idx+1:03d}"

                    # Map recommendation type to action type
                    action_type_map = {
                        'RESTOCK': 'RESTOCK',
                        'MOVE': 'MOVE',
                        'REMOVE_OR_RELOCATE': 'REMOVE',
                        'ADD_FACINGS': 'ADD_FACINGS',
                        'REPRINT_LABEL': 'REPRINT_LABEL'
                    }
                    action_type = action_type_map.get(recommendation.type, recommendation.type)

                    # Calculate due_by based on priority (using SGT)
                    default_due_hours = pog_config.get('rules', {}).get('default_due_hours', 24)
                    due_by = action_created_at + timedelta(hours=default_due_hours)

                    # Get slot_id from recommendation details if available
                    slot_id = None
                    from_slot = None
                    to_slot = None
                    qty_estimate = None
                    needed = None

                    if hasattr(recommendation, 'details') and isinstance(recommendation.details, dict):
                        slot_id = recommendation.details.get('slot_id')
                        from_slot = recommendation.details.get('from_slot')
                        to_slot = recommendation.details.get('to_slot')
                        qty_estimate = recommendation.details.get('qty_estimate')
                        needed = recommendation.details.get('needed')

                    action_insert_query = """
                        INSERT INTO actions (
                            action_id, scan_id, store_id, aisle, action_type, priority, status,
                            sku_id, slot_id, description, details, qty_estimate, needed,
                            from_slot, to_slot, created_at, due_by, completed_at, completed_by
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    db.execute_query(action_insert_query, (
                        action_id,
                        scan_id,
                        store_id,
                        photos,  # aisle/category
                        action_type,
                        recommendation.priority,
                        'OPEN',  # Initial status
                        recommendation.sku_id,
                        slot_id,
                        recommendation.action,  # Human-readable description
                        None,  # details field (optional)
                        qty_estimate,
                        needed,
                        from_slot,
                        to_slot,
                        action_created_at.isoformat(),  # Explicit created_at in SGT
                        due_by.isoformat(),  # due_by in SGT
                        None,  # completed_at
                        None   # completed_by
                    ))
                except Exception as action_err:
                    print(f"⚠️  Failed to create action {idx+1}: {str(action_err)}")

            print(f"✅ Created {len(recommendations)} actions from recommendations")

        except Exception as db_err:
            print(f"⚠️  Database save error: {str(db_err)}")
            import traceback
            traceback.print_exc()
            # Still add to mock_db as fallback
            mock_db.MOCK_SCANS.insert(0, new_scan)

        # Old HTTP-based save code removed - now using direct database operations above

        print(f"✅ Processing complete for scan {scan_id}: {len(detections)} detections, {len(final_violations)} violations")

        # Convert detections to dict format
        detections_dict_list = []
        for det in detections:
            det_dict = {
                'sku': det.sku,
                'label': det.label,
                'bbox': det.bbox,
                'conf': det.conf
            }
            # Include depth_count if available (from depth estimator)
            if hasattr(det, 'depth_count') and det.depth_count is not None:
                det_dict['depth_count'] = det.depth_count
            detections_dict_list.append(det_dict)

        # Convert violations to dict format
        violations_dict_list = []
        for viol in final_violations:
            violations_dict_list.append(viol.model_dump() if hasattr(viol, 'model_dump') else viol.dict())

        # Convert recommendations to dict format
        recommendations_dict_list = []
        for rec in recommendations:
            recommendations_dict_list.append(rec.model_dump() if hasattr(rec, 'model_dump') else rec.dict())

        # Return complete results
        return ImageUploadResponse(
            success=True,
            message="Upload and processing successful",
            scan_id=scan_id,
            store_id=store_id,
            photos=photos,
            timestamp=timestamp,
            file_path=str(file_path),
            detections_count=len(detections),
            violations_count=len(final_violations),
            recommendations_count=len(recommendations),
            detections=detections_dict_list,
            violations=violations_dict_list,
            recommendations=recommendations_dict_list,
            total_detections=len(detections),
            total_violations=len(final_violations)
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Upload error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.post("/api/v1/videos/upload", response_model=ImageUploadResponse)
async def upload_video(
    file: UploadFile = File(...),
    photos: str = Form(...),  # Category name like "Cereals"
    timestamp: str = Form(...),
    shelf_id: str = Form(None),  # Optional shelf ID
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Upload shelf video with metadata - extracts best frame and processes like image.

    Expected form data:
    - file: Video file (MP4, MOV, etc.)
    - photos: Category name (e.g., 'Cereals')
    - timestamp: ISO format timestamp
    - shelf_id: Shelf identifier (e.g., 'SHELF_SN_A1') - optional

    Pipeline:
    1. Save video temporarily
    2. Extract frames using OpenCV
    3. Score frames (sharpness, lighting, coverage)
    4. Select best frame
    5. Save best frame as image
    6. Process image through normal detection pipeline
    7. Return same response as image upload

    Store is determined from authenticated user's token.
    Processes video immediately and returns complete results.

    Requires authentication.
    """
    from services.video_processor import process_video_to_image

    print(f"🎥 VIDEO UPLOAD REQUEST RECEIVED:")
    print(f"  - File: {file.filename if file else 'NONE'}, Type: {file.content_type if file else 'NONE'}")
    print(f"  - Photos (category): {photos}")
    print(f"  - Shelf ID: {shelf_id}")
    print(f"  - Timestamp: {timestamp}")
    print(f"  - User: {current_user.email}, Store IDs: {current_user.store_ids}")

    video_temp_path = None

    try:
        # Get store from authenticated user
        if current_user.role == "regional_manager":
            store_id = "SG001"
        elif current_user.store_ids:
            store_id = current_user.store_ids[0]
        else:
            raise HTTPException(status_code=400, detail="User has no assigned stores")

        # Validate file type (video)
        if not file.content_type or not file.content_type.startswith('video/'):
            raise HTTPException(status_code=400, detail="File must be a video")

        # Generate scan ID
        try:
            client_dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            from timezone_utils import to_sgt
            client_dt_sgt = to_sgt(client_dt)
        except Exception as e:
            print(f"⚠️  Failed to parse timestamp '{timestamp}', using server time: {e}")
            client_dt_sgt = now_sgt()

        scan_id = f"{client_dt_sgt.strftime('%Y%m%d')}_{client_dt_sgt.strftime('%H%M%S')}_{store_id}"

        # Save video temporarily
        video_extension = file.filename.split('.')[-1] if file.filename else 'mp4'
        video_temp_filename = f"{scan_id}_video.{video_extension}"
        video_temp_path = UPLOAD_DIR / video_temp_filename

        with open(video_temp_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        print(f"✅ Video saved temporarily: {video_temp_filename}")

        # Create output image path
        image_filename = f"{scan_id}_{photos}.jpg"
        image_path = UPLOAD_DIR / image_filename

        # Process video → extract best frame → save as image
        print(f"🎬 Processing video to extract best frame...")
        video_result = process_video_to_image(
            video_path=video_temp_path,
            output_image_path=image_path,
            max_frames=30
        )

        if not video_result or not video_result.get('success'):
            raise HTTPException(status_code=400, detail="Failed to extract frame from video")

        print(f"✅ Best frame extracted and saved: {image_filename}")
        print(f"   Frame quality score: {video_result['quality_metrics']['composite_score']:.3f}")
        print(f"   Frame index: {video_result['best_frame_index']} @ {video_result['best_frame_timestamp']:.2f}s")

        # Delete temporary video file
        try:
            video_temp_path.unlink()
            print(f"🗑️  Temporary video deleted")
        except Exception as cleanup_err:
            print(f"⚠️  Failed to delete temp video: {cleanup_err}")

        # Now process the extracted image through normal pipeline
        # (Same logic as image upload from here on)

        print(f"📸 Starting synchronous image processing for scan {scan_id}")

        detections = []
        quality_status = QualityStatus(video_result['quality_status'])

        # Use quality metrics from video processing
        video_metrics = video_result['quality_metrics']
        quality_metrics = QualityMetrics(
            lighting=min(1.0, video_metrics['brightness'] / 255.0),
            blur=max(0.0, 1.0 - video_metrics['sharpness'] / 1000.0),
            coverage=video_metrics['histogram_coverage']
        )
        quality_hints = video_result.get('quality_hints', [])

        # Step 1: CV Detection
        print(f"🔍 Step 1: CV Detection")
        try:
            cv_service_url = os.getenv('CV_SERVICE_URL', 'http://localhost:8002')
            async with httpx.AsyncClient(timeout=180.0) as client:
                cv_payload = {
                    "scan_id": scan_id,
                    "store_id": store_id,
                    "category": "Cereals",
                    "image_url": str(image_path)
                }
                cv_response = await client.post(f'{cv_service_url}/predict', json=cv_payload)
                cv_response.raise_for_status()
                cv_data = cv_response.json()

                # Extract detections
                for det in cv_data.get('detections', []):
                    detections.append(Detection(
                        sku=det.get('sku', 'UNKNOWN'),
                        bbox=det.get('bbox', [0, 0, 0, 0]),
                        conf=det.get('conf', 0.0),
                        label=det.get('class_name', det.get('sku', 'UNKNOWN'))
                    ))

                print(f"✅ CV detection complete: {len(detections)} products detected")
        except Exception as e:
            print(f"⚠️  CV service error: {str(e)}")

        # Step 2: POG Validation (reusing same logic as image upload)
        print(f"📋 Step 2: POG Validation")
        violations = []
        final_violations = []
        slots = []

        try:
            if pog_matcher is None:
                print("⚠️  POG matcher not initialized, skipping validation")
            else:
                db = get_db()
                planogram_query = """
                    SELECT p.planogram_id, p.slots
                    FROM store_planogram_map spm
                    JOIN planograms p ON spm.planogram_id = p.planogram_id
                    WHERE spm.store_id = ? AND spm.category = ?
                    AND (spm.effective_to IS NULL OR spm.effective_to >= DATE('now'))
                """
                planogram_result = db.execute_query(planogram_query, (store_id, "Cereals"))

                if planogram_result:
                    planogram_id = planogram_result[0]['planogram_id']
                    slots_json = planogram_result[0]['slots']
                    slots = json.loads(slots_json) if isinstance(slots_json, str) else slots_json

                    # Convert position formats (same as image upload)
                    for slot in slots:
                        if 'bbox' not in slot:
                            if 'position' in slot and slot['position'] is not None:
                                pos = slot['position']
                                slot['bbox'] = [pos['x'], pos['y'], pos['w'], pos['h']]
                            elif 'x_range' in slot and 'y_range' in slot:
                                x_min, x_max = slot['x_range']
                                y_min, y_max = slot['y_range']
                                slot['bbox'] = [x_min, y_min, x_max - x_min, y_max - y_min]
                        if 'expected_sku' in slot:
                            slot['sku'] = slot['expected_sku']

                    # Match detections to planogram
                    detections_dict = [
                        {'sku': det.sku, 'conf': det.conf, 'bbox': det.bbox}
                        for det in detections
                    ]

                    matching_result = pog_matcher.match_detections_to_planogram(
                        detections_dict,
                        slots,
                        store_id=store_id,
                        category="Cereals"
                    )

                    if matching_result:
                        final_violations = matching_result.get('violations', [])
                        print(f"✅ POG validation complete: {len(final_violations)} violations found")

        except Exception as e:
            print(f"⚠️  POG validation error: {str(e)}")

        # Save to database (same as image upload)
        try:
            db = get_db()

            hints_list = quality_hints if quality_hints else []

            scan_insert_query = """
                INSERT INTO scans (
                    scan_id, store_id, aisle, category, timestamp,
                    image_url, thumbnail_url, quality_status, quality_metrics,
                    quality_hints, total_detections, total_violations, processing_status, shelf_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            db.execute_query(scan_insert_query, (
                scan_id,
                store_id,
                photos,
                photos,
                client_dt_sgt.isoformat(),
                f"/images/{image_filename}",
                f"/images/{image_filename}",
                quality_status.value,
                json.dumps(quality_metrics.dict()),
                json.dumps(hints_list),
                len(detections),
                len(final_violations),
                'COMPLETED',
                shelf_id
            ))
            print(f"✅ Scan saved to database")

            # Save detections (same logic as image upload)
            for idx, detection in enumerate(detections):
                try:
                    detection_id = f"{scan_id}_D{idx+1:03d}"
                    bbox = detection.bbox if detection.bbox else [None, None, None, None]

                    if bbox and bbox[0] is not None and bbox[2] is not None:
                        x1, y1, w, h = bbox
                        bbox_db = [x1, y1, x1 + w, y1 + h]
                    else:
                        bbox_db = [None, None, None, None]

                    slot_id = None
                    if bbox and bbox[0] is not None and slots:
                        slot_id = calculate_slot_id_spatial(bbox, slots)
                    if not slot_id:
                        slot_id = f"slot_{idx+1}"

                    detection_insert_query = """
                        INSERT INTO detections (
                            detection_id, scan_id, sku_id, label, confidence,
                            bbox_x1, bbox_y1, bbox_x2, bbox_y2, slot_id, depth_count
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    depth_count = getattr(detection, 'depth_count', 1)

                    db.execute_query(detection_insert_query, (
                        detection_id,
                        scan_id,
                        detection.sku or 'UNKNOWN',
                        detection.label or detection.sku,
                        detection.conf,
                        bbox_db[0], bbox_db[1], bbox_db[2], bbox_db[3],
                        slot_id,
                        depth_count
                    ))
                except Exception as det_err:
                    print(f"⚠️  Failed to save detection {idx+1}: {str(det_err)}")

            print(f"✅ Saved {len(detections)} detections to database")

            # Save violations (simplified for brevity - same as image upload)
            for idx, violation in enumerate(final_violations):
                try:
                    violation_id = f"{scan_id}_V{idx+1:03d}"
                    slot_id = getattr(violation, 'slot_id', f"slot_{idx+1}")

                    violation_insert_query = """
                        INSERT INTO violations (
                            violation_id, scan_id, violation_type, sku_id, slot_id,
                            severity, product_name, brand, details
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    db.execute_query(violation_insert_query, (
                        violation_id,
                        scan_id,
                        getattr(violation, 'type', 'UNKNOWN'),
                        getattr(violation, 'sku', 'UNKNOWN'),
                        slot_id,
                        getattr(violation, 'severity', 'medium'),
                        getattr(violation, 'product_name', 'Unknown Product'),
                        getattr(violation, 'brand', 'Unknown Brand'),
                        json.dumps(getattr(violation, 'details', {}))
                    ))
                except Exception as vio_err:
                    print(f"⚠️  Failed to save violation {idx+1}: {str(vio_err)}")

            print(f"✅ Saved {len(final_violations)} violations to database")

        except Exception as db_err:
            print(f"⚠️  Database save error: {str(db_err)}")
            # Continue even if DB save fails

        # Return same response format as image upload
        return ImageUploadResponse(
            success=True,
            message="Video processed successfully - best frame extracted and analyzed",
            scan_id=scan_id,
            store_id=store_id,
            photos=photos,
            timestamp=client_dt_sgt.isoformat(),
            file_path=f"/images/{image_filename}",
            detections_count=len(detections),
            violations_count=len(final_violations),
            recommendations_count=0,
            detections=[{'sku': d.sku, 'conf': d.conf, 'label': d.label} for d in detections],
            violations=[],
            recommendations=[],
            total_detections=len(detections),
            total_violations=len(final_violations)
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Video upload error: {str(e)}")
        # Clean up temp video if it exists
        if video_temp_path and video_temp_path.exists():
            try:
                video_temp_path.unlink()
            except:
                pass
        raise HTTPException(status_code=500, detail=f"Video upload failed: {str(e)}")


@app.post("/api/v1/images/check-quality")
async def check_quality(file: UploadFile = File(...)):
    """
    Check image quality in real-time without saving.
    Returns quality metrics for camera preview feedback.
    """
    print(f"🔍 [QUALITY CHECK] Received request, file: {file.filename}, content_type: {file.content_type}")
    try:
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix='.jpg') as temp_file:
            content = await file.read()
            print(f"🔍 [QUALITY CHECK] Read {len(content)} bytes from uploaded file")
            temp_file.write(content)
            temp_path = temp_file.name
            print(f"🔍 [QUALITY CHECK] Saved to temp file: {temp_path}")

        try:
            # Forward to CV service quality check
            # Use environment variable or fallback to 127.0.0.1 for local development
            cv_service_url = os.getenv('CV_SERVICE_URL', 'http://127.0.0.1:8002')
            print(f"🔍 [QUALITY CHECK] CV service URL: {cv_service_url}")

            # Create client with explicit settings to avoid DNS issues
            limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
            async with httpx.AsyncClient(
                timeout=10.0,
                limits=limits,
                http2=False  # Disable HTTP/2
            ) as client:
                with open(temp_path, 'rb') as f:
                    files = {'file': ('image.jpg', f, 'image/jpeg')}
                    print(f"🔍 [QUALITY CHECK] Posting to: {cv_service_url}/quality")
                    response = await client.post(
                        f'{cv_service_url}/quality',
                        files=files
                    )
                    print(f"🔍 [QUALITY CHECK] Response status: {response.status_code}")
                    print(f"🔍 [QUALITY CHECK] Response body: {response.text[:500]}")
                    response.raise_for_status()
                    result = response.json()
                    print(f"🔍 [QUALITY CHECK] Success! Returning result: {result}")
                    return result
        finally:
            # Clean up temp file
            print(f"🔍 [QUALITY CHECK] Cleaning up temp file: {temp_path}")
            os.unlink(temp_path)

    except (httpx.TimeoutException, httpx.ConnectError, httpx.ConnectTimeout) as e:
        print(f"❌ [QUALITY CHECK] Connection/timeout error: {str(e)}")
        # CV service is not running - return fallback response
        return {
            "quality": {
                "status": "fair",
                "message": "Quality check unavailable",
                "metrics": {
                    "blur": 50,
                    "brightness": 50,
                    "glare": 0,
                    "coverage": 85
                },
                "ok": True,
                "issues": []
            }
        }
    except httpx.HTTPError as e:
        import traceback
        print(f"❌ [QUALITY CHECK] HTTP error: {str(e)}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"❌ [QUALITY CHECK] Response status: {e.response.status_code}")
            print(f"❌ [QUALITY CHECK] Response body: {e.response.text[:500]}")
        print(f"❌ [QUALITY CHECK] Traceback:\n{traceback.format_exc()}")
        # Return fallback response instead of raising error - allows capture to proceed
        return {
            "quality": {
                "status": "fair",
                "message": "Quality check unavailable",
                "metrics": {
                    "blur": 50,
                    "brightness": 50,
                    "glare": 0,
                    "coverage": 85
                },
                "ok": True,
                "issues": []
            }
        }
    except Exception as e:
        import traceback
        print(f"❌ [QUALITY CHECK] Unexpected error: {str(e)}")
        print(f"❌ [QUALITY CHECK] Error type: {type(e).__name__}")
        print(f"❌ [QUALITY CHECK] Traceback:\n{traceback.format_exc()}")
        # Return fallback response instead of raising error - allows capture to proceed
        return {
            "quality": {
                "status": "fair",
                "message": "Quality check unavailable",
                "metrics": {
                    "blur": 50,
                    "brightness": 50,
                    "glare": 0,
                    "coverage": 85
                },
                "ok": True,
                "issues": []
            }
        }

@app.get("/api/v1/analytics")
async def get_analytics():
    return {
        "total_shelves": 0,
        "total_products": 0,
        "compliance_rate": 0.0
    }

class ComplianceCheckRequest(BaseModel):
    scan_id: str
    store_id: str
    aisle: str
    detections: List[dict]
    planogram_data: Optional[dict] = None

@app.post("/api/v1/planogram/compliance")
async def check_planogram_compliance(request: ComplianceCheckRequest):
    """
    Check shelf compliance against planogram expectations

    Body parameters:
    - scan_id: Scan identifier
    - store_id: Store identifier (e.g., 'SG001')
    - aisle: Aisle location (e.g., 'Cereals')
    - detections: List of detected products with SKUs and positions
    - planogram_data: Optional planogram layout (if not provided, uses defaults)

    Returns:
    - Compliance report with violations and recommendations
    """
    try:
        # Forward to CV service for planogram checking
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                'http://localhost:8002/planogram/check',
                json=request.dict()
            )
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError as e:
        print(f"Planogram check error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Planogram compliance check failed: {str(e)}")


# ============================================================================
# WEB APP ENDPOINTS
# ============================================================================

@app.get("/api/stores", response_model=List[Store])
async def list_stores(current_user: CurrentUser = Depends(get_current_user)):
    """Get stores accessible to current user"""
    all_stores = mock_db.get_stores()
    accessible_store_ids = current_user.get_accessible_stores()

    if accessible_store_ids is None:  # Regional manager - all stores
        return all_stores

    # Filter to only accessible stores
    return [s for s in all_stores if s.store_id in accessible_store_ids]


@app.get("/api/scans", response_model=ScanListResponse)
async def list_scans(
    store_id: Optional[str] = Query(None, description="Filter by store ID"),
    from_date: Optional[str] = Query(None, alias="from", description="Start date (ISO format)"),
    to_date: Optional[str] = Query(None, alias="to", description="End date (ISO format)"),
    category: Optional[str] = Query(None, description="Filter by category"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get list of scans with optional filtering

    Query parameters:
    - store_id: Filter by store (e.g., 'SG001')
    - from: Start date in ISO format
    - to: End date in ISO format
    - category: Filter by category (e.g., 'Snacks', 'Beverages')
    """
    try:
        # Get accessible stores for filtering
        accessible_stores = current_user.get_accessible_stores()

        # If user specified a store_id, verify they have access
        if store_id:
            await verify_store_access(store_id, current_user)

        scans = mock_db.get_scans(
            store_id=store_id,
            from_date=from_date,
            to_date=to_date,
            category=category
        )

        # Filter scans to only accessible stores
        if accessible_stores is not None:
            scans = [s for s in scans if s.store_id in accessible_stores]

        return ScanListResponse(
            scans=scans,
            total=len(scans)
        )
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error fetching scans: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch scans: {str(e)}")


@app.get("/api/scans/{scan_id}", response_model=Scan)
async def get_scan_detail(scan_id: str, current_user: CurrentUser = Depends(get_current_user)):
    """
    Get detailed information about a specific scan

    Returns:
    - Full scan details including detections, violations, and quality metrics
    """
    scan = mock_db.get_scan_by_id(scan_id)

    if not scan:
        raise HTTPException(status_code=404, detail=f"Scan {scan_id} not found")

    # Verify user has access to this scan's store
    await verify_store_access(scan.store_id, current_user)

    return scan


@app.get("/api/actions", response_model=ActionListResponse)
async def list_actions(
    store_id: Optional[str] = Query(None, description="Filter by store ID"),
    status: Optional[str] = Query(None, description="Filter by status (PENDING, IN_PROGRESS, DONE)"),
    priority: Optional[str] = Query(None, description="Filter by priority (HIGH, MEDIUM, LOW)"),
    action_type: Optional[str] = Query(None, description="Filter by action type"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get list of actions with optional filtering

    Query parameters:
    - store_id: Filter by store (e.g., 'SG001')
    - status: Filter by status (PENDING, IN_PROGRESS, DONE, CANCELLED)
    - priority: Filter by priority (HIGH, MEDIUM, LOW)
    - action_type: Filter by action type (RESTOCK, MOVE, etc.)
    """
    try:
        # Get accessible stores for filtering
        accessible_stores = current_user.get_accessible_stores()

        # If user specified a store_id, verify they have access
        if store_id:
            await verify_store_access(store_id, current_user)

        actions = mock_db.get_actions(
            store_id=store_id,
            status=status,
            priority=priority,
            action_type=action_type
        )

        # Filter actions to only accessible stores
        if accessible_stores is not None:
            actions = [a for a in actions if a.store_id in accessible_stores]

        return ActionListResponse(
            actions=actions,
            total=len(actions)
        )
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error fetching actions: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch actions: {str(e)}")


@app.patch("/api/actions/{action_id}", response_model=Action)
async def update_action(
    action_id: str,
    request: UpdateActionRequest,
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Update an action's status or completion details

    Body parameters:
    - status: New status (PENDING, IN_PROGRESS, DONE, CANCELLED)
    - completed_by: User who completed the action
    - completed_at: Completion timestamp (ISO format)
    """
    try:
        # First, get the action to check its store
        action = mock_db.get_action_by_id(action_id)
        if not action:
            raise HTTPException(status_code=404, detail=f"Action {action_id} not found")

        # Verify user has access to this action's store
        await verify_store_access(action.store_id, current_user)

        # Build updates dict
        updates = {}
        if request.status is not None:
            updates["status"] = request.status
        if request.completed_by is not None:
            updates["completed_by"] = request.completed_by
        if request.completed_at is not None:
            updates["completed_at"] = request.completed_at

        updated_action = mock_db.update_action(action_id, updates)

        print(f"Action {action_id} updated: {updates}")
        return updated_action

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error updating action: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update action: {str(e)}")


@app.post("/api/actions/bulk-update")
async def bulk_update_actions(
    request: BulkUpdateActionsRequest,
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Update multiple actions at once

    Body parameters:
    - action_ids: List of action IDs to update
    - status: New status to apply
    - completed_by: User who completed the actions
    - completed_at: Completion timestamp (ISO format)
    """
    try:
        # Verify user has access to all actions' stores
        for action_id in request.action_ids:
            action = mock_db.get_action_by_id(action_id)
            if action:
                await verify_store_access(action.store_id, current_user)

        # Build updates dict
        updates = {}
        if request.status is not None:
            updates["status"] = request.status
        if request.completed_by is not None:
            updates["completed_by"] = request.completed_by
        if request.completed_at is not None:
            updates["completed_at"] = request.completed_at

        updated_count = mock_db.bulk_update_actions(request.action_ids, updates)

        print(f"Bulk updated {updated_count} actions: {updates}")

        return {
            "success": True,
            "updated_count": updated_count,
            "action_ids": request.action_ids
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error in bulk update: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to bulk update actions: {str(e)}")


# Mount static files AFTER all routes (important for FastAPI)
app.mount("/images", StaticFiles(directory=str(UPLOAD_DIR)), name="images")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
