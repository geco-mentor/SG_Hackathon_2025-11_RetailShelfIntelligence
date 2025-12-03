"""
Analytics Router
Handles KPIs, trends, and analytics dashboards
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from database import Database, get_db
from auth import CurrentUser, get_current_user, verify_store_access

router = APIRouter(prefix="/analytics", tags=["analytics"])


# ============================================================================
# ANALYTICS ENDPOINTS
# ============================================================================

@router.get("/kpis")
async def get_analytics_kpis(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get KPI metrics for dashboard cards

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns:
    - total_actions: Total number of actions
    - pending_actions: Actions with status OPEN or IN_PROGRESS
    - completed_actions: Actions with status DONE
    - compliance_score: Percentage of scans without violations (overall)
    - restock_compliance: Percentage of RESTOCK actions completed
    - planogram_compliance: Percentage of planogram actions (MOVE, REMOVE_OR_RELOCATE, ADD_FACINGS) completed
    """
    try:
        # Build WHERE clauses
        where_actions = []
        where_scans = []
        params_actions = []
        params_scans = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            # User has limited store access
            if store_id:
                # Verify user can access the requested store
                await verify_store_access(store_id, current_user)
                where_actions.append("s.store_id = ?")
                params_actions.append(store_id)
                where_scans.append("s.store_id = ?")
                params_scans.append(store_id)
            else:
                # Filter to user's accessible stores
                if len(accessible_stores) == 1:
                    where_actions.append("s.store_id = ?")
                    params_actions.append(accessible_stores[0])
                    where_scans.append("s.store_id = ?")
                    params_scans.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_actions.append(f"s.store_id IN ({placeholders})")
                    params_actions.extend(accessible_stores)
                    where_scans.append(f"s.store_id IN ({placeholders})")
                    params_scans.extend(accessible_stores)
        else:
            # Regional manager - can access all stores
            if store_id:
                where_actions.append("s.store_id = ?")
                params_actions.append(store_id)
                where_scans.append("s.store_id = ?")
                params_scans.append(store_id)

        if from_date:
            where_actions.append("DATE(s.timestamp, 'localtime') >= ?")
            params_actions.append(from_date)
            where_scans.append("DATE(s.timestamp, 'localtime') >= ?")
            params_scans.append(from_date)

        if to_date:
            where_actions.append("DATE(s.timestamp, 'localtime') <= ?")
            params_actions.append(to_date)
            where_scans.append("DATE(s.timestamp, 'localtime') <= ?")
            params_scans.append(to_date)

        where_actions_str = " AND " + " AND ".join(where_actions) if where_actions else ""
        where_scans_str = " AND " + " AND ".join(where_scans) if where_scans else ""

        # Query actions metrics (join with scans to filter by scan timestamp)
        actions_query = f"""
            SELECT
                COUNT(*) as total_actions,
                SUM(CASE WHEN a.status IN ('OPEN', 'IN_PROGRESS') THEN 1 ELSE 0 END) as pending_actions,
                SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_actions
            FROM actions a
            INNER JOIN scans s ON a.scan_id = s.scan_id
            WHERE 1=1 {where_actions_str}
        """

        actions_result = db.execute_one(actions_query, tuple(params_actions) if params_actions else None)

        # Get action counts directly from actions table
        total_actions = actions_result['total_actions'] or 0
        pending_actions = actions_result['pending_actions'] or 0
        completed_actions = actions_result['completed_actions'] or 0

        # Query compliance score (% of scans with no pending violations)
        # A scan is compliant if it has no pending actions (all violations resolved)
        compliance_query = f"""
            SELECT
                COUNT(DISTINCT s.scan_id) as total_scans,
                COUNT(DISTINCT CASE
                    WHEN (SELECT COUNT(*) FROM actions a
                          WHERE a.scan_id = s.scan_id
                          AND a.status IN ('OPEN', 'IN_PROGRESS')) = 0
                    THEN s.scan_id
                END) as compliant_scans
            FROM scans s
            WHERE 1=1 {where_scans_str}
        """

        compliance_result = db.execute_one(compliance_query, tuple(params_scans) if params_scans else None)

        # Calculate compliance score
        total_scans = compliance_result['total_scans'] or 0
        compliant_scans = compliance_result['compliant_scans'] or 0
        compliance_score = round((compliant_scans / total_scans * 100) if total_scans > 0 else 0, 1)

        # Query restock compliance (RESTOCK action type)
        restock_compliance_query = f"""
            SELECT
                COUNT(*) as total_restock_actions,
                SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_restock_actions
            FROM actions a
            INNER JOIN scans s ON a.scan_id = s.scan_id
            WHERE a.action_type = 'RESTOCK' {where_actions_str}
        """

        restock_result = db.execute_one(restock_compliance_query, tuple(params_actions) if params_actions else None)
        total_restock = restock_result['total_restock_actions'] or 0
        completed_restock = restock_result['completed_restock_actions'] or 0
        restock_compliance = round((completed_restock / total_restock * 100) if total_restock > 0 else 0, 1)

        # Query planogram compliance (MOVE, REPOSITION, REMOVE_OR_RELOCATE, ADD_FACINGS action types)
        planogram_compliance_query = f"""
            SELECT
                COUNT(*) as total_planogram_actions,
                SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_planogram_actions
            FROM actions a
            INNER JOIN scans s ON a.scan_id = s.scan_id
            WHERE a.action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') {where_actions_str}
        """

        planogram_result = db.execute_one(planogram_compliance_query, tuple(params_actions) if params_actions else None)
        total_planogram = planogram_result['total_planogram_actions'] or 0
        completed_planogram = planogram_result['completed_planogram_actions'] or 0
        planogram_compliance = round((completed_planogram / total_planogram * 100) if total_planogram > 0 else 0, 1)

        result = {
            "total_actions": total_actions,
            "pending_actions": pending_actions,
            "completed_actions": completed_actions,
            "compliance_score": compliance_score,
            "restock_compliance": restock_compliance,
            "planogram_compliance": planogram_compliance
        }

        print(f"📊 KPI Data calculated: {result}")
        print(f"   Restock: {completed_restock}/{total_restock} = {restock_compliance}%")
        print(f"   Planogram: {completed_planogram}/{total_planogram} = {planogram_compliance}%")

        return result

    except Exception as e:
        print(f"❌ Analytics KPIs error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch KPIs: {str(e)}")


