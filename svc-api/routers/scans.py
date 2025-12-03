"""
Scans Router
Handles scan records, violations, detections, and recommendations
"""
import json
import ast
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Depends, Form
from database import Database, get_db
from auth import CurrentUser, get_current_user, verify_store_access

router = APIRouter(tags=["scans"])


# ============================================================================
# SCANS ENDPOINTS
# ============================================================================

@router.get("/scans")
async def get_scans(
    store_id: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None, alias="from"),
    to_date: Optional[str] = Query(None, alias="to"),
    quality_status: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get scans with optional filters

    Query parameters:
    - store_id: Filter by store
    - category: Filter by category
    - from: Start date (YYYY-MM-DD)
    - to: End date (YYYY-MM-DD)
    - quality_status: Filter by quality status
    - limit: Max results (default 50, max 200)
    - offset: Pagination offset
    """
    try:
        where_clauses = []
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            # User has limited store access
            if store_id:
                # Verify user can access the requested store
                await verify_store_access(store_id, current_user)
                where_clauses.append("store_id = ?")
                params.append(store_id)
            else:
                # Filter to user's accessible stores
                if len(accessible_stores) == 1:
                    where_clauses.append("store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            # Regional manager - can access all stores
            if store_id:
                where_clauses.append("store_id = ?")
                params.append(store_id)

        if category:
            where_clauses.append("category = ?")
            params.append(category)

        if from_date:
            where_clauses.append("DATE(timestamp, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(timestamp, 'localtime') <= ?")
            params.append(to_date)

        if quality_status:
            where_clauses.append("quality_status = ?")
            params.append(quality_status)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        # Get total count
        count_query = f"SELECT COUNT(*) as total FROM scans WHERE 1=1 {where_str}"
        count_result = db.execute_one(count_query, tuple(params) if params else None)
        total = count_result['total']

        # Get scans
        query = f"""
            SELECT *
            FROM scans
            WHERE 1=1 {where_str}
            ORDER BY timestamp DESC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        scans = db.execute_query(query, tuple(params))

        # Parse JSON fields and add action status counts
        for scan in scans:
            # Handle both JSON and Python literal formats
            if scan['quality_metrics']:
                try:
                    scan['quality_metrics'] = json.loads(scan['quality_metrics'])
                except json.JSONDecodeError:
                    # Try parsing as Python literal (in case it's saved as str(dict))
                    try:
                        scan['quality_metrics'] = ast.literal_eval(scan['quality_metrics'])
                    except (ValueError, SyntaxError):
                        scan['quality_metrics'] = None
            else:
                scan['quality_metrics'] = None

            if scan['quality_hints']:
                try:
                    scan['quality_hints'] = json.loads(scan['quality_hints'])
                except json.JSONDecodeError:
                    try:
                        scan['quality_hints'] = ast.literal_eval(scan['quality_hints'])
                    except (ValueError, SyntaxError):
                        scan['quality_hints'] = []
            else:
                scan['quality_hints'] = []

            # Get action status counts for this scan
            action_counts_query = """
                SELECT
                    COUNT(*) as total_actions,
                    SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as completed_actions,
                    SUM(CASE WHEN status IN ('OPEN', 'IN_PROGRESS') THEN 1 ELSE 0 END) as pending_actions
                FROM actions
                WHERE scan_id = ?
            """
            action_counts = db.execute_one(action_counts_query, (scan['scan_id'],))
            scan['total_actions'] = action_counts['total_actions'] or 0
            scan['completed_actions'] = action_counts['completed_actions'] or 0
            scan['pending_actions'] = action_counts['pending_actions'] or 0

        return {
            "scans": scans,
            "total": total,
            "limit": limit,
            "offset": offset
        }

    except Exception as e:
        print(f"❌ Get scans error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch scans: {str(e)}")


