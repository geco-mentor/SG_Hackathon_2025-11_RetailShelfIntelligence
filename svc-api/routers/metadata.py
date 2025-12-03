"""
Metadata Router
Handles products, shelves, planograms, store-planogram mappings, and pricing
"""
import json
import csv
import io
from typing import List, Optional
from datetime import date
from fastapi import APIRouter, HTTPException, Query, Depends, UploadFile, File
from database import Database, get_db
from models import (
    Product, ProductCreate, BulkUploadResult,
    Shelf, ShelfCreate,
    Planogram, PlanogramCreate,
    StorePlanogramMap, StorePlanogramMapCreate, StorePlanogramQuery,
    Pricing, PricingCreate,
    CategoryEnum
)

router = APIRouter(prefix="/meta", tags=["metadata"])


# ============================================================================
# PRODUCTS ENDPOINTS
# ============================================================================

@router.get("/products", response_model=List[Product])
async def get_products(
    sku_id: Optional[str] = Query(None),
    category: Optional[CategoryEnum] = Query(None),
    brand: Optional[str] = Query(None),
    is_top_sku: Optional[bool] = Query(None),
    db: Database = Depends(get_db)
):
    """Get products with optional filters"""
    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if sku_id:
        query += f" AND sku_id = ?"
        params.append(sku_id)
    if category:
        query += f" AND category = ?"
        params.append(category.value)
    if brand:
        query += f" AND brand = ?"
        params.append(brand)
    if is_top_sku is not None:
        query += f" AND is_top_sku = ?"
        params.append(1 if is_top_sku else 0)

    query += " ORDER BY sku_id"

    results = db.execute_query(query, tuple(params) if params else None)
    # Convert is_top_sku from int to bool
    for r in results:
        r['is_top_sku'] = bool(r['is_top_sku'])
    return results


@router.post("/products", response_model=Product, status_code=201)
async def create_product(product: ProductCreate, db: Database = Depends(get_db)):
    """Create a new product"""
    query = """
        INSERT INTO products (sku_id, name, brand, category, pack_size, barcode, is_top_sku)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(sku_id) DO UPDATE SET
            name = excluded.name,
            brand = excluded.brand,
            category = excluded.category,
            pack_size = excluded.pack_size,
            barcode = excluded.barcode,
            is_top_sku = excluded.is_top_sku
    """
    with db.get_cursor() as cursor:
        cursor.execute(query, (
            product.sku_id, product.name, product.brand, product.category.value,
            product.pack_size, product.barcode, 1 if product.is_top_sku else 0
        ))
        cursor.execute("SELECT * FROM products WHERE sku_id = ?", (product.sku_id,))
        result = dict(cursor.fetchone())
        result['is_top_sku'] = bool(result['is_top_sku'])
        return result


