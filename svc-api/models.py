from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime, date
from enum import Enum


class QualityStatus(str, Enum):
    GOOD = "GOOD"
    FAIR = "FAIR"
    POOR = "POOR"


class ScanStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ActionType(str, Enum):
    RESTOCK = "RESTOCK"
    MOVE = "MOVE"
    REMOVE_OR_RELOCATE = "REMOVE_OR_RELOCATE"
    ADD_FACINGS = "ADD_FACINGS"
    REPRINT_LABEL = "REPRINT_LABEL"


class Priority(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class ActionStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    CANCELLED = "CANCELLED"


# Detection model
class Detection(BaseModel):
    sku: str
    bbox: List[float]  # [x, y, w, h] normalized
    conf: float
    label: Optional[str] = None
    depth_count: Optional[int] = 1  # Number of products stacked in depth (1-4)


# Violation model
class Violation(BaseModel):
    type: str
    sku: Optional[str] = None
    slot_id: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


# Quality metrics
class QualityMetrics(BaseModel):
    lighting: float
    blur: float
    coverage: float


# Recommendation model
class Recommendation(BaseModel):
    type: str
    priority: str
    sku_id: Optional[str] = None
    product_name: Optional[str] = None
    action: str
    details: Optional[dict] = None  # Additional metadata for action creation

# Scan model
class Scan(BaseModel):
    scan_id: str
    store_id: str
    store_name: str
    aisle: str
    category: str
    timestamp: str
    image_url: str
    thumbnail_url: Optional[str] = None
    quality_status: QualityStatus
    quality_metrics: Optional[QualityMetrics] = None
    quality_hints: Optional[List[str]] = None
    detections: List[Detection]
    violations: Optional[List[Violation]] = None
    recommendations: Optional[List[Recommendation]] = None
    total_detections: int
    total_violations: int
    # Async processing fields
    processing_status: Optional[ScanStatus] = ScanStatus.COMPLETED  # Default to COMPLETED for backward compatibility
    task_id: Optional[str] = None  # Celery task ID
    progress: Optional[int] = 100  # 0-100, default to 100 for completed
    error_message: Optional[str] = None  # Error details if failed


# Action model
class Action(BaseModel):
    action_id: str
    scan_id: str
    store_id: str
    store_name: str
    aisle: str
    action_type: ActionType
    priority: Priority
    status: ActionStatus
    sku: Optional[str] = None
    slot_id: Optional[str] = None
    description: str
    details: Optional[Dict[str, Any]] = None
    created_at: str
    due_at: Optional[str] = None
    completed_at: Optional[str] = None
    completed_by: Optional[str] = None


# Store model
class Store(BaseModel):
    store_id: str
    store_name: str
    location: str
    region: str


# Request/Response models
class UpdateActionRequest(BaseModel):
    status: Optional[ActionStatus] = None
    completed_by: Optional[str] = None
    completed_at: Optional[str] = None


class BulkUpdateActionsRequest(BaseModel):
    action_ids: List[str]
    status: Optional[ActionStatus] = None
    completed_by: Optional[str] = None
    completed_at: Optional[str] = None


class ScanListResponse(BaseModel):
    scans: List[Scan]
    total: int


class ActionListResponse(BaseModel):
    actions: List[Action]
    total: int


# ============================================================================
# METADATA MODELS (from svc-meta)
# ============================================================================

class CategoryEnum(str, Enum):
    SNACKS = "Snacks"
    BEVERAGES = "Beverages"
    DAIRY = "Dairy"
    EGGS = "Eggs"
    CEREALS = "Cereals"


class CurrencyEnum(str, Enum):
    SGD = "SGD"
    USD = "USD"
    EUR = "EUR"


# Product models
class ProductBase(BaseModel):
    sku_id: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=500)
    brand: str = Field(..., min_length=1, max_length=200)
    category: CategoryEnum
    pack_size: Optional[str] = Field(None, max_length=100)
    barcode: Optional[str] = Field(None, max_length=50)
    is_top_sku: bool = False


class Product(ProductBase):
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ProductCreate(ProductBase):
    pass


class ProductUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=500)
    brand: Optional[str] = Field(None, min_length=1, max_length=200)
    category: Optional[CategoryEnum] = None
    pack_size: Optional[str] = Field(None, max_length=100)
    barcode: Optional[str] = Field(None, max_length=50)
    is_top_sku: Optional[bool] = None


# Shelf models
class ShelfBase(BaseModel):
    shelf_id: str = Field(..., min_length=1, max_length=100)
    category: CategoryEnum
    aisle: Optional[str] = Field(None, max_length=50)
    rows: int = Field(..., gt=0, le=20)
    columns: int = Field(..., gt=0, le=50)
    width_cm: Optional[int] = Field(None, gt=0)
    height_cm: Optional[int] = Field(None, gt=0)


class Shelf(ShelfBase):
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ShelfCreate(ShelfBase):
    pass


