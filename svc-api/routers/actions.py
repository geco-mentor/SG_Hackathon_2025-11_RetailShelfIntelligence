"""
Actions Router
Handles action items, updates, and analytics
"""
import json
import ast
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, Depends, Form
from database import Database, get_db
from auth import CurrentUser, get_current_user, verify_store_access
from timezone_utils import now_sgt, now_sgt_iso

router = APIRouter(prefix="/actions", tags=["actions"])


# ============================================================================
# ACTIONS ENDPOINTS
# ============================================================================

@router.get("")
async def get_actions(
    store_id: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    action_type: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get actions with optional filters

    Query parameters:
    - store_id: Filter by store
    - status: Filter by status (OPEN, IN_PROGRESS, DONE)
    - action_type: Filter by action type
    - priority: Filter by priority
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

        if status:
            where_clauses.append("status = ?")
            params.append(status)

        if action_type:
            where_clauses.append("action_type = ?")
            params.append(action_type)

        if priority:
            where_clauses.append("priority = ?")
            params.append(priority)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        # Get total count
        count_query = f"SELECT COUNT(*) as total FROM actions WHERE 1=1 {where_str}"
        count_result = db.execute_one(count_query, tuple(params) if params else None)
        total = count_result['total']

        # Get actions
        query = f"""
            SELECT *
            FROM actions
            WHERE 1=1 {where_str}
            ORDER BY created_at DESC
            LIMIT ? OFFSET ?
        """
        params.extend([limit, offset])
        actions = db.execute_query(query, tuple(params))

        # Parse JSON details
        for action in actions:
            action['details'] = json.loads(action['details']) if action['details'] else {}

        return {
            "actions": actions,
            "total": total,
            "limit": limit,
            "offset": offset
        }

    except Exception as e:
        print(f"❌ Get actions error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch actions: {str(e)}")


@router.patch("/{action_id}")
async def update_action(
    action_id: str,
    update_data: dict,
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """Update action status"""
    try:
        # Check if action exists and verify access
        check_query = "SELECT action_id, store_id FROM actions WHERE action_id = ?"
        existing = db.execute_one(check_query, (action_id,))

        if not existing:
            raise HTTPException(status_code=404, detail="Action not found")

        # Verify user can access this action's store
        await verify_store_access(current_user, existing['store_id'])

        update_fields = []
        params = []

        # Extract status from request body
        status = update_data.get('status')
        completed_by = update_data.get('completed_by')

        if status:
            update_fields.append("status = ?")
            params.append(status)

            if status == "DONE":
                update_fields.append("completed_at = ?")
                params.append(now_sgt_iso())

                if completed_by:
                    update_fields.append("completed_by = ?")
                    params.append(completed_by)

        if not update_fields:
            raise HTTPException(status_code=400, detail="No fields to update")

        params.append(action_id)
        update_query = f"""
            UPDATE actions
            SET {', '.join(update_fields)}
            WHERE action_id = ?
        """

        with db.get_cursor() as cursor:
            cursor.execute(update_query, tuple(params))

        return {"action_id": action_id, "message": "Action updated successfully"}

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Update action error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update action: {str(e)}")


@router.get("/daily")
async def get_actions_by_day(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    action_type: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get actions grouped by day with details

    Query parameters:
    - store_id: Filter by store (optional)
    - from_date: Start date (YYYY-MM-DD) (optional)
    - to_date: End date (YYYY-MM-DD) (optional)
    - status: Filter by status (OPEN, IN_PROGRESS, DONE) (optional)
    - action_type: Filter by action type (optional)
    - priority: Filter by priority (High, Medium, Low) (optional)

    Returns actions grouped by date with summary counts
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

        if from_date:
            where_clauses.append("DATE(created_at) >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(created_at) <= ?")
            params.append(to_date)

        if status:
            where_clauses.append("status = ?")
            params.append(status)

        if action_type:
            where_clauses.append("action_type = ?")
            params.append(action_type)

        if priority:
            where_clauses.append("priority = ?")
            params.append(priority)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        # Get actions grouped by day
        query = f"""
            SELECT
                DATE(created_at) as date,
                COUNT(*) as total_actions,
                SUM(CASE WHEN status = 'OPEN' THEN 1 ELSE 0 END) as open_count,
                SUM(CASE WHEN status = 'IN_PROGRESS' THEN 1 ELSE 0 END) as in_progress_count,
                SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as done_count,
                SUM(CASE WHEN priority = 'High' THEN 1 ELSE 0 END) as high_priority_count,
                SUM(CASE WHEN priority = 'Medium' THEN 1 ELSE 0 END) as medium_priority_count,
                SUM(CASE WHEN priority = 'Low' THEN 1 ELSE 0 END) as low_priority_count
            FROM actions
            WHERE 1=1 {where_str}
            GROUP BY DATE(created_at)
            ORDER BY DATE(created_at) DESC
        """

        daily_summary = db.execute_query(query, tuple(params) if params else None)

        # For each date, get the actual actions
        result = []
        for day in daily_summary:
            date_str = day['date']

            # Get actions for this specific date
            actions_query = f"""
                SELECT *
                FROM actions
                WHERE DATE(created_at) = ? {where_str}
                ORDER BY priority DESC, created_at DESC
            """
            actions_params = [date_str]
            if params:
                actions_params.extend(params)

            actions = db.execute_query(actions_query, tuple(actions_params))

            # Parse JSON details for each action
            for action in actions:
                if action['details']:
                    try:
                        action['details'] = json.loads(action['details'])
                    except json.JSONDecodeError:
                        # Handle Python dict format (single quotes)
                        try:
                            action['details'] = ast.literal_eval(action['details'])
                        except (ValueError, SyntaxError):
                            action['details'] = {}
                else:
                    action['details'] = {}

            result.append({
                "date": date_str,
                "summary": {
                    "total": day['total_actions'],
                    "open": day['open_count'],
                    "in_progress": day['in_progress_count'],
                    "done": day['done_count'],
                    "high_priority": day['high_priority_count'],
                    "medium_priority": day['medium_priority_count'],
                    "low_priority": day['low_priority_count']
                },
                "actions": actions
            })

        return {
            "days": result,
            "total_days": len(result)
        }

    except Exception as e:
        print(f"❌ Get actions by day error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch actions by day: {str(e)}")


@router.get("/by-type")
async def get_actions_by_type(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get actions grouped by type with counts

    Query parameters:
    - store_id: Filter by store (optional)
    - from_date: Start date (YYYY-MM-DD) (optional)
    - to_date: End date (YYYY-MM-DD) (optional)
    - status: Filter by status (OPEN, IN_PROGRESS, DONE) (optional)

    Returns actions grouped by action type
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

        if from_date:
            where_clauses.append("DATE(created_at) >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(created_at) <= ?")
            params.append(to_date)

        if status:
            where_clauses.append("status = ?")
            params.append(status)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT
                action_type,
                COUNT(*) as total,
                SUM(CASE WHEN status = 'OPEN' THEN 1 ELSE 0 END) as open,
                SUM(CASE WHEN status = 'IN_PROGRESS' THEN 1 ELSE 0 END) as in_progress,
                SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as done,
                SUM(CASE WHEN priority = 'High' THEN 1 ELSE 0 END) as high_priority,
                SUM(CASE WHEN priority = 'Medium' THEN 1 ELSE 0 END) as medium_priority,
                SUM(CASE WHEN priority = 'Low' THEN 1 ELSE 0 END) as low_priority
            FROM actions
            WHERE 1=1 {where_str}
            GROUP BY action_type
            ORDER BY total DESC
        """

        results = db.execute_query(query, tuple(params) if params else None)

        return {
            "by_type": results,
            "total_types": len(results)
        }

    except Exception as e:
        print(f"❌ Get actions by type error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch actions by type: {str(e)}")


@router.get("/compliance")
async def get_compliance_metrics(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get compliance metrics and statistics

    Query parameters:
    - store_id: Filter by store (optional)
    - from_date: Start date (YYYY-MM-DD) (optional)
    - to_date: End date (YYYY-MM-DD) (optional)

    Returns compliance scores and violation statistics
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
                where_clauses.append("s.store_id = ?")
                params.append(store_id)
            else:
                # Filter to user's accessible stores
                if len(accessible_stores) == 1:
                    where_clauses.append("s.store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"s.store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            # Regional manager - can access all stores
            if store_id:
                where_clauses.append("s.store_id = ?")
                params.append(store_id)

        if from_date:
            where_clauses.append("DATE(s.timestamp) >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(s.timestamp) <= ?")
            params.append(to_date)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        # Get overall compliance metrics (SCAN-LEVEL: % of scans with all actions resolved)
        # This matches the dashboard KPI calculation
        query = f"""
            SELECT
                COUNT(DISTINCT s.scan_id) as total_scans,
                SUM(s.total_violations) as total_violations,
                SUM(s.total_detections) as total_detections,
                COUNT(DISTINCT CASE
                    WHEN (SELECT COUNT(*) FROM actions a
                          WHERE a.scan_id = s.scan_id
                          AND a.status IN ('OPEN', 'IN_PROGRESS')) = 0
                    THEN s.scan_id
                END) as compliant_scans,
                COUNT(DISTINCT CASE
                    WHEN (SELECT COUNT(*) FROM actions a
                          WHERE a.scan_id = s.scan_id
                          AND a.status IN ('OPEN', 'IN_PROGRESS')) > 0
                    THEN s.scan_id
                END) as non_compliant_scans
            FROM scans s
            WHERE 1=1 {where_str}
        """

        metrics = db.execute_query(query, tuple(params) if params else None)
        result = metrics[0] if metrics else {
            'total_scans': 0,
            'total_violations': 0,
            'total_detections': 0,
            'compliant_scans': 0,
            'non_compliant_scans': 0
        }

        # Calculate scan-level compliance score
        total_scans = result['total_scans'] or 0
        compliant_scans = result['compliant_scans'] or 0
        compliance_score = round((compliant_scans / total_scans * 100) if total_scans > 0 else 0, 1)

        # Get restock compliance (RESTOCK action type)
        restock_query = f"""
            SELECT
                COUNT(*) as total_restock,
                SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_restock
            FROM actions a
            INNER JOIN scans s ON a.scan_id = s.scan_id
            WHERE a.action_type = 'RESTOCK' {where_str}
        """
        restock_result = db.execute_one(restock_query, tuple(params) if params else None)
        total_restock = restock_result['total_restock'] or 0
        completed_restock = restock_result['completed_restock'] or 0
        restock_compliance = round((completed_restock / total_restock * 100) if total_restock > 0 else 0, 1)

        # Get planogram compliance (MOVE, REPOSITION, REMOVE_OR_RELOCATE, ADD_FACINGS)
        planogram_query = f"""
            SELECT
                COUNT(*) as total_planogram,
                SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_planogram
            FROM actions a
            INNER JOIN scans s ON a.scan_id = s.scan_id
            WHERE a.action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') {where_str}
        """
        planogram_result = db.execute_one(planogram_query, tuple(params) if params else None)
        total_planogram = planogram_result['total_planogram'] or 0
        completed_planogram = planogram_result['completed_planogram'] or 0
        planogram_compliance = round((completed_planogram / total_planogram * 100) if total_planogram > 0 else 0, 1)

        # Get violation breakdown by type
        violation_query = f"""
            SELECT
                v.violation_type,
                COUNT(*) as count,
                v.severity
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            WHERE 1=1 {where_str}
            GROUP BY v.violation_type, v.severity
            ORDER BY count DESC
        """

        violations_by_type = db.execute_query(violation_query, tuple(params) if params else None)

        return {
            "compliance_score": compliance_score,
            "restock_compliance": restock_compliance,
            "planogram_compliance": planogram_compliance,
            "total_scans": total_scans,
            "total_violations": result['total_violations'] or 0,
            "total_detections": result['total_detections'] or 0,
            "compliant_scans": compliant_scans,
            "non_compliant_scans": result['non_compliant_scans'] or 0,
            "violations_by_type": violations_by_type
        }

    except Exception as e:
        print(f"❌ Get compliance metrics error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch compliance metrics: {str(e)}")


@router.post("", status_code=201)
async def create_action(
    action_id: str = Form(...),
    scan_id: str = Form(...),
    store_id: str = Form(...),
    aisle: str = Form(...),
    action_type: str = Form(...),
    priority: str = Form(...),
    status: str = Form(...),
    sku_id: str = Form(...),
    slot_id: str = Form(...),
    description: str = Form(...),
    details: str = Form(...),
    due_by: str = Form(...),
    qty_estimate: Optional[str] = Form(None),
    needed: Optional[str] = Form(None),
    from_slot: Optional[str] = Form(None),
    to_slot: Optional[str] = Form(None),
    completed_at: Optional[str] = Form(None),
    completed_by: Optional[str] = Form(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Create a new action record

    Form parameters:
    - action_id: Unique action identifier
    - scan_id: Associated scan ID
    - store_id: Store identifier
    - aisle: Aisle location
    - action_type: Type of action (RESTOCK, MOVE, etc.)
    - priority: Priority (High, Medium, Low)
    - status: Status (OPEN, IN_PROGRESS, DONE)
    - sku_id: Product SKU
    - slot_id: Shelf position
    - description: Action description
    - details: JSON string with additional details
    - due_by: Due date (ISO format)
    - qty_estimate: Optional quantity for restock
    - needed: Optional count for add facings
    - from_slot: Optional source slot for moves
    - to_slot: Optional destination slot for moves
    - completed_at: Optional completion timestamp
    - completed_by: Optional completion user
    """
    try:
        # Verify user can create actions for this store
        await verify_store_access(store_id, current_user)
        insert_query = """
            INSERT INTO actions (
                action_id, scan_id, store_id, aisle, action_type, priority, status,
                sku_id, slot_id, description, details, qty_estimate, needed,
                from_slot, to_slot, due_by, completed_at, completed_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """

        with db.get_cursor() as cursor:
            cursor.execute(insert_query, (
                action_id, scan_id, store_id, aisle, action_type, priority, status,
                sku_id, slot_id, description, details,
                int(qty_estimate) if qty_estimate else None,
                int(needed) if needed else None,
                from_slot, to_slot, due_by, completed_at, completed_by
            ))

        return {"action_id": action_id, "message": "Action created successfully"}

    except Exception as e:
        print(f"❌ Create action error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create action: {str(e)}")
