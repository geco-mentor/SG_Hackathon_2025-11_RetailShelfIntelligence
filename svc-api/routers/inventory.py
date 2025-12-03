"""
Inventory Router
Handles inventory management, low stock alerts, and restock actions
"""
from typing import Optional, List
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel
from database import Database, get_db
from services.inventory import InventoryService, InventoryLevel, RestockAction

router = APIRouter(tags=["inventory"], prefix="/inventory")


class InventoryResponse(BaseModel):
    """Response model for inventory level"""
    sku_id: str
    product_name: str
    store_id: str
    backroom_on_hand: int
    backroom_reserved: int
    backroom_available: int
    warehouse_available: int
    total_available: int
    can_restock: bool
    min_stock_level: int
    max_stock_level: int
    restock_needed: bool


class RestockActionResponse(BaseModel):
    """Response model for restock action"""
    sku_id: str
    product_name: str
    gap_id: str
    gap_capacity: int
    recommended_quantity: int
    source: str
    feasibility: str
    action_text: str
    priority: int
    estimated_time_hours: Optional[int]


class LowStockItem(BaseModel):
    """Response model for low stock item"""
    sku_id: str
    product_name: str
    quantity_on_hand: int
    min_stock_level: int
    max_stock_level: int
    stock_percentage: float
    urgency: str


# ============================================================================
# LOW STOCK ENDPOINTS (Must be before /{store_id}/{sku_id} to avoid routing conflict)
# ============================================================================

@router.get("/{store_id}/low-stock", response_model=List[LowStockItem])
async def get_low_stock_items(
    store_id: str,
    threshold_pct: float = Query(0.5, ge=0.0, le=1.0, description="Stock threshold percentage"),
    db: Database = Depends(get_db)
):
    """
    Get items running low on stock at a store

    Args:
        store_id: Store identifier (e.g., 'SG001')
        threshold_pct: Alert when stock below this % of max (default 0.5 = 50%)

    Returns:
        List of low stock items sorted by urgency
    """
    try:
        inventory_service = InventoryService(db_path=db.db_path)
        low_stock_items = inventory_service.get_low_stock_items(store_id, threshold_pct)

        return [
            LowStockItem(
                sku_id=item['sku_id'],
                product_name=item['product_name'],
                quantity_on_hand=item['quantity_on_hand'],
                min_stock_level=item['min_stock_level'],
                max_stock_level=item['max_stock_level'],
                stock_percentage=item['stock_percentage'],
                urgency=item['urgency']
            )
            for item in low_stock_items
        ]

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get low stock items: {str(e)}"
        )


# ============================================================================
# INVENTORY LEVEL ENDPOINTS
# ============================================================================

@router.get("/{store_id}/{sku_id}", response_model=InventoryResponse)
async def get_inventory_level(
    store_id: str,
    sku_id: str,
    db: Database = Depends(get_db)
):
    """
    Get inventory level for a specific SKU at a store

    Args:
        store_id: Store identifier (e.g., 'SG001')
        sku_id: Product SKU

    Returns:
        InventoryResponse with current stock levels
    """
    try:
        inventory_service = InventoryService(db_path=db.db_path)
        inventory = inventory_service.get_inventory_level(store_id, sku_id)

        if not inventory:
            raise HTTPException(
                status_code=404,
                detail=f"Inventory not found for SKU {sku_id} at store {store_id}"
            )

        return InventoryResponse(
            sku_id=inventory.sku_id,
            product_name=inventory.product_name,
            store_id=inventory.store_id,
            backroom_on_hand=inventory.backroom_on_hand,
            backroom_reserved=inventory.backroom_reserved,
            backroom_available=inventory.backroom_available,
            warehouse_available=inventory.warehouse_available,
            total_available=inventory.total_available,
            can_restock=inventory.can_restock,
            min_stock_level=inventory.min_stock_level,
            max_stock_level=inventory.max_stock_level,
            restock_needed=inventory.restock_needed
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get inventory level: {str(e)}"
        )


# ============================================================================
# RESTOCK FEASIBILITY ENDPOINTS
# ============================================================================

@router.post("/restock-feasibility", response_model=List[RestockActionResponse])
async def check_restock_feasibility(
    store_id: str = Query(..., description="Store identifier"),
    restock_recommendations: List[dict] = None,
    db: Database = Depends(get_db)
):
    """
    Check inventory feasibility for restock recommendations

    Body:
        restock_recommendations: List of gap recommendations from dimension analysis

    Returns:
        List of RestockAction with feasibility assessment and priorities
    """
    try:
        if not restock_recommendations:
            return []

        inventory_service = InventoryService(db_path=db.db_path)
        actions = inventory_service.check_restock_feasibility(
            store_id, restock_recommendations
        )

        return [
            RestockActionResponse(
                sku_id=action.sku_id,
                product_name=action.product_name,
                gap_id=action.gap_id,
                gap_capacity=action.gap_capacity,
                recommended_quantity=action.recommended_quantity,
                source=action.source,
                feasibility=action.feasibility,
                action_text=action.action_text,
                priority=action.priority,
                estimated_time_hours=action.estimated_time_hours
            )
            for action in actions
        ]

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to check restock feasibility: {str(e)}"
        )


# ============================================================================
# RESTOCK TRANSACTION ENDPOINTS
# ============================================================================

@router.post("/restock")
async def record_restock(
    store_id: str = Query(..., description="Store identifier"),
    sku_id: str = Query(..., description="Product SKU"),
    quantity: int = Query(..., ge=1, description="Quantity restocked"),
    source: str = Query(..., description="Source: backroom, warehouse, or supplier"),
    reference_id: Optional[str] = Query(None, description="Optional scan ID or order ID"),
    notes: Optional[str] = Query(None, description="Optional notes"),
    db: Database = Depends(get_db)
):
    """
    Record a restock transaction

    Args:
        store_id: Store ID
        sku_id: Product SKU
        quantity: Quantity restocked
        source: Source of stock (backroom, warehouse, supplier)
        reference_id: Optional scan ID or order ID
        notes: Optional notes

    Returns:
        Success message
    """
    try:
        inventory_service = InventoryService(db_path=db.db_path)
        success = inventory_service.record_restock(
            store_id, sku_id, quantity, source, reference_id, notes
        )

        if not success:
            raise HTTPException(
                status_code=500,
                detail="Failed to record restock transaction"
            )

        return {
            "success": True,
            "message": f"Recorded restock of {quantity} units of {sku_id} from {source}"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to record restock: {str(e)}"
        )
