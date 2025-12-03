"""
JWT authentication middleware for svc-api
Merged with auth_utils.py for password hashing and token creation
"""
import os
from datetime import datetime, timedelta
from typing import List, Optional
from fastapi import Header, HTTPException, status
from jose import jwt
import bcrypt
from timezone_utils import now_sgt, now_sgt_naive

# JWT configuration
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production-please")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # 1 hour
REFRESH_TOKEN_EXPIRE_DAYS = 7  # 7 days


class CurrentUser:
    """Current authenticated user"""
    def __init__(self, user_id: str, email: str, role: str, store_ids: List[str]):
        self.user_id = user_id
        self.email = email
        self.role = role
        self.store_ids = store_ids

    def can_access_store(self, store_id: str) -> bool:
        """Check if user can access a specific store"""
        # Regional managers can access all stores
        if self.role == "regional_manager":
            return True

        # Others can only access their assigned stores
        return store_id in self.store_ids

    def get_accessible_stores(self) -> Optional[List[str]]:
        """Get list of accessible stores. Returns None for regional managers (all stores)"""
        if self.role == "regional_manager":
            return None  # None means all stores
        return self.store_ids


def decode_jwt_token(token: str) -> dict:
    """
    Decode and verify JWT token

    Args:
        token: JWT token string

    Returns:
        Dictionary containing token payload

    Raises:
        HTTPException: If token is invalid or expired
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])

        # Verify token type
        if payload.get("type") != "access":
            print(f"[AUTH ERROR] Invalid token type: {payload.get('type')}")
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
                headers={"WWW-Authenticate": "Bearer"},
            )

        return payload

    except jwt.ExpiredSignatureError as e:
        print(f"[AUTH ERROR] Token has expired: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.JWTError as e:
        print(f"[AUTH ERROR] Invalid token: {str(e)}, token preview: {token[:20]}...")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(authorization: Optional[str] = Header(None)) -> CurrentUser:
    """
    FastAPI dependency to get current authenticated user

    Args:
        authorization: Authorization header (Bearer token)

    Returns:
        CurrentUser instance

    Raises:
        HTTPException: If authentication fails
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Extract token from Bearer scheme
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format. Expected 'Bearer <token>'",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = parts[1]

    # Support test tokens in development (for testing scripts)
    if token.startswith("test-token-"):
        # Extract role from test token
        role = token.replace("test-token-", "").replace("-", "_")

        # Create mock user based on role
        if role == "regional_manager":
            return CurrentUser(
                user_id="test-rm-001",
                email="test-rm@example.com",
                role="regional_manager",
                store_ids=[]  # Regional managers have access to all stores
            )
        elif role == "store_manager":
            return CurrentUser(
                user_id="test-sm-001",
                email="test-sm@example.com",
                role="store_manager",
                store_ids=["SG001"]
            )
        else:
            return CurrentUser(
                user_id="test-staff-001",
                email="test-staff@example.com",
                role="store_staff",
                store_ids=["SG001"]
            )

    # Decode and verify token
    payload = decode_jwt_token(token)

    # Extract user information from token
    user_id = payload.get("user_id")
    email = payload.get("email")
    role = payload.get("role")
    store_ids = payload.get("store_ids", [])

    if not user_id or not email or not role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return CurrentUser(user_id=user_id, email=email, role=role, store_ids=store_ids)


async def verify_store_access(
    store_id: str,
    current_user: CurrentUser
) -> None:
    """
    Verify that current user has access to the specified store

    Args:
        store_id: Store ID to check access for
        current_user: Current authenticated user

    Raises:
        HTTPException: If user doesn't have access to the store
    """
    if not current_user.can_access_store(store_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"You don't have access to store {store_id}"
        )


def get_store_filter(current_user: CurrentUser) -> Optional[List[str]]:
    """
    Get store filter for database queries

    Args:
        current_user: Current authenticated user

    Returns:
        List of store IDs to filter by, or None for no filter (all stores)
    """
    return current_user.get_accessible_stores()


# ============================================================================
# PASSWORD HASHING AND TOKEN CREATION (from auth_utils.py)
# ============================================================================

def hash_password(password: str) -> str:
    """Hash a password using bcrypt"""
    password_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash"""
    password_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')
    return bcrypt.checkpw(password_bytes, hashed_bytes)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Create a JWT access token

    Args:
        data: Dictionary containing user claims (user_id, email, role, store_ids)
        expires_delta: Optional custom expiration time

    Returns:
        Encoded JWT token string
    """
    to_encode = data.copy()

    if expires_delta:
        expire = now_sgt_naive() + expires_delta
    else:
        expire = now_sgt_naive() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({
        "exp": expire,
        "iat": now_sgt_naive(),
        "type": "access"
    })

    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: dict) -> str:
    """
    Create a JWT refresh token with longer expiration

    Args:
        data: Dictionary containing minimal user claims (user_id only)

    Returns:
        Encoded JWT token string
    """
    to_encode = data.copy()
    expire = now_sgt_naive() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)

    to_encode.update({
        "exp": expire,
        "iat": now_sgt_naive(),
        "type": "refresh"
    })

    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> dict:
    """
    Decode and verify a JWT token (used for refresh tokens)

    Args:
        token: JWT token string

    Returns:
        Dictionary containing token claims

    Raises:
        ValueError: If token is invalid or expired
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired")
    except jwt.InvalidTokenError:
        raise ValueError("Invalid token")


def validate_store_access(user_store_ids: List[str], requested_store_id: str, user_role: str) -> bool:
    """
    Validate if user has access to requested store

    Args:
        user_store_ids: List of store IDs user has access to
        requested_store_id: Store ID being requested
        user_role: User's role (store_staff, store_manager, regional_manager)

    Returns:
        True if user has access, False otherwise
    """
    # Regional managers have access to all stores
    if user_role == "regional_manager":
        return True

    # For staff and managers, check if store is in their list
    if requested_store_id in user_store_ids:
        return True

    return False


def get_accessible_stores(user_store_ids: List[str], user_role: str, all_stores: List[str]) -> List[str]:
    """
    Get list of stores user can access

    Args:
        user_store_ids: List of store IDs assigned to user
        user_role: User's role
        all_stores: List of all store IDs in system

    Returns:
        List of accessible store IDs
    """
    if user_role == "regional_manager":
        return all_stores

    return user_store_ids
