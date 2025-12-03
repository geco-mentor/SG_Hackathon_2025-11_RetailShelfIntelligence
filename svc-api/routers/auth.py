"""
Authentication Router
Handles login, token refresh, and user information
"""
import json
from fastapi import APIRouter, HTTPException, Query, Depends
from database import Database, get_db
from models import LoginRequest, LoginResponse, RefreshTokenRequest, User
from auth import verify_password, create_access_token, create_refresh_token, decode_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(request: LoginRequest, db: Database = Depends(get_db)):
    """
    Authenticate user and return JWT tokens

    Body parameters:
    - email: User email
    - password: User password

    Returns:
    - access_token: JWT access token (1 hour)
    - refresh_token: JWT refresh token (7 days)
    - user: User information
    """
    try:
        # Query user from database
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT user_id, email, password_hash, name, role, store_ids, is_active, created_at, updated_at
                FROM users
                WHERE email = ? AND is_active = 1
            """, (request.email,))

            user_row = cursor.fetchone()

            if not user_row:
                raise HTTPException(status_code=401, detail="Invalid email or password")

            # Verify password
            if not verify_password(request.password, user_row['password_hash']):
                raise HTTPException(status_code=401, detail="Invalid email or password")

            # Parse store_ids from JSON
            store_ids = json.loads(user_row['store_ids']) if user_row['store_ids'] else []

            # Get primary store name from stores table
            store_name = None
            if store_ids:
                cursor.execute("""
                    SELECT store_name FROM stores WHERE store_id = ?
                """, (store_ids[0],))
                store_row = cursor.fetchone()
                if store_row:
                    store_name = store_row['store_name']
                else:
                    store_name = store_ids[0]  # Fallback to store_id if not found
            elif user_row['role'] == 'regional_manager' or user_row['role'] == 'brand_manager':
                store_name = "All Stores"

            # Create user object
            user = User(
                user_id=user_row['user_id'],
                email=user_row['email'],
                name=user_row['name'],
                role=user_row['role'],
                store_ids=store_ids,
                store_name=store_name,
                is_active=bool(user_row['is_active']),
                created_at=user_row['created_at'],
                updated_at=user_row['updated_at']
            )

            # Create JWT tokens
            token_data = {
                'user_id': user.user_id,
                'email': user.email,
                'role': user.role,
                'store_ids': user.store_ids
            }

            access_token = create_access_token(token_data)
            refresh_token = create_refresh_token({'user_id': user.user_id})

            print(f"✅ User logged in: {user.email} ({user.role})")

            return LoginResponse(
                access_token=access_token,
                refresh_token=refresh_token,
                token_type="bearer",
                user=user
            )

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Login error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Login failed: {str(e)}")


@router.post("/refresh")
async def refresh_token(request: RefreshTokenRequest, db: Database = Depends(get_db)):
    """
    Refresh access token using refresh token

    Body parameters:
    - refresh_token: JWT refresh token

    Returns:
    - access_token: New JWT access token
    - token_type: "bearer"
    """
    try:
        # Decode refresh token
        payload = decode_token(request.refresh_token)

        if payload.get('type') != 'refresh':
            raise HTTPException(status_code=401, detail="Invalid token type")

        user_id = payload.get('user_id')
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")

        # Get user from database
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT user_id, email, role, store_ids, is_active
                FROM users
                WHERE user_id = ? AND is_active = 1
            """, (user_id,))

            user_row = cursor.fetchone()

            if not user_row:
                raise HTTPException(status_code=401, detail="User not found")

            # Parse store_ids
            store_ids = json.loads(user_row['store_ids']) if user_row['store_ids'] else []

            # Create new access token
            token_data = {
                'user_id': user_row['user_id'],
                'email': user_row['email'],
                'role': user_row['role'],
                'store_ids': store_ids
            }

            new_access_token = create_access_token(token_data)

            return {
                'access_token': new_access_token,
                'token_type': 'bearer'
            }

    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Token refresh error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Token refresh failed: {str(e)}")


@router.get("/me", response_model=User)
async def get_current_user_endpoint(authorization: str = Query(None, alias="Authorization"), db: Database = Depends(get_db)):
    """
    Get current user information from JWT token

    Headers:
    - Authorization: Bearer <access_token>

    Returns:
    - User information
    """
    try:
        if not authorization or not authorization.startswith('Bearer '):
            raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

        # Extract token
        token = authorization.split(' ')[1]

        # Decode token
        payload = decode_token(token)

        if payload.get('type') != 'access':
            raise HTTPException(status_code=401, detail="Invalid token type")

        user_id = payload.get('user_id')
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")

        # Get user from database
        with db.get_cursor() as cursor:
            cursor.execute("""
                SELECT user_id, email, name, role, store_ids, is_active, created_at, updated_at
                FROM users
                WHERE user_id = ? AND is_active = 1
            """, (user_id,))

            user_row = cursor.fetchone()

            if not user_row:
                raise HTTPException(status_code=401, detail="User not found")

            # Parse store_ids
            store_ids = json.loads(user_row['store_ids']) if user_row['store_ids'] else []

            # Get primary store name from stores table
            store_name = None
            if store_ids:
                cursor.execute("""
                    SELECT store_name FROM stores WHERE store_id = ?
                """, (store_ids[0],))
                store_row = cursor.fetchone()
                if store_row:
                    store_name = store_row['store_name']
                else:
                    store_name = store_ids[0]  # Fallback to store_id if not found
            elif user_row['role'] == 'regional_manager' or user_row['role'] == 'brand_manager':
                store_name = "All Stores"

            return User(
                user_id=user_row['user_id'],
                email=user_row['email'],
                name=user_row['name'],
                role=user_row['role'],
                store_ids=store_ids,
                store_name=store_name,
                is_active=bool(user_row['is_active']),
                created_at=user_row['created_at'],
                updated_at=user_row['updated_at']
            )

    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Get current user error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get user: {str(e)}")