@router.post("/products/bulk", response_model=BulkUploadResult)
async def bulk_upload_products(file: UploadFile = File(...), db: Database = Depends(get_db)):
    """Bulk upload products from CSV file"""
    result = BulkUploadResult()

    try:
        content = await file.read()
        content_str = content.decode('utf-8')
        csv_reader = csv.DictReader(io.StringIO(content_str))

        for row in csv_reader:
            result.total += 1
            try:
                if not all(k in row for k in ['sku_id', 'name', 'brand', 'category']):
                    result.skipped += 1
                    result.errors.append(f"Row {result.total}: Missing required fields")
                    continue

                if row['category'] not in [c.value for c in CategoryEnum]:
                    result.skipped += 1
                    result.errors.append(f"Row {result.total}: Invalid category '{row['category']}'")
                    continue

                is_top_sku = row.get('is_top_sku', 'false').lower() in ['true', '1', 'yes']

                with db.get_cursor() as cursor:
                    cursor.execute("SELECT sku_id FROM products WHERE sku_id = ?", (row['sku_id'],))
                    exists = cursor.fetchone() is not None

                    cursor.execute("""
                        INSERT OR REPLACE INTO products (sku_id, name, brand, category, pack_size, barcode, is_top_sku)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        row['sku_id'], row['name'], row['brand'], row['category'],
                        row.get('pack_size'), row.get('barcode'), 1 if is_top_sku else 0
                    ))

                    if exists:
                        result.updated += 1
                    else:
                        result.inserted += 1

            except Exception as e:
                result.skipped += 1
                result.errors.append(f"Row {result.total}: {str(e)}")

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to process file: {str(e)}")

    return result


# ============================================================================
# SHELVES ENDPOINTS
# ============================================================================

@router.post("/shelves", response_model=Shelf, status_code=201)
async def create_shelf(shelf: ShelfCreate, db: Database = Depends(get_db)):
    """Create a new shelf"""
    query = """
        INSERT INTO shelves (shelf_id, category, aisle, rows, columns, width_cm, height_cm)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    with db.get_cursor() as cursor:
        cursor.execute(query, (
            shelf.shelf_id, shelf.category.value, shelf.aisle,
            shelf.rows, shelf.columns, shelf.width_cm, shelf.height_cm
        ))
        cursor.execute("SELECT * FROM shelves WHERE shelf_id = ?", (shelf.shelf_id,))
        return dict(cursor.fetchone())


# ============================================================================
# PLANOGRAMS ENDPOINTS
# ============================================================================

@router.get("/planograms/{planogram_id}", response_model=Planogram)
async def get_planogram(planogram_id: str, db: Database = Depends(get_db)):
    """Get planogram by ID"""
    query = "SELECT * FROM planograms WHERE planogram_id = ?"
    result = db.execute_one(query, (planogram_id,))

    if not result:
        raise HTTPException(status_code=404, detail="Planogram not found")

    result['slots'] = json.loads(result['slots'])
    return result


@router.post("/planograms", response_model=Planogram, status_code=201)
async def create_planogram(planogram: PlanogramCreate, db: Database = Depends(get_db)):
    """Create a new planogram"""
    shelf_query = "SELECT shelf_id FROM shelves WHERE shelf_id = ?"
    shelf = db.execute_one(shelf_query, (planogram.shelf_id,))
    if not shelf:
        raise HTTPException(status_code=404, detail=f"Shelf '{planogram.shelf_id}' not found")

    slots_json = json.dumps([slot.model_dump() for slot in planogram.slots])

    query = """
        INSERT OR REPLACE INTO planograms (planogram_id, shelf_id, rows, columns, slots)
        VALUES (?, ?, ?, ?, ?)
    """
    with db.get_cursor() as cursor:
        cursor.execute(query, (
            planogram.planogram_id, planogram.shelf_id,
            planogram.rows, planogram.columns, slots_json
        ))
        cursor.execute("SELECT * FROM planograms WHERE planogram_id = ?", (planogram.planogram_id,))
        result = dict(cursor.fetchone())
        result['slots'] = json.loads(result['slots'])
        return result


# ============================================================================
# STORE PLANOGRAM MAP ENDPOINTS
# ============================================================================

@router.get("/store-planogram", response_model=StorePlanogramQuery)
async def get_store_planogram(
    store_id: str = Query(...),
    category: CategoryEnum = Query(...),
    effective_date: Optional[date] = Query(None),
    db: Database = Depends(get_db)
):
    """Get planogram for a store and category"""
    if effective_date is None:
        effective_date = date.today()

    query = """
        SELECT store_id, category, planogram_id, effective_from, effective_to
        FROM store_planogram_map
        WHERE store_id = ?
          AND category = ?
          AND effective_from <= ?
          AND (effective_to IS NULL OR effective_to >= ?)
        ORDER BY effective_from DESC
        LIMIT 1
    """

    result = db.execute_one(query, (store_id, category.value, effective_date, effective_date))

    if not result:
        raise HTTPException(
            status_code=404,
            detail=f"No planogram found for store '{store_id}', category '{category.value}'"
        )

    return result


@router.post("/store-planogram", response_model=StorePlanogramMap, status_code=201)
async def create_store_planogram_map(
    mapping: StorePlanogramMapCreate,
    db: Database = Depends(get_db)
):
    """Create store to planogram mapping"""
    pog_query = "SELECT planogram_id FROM planograms WHERE planogram_id = ?"
    pog = db.execute_one(pog_query, (mapping.planogram_id,))
    if not pog:
        raise HTTPException(status_code=404, detail=f"Planogram '{mapping.planogram_id}' not found")

    query = """
        INSERT INTO store_planogram_map (store_id, category, planogram_id, effective_from, effective_to)
        VALUES (?, ?, ?, ?, ?)
    """
    with db.get_cursor() as cursor:
        cursor.execute(query, (
            mapping.store_id, mapping.category.value, mapping.planogram_id,
            mapping.effective_from, mapping.effective_to
        ))
        cursor.execute("""
            SELECT * FROM store_planogram_map
            WHERE store_id = ? AND category = ? AND effective_from = ?
        """, (mapping.store_id, mapping.category.value, mapping.effective_from))
        return dict(cursor.fetchone())


@router.get("/store-categories", response_model=List[str])
async def get_store_categories(
    store_id: str = Query(..., description="Store ID to get categories for"),
    effective_date: Optional[date] = Query(None),
    db: Database = Depends(get_db)
):
    """Get all categories available for a specific store"""
    if effective_date is None:
        effective_date = date.today()

    query = """
        SELECT DISTINCT category
        FROM store_planogram_map
        WHERE store_id = ?
          AND effective_from <= ?
          AND (effective_to IS NULL OR effective_to >= ?)
        ORDER BY category
    """

    results = db.execute_query(query, (store_id, effective_date, effective_date))
    categories = [row['category'] for row in results]

    return categories


@router.get("/store-shelves")
async def get_store_shelves(
    store_id: str = Query(..., description="Store ID to get shelves for"),
    category: Optional[str] = Query(None, description="Filter by category (optional)"),
    db: Database = Depends(get_db)
):
    """
    Get all shelves for a specific store with their planogram information

    Returns: List of shelves with format:
    {
        shelf_id: str,
        category: str,
        aisle: str,
        rows: int,
        columns: int,
        planogram_id: str | null,
        planogram_name: str | null
    }
    """
    # Query to get shelves with their associated planograms for the store
    query = """
        SELECT
            s.shelf_id,
            s.category,
            s.aisle,
            s.rows,
            s.columns,
            p.planogram_id,
            p.name as planogram_name
        FROM shelves s
        LEFT JOIN planograms p ON s.shelf_id = p.shelf_id
        LEFT JOIN store_planogram_map spm
            ON p.planogram_id = spm.planogram_id
            AND spm.store_id = ?
        WHERE 1=1
    """
    params = [store_id]

    if category:
        query += " AND s.category = ?"
        params.append(category)

    query += " ORDER BY s.category, s.aisle"

    results = db.execute_query(query, tuple(params))

    return {
        "shelves": results,
        "total": len(results)
    }


# ============================================================================
# PRICING ENDPOINTS
# ============================================================================

@router.get("/pricing", response_model=List[Pricing])
async def get_pricing(
    sku_id: Optional[str] = Query(None),
    effective_date: Optional[date] = Query(None),
    db: Database = Depends(get_db)
):
    """Get pricing with optional filters"""
    if effective_date is None:
        effective_date = date.today()

    query = """
        SELECT * FROM pricing
        WHERE 1=1
    """
    params = []

    if sku_id:
        query += " AND sku_id = ?"
        params.append(sku_id)

    query += " AND effective_from <= ?"
    params.append(effective_date)

    query += " AND (effective_to IS NULL OR effective_to >= ?)"
    params.append(effective_date)

    query += " ORDER BY sku_id, effective_from DESC"

    results = db.execute_query(query, tuple(params))
    return results


@router.post("/pricing", response_model=Pricing, status_code=201)
async def create_pricing(pricing: PricingCreate, db: Database = Depends(get_db)):
    """Create pricing entry"""
    query = """
        INSERT INTO pricing (sku_id, price, currency, effective_from, effective_to)
        VALUES (?, ?, ?, ?, ?)
    """
    with db.get_cursor() as cursor:
        cursor.execute(query, (
            pricing.sku_id, pricing.price, pricing.currency.value,
            pricing.effective_from, pricing.effective_to
        ))
        cursor.execute("""
            SELECT * FROM pricing WHERE sku_id = ? AND effective_from = ?
        """, (pricing.sku_id, pricing.effective_from))
        return dict(cursor.fetchone())