@router.get("/scans/{scan_id}")
async def get_scan_detail(
    scan_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """Get scan details including violations"""
    try:
        # Get scan
        scan_query = "SELECT * FROM scans WHERE scan_id = ?"
        scan = db.execute_one(scan_query, (scan_id,))

        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found")

        # Verify user can access this scan's store
        await verify_store_access(scan['store_id'], current_user)

        # Parse JSON fields
        # Handle both JSON and Python literal formats for quality_metrics
        if scan['quality_metrics']:
            try:
                scan['quality_metrics'] = json.loads(scan['quality_metrics'])
            except json.JSONDecodeError:
                try:
                    scan['quality_metrics'] = ast.literal_eval(scan['quality_metrics'])
                except (ValueError, SyntaxError):
                    scan['quality_metrics'] = None
        else:
            scan['quality_metrics'] = None

        # Handle both JSON and Python literal formats for quality_hints
        if scan['quality_hints']:
            try:
                scan['quality_hints'] = json.loads(scan['quality_hints'])
            except json.JSONDecodeError:
                try:
                    scan['quality_hints'] = ast.literal_eval(scan['quality_hints'])
                except (ValueError, SyntaxError):
                    scan['quality_hints'] = []
        else:
            scan['quality_hints'] = []

        # Get violations
        violations_query = "SELECT * FROM violations WHERE scan_id = ?"
        violations = db.execute_query(violations_query, (scan_id,))

        # Parse violation details
        for v in violations:
            if v['details']:
                try:
                    v['details'] = json.loads(v['details'])
                except json.JSONDecodeError:
                    try:
                        v['details'] = ast.literal_eval(v['details'])
                    except (ValueError, SyntaxError):
                        v['details'] = {}
            else:
                v['details'] = {}

        scan['violations'] = violations

        # Get detections
        detections_query = "SELECT * FROM detections WHERE scan_id = ? ORDER BY confidence DESC"
        detections = db.execute_query(detections_query, (scan_id,))

        # Format detections for frontend
        scan['detections'] = [
            {
                'sku': d['sku_id'],
                'label': d['label'],
                'conf': d['confidence'],
                'bbox': [d['bbox_x1'], d['bbox_y1'], d['bbox_x2'], d['bbox_y2']] if d['bbox_x1'] is not None else None,
                'slot_id': d['slot_id']
            }
            for d in detections
        ]

        # Get recommendations
        recommendations_query = "SELECT * FROM recommendations WHERE scan_id = ? ORDER BY priority DESC, created_at ASC"
        recommendations = db.execute_query(recommendations_query, (scan_id,))

        # Parse recommendation details
        for rec in recommendations:
            if rec['details']:
                try:
                    rec['details'] = json.loads(rec['details'])
                except json.JSONDecodeError:
                    rec['details'] = {}
            else:
                rec['details'] = {}

        scan['recommendations'] = recommendations

        return scan

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Get scan detail error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch scan: {str(e)}")


@router.post("/scans", status_code=201)
async def create_scan(
    scan_id: str = Form(...),
    store_id: str = Form(...),
    aisle: str = Form(...),
    category: str = Form(...),
    timestamp: str = Form(...),
    image_url: str = Form(...),
    thumbnail_url: Optional[str] = Form(None),
    quality_status: str = Form("GOOD"),
    quality_metrics: Optional[str] = Form(None),
    quality_hints: Optional[str] = Form(None),
    total_detections: int = Form(0),
    total_violations: int = Form(0),
    processing_status: str = Form("COMPLETED"),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """Create a new scan"""
    try:
        # Verify user can create scans for this store
        await verify_store_access(store_id, current_user)
        query = """
            INSERT INTO scans (
                scan_id, store_id, aisle, category, timestamp,
                image_url, thumbnail_url, quality_status, quality_metrics,
                quality_hints, total_detections, total_violations, processing_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        with db.get_cursor() as cursor:
            cursor.execute(query, (
                scan_id, store_id, aisle, category, timestamp,
                image_url, thumbnail_url, quality_status, quality_metrics,
                quality_hints, total_detections, total_violations, processing_status
            ))

        return {"scan_id": scan_id, "message": "Scan created successfully"}

    except Exception as e:
        print(f"❌ Create scan error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create scan: {str(e)}")


# ============================================================================
# VIOLATIONS ENDPOINTS
# ============================================================================

@router.post("/violations", status_code=201)
async def create_violation(
    violation_id: str = Form(...),
    scan_id: str = Form(...),
    violation_type: str = Form(...),
    sku_id: str = Form(...),
    slot_id: str = Form(...),
    severity: str = Form(...),
    product_name: str = Form(...),
    brand: str = Form(...),
    details: str = Form(...),
    db: Database = Depends(get_db)
):
    """
    Create a new violation record

    Form parameters:
    - violation_id: Unique violation identifier
    - scan_id: Associated scan ID
    - violation_type: Type of violation
    - sku_id: Product SKU
    - slot_id: Shelf position
    - severity: Violation severity (low/medium/high)
    - product_name: Product name
    - brand: Brand name
    - details: JSON string with additional details
    """
    try:
        insert_query = """
            INSERT INTO violations (
                violation_id, scan_id, violation_type, sku_id, slot_id,
                severity, product_name, brand, details
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        with db.get_cursor() as cursor:
            cursor.execute(insert_query, (
                violation_id, scan_id, violation_type, sku_id, slot_id,
                severity, product_name, brand, details
            ))

        return {"violation_id": violation_id, "message": "Violation created successfully"}

    except Exception as e:
        print(f"❌ Create violation error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create violation: {str(e)}")


# ============================================================================
# DETECTIONS ENDPOINTS
# ============================================================================

@router.post("/detections", status_code=201)
async def create_detection(
    detection_id: str = Form(...),
    scan_id: str = Form(...),
    sku_id: str = Form(None),
    label: str = Form(...),
    confidence: float = Form(...),
    bbox_x1: float = Form(None),
    bbox_y1: float = Form(None),
    bbox_x2: float = Form(None),
    bbox_y2: float = Form(None),
    slot_id: str = Form(None),
    depth_count: int = Form(1),
    db: Database = Depends(get_db)
):
    """
    Create a new detection record

    Form parameters:
    - detection_id: Unique detection identifier
    - scan_id: Associated scan ID
    - sku_id: Product SKU (optional)
    - label: Detection label/class name
    - confidence: Detection confidence (0.0-1.0)
    - bbox_x1, bbox_y1, bbox_x2, bbox_y2: Bounding box coordinates (optional)
    - slot_id: Mapped slot position (optional)
    - depth_count: Number of products stacked in depth (default: 1)
    """
    try:
        insert_query = """
            INSERT INTO detections (
                detection_id, scan_id, sku_id, label, confidence,
                bbox_x1, bbox_y1, bbox_x2, bbox_y2, slot_id, depth_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        with db.get_cursor() as cursor:
            cursor.execute(insert_query, (
                detection_id, scan_id, sku_id, label, confidence,
                bbox_x1, bbox_y1, bbox_x2, bbox_y2, slot_id, depth_count
            ))

        return {"detection_id": detection_id, "message": "Detection created successfully"}

    except Exception as e:
        print(f"❌ Create detection error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create detection: {str(e)}")


# ============================================================================
# RECOMMENDATIONS ENDPOINTS
# ============================================================================

@router.post("/recommendations", status_code=201)
async def create_recommendation(
    recommendation_id: str = Form(...),
    scan_id: str = Form(...),
    type: str = Form(...),
    priority: str = Form(...),
    sku_id: str = Form(None),
    product_name: str = Form(None),
    action: str = Form(...),
    details: str = Form(None),
    db: Database = Depends(get_db)
):
    """
    Create a new recommendation record

    Form parameters:
    - recommendation_id: Unique recommendation identifier
    - scan_id: Associated scan ID
    - type: Recommendation type (RESTOCK, MOVE, REMOVE, etc.)
    - priority: Priority level (high, medium, low)
    - sku_id: Product SKU (optional)
    - product_name: Product name (optional)
    - action: Human-readable action description
    - details: JSON string with additional context (optional)
    """
    try:
        insert_query = """
            INSERT INTO recommendations (
                recommendation_id, scan_id, type, priority, sku_id,
                product_name, action, details
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """

        with db.get_cursor() as cursor:
            cursor.execute(insert_query, (
                recommendation_id, scan_id, type, priority, sku_id,
                product_name, action, details
            ))

        return {"recommendation_id": recommendation_id, "message": "Recommendation created successfully"}

    except Exception as e:
        print(f"❌ Create recommendation error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create recommendation: {str(e)}")