# Slot position model
class SlotPosition(BaseModel):
    x: float = Field(..., ge=0.0, le=1.0, description="Normalized X position (0-1)")
    y: float = Field(..., ge=0.0, le=1.0, description="Normalized Y position (0-1)")
    w: float = Field(..., ge=0.0, le=1.0, description="Normalized width (0-1)")
    h: float = Field(..., ge=0.0, le=1.0, description="Normalized height (0-1)")

    @field_validator('w')
    @classmethod
    def validate_width(cls, v, info):
        if 'x' in info.data and info.data['x'] + v > 1.0:
            raise ValueError('x + w must be <= 1.0')
        return v

    @field_validator('h')
    @classmethod
    def validate_height(cls, v, info):
        if 'y' in info.data and info.data['y'] + v > 1.0:
            raise ValueError('y + h must be <= 1.0')
        return v


# Slot model
class Slot(BaseModel):
    slot_id: str = Field(..., min_length=1, max_length=50)
    row_number: Optional[int] = Field(None, ge=1, le=20, description="Row number (1-indexed)")
    column_number: Optional[int] = Field(None, ge=1, le=50, description="Column number (1-indexed)")
    expected_sku: Optional[str] = Field(None, max_length=100)
    expected_facings: int = Field(1, ge=1, le=20)
    position: Optional[SlotPosition] = Field(None, description="Position coordinates (optional if row_number and column_number provided)")


# Planogram models
class PlanogramBase(BaseModel):
    planogram_id: str = Field(..., min_length=1, max_length=100)
    shelf_id: str = Field(..., min_length=1, max_length=100)
    rows: Optional[int] = Field(None, gt=0, le=20, description="Optional - can be inferred from slots")
    columns: Optional[int] = Field(None, gt=0, le=50, description="Optional - can be inferred from slots")
    slots: List[Slot] = Field(..., min_items=1)

    @field_validator('slots')
    @classmethod
    def validate_slots(cls, v):
        # Check for unique slot_ids
        slot_ids = [slot.slot_id for slot in v]
        if len(slot_ids) != len(set(slot_ids)):
            raise ValueError('slot_id must be unique within planogram')
        return v


class Planogram(PlanogramBase):
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PlanogramCreate(PlanogramBase):
    pass


# Store planogram map models
class StorePlanogramMapBase(BaseModel):
    store_id: str = Field(..., min_length=1, max_length=100)
    category: CategoryEnum
    planogram_id: str = Field(..., min_length=1, max_length=100)
    effective_from: date = Field(default_factory=date.today)
    effective_to: Optional[date] = None

    @field_validator('effective_to')
    @classmethod
    def validate_dates(cls, v, info):
        if v is not None and 'effective_from' in info.data:
            if v < info.data['effective_from']:
                raise ValueError('effective_to must be >= effective_from')
        return v


class StorePlanogramMap(StorePlanogramMapBase):
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class StorePlanogramMapCreate(StorePlanogramMapBase):
    pass


# Pricing models
class PricingBase(BaseModel):
    sku_id: str = Field(..., min_length=1, max_length=100)
    price: float = Field(..., ge=0, le=9999999.99)
    currency: CurrencyEnum = CurrencyEnum.SGD
    effective_from: date = Field(default_factory=date.today)
    effective_to: Optional[date] = None

    @field_validator('effective_to')
    @classmethod
    def validate_dates(cls, v, info):
        if v is not None and 'effective_from' in info.data:
            if v < info.data['effective_from']:
                raise ValueError('effective_to must be >= effective_from')
        return v


class Pricing(PricingBase):
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class PricingCreate(PricingBase):
    pass


# Bulk upload responses
class BulkUploadResult(BaseModel):
    inserted: int = 0
    updated: int = 0
    skipped: int = 0
    errors: List[str] = Field(default_factory=list)
    total: int = 0


# Query response models
class StorePlanogramQuery(BaseModel):
    store_id: str
    category: CategoryEnum
    planogram_id: str
    effective_from: date
    effective_to: Optional[date] = None


# User role enum
class UserRole(str, Enum):
    STORE_STAFF = "store_staff"
    STORE_MANAGER = "store_manager"
    REGIONAL_MANAGER = "regional_manager"
    BRAND_MANAGER = "brand_manager"


# User models
class UserBase(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    name: str = Field(..., min_length=1, max_length=200)
    role: UserRole
    store_ids: List[str] = Field(default_factory=list, description="List of store IDs user has access to")
    store_name: Optional[str] = Field(None, description="Primary store name for display")
    is_active: bool = True


class User(UserBase):
    user_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=100)


class UserUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    role: Optional[UserRole] = None
    store_ids: Optional[List[str]] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=8, max_length=100)


# Authentication models
class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=100)


class LoginResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: User


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class TokenData(BaseModel):
    user_id: str
    email: str
    role: str
    store_ids: List[str]
