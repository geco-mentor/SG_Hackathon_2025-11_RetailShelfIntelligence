"""
Admin Router
Handles user management and store management
Regional Managers only
"""
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query, Depends, Form
from database import Database, get_db
from auth import CurrentUser, get_current_user
import hashlib

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ============================================================================
# USER MANAGEMENT
# ============================================================================

@router.get("/users")
async def get_users(
    role: Optional[str] = Query(None),
    store_id: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get all users (Regional Managers only)

    Query parameters:
    - role: Filter by role (optional)
    - store_id: Filter by store (optional)
    """
    try:
        # Verify role - only regional managers
        if current_user.role != 'regional_manager':
            raise HTTPException(status_code=403, detail="Regional Manager role required")

        where_clauses = []
        params = []

        if role:
            where_clauses.append("role = ?")
            params.append(role)

        if store_id:
            where_clauses.append("store_ids LIKE ?")
            params.append(f"%{store_id}%")

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT user_id, email, name, role, store_ids, is_active, created_at
            FROM users
            WHERE 1=1 {where_str}
            ORDER BY created_at DESC
        """

        users = db.execute_query(query, tuple(params) if params else None)

        # Parse store_ids JSON
        import json
        for user in users:
            if user['store_ids']:
                try:
                    user['store_ids'] = json.loads(user['store_ids'])
                except:
                    user['store_ids'] = []
            else:
                user['store_ids'] = []

        return {
            "users": users,
            "total": len(users)
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Get users error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch users: {str(e)}")


@router.post("/users", status_code=201)
async def create_user(
    email: str = Form(...),
    password: str = Form(...),
    name: str = Form(...),
    role: str = Form(...),
    store_ids: str = Form(...),  # JSON array as string
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Create a new user (Regional Managers only)

    Form parameters:
    - email: User email
    - password: User password (will be hashed)
    - name: User full name
    - role: User role (store_staff, store_manager, regional_manager)
    - store_ids: JSON array of store IDs (e.g., '["SG001", "SG002"]')
    """
    try:
        # Verify role - only regional managers
        if current_user.role != 'regional_manager':
            raise HTTPException(status_code=403, detail="Regional Manager role required")

        # Validate role
        valid_roles = ['store_staff', 'store_manager', 'regional_manager']
        if role not in valid_roles:
            raise HTTPException(status_code=400, detail=f"Invalid role. Must be one of: {valid_roles}")

        # Hash password
        password_hash = hashlib.sha256(password.encode()).hexdigest()

        # Generate user ID
        import uuid
        user_id = f"USR{str(uuid.uuid4())[:8].upper()}"

        # Insert user
        query = """
            INSERT INTO users (user_id, email, password_hash, name, role, store_ids, is_active)
            VALUES (?, ?, ?, ?, ?, ?, 1)
        """

        with db.get_cursor() as cursor:
            cursor.execute(query, (user_id, email, password_hash, name, role, store_ids))

        return {
            "user_id": user_id,
            "message": "User created successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Create user error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create user: {str(e)}")


@router.put("/users/{user_id}")
async def update_user(
    user_id: str,
    email: Optional[str] = Form(None),
    password: Optional[str] = Form(None),
    name: Optional[str] = Form(None),
    role: Optional[str] = Form(None),
    store_ids: Optional[str] = Form(None),
    is_active: Optional[bool] = Form(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Update a user (Regional Managers and Store Managers)

    Regional Managers can update any user.
    Store Managers can only update users in their own stores.

    Form parameters (all optional):
    - email: User email
    - password: User password (will be hashed)
    - name: User full name
    - role: User role (store_staff, store_manager, regional_manager)
    - store_ids: JSON array of store IDs (e.g., '["SG001", "SG002"]')
    - is_active: Active status (true/false)
    """
    try:
        # Check if user exists first
        check_query = "SELECT user_id, role, store_ids FROM users WHERE user_id = ?"
        existing_user = db.execute_one(check_query, (user_id,))

        if not existing_user:
            raise HTTPException(status_code=404, detail="User not found")

        # Permission checks
        if current_user.role == 'regional_manager':
            # Regional managers can update anyone
            pass
        elif current_user.role == 'store_manager':
            # Store managers can only update users in their stores
            import json
            user_store_ids = json.loads(existing_user['store_ids']) if existing_user['store_ids'] else []

            # Check if any of the user's stores overlap with the manager's stores
            has_access = any(store_id in current_user.store_ids for store_id in user_store_ids)

            if not has_access:
                raise HTTPException(
                    status_code=403,
                    detail="You can only update users assigned to your stores"
                )

            # Store managers cannot change role or store assignments
            if role is not None and role != existing_user['role']:
                raise HTTPException(
                    status_code=403,
                    detail="Store Managers cannot change user roles"
                )
            if store_ids is not None:
                raise HTTPException(
                    status_code=403,
                    detail="Store Managers cannot change store assignments"
                )
        else:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        # Build update query
        update_fields = []
        params = []

        if email is not None:
            update_fields.append("email = ?")
            params.append(email)

        if password is not None:
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            update_fields.append("password_hash = ?")
            params.append(password_hash)

        if name is not None:
            update_fields.append("name = ?")
            params.append(name)

        if role is not None:
            valid_roles = ['store_staff', 'store_manager', 'regional_manager']
            if role not in valid_roles:
                raise HTTPException(status_code=400, detail=f"Invalid role. Must be one of: {valid_roles}")
            update_fields.append("role = ?")
            params.append(role)

        if store_ids is not None:
            update_fields.append("store_ids = ?")
            params.append(store_ids)

        if is_active is not None:
            update_fields.append("is_active = ?")
            params.append(1 if is_active else 0)

        if not update_fields:
            raise HTTPException(status_code=400, detail="No fields to update")

        # Add updated_at timestamp
        update_fields.append("updated_at = CURRENT_TIMESTAMP")

        # Execute update
        params.append(user_id)
        query = f"UPDATE users SET {', '.join(update_fields)} WHERE user_id = ?"
        db.execute_update(query, tuple(params))

        # Fetch updated user
        fetch_query = "SELECT user_id, email, name, role, store_ids, is_active, created_at, updated_at FROM users WHERE user_id = ?"
        updated_user = db.execute_one(fetch_query, (user_id,))

        # Parse store_ids JSON
        import json
        if updated_user['store_ids']:
            try:
                updated_user['store_ids'] = json.loads(updated_user['store_ids'])
            except:
                updated_user['store_ids'] = []
        else:
            updated_user['store_ids'] = []

        return {
            "message": "User updated successfully",
            "user": updated_user
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Update user error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update user: {str(e)}")


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Delete a user (Regional Managers only)
    """
    try:
        # Verify role - only regional managers
        if current_user.role != 'regional_manager':
            raise HTTPException(status_code=403, detail="Regional Manager role required")

        # Prevent self-deletion
        if user_id == current_user.user_id:
            raise HTTPException(status_code=400, detail="Cannot delete your own account")

        # Delete user
        query = "DELETE FROM users WHERE user_id = ?"
        affected = db.execute_update(query, (user_id,))

        if affected == 0:
            raise HTTPException(status_code=404, detail="User not found")

        return {"message": "User deleted successfully"}

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Delete user error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete user: {str(e)}")


# ============================================================================
# STORE MANAGEMENT
# ============================================================================

@router.get("/stores")
async def get_all_stores(
    region: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Get all stores (Regional Managers only)

    Query parameters:
    - region: Filter by region (optional)
    - is_active: Filter by active status (optional)
    """
    try:
        # Verify role - only regional managers
        if current_user.role != 'regional_manager':
            raise HTTPException(status_code=403, detail="Regional Manager role required")

        where_clauses = []
        params = []

        if region:
            where_clauses.append("region = ?")
            params.append(region)

        if is_active is not None:
            where_clauses.append("is_active = ?")
            params.append(1 if is_active else 0)

        where_str = " AND " + " AND ".join(where_clauses) if where_clauses else ""

        query = f"""
            SELECT *
            FROM stores
            WHERE 1=1 {where_str}
            ORDER BY store_name
        """

        stores = db.execute_query(query, tuple(params) if params else None)

        for store in stores:
            store['is_active'] = bool(store['is_active'])

        return {
            "stores": stores,
            "total": len(stores)
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Get stores error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to fetch stores: {str(e)}")


@router.post("/stores", status_code=201)
async def create_store(
    store_id: str = Form(...),
    store_name: str = Form(...),
    location: str = Form(...),
    region: str = Form(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Create a new store (Regional Managers only)

    Form parameters:
    - store_id: Unique store identifier (e.g., 'SG003')
    - store_name: Store display name
    - location: Store location/address
    - region: Region code (e.g., 'Singapore', 'Malaysia')
    """
    try:
        # Verify role - only regional managers
        if current_user.role != 'regional_manager':
            raise HTTPException(status_code=403, detail="Regional Manager role required")

        # Insert store
        query = """
            INSERT INTO stores (store_id, store_name, location, region, is_active)
            VALUES (?, ?, ?, ?, 1)
        """

        with db.get_cursor() as cursor:
            cursor.execute(query, (store_id, store_name, location, region))

        return {
            "store_id": store_id,
            "message": "Store created successfully"
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Create store error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to create store: {str(e)}")


@router.put("/stores/{store_id}")
async def update_store(
    store_id: str,
    store_name: Optional[str] = Form(None),
    location: Optional[str] = Form(None),
    region: Optional[str] = Form(None),
    is_active: Optional[bool] = Form(None),
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Update a store (Regional Managers and Store Managers)

    Regional Managers can update any store.
    Store Managers can only update stores they are assigned to.

    Form parameters (all optional):
    - store_name: Store display name
    - location: Store location/address
    - region: Region code (e.g., 'Singapore', 'Malaysia')
    - is_active: Active status (true/false)
    """
    try:
        # Check if store exists first
        check_query = "SELECT store_id FROM stores WHERE store_id = ?"
        existing_store = db.execute_one(check_query, (store_id,))

        if not existing_store:
            raise HTTPException(status_code=404, detail="Store not found")

        # Permission checks
        if current_user.role == 'regional_manager':
            # Regional managers can update any store
            pass
        elif current_user.role == 'store_manager':
            # Store managers can only update their own stores
            if store_id not in current_user.store_ids:
                raise HTTPException(
                    status_code=403,
                    detail="You can only update stores you are assigned to"
                )
        else:
            raise HTTPException(status_code=403, detail="Insufficient permissions")

        # Build update query
        update_fields = []
        params = []

        if store_name is not None:
            update_fields.append("store_name = ?")
            params.append(store_name)

        if location is not None:
            update_fields.append("location = ?")
            params.append(location)

        if region is not None:
            update_fields.append("region = ?")
            params.append(region)

        if is_active is not None:
            update_fields.append("is_active = ?")
            params.append(1 if is_active else 0)

        if not update_fields:
            raise HTTPException(status_code=400, detail="No fields to update")

        # Add updated_at timestamp
        update_fields.append("updated_at = CURRENT_TIMESTAMP")

        # Execute update
        params.append(store_id)
        query = f"UPDATE stores SET {', '.join(update_fields)} WHERE store_id = ?"
        db.execute_update(query, tuple(params))

        # Fetch updated store
        fetch_query = "SELECT * FROM stores WHERE store_id = ?"
        updated_store = db.execute_one(fetch_query, (store_id,))

        updated_store['is_active'] = bool(updated_store['is_active'])

        return {
            "message": "Store updated successfully",
            "store": updated_store
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Update store error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update store: {str(e)}")


@router.delete("/stores/{store_id}")
async def delete_store(
    store_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db)
):
    """
    Delete a store (Regional Managers only)

    Note: This will soft-delete the store by setting is_active to 0
    """
    try:
        # Verify role - only regional managers
        if current_user.role != 'regional_manager':
            raise HTTPException(status_code=403, detail="Regional Manager role required")

        # Soft delete - set is_active to 0
        query = "UPDATE stores SET is_active = 0 WHERE store_id = ?"
        affected = db.execute_update(query, (store_id,))

        if affected == 0:
            raise HTTPException(status_code=404, detail="Store not found")

        return {"message": "Store deactivated successfully"}

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Delete store error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to delete store: {str(e)}")