@router.get("/trends")
async def get_analytics_trends(
    store_id: Optional[str] = Query(None),
    days: int = Query(7, ge=1, le=30),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get daily action trends for the last N days

    Query parameters:
    - store_id: Optional filter by store
    - days: Number of days to include (default 7, max 30)

    Returns list of:
    - date: Date string (YYYY-MM-DD)
    - completed: Number of completed actions
    - pending: Number of pending actions
    - total: Total actions
    """
    try:
        where_clause = ""
        params = [days]

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            # User has limited store access
            if store_id:
                # Verify user can access the requested store
                await verify_store_access(store_id, current_user)
                where_clause = "AND store_id = ?"
                params.append(store_id)
            else:
                # Filter to user's accessible stores
                if len(accessible_stores) == 1:
                    where_clause = "AND store_id = ?"
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clause = f"AND store_id IN ({placeholders})"
                    params.extend(accessible_stores)
        else:
            # Regional manager - can access all stores
            if store_id:
                where_clause = "AND store_id = ?"
                params.append(store_id)

        query = f"""
            SELECT
                DATE(created_at, 'localtime') as date,
                SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as completed,
                SUM(CASE WHEN status IN ('OPEN', 'IN_PROGRESS') THEN 1 ELSE 0 END) as pending,
                COUNT(*) as total
            FROM actions
            WHERE DATE(created_at, 'localtime') >= DATE('now', '-' || ? || ' days')
            {where_clause}
            GROUP BY DATE(created_at, 'localtime')
            ORDER BY date ASC
        """

        results = db.execute_query(query, tuple(params))

        return results

    except Exception as e:
        print(f"❌ Analytics trends error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch trends: {str(e)}")


@router.get("/actions-by-type")
async def get_analytics_actions_by_type(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get action counts grouped by type

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns list of:
    - type: Display name
    - typeKey: Action type key
    - count: Number of actions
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
            where_clauses.append("DATE(created_at, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(created_at, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT
                action_type as typeKey,
                COUNT(*) as count
            FROM actions
            WHERE status IN ('OPEN', 'IN_PROGRESS') {where_str}
            GROUP BY action_type
            ORDER BY count DESC
        """

        results = db.execute_query(query, tuple(params) if params else None)

        # Map type keys to display names
        type_names = {
            'RESTOCK': 'Restock',
            'MOVE': 'Move Product',
            'REORDER': 'Reorder',
            'REMOVE_OR_RELOCATE': 'Remove',
            'REMOVE': 'Remove',
            'REMOVE_EXCESS': 'Remove Excess',
            'ADD_FACINGS': 'Add Facings',
            'REPRINT_LABEL': 'Reprint Label'
        }

        # Add display names
        for row in results:
            row['type'] = type_names.get(row['typeKey'], row['typeKey'])

        return results

    except Exception as e:
        print(f"❌ Analytics actions by type error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch actions by type: {str(e)}")


@router.get("/compliance")
async def get_analytics_compliance(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get compliance distribution for pie chart based on violation severity

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns list of:
    - name: Category name (Low Priority, Medium Priority, High Priority)
    - value: Percentage of violations by severity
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
            where_clauses.append("DATE(s.timestamp, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        # Count violations by severity (only for scans with pending actions, and only OPEN violations)
        query = f"""
            SELECT
                COUNT(CASE WHEN v.severity = 'low' THEN 1 END) as low_count,
                COUNT(CASE WHEN v.severity = 'medium' THEN 1 END) as medium_count,
                COUNT(CASE WHEN v.severity = 'high' THEN 1 END) as high_count,
                COUNT(*) as total_violations
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            WHERE v.status = 'OPEN'
            AND EXISTS (
                SELECT 1 FROM actions a
                WHERE a.scan_id = v.scan_id
                AND a.status IN ('OPEN', 'IN_PROGRESS')
            ) {where_str}
        """

        result = db.execute_one(query, tuple(params) if params else None)

        total = result['total_violations'] or 0

        # If no violations, return zeros
        if total == 0:
            return [
                {"name": "Low Priority", "value": 0},
                {"name": "Medium Priority", "value": 0},
                {"name": "High Priority", "value": 0}
            ]

        # Calculate percentages and ensure they sum to exactly 100
        low_count = result['low_count'] or 0
        medium_count = result['medium_count'] or 0
        high_count = result['high_count'] or 0

        # Calculate exact percentages
        low_pct_exact = (low_count / total * 100)
        medium_pct_exact = (medium_count / total * 100)
        high_pct_exact = (high_count / total * 100)

        # Round to integers
        low_pct = round(low_pct_exact)
        medium_pct = round(medium_pct_exact)
        high_pct = round(high_pct_exact)

        # Calculate the difference from 100
        total_pct = low_pct + medium_pct + high_pct
        diff = 100 - total_pct

        # Adjust the largest segment to absorb the rounding difference
        if diff != 0:
            # Find which segment has the largest count
            if high_count >= medium_count and high_count >= low_count:
                high_pct += diff
            elif medium_count >= low_count:
                medium_pct += diff
            else:
                low_pct += diff

        # Return in order: Low (green), Medium (orange), High (red)
        return [
            {"name": "Low Priority", "value": low_pct},
            {"name": "Medium Priority", "value": medium_pct},
            {"name": "High Priority", "value": high_pct}
        ]

    except Exception as e:
        print(f"❌ Analytics compliance error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch compliance: {str(e)}")


@router.get("/store-performance")
async def get_analytics_store_performance(
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get performance metrics for all stores (Regional Manager only)

    Query parameters:
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns list of:
    - store: Store ID
    - store_name: Store name
    - compliance: Compliance score (percentage)
    - violations: Total violations count
    """
    try:
        # Only regional managers can access store performance comparison
        if current_user.role != "regional_manager":
            raise HTTPException(status_code=403, detail="Access denied: Regional Manager role required")

        where_clauses = []
        params = []

        if from_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT
                st.store_id as store,
                st.store_name,
                COUNT(DISTINCT s.scan_id) as total_scans,
                SUM(s.total_violations) as violations,
                ROUND(
                    CAST(SUM(CASE WHEN s.total_violations = 0 THEN 1 ELSE 0 END) AS FLOAT) /
                    COUNT(DISTINCT s.scan_id) * 100,
                    1
                ) as compliance
            FROM stores st
            LEFT JOIN scans s ON st.store_id = s.store_id
            WHERE st.is_active = 1 {where_str}
            GROUP BY st.store_id, st.store_name
            ORDER BY compliance DESC
        """

        results = db.execute_query(query, tuple(params) if params else None)

        # Ensure violations is not None
        for row in results:
            row['violations'] = row['violations'] or 0
            row['compliance'] = row['compliance'] or 0

        return results

    except Exception as e:
        print(f"❌ Analytics store performance error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch store performance: {str(e)}")


@router.get("/action-completion-rate")
async def get_action_completion_rate(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Calculate action completion rate (% of actions completed)

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns:
    - completion_rate: Percentage of completed actions
    - total_actions: Total number of actions
    - completed_actions: Number of completed actions
    - pending_actions: Number of pending actions
    """
    try:
        where_clauses = []
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("store_id = ?")
                params.append(store_id)

        if from_date:
            where_clauses.append("DATE(created_at, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(created_at, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT
                COUNT(*) as total_actions,
                SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as completed_actions,
                SUM(CASE WHEN status IN ('OPEN', 'IN_PROGRESS') THEN 1 ELSE 0 END) as pending_actions
            FROM actions
            WHERE 1=1 {where_str}
        """

        result = db.execute_one(query, tuple(params) if params else None)

        total = result['total_actions'] or 0
        completed = result['completed_actions'] or 0
        pending = result['pending_actions'] or 0

        completion_rate = round((completed / total * 100) if total > 0 else 0, 1)

        return {
            "completion_rate": completion_rate,
            "total_actions": total,
            "completed_actions": completed,
            "pending_actions": pending
        }

    except Exception as e:
        print(f"❌ Action completion rate error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch action completion rate: {str(e)}")


@router.get("/action-completion-rate-trends")
async def get_action_completion_rate_trends(
    store_id: Optional[str] = Query(None),
    days: int = Query(7, ge=1, le=90),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get action completion rate trends over time

    Query parameters:
    - store_id: Optional filter by store
    - days: Number of days to look back (default 7, max 90)

    Returns:
    - List of daily completion rates with date, completion_rate, total, completed, pending
    """
    try:
        where_clauses = []
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("store_id = ?")
                params.append(store_id)

        # Date filter for last N days
        where_clauses.append("DATE(created_at, 'localtime') >= DATE('now', 'localtime', ?)")
        params.append(f'-{days} days')

        where_str = " AND ".join(where_clauses) if where_clauses else "1=1"

        query = f"""
            SELECT
                DATE(created_at, 'localtime') as date,
                COUNT(*) as total,
                SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as completed,
                SUM(CASE WHEN status IN ('OPEN', 'IN_PROGRESS') THEN 1 ELSE 0 END) as pending
            FROM actions
            WHERE {where_str}
            GROUP BY DATE(created_at, 'localtime')
            ORDER BY date ASC
        """

        results = db.execute_query(query, tuple(params) if params else None)

        # Calculate completion rate for each day
        trends = []
        for row in results:
            total = row['total'] or 0
            completed = row['completed'] or 0
            pending = row['pending'] or 0
            completion_rate = round((completed / total * 100) if total > 0 else 0, 1)

            trends.append({
                "date": row['date'],
                "completion_rate": completion_rate,
                "total": total,
                "completed": completed,
                "pending": pending
            })

        return trends

    except Exception as e:
        print(f"❌ Action completion rate trends error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch action completion rate trends: {str(e)}")


@router.get("/average-resolution-time")
async def get_average_resolution_time(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    group_by: Optional[str] = Query(None, regex="^(store|priority|type)$"),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Calculate average time to resolve actions (in hours)

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)
    - group_by: Optional grouping (store, priority, type)

    Returns:
    - avg_resolution_hours: Average time in hours
    - If group_by specified: list of grouped results
    """
    try:
        where_clauses = ["status = 'DONE'", "completed_at IS NOT NULL"]
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("store_id = ?")
                params.append(store_id)

        if from_date:
            where_clauses.append("DATE(created_at, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(created_at, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND ".join(where_clauses)

        if group_by:
            # Group by specified field
            group_field_map = {
                "store": "store_id",
                "priority": "priority",
                "type": "action_type"
            }
            group_field = group_field_map[group_by]

            query = f"""
                SELECT
                    {group_field} as group_key,
                    COUNT(*) as completed_count,
                    ROUND(AVG((julianday(completed_at) - julianday(created_at)) * 24), 1) as avg_resolution_hours
                FROM actions
                WHERE {where_str}
                GROUP BY {group_field}
                ORDER BY avg_resolution_hours ASC
            """

            results = db.execute_query(query, tuple(params) if params else None)

            # Add store names if grouping by store
            if group_by == "store":
                store_query = "SELECT store_id, store_name FROM stores"
                stores = {row['store_id']: row['store_name'] for row in db.execute_query(store_query)}
                for row in results:
                    row['store_name'] = stores.get(row['group_key'], row['group_key'])

            return results
        else:
            # Overall average
            query = f"""
                SELECT
                    COUNT(*) as completed_count,
                    ROUND(AVG((julianday(completed_at) - julianday(created_at)) * 24), 1) as avg_resolution_hours
                FROM actions
                WHERE {where_str}
            """

            result = db.execute_one(query, tuple(params) if params else None)

            return {
                "completed_count": result['completed_count'] or 0,
                "avg_resolution_hours": result['avg_resolution_hours'] or 0
            }

    except Exception as e:
        print(f"❌ Average resolution time error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch average resolution time: {str(e)}")


@router.get("/category-performance")
async def get_category_performance(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get performance metrics grouped by product category

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns list of:
    - category: Product category name
    - total_scans: Number of scans
    - violations: Total violations
    - compliance: Compliance percentage
    - actions: Total actions generated
    """
    try:
        where_clauses = []
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("s.store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("s.store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"s.store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("s.store_id = ?")
                params.append(store_id)

        if from_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT
                s.category,
                COUNT(DISTINCT s.scan_id) as total_scans,
                SUM(s.total_violations) as violations,
                ROUND(
                    CAST(SUM(CASE WHEN s.total_violations = 0 THEN 1 ELSE 0 END) AS FLOAT) /
                    COUNT(DISTINCT s.scan_id) * 100,
                    1
                ) as compliance,
                COUNT(DISTINCT a.action_id) as actions
            FROM scans s
            LEFT JOIN actions a ON s.scan_id = a.scan_id
            WHERE s.category IS NOT NULL {where_str}
            GROUP BY s.category
            ORDER BY compliance DESC, total_scans DESC
        """

        results = db.execute_query(query, tuple(params) if params else None)

        # Ensure no null values
        for row in results:
            row['violations'] = row['violations'] or 0
            row['compliance'] = row['compliance'] or 0
            row['actions'] = row['actions'] or 0

        return results

    except Exception as e:
        print(f"❌ Category performance error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch category performance: {str(e)}")


@router.get("/aisle-performance")
async def get_aisle_performance(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get performance metrics grouped by aisle

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns list of:
    - aisle: Aisle identifier
    - total_scans: Number of scans
    - violations: Total violations
    - compliance: Compliance percentage
    - actions: Total actions generated
    - pending_actions: Pending actions count
    """
    try:
        where_clauses = []
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("s.store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("s.store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"s.store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("s.store_id = ?")
                params.append(store_id)

        if from_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT
                s.aisle,
                COUNT(DISTINCT s.scan_id) as total_scans,
                SUM(s.total_violations) as violations,
                ROUND(
                    CAST(SUM(CASE WHEN s.total_violations = 0 THEN 1 ELSE 0 END) AS FLOAT) /
                    COUNT(DISTINCT s.scan_id) * 100,
                    1
                ) as compliance,
                COUNT(DISTINCT a.action_id) as actions,
                SUM(CASE WHEN a.status IN ('OPEN', 'IN_PROGRESS') THEN 1 ELSE 0 END) as pending_actions
            FROM scans s
            LEFT JOIN actions a ON s.scan_id = a.scan_id
            WHERE s.aisle IS NOT NULL {where_str}
            GROUP BY s.aisle
            ORDER BY s.aisle ASC
        """

        results = db.execute_query(query, tuple(params) if params else None)

        # Ensure no null values
        for row in results:
            row['violations'] = row['violations'] or 0
            row['compliance'] = row['compliance'] or 0
            row['actions'] = row['actions'] or 0
            row['pending_actions'] = row['pending_actions'] or 0

        return results

    except Exception as e:
        print(f"❌ Aisle performance error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch aisle performance: {str(e)}")


@router.get("/scan-quality-trends")
async def get_scan_quality_trends(
    store_id: Optional[str] = Query(None),
    days: int = Query(7, ge=1, le=30),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get scan quality metrics over time

    Query parameters:
    - store_id: Optional filter by store
    - days: Number of days to include (default 7, max 30)

    Returns list of:
    - date: Date string (YYYY-MM-DD)
    - total_scans: Number of scans
    - high_quality: Scans with high quality
    - medium_quality: Scans with medium quality
    - low_quality: Scans with low quality
    - avg_quality_score: Average quality score (0-100)
    """
    try:
        where_clauses = []
        params = [days]

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("store_id = ?")
                params.append(store_id)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT
                DATE(timestamp, 'localtime') as date,
                COUNT(*) as total_scans,
                SUM(CASE WHEN quality_status = 'GOOD' THEN 1 ELSE 0 END) as high_quality,
                SUM(CASE WHEN quality_status = 'FAIR' THEN 1 ELSE 0 END) as medium_quality,
                SUM(CASE WHEN quality_status = 'POOR' THEN 1 ELSE 0 END) as low_quality,
                ROUND(AVG(
                    CASE quality_status
                        WHEN 'GOOD' THEN 90
                        WHEN 'FAIR' THEN 60
                        WHEN 'POOR' THEN 30
                        ELSE 50
                    END
                ), 1) as avg_quality_score
            FROM scans
            WHERE DATE(timestamp, 'localtime') >= DATE('now', '-' || ? || ' days') {where_str}
            GROUP BY DATE(timestamp, 'localtime')
            ORDER BY date ASC
        """

        results = db.execute_query(query, tuple(params))

        return results

    except Exception as e:
        print(f"❌ Scan quality trends error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch scan quality trends: {str(e)}")


@router.get("/violation-breakdown")
async def get_violation_breakdown(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    group_by: Optional[str] = Query("type", regex="^(type|store|severity)$"),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get detailed violation breakdown

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)
    - group_by: Grouping field (type, store, severity) - default: type

    Returns list of grouped violation counts
    """
    try:
        where_clauses = []
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("s.store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("s.store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"s.store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("s.store_id = ?")
                params.append(store_id)

        if from_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(s.timestamp, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        group_field_map = {
            "type": "v.violation_type",
            "store": "s.store_id",
            "severity": "v.severity"
        }
        group_field = group_field_map[group_by]

        query = f"""
            SELECT
                {group_field} as group_key,
                COUNT(*) as count,
                ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 1) as percentage
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            WHERE v.status = 'OPEN' {where_str}
            GROUP BY {group_field}
            ORDER BY count DESC
        """

        results = db.execute_query(query, tuple(params) if params else None)

        # Add store names if grouping by store
        if group_by == "store":
            store_query = "SELECT store_id, store_name FROM stores"
            stores = {row['store_id']: row['store_name'] for row in db.execute_query(store_query)}
            for row in results:
                row['store_name'] = stores.get(row['group_key'], row['group_key'])

        return results

    except Exception as e:
        print(f"❌ Violation breakdown error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch violation breakdown: {str(e)}")


@router.get("/time-comparison")
async def get_time_comparison(
    store_id: Optional[str] = Query(None),
    metric: str = Query("actions", regex="^(actions|compliance|violations|resolution_time|restock_compliance|planogram_compliance)$"),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get week-over-week and month-over-month comparisons

    Query parameters:
    - store_id: Optional filter by store
    - metric: Metric to compare (actions, compliance, violations, resolution_time, restock_compliance, planogram_compliance)

    Returns:
    - current_week: Current week value
    - previous_week: Previous week value
    - week_over_week_change: Percentage change (or null if insufficient data)
    - current_month: Current month value
    - previous_month: Previous month value
    - month_over_month_change: Percentage change (or null if insufficient data)
    """
    try:
        where_clauses = []
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"store_id IN ({placeholders})")
                    params.extend(accessible_stores)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        if metric == "actions":
            query = f"""
                SELECT
                    SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-7 days') THEN 1 ELSE 0 END) as current_week,
                    SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-14 days') AND DATE(created_at, 'localtime') < DATE('now', '-7 days') THEN 1 ELSE 0 END) as previous_week,
                    SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-30 days') THEN 1 ELSE 0 END) as current_month,
                    SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-60 days') AND DATE(created_at, 'localtime') < DATE('now', '-30 days') THEN 1 ELSE 0 END) as previous_month
                FROM actions
                WHERE 1=1 {where_str}
            """
        elif metric == "compliance":
            # Need to join with scans
            query = f"""
                SELECT
                    ROUND(AVG(CASE WHEN DATE(s.timestamp, 'localtime') >= DATE('now', '-7 days') THEN CASE WHEN s.total_violations = 0 THEN 100 ELSE 0 END END), 1) as current_week,
                    ROUND(AVG(CASE WHEN DATE(s.timestamp, 'localtime') >= DATE('now', '-14 days') AND DATE(s.timestamp, 'localtime') < DATE('now', '-7 days') THEN CASE WHEN s.total_violations = 0 THEN 100 ELSE 0 END END), 1) as previous_week,
                    ROUND(AVG(CASE WHEN DATE(s.timestamp, 'localtime') >= DATE('now', '-30 days') THEN CASE WHEN s.total_violations = 0 THEN 100 ELSE 0 END END), 1) as current_month,
                    ROUND(AVG(CASE WHEN DATE(s.timestamp, 'localtime') >= DATE('now', '-60 days') AND DATE(s.timestamp, 'localtime') < DATE('now', '-30 days') THEN CASE WHEN s.total_violations = 0 THEN 100 ELSE 0 END END), 1) as previous_month
                FROM scans s
                WHERE 1=1 {where_str.replace('store_id', 's.store_id')}
            """
        elif metric == "violations":
            query = f"""
                SELECT
                    SUM(CASE WHEN DATE(s.timestamp, 'localtime') >= DATE('now', '-7 days') THEN s.total_violations ELSE 0 END) as current_week,
                    SUM(CASE WHEN DATE(s.timestamp, 'localtime') >= DATE('now', '-14 days') AND DATE(s.timestamp, 'localtime') < DATE('now', '-7 days') THEN s.total_violations ELSE 0 END) as previous_week,
                    SUM(CASE WHEN DATE(s.timestamp, 'localtime') >= DATE('now', '-30 days') THEN s.total_violations ELSE 0 END) as current_month,
                    SUM(CASE WHEN DATE(s.timestamp, 'localtime') >= DATE('now', '-60 days') AND DATE(s.timestamp, 'localtime') < DATE('now', '-30 days') THEN s.total_violations ELSE 0 END) as previous_month
                FROM scans s
                WHERE 1=1 {where_str.replace('store_id', 's.store_id')}
            """
        elif metric == "resolution_time":
            query = f"""
                SELECT
                    ROUND(AVG(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-7 days') AND status = 'DONE' THEN (julianday(completed_at) - julianday(created_at)) * 24 END), 1) as current_week,
                    ROUND(AVG(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-14 days') AND DATE(created_at, 'localtime') < DATE('now', '-7 days') AND status = 'DONE' THEN (julianday(completed_at) - julianday(created_at)) * 24 END), 1) as previous_week,
                    ROUND(AVG(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-30 days') AND status = 'DONE' THEN (julianday(completed_at) - julianday(created_at)) * 24 END), 1) as current_month,
                    ROUND(AVG(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-60 days') AND DATE(created_at, 'localtime') < DATE('now', '-30 days') AND status = 'DONE' THEN (julianday(completed_at) - julianday(created_at)) * 24 END), 1) as previous_month
                FROM actions
                WHERE 1=1 {where_str}
            """
        elif metric == "restock_compliance":
            # Calculate restock compliance as percentage of completed RESTOCK actions
            query = f"""
                SELECT
                    ROUND(
                        CAST(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-7 days') AND action_type = 'RESTOCK' AND status = 'DONE' THEN 1 ELSE 0 END) AS FLOAT) * 100 /
                        NULLIF(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-7 days') AND action_type = 'RESTOCK' THEN 1 ELSE 0 END), 0),
                        1
                    ) as current_week,
                    ROUND(
                        CAST(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-14 days') AND DATE(created_at, 'localtime') < DATE('now', '-7 days') AND action_type = 'RESTOCK' AND status = 'DONE' THEN 1 ELSE 0 END) AS FLOAT) * 100 /
                        NULLIF(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-14 days') AND DATE(created_at, 'localtime') < DATE('now', '-7 days') AND action_type = 'RESTOCK' THEN 1 ELSE 0 END), 0),
                        1
                    ) as previous_week,
                    ROUND(
                        CAST(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-30 days') AND action_type = 'RESTOCK' AND status = 'DONE' THEN 1 ELSE 0 END) AS FLOAT) * 100 /
                        NULLIF(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-30 days') AND action_type = 'RESTOCK' THEN 1 ELSE 0 END), 0),
                        1
                    ) as current_month,
                    ROUND(
                        CAST(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-60 days') AND DATE(created_at, 'localtime') < DATE('now', '-30 days') AND action_type = 'RESTOCK' AND status = 'DONE' THEN 1 ELSE 0 END) AS FLOAT) * 100 /
                        NULLIF(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-60 days') AND DATE(created_at, 'localtime') < DATE('now', '-30 days') AND action_type = 'RESTOCK' THEN 1 ELSE 0 END), 0),
                        1
                    ) as previous_month
                FROM actions
                WHERE 1=1 {where_str}
            """
        elif metric == "planogram_compliance":
            # Calculate planogram compliance as percentage of completed planogram actions (MOVE, REPOSITION, REMOVE_OR_RELOCATE, ADD_FACINGS)
            query = f"""
                SELECT
                    ROUND(
                        CAST(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-7 days') AND action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') AND status = 'DONE' THEN 1 ELSE 0 END) AS FLOAT) * 100 /
                        NULLIF(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-7 days') AND action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') THEN 1 ELSE 0 END), 0),
                        1
                    ) as current_week,
                    ROUND(
                        CAST(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-14 days') AND DATE(created_at, 'localtime') < DATE('now', '-7 days') AND action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') AND status = 'DONE' THEN 1 ELSE 0 END) AS FLOAT) * 100 /
                        NULLIF(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-14 days') AND DATE(created_at, 'localtime') < DATE('now', '-7 days') AND action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') THEN 1 ELSE 0 END), 0),
                        1
                    ) as previous_week,
                    ROUND(
                        CAST(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-30 days') AND action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') AND status = 'DONE' THEN 1 ELSE 0 END) AS FLOAT) * 100 /
                        NULLIF(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-30 days') AND action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') THEN 1 ELSE 0 END), 0),
                        1
                    ) as current_month,
                    ROUND(
                        CAST(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-60 days') AND DATE(created_at, 'localtime') < DATE('now', '-30 days') AND action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') AND status = 'DONE' THEN 1 ELSE 0 END) AS FLOAT) * 100 /
                        NULLIF(SUM(CASE WHEN DATE(created_at, 'localtime') >= DATE('now', '-60 days') AND DATE(created_at, 'localtime') < DATE('now', '-30 days') AND action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS') THEN 1 ELSE 0 END), 0),
                        1
                    ) as previous_month
                FROM actions
                WHERE 1=1 {where_str}
            """

        result = db.execute_one(query, tuple(params) if params else None)

        current_week = result['current_week'] or 0
        previous_week = result['previous_week'] or 0
        current_month = result['current_month'] or 0
        previous_month = result['previous_month'] or 0

        # Calculate percentage changes
        # Return None (null) if there's no previous data to compare against
        week_over_week_change = round(((current_week - previous_week) / previous_week * 100), 1) if previous_week > 0 else None
        month_over_month_change = round(((current_month - previous_month) / previous_month * 100), 1) if previous_month > 0 else None

        return {
            "metric": metric,
            "current_week": current_week,
            "previous_week": previous_week,
            "week_over_week_change": week_over_week_change,
            "current_month": current_month,
            "previous_month": previous_month,
            "month_over_month_change": month_over_month_change
        }

    except Exception as e:
        print(f"❌ Time comparison error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch time comparison: {str(e)}")


@router.get("/staff-productivity")
async def get_staff_productivity(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get staff productivity metrics

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns list of:
    - user_id: User identifier
    - completed_actions: Number of completed actions
    - avg_resolution_hours: Average resolution time in hours
    """
    try:
        where_clauses = ["status = 'DONE'", "completed_by IS NOT NULL"]
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("store_id = ?")
                params.append(store_id)

        if from_date:
            where_clauses.append("DATE(completed_at) >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(completed_at) <= ?")
            params.append(to_date)

        where_str = " AND ".join(where_clauses)

        query = f"""
            SELECT
                completed_by as user_id,
                COUNT(*) as completed_actions,
                ROUND(AVG((julianday(completed_at) - julianday(created_at)) * 24), 1) as avg_resolution_hours
            FROM actions
            WHERE {where_str}
            GROUP BY completed_by
            ORDER BY completed_actions DESC
        """

        results = db.execute_query(query, tuple(params) if params else None)

        return results

    except Exception as e:
        print(f"❌ Staff productivity error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch staff productivity: {str(e)}")


@router.get("/inventory-efficiency")
async def get_inventory_efficiency(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get inventory efficiency metrics (restock accuracy)

    Query parameters:
    - store_id: Optional filter by store
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns:
    - total_restock_actions: Total restock actions
    - completed_restock_actions: Completed restock actions
    - restock_completion_rate: Completion percentage
    - avg_qty_estimate: Average quantity estimate
    """
    try:
        where_clauses = ["action_type = 'RESTOCK'"]
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            if store_id:
                await verify_store_access(store_id, current_user)
                where_clauses.append("store_id = ?")
                params.append(store_id)
            else:
                if len(accessible_stores) == 1:
                    where_clauses.append("store_id = ?")
                    params.append(accessible_stores[0])
                else:
                    placeholders = ','.join('?' * len(accessible_stores))
                    where_clauses.append(f"store_id IN ({placeholders})")
                    params.extend(accessible_stores)
        else:
            if store_id:
                where_clauses.append("store_id = ?")
                params.append(store_id)

        if from_date:
            where_clauses.append("DATE(created_at, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses.append("DATE(created_at, 'localtime') <= ?")
            params.append(to_date)

        where_str = " AND ".join(where_clauses)

        query = f"""
            SELECT
                COUNT(*) as total_restock_actions,
                SUM(CASE WHEN status = 'DONE' THEN 1 ELSE 0 END) as completed_restock_actions,
                ROUND(AVG(CASE WHEN qty_estimate IS NOT NULL THEN qty_estimate ELSE 0 END), 1) as avg_qty_estimate
            FROM actions
            WHERE {where_str}
        """

        result = db.execute_one(query, tuple(params) if params else None)

        total = result['total_restock_actions'] or 0
        completed = result['completed_restock_actions'] or 0
        restock_completion_rate = round((completed / total * 100) if total > 0 else 0, 1)

        return {
            "total_restock_actions": total,
            "completed_restock_actions": completed,
            "restock_completion_rate": restock_completion_rate,
            "avg_qty_estimate": result['avg_qty_estimate'] or 0
        }

    except Exception as e:
        print(f"❌ Inventory efficiency error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch inventory efficiency: {str(e)}")


@router.get("/regional-benchmarks")
async def get_regional_benchmarks(
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get regional benchmark averages for comparison

    Query parameters:
    - store_id: Optional store to compare against regional average
    - from_date: Optional start date (YYYY-MM-DD)
    - to_date: Optional end date (YYYY-MM-DD)

    Returns:
    - regional_compliance: Regional average compliance score
    - regional_completion_rate: Regional average action completion rate
    - regional_resolution_time: Regional average resolution time (hours)
    - store_compliance: Store's compliance (if store_id provided)
    - store_completion_rate: Store's completion rate (if store_id provided)
    - store_resolution_time: Store's resolution time (if store_id provided)
    """
    try:
        where_clauses_scans = []
        where_clauses_actions = []
        params = []

        # Filter by accessible stores for regional calculation
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None and len(accessible_stores) > 0:
            placeholders = ','.join('?' * len(accessible_stores))
            where_clauses_scans.append(f"s.store_id IN ({placeholders})")
            where_clauses_actions.append(f"a.store_id IN ({placeholders})")
            params.extend(accessible_stores)

        if from_date:
            where_clauses_scans.append("DATE(s.timestamp, 'localtime') >= ?")
            where_clauses_actions.append("DATE(a.created_at, 'localtime') >= ?")
            params.append(from_date)

        if to_date:
            where_clauses_scans.append("DATE(s.timestamp, 'localtime') <= ?")
            where_clauses_actions.append("DATE(a.created_at, 'localtime') <= ?")
            params.append(to_date)

        where_str_scans = " AND " + " AND ".join(where_clauses_scans) if where_clauses_scans else ""
        where_str_actions = " AND " + " AND ".join(where_clauses_actions) if where_clauses_actions else ""

        # Get regional averages
        # IMPORTANT: Use scan-level compliance (% of scans with ALL actions done)
        # This matches the dashboard KPI calculation
        regional_query = f"""
            SELECT
                ROUND(
                    (COUNT(DISTINCT CASE
                        WHEN (SELECT COUNT(*) FROM actions a
                              WHERE a.scan_id = s.scan_id
                              AND a.status IN ('OPEN', 'IN_PROGRESS')) = 0
                        THEN s.scan_id
                    END) * 100.0) / NULLIF(COUNT(DISTINCT s.scan_id), 0),
                    1
                ) as regional_compliance,
                ROUND(AVG(CASE WHEN a.status = 'DONE' THEN 100 ELSE 0 END), 1) as regional_completion_rate,
                ROUND(AVG(CASE WHEN a.status = 'DONE' AND a.completed_at IS NOT NULL
                    THEN (julianday(a.completed_at) - julianday(a.created_at)) * 24 END), 1) as regional_resolution_time
            FROM scans s
            LEFT JOIN actions a ON s.scan_id = a.scan_id
            WHERE 1=1 {where_str_scans}
        """

        regional_result = db.execute_one(regional_query, tuple(params) if params else None)

        response = {
            "regional_compliance": regional_result['regional_compliance'] or 0,
            "regional_completion_rate": regional_result['regional_completion_rate'] or 0,
            "regional_resolution_time": regional_result['regional_resolution_time'] or 0
        }

        # If store_id provided, get store-specific metrics
        if store_id:
            await verify_store_access(store_id, current_user)

            store_params = [store_id]
            store_where_scans = ["s.store_id = ?"]
            store_where_actions = ["a.store_id = ?"]

            if from_date:
                store_where_scans.append("DATE(s.timestamp, 'localtime') >= ?")
                store_where_actions.append("DATE(a.created_at, 'localtime') >= ?")
                store_params.append(from_date)

            if to_date:
                store_where_scans.append("DATE(s.timestamp, 'localtime') <= ?")
                store_where_actions.append("DATE(a.created_at, 'localtime') <= ?")
                store_params.append(to_date)

            store_where_str_scans = " AND ".join(store_where_scans)
            store_where_str_actions = " AND ".join(store_where_actions)

            # IMPORTANT: Use scan-level compliance (% of scans with ALL actions done)
            # This matches the dashboard KPI calculation
            store_query = f"""
                SELECT
                    ROUND(
                        (COUNT(DISTINCT CASE
                            WHEN (SELECT COUNT(*) FROM actions a2
                                  WHERE a2.scan_id = s.scan_id
                                  AND a2.status IN ('OPEN', 'IN_PROGRESS')) = 0
                            THEN s.scan_id
                        END) * 100.0) / NULLIF(COUNT(DISTINCT s.scan_id), 0),
                        1
                    ) as store_compliance,
                    ROUND(AVG(CASE WHEN a.status = 'DONE' THEN 100 ELSE 0 END), 1) as store_completion_rate,
                    ROUND(AVG(CASE WHEN a.status = 'DONE' AND a.completed_at IS NOT NULL
                        THEN (julianday(a.completed_at) - julianday(a.created_at)) * 24 END), 1) as store_resolution_time
                FROM scans s
                LEFT JOIN actions a ON s.scan_id = a.scan_id
                WHERE {store_where_str_scans}
            """

            store_result = db.execute_one(store_query, tuple(store_params))

            response.update({
                "store_id": store_id,
                "store_compliance": store_result['store_compliance'] or 0,
                "store_completion_rate": store_result['store_completion_rate'] or 0,
                "store_resolution_time": store_result['store_resolution_time'] or 0,
                "compliance_vs_regional": round((store_result['store_compliance'] or 0) - response['regional_compliance'], 1),
                "completion_rate_vs_regional": round((store_result['store_completion_rate'] or 0) - response['regional_completion_rate'], 1),
                "resolution_time_vs_regional": round((store_result['store_resolution_time'] or 0) - response['regional_resolution_time'], 1)
            })

        return response

    except Exception as e:
        print(f"❌ Regional benchmarks error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch regional benchmarks: {str(e)}")
