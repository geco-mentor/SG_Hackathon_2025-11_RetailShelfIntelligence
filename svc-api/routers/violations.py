"""
Violations Management Router
Provides endpoints for managing violations, including resolution tracking
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional, List, Dict
from datetime import datetime
from auth import get_current_user, CurrentUser
from database import get_db

router = APIRouter(prefix="/violations", tags=["Violations"])


@router.put("/{violation_id}/resolve")
async def resolve_violation(
    violation_id: str,
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Mark a violation as resolved

    Args:
        violation_id: The ID of the violation to resolve
        current_user: Authenticated user

    Returns:
        Updated violation details
    """
    try:
        db = get_db()

        # Check if violation exists and is currently OPEN
        check_query = """
            SELECT violation_id, status, violation_type, sku_id, brand, product_name
            FROM violations
            WHERE violation_id = ?
        """
        violation = db.fetch_one(check_query, (violation_id,))

        if not violation:
            raise HTTPException(status_code=404, detail=f"Violation {violation_id} not found")

        if violation['status'] != 'OPEN':
            raise HTTPException(
                status_code=400,
                detail=f"Violation is already {violation['status']}. Can only resolve OPEN violations."
            )

        # Update violation status to RESOLVED
        update_query = """
            UPDATE violations
            SET status = 'RESOLVED',
                resolved_at = datetime('now'),
                resolved_by = ?
            WHERE violation_id = ?
        """
        db.execute_query(update_query, (current_user.user_id, violation_id))

        # Also resolve any duplicate violations linked to this one
        resolve_duplicates_query = """
            UPDATE violations
            SET status = 'RESOLVED',
                resolved_at = datetime('now'),
                resolved_by = ?
            WHERE parent_violation_id = ?
            AND status = 'DUPLICATE'
        """
        db.execute_query(resolve_duplicates_query, (current_user.user_id, violation_id))

        # Get updated violation
        violation_updated = db.fetch_one(check_query, (violation_id,))

        return {
            "success": True,
            "message": f"Violation {violation_id} resolved successfully",
            "violation": dict(violation_updated)
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error resolving violation: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to resolve violation: {str(e)}")


@router.get("/open")
async def get_open_violations(
    store_id: Optional[str] = Query(None, description="Filter by store"),
    severity: Optional[str] = Query(None, description="Filter by severity: low, medium, high"),
    violation_type: Optional[str] = Query(None, description="Filter by violation type"),
    brand: Optional[str] = Query(None, description="Filter by brand"),
    limit: int = Query(100, description="Maximum number of violations to return"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get all open violations across stores

    Filters:
    - store_id: Filter by specific store
    - severity: Filter by severity level
    - violation_type: Filter by type of violation
    - brand: Filter by brand name
    - limit: Maximum results to return

    Returns:
        List of open violations with details
    """
    try:
        db = get_db()

        where_clauses = ["v.status = 'OPEN'"]
        params = []

        if store_id:
            where_clauses.append("s.store_id = ?")
            params.append(store_id)

        if severity:
            where_clauses.append("v.severity = ?")
            params.append(severity)

        if violation_type:
            where_clauses.append("v.violation_type = ?")
            params.append(violation_type)

        if brand:
            where_clauses.append("v.brand = ?")
            params.append(brand)

        where_str = " AND ".join(where_clauses)

        query = f"""
            SELECT
                v.violation_id,
                v.scan_id,
                s.store_id,
                s.shelf_id,
                v.violation_type,
                v.sku_id,
                v.slot_id,
                v.severity,
                v.product_name,
                v.brand,
                v.details,
                v.created_at,
                v.status,
                (SELECT COUNT(*) FROM violations v2
                 WHERE v2.parent_violation_id = v.violation_id
                 AND v2.status = 'DUPLICATE') as duplicate_count
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            WHERE {where_str}
            ORDER BY v.created_at DESC
            LIMIT ?
        """

        params.append(limit)
        results = db.execute_query(query, tuple(params))

        return {
            "count": len(results),
            "violations": [dict(row) for row in results]
        }

    except Exception as e:
        print(f"❌ Error fetching open violations: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch violations: {str(e)}")


@router.get("/{violation_id}")
async def get_violation_details(
    violation_id: str,
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get detailed information about a specific violation

    Args:
        violation_id: The violation ID to retrieve

    Returns:
        Violation details including any linked duplicates
    """
    try:
        db = get_db()

        # Get main violation
        query = """
            SELECT
                v.*,
                s.store_id,
                s.store_name,
                s.shelf_id,
                s.timestamp as scan_timestamp
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            WHERE v.violation_id = ?
        """
        violation = db.fetch_one(query, (violation_id,))

        if not violation:
            raise HTTPException(status_code=404, detail=f"Violation {violation_id} not found")

        violation_dict = dict(violation)

        # Get duplicates if this is a parent violation
        duplicates_query = """
            SELECT
                v.violation_id,
                v.scan_id,
                v.created_at,
                s.timestamp as scan_timestamp
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            WHERE v.parent_violation_id = ?
            ORDER BY v.created_at DESC
        """
        duplicates = db.execute_query(duplicates_query, (violation_id,))
        violation_dict['duplicates'] = [dict(row) for row in duplicates]
        violation_dict['duplicate_count'] = len(duplicates)

        # If this is a duplicate, get the parent
        if violation_dict.get('parent_violation_id'):
            parent = db.fetch_one(query, (violation_dict['parent_violation_id'],))
            violation_dict['parent'] = dict(parent) if parent else None

        return violation_dict

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error fetching violation details: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch violation: {str(e)}")


@router.get("/{violation_id}/duplicates")
async def get_violation_duplicates(
    violation_id: str,
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get all duplicate violations linked to this violation

    Args:
        violation_id: The parent violation ID

    Returns:
        List of duplicate violations
    """
    try:
        db = get_db()

        # Verify parent exists
        parent_query = "SELECT violation_id, status FROM violations WHERE violation_id = ?"
        parent = db.fetch_one(parent_query, (violation_id,))

        if not parent:
            raise HTTPException(status_code=404, detail=f"Violation {violation_id} not found")

        # Get duplicates
        query = """
            SELECT
                v.violation_id,
                v.scan_id,
                v.violation_type,
                v.sku_id,
                v.severity,
                v.product_name,
                v.brand,
                v.created_at,
                v.status,
                s.store_id,
                s.shelf_id,
                s.timestamp as scan_timestamp
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            WHERE v.parent_violation_id = ?
            ORDER BY v.created_at DESC
        """
        duplicates = db.execute_query(query, (violation_id,))

        return {
            "parent_violation_id": violation_id,
            "parent_status": parent['status'],
            "duplicate_count": len(duplicates),
            "duplicates": [dict(row) for row in duplicates]
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Error fetching duplicates: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch duplicates: {str(e)}")


@router.get("/summary/by-status")
async def get_violations_summary(
    store_id: Optional[str] = Query(None, description="Filter by store"),
    days: int = Query(7, description="Number of days to analyze"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get summary of violations grouped by status

    Returns:
        Count of violations by status (OPEN, RESOLVED, DUPLICATE)
    """
    try:
        db = get_db()

        where_clauses = []
        params = []

        if store_id:
            where_clauses.append("s.store_id = ?")
            params.append(store_id)

        where_clauses.append("date(v.created_at) >= date('now', ? || ' days')")
        params.append(f'-{days}')

        where_str = " AND ".join(where_clauses) if where_clauses else "1=1"

        query = f"""
            SELECT
                v.status,
                COUNT(*) as count,
                COUNT(DISTINCT v.scan_id) as scan_count,
                MIN(v.created_at) as first_occurrence,
                MAX(v.created_at) as last_occurrence
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            WHERE {where_str}
            GROUP BY v.status
            ORDER BY
                CASE v.status
                    WHEN 'OPEN' THEN 1
                    WHEN 'DUPLICATE' THEN 2
                    WHEN 'RESOLVED' THEN 3
                    ELSE 4
                END
        """

        results = db.execute_query(query, tuple(params))

        return {
            "days": days,
            "store_id": store_id,
            "summary": [dict(row) for row in results]
        }

    except Exception as e:
        print(f"❌ Error fetching violations summary: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch summary: {str(e)}")
