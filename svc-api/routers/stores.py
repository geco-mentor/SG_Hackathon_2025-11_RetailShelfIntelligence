"""
Stores Router
Handles store information and listings
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Depends
from database import Database, get_db
from auth import CurrentUser, get_current_user

router = APIRouter(prefix="/api/stores", tags=["stores"])


# ============================================================================
# STORES ENDPOINTS
# ============================================================================

@router.get("")
async def get_stores(
    region: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None, alias="is_active"),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get stores filtered by user's access

    Query parameters:
    - region: Filter by region (optional)
    - is_active: Filter by active status (optional)

    Returns:
    - stores: List of store objects (filtered by user's accessible stores)
    """
    try:
        where_clauses = []
        params = []

        # Filter by accessible stores
        accessible_stores = current_user.get_accessible_stores()
        if accessible_stores is not None:
            # User has limited store access
            if len(accessible_stores) == 1:
                where_clauses.append("store_id = ?")
                params.append(accessible_stores[0])
            else:
                placeholders = ','.join('?' * len(accessible_stores))
                where_clauses.append(f"store_id IN ({placeholders})")
                params.extend(accessible_stores)
        # else: Regional manager can see all stores

        if region:
            where_clauses.append("region = ?")
            params.append(region)

        if is_active is not None:
            where_clauses.append("is_active = ?")
            params.append(1 if is_active else 0)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT store_id, store_name, location, region, is_active, created_at, updated_at
            FROM stores
            WHERE 1=1 {where_str}
            ORDER BY store_name
        """

        stores = db.execute_query(query, tuple(params) if params else None)

        # Convert is_active from int to bool for each store
        for store in stores:
            store['is_active'] = bool(store['is_active'])
            # Format for mobile app compatibility
            store['id'] = store['store_id']
            store['name'] = store['store_name']

        return {
            "stores": stores,
            "total": len(stores)
        }

    except Exception as e:
        print(f"❌ Get stores error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch stores: {str(e)}")
