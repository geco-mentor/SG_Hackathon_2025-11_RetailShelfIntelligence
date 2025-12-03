"""
Pydantic models for CV service API
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    """Request model for prediction endpoint"""
    scan_id: str = Field(..., description="Unique scan identifier")
    store_id: str = Field(..., description="Store identifier")
    category: str = Field(..., description="Product category (Snacks, Dairy, etc.)")
    image_url: str = Field(..., description="Image URL or local path")


class BoundingBox(BaseModel):
    """Normalized bounding box [x, y, w, h] in 0-1 coordinates"""
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)
    w: float = Field(..., ge=0.0, le=1.0)
    h: float = Field(..., ge=0.0, le=1.0)


class Detection(BaseModel):
    """Product detection result"""
    sku: str = Field(..., description="SKU identifier")
    conf: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    bbox: List[float] = Field(..., description="Normalized bbox [x,y,w,h]")
    class_id: Optional[int] = Field(None, description="YOLO class ID")
    class_name: Optional[str] = Field(None, description="YOLO class name")
    depth_count: Optional[int] = Field(1, description="Number of products stacked in depth")


class PriceTag(BaseModel):
    """OCR-detected price tag"""
    sku_hint: Optional[str] = Field(None, description="Associated SKU if detectable")
    price_detected: str = Field(..., description="Detected price string")
    bbox: List[float] = Field(..., description="Normalized bbox [x,y,w,h]")
    confidence: Optional[float] = Field(None, description="OCR confidence")


class QualityCheck(BaseModel):
    """Image quality assessment"""
    ok: bool = Field(..., description="Overall quality pass/fail")
    issues: List[str] = Field(default_factory=list, description="Quality issues detected")
    metrics: Dict[str, float] = Field(default_factory=dict, description="Quality metrics")


class SKUCount(BaseModel):
    """Per-SKU product count"""
    sku: str = Field(..., description="SKU identifier")
    count: int = Field(..., description="Number of instances detected")
    product_name: Optional[str] = Field(None, description="Product name if available")
    avg_confidence: float = Field(..., description="Average confidence across all instances")


class PredictResponse(BaseModel):
    """Response model for prediction endpoint"""
    scan_id: str
    quality: QualityCheck
    detections: List[Detection]
    sku_counts: Optional[Dict[str, int]] = Field(default_factory=dict, description="Count per SKU (sku_id -> count)")
    price_tags: Optional[List[PriceTag]] = Field(default_factory=list)
    latency_ms: float = Field(..., description="Processing latency in milliseconds")
    metrics: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metrics")


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    service: str
    model_loaded: bool
    device: str
