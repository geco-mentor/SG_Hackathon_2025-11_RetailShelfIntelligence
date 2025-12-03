"""
Shelf Analytics API Router

Provides analytics data for shelf performance including:
- Sales by shelf position (Eye Level, Top, Bottom)
- Performance by aisle and category
- Growth comparisons
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from database import get_db
from database.db import Database
from auth import get_current_user
from typing import List, Optional
from datetime import datetime, timedelta
import json
from services.shelf_position import ShelfPositionService

router = APIRouter(prefix="/analytics/shelf", tags=["Shelf Analytics"])


@router.get("/performance")
async def get_shelf_performance(
    store_id: Optional[str] = Query(None, description="Store ID to filter by"),
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    db: Database = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get shelf performance analytics aggregated by aisle, shelf, and position.

    Returns sales data grouped by shelf position (Eye Level, Top, Bottom) with:
    - Units sold
    - Sales amount
    - Growth percentages vs previous period
    - Category information
    """
    try:
        # Determine store_id from user if not provided
        if not store_id:
            if current_user.get("role") == "store_staff" or current_user.get("role") == "store_manager":
                store_ids = current_user.get("store_ids", [])
                if not store_ids:
                    raise HTTPException(status_code=400, detail="No store associated with user")
                store_id = store_ids[0]
            else:
                raise HTTPException(status_code=400, detail="store_id is required")

        # Parse dates
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")

        # Calculate previous period for growth comparison (week-over-week)
        # Always compare with the same period length from the previous week
        period_days = (end_dt - start_dt).days + 1
        prev_start_dt = start_dt - timedelta(days=7)
        prev_end_dt = end_dt - timedelta(days=7)

        # SQL query to aggregate shelf performance
        # This joins: detections -> planograms -> shelves -> sales_line_items
        query = """
        WITH latest_positions AS (
            -- Get most recent position for each SKU in the store (SQLite compatible)
            SELECT
                d.sku_id,
                d.slot_id,
                sc.shelf_id,
                sc.aisle,
                sc.category
            FROM detections d
            JOIN scans sc ON d.scan_id = sc.scan_id
            WHERE sc.store_id = :store_id
                AND d.slot_id IS NOT NULL
                AND sc.shelf_id IS NOT NULL
                AND d.detection_id IN (
                    SELECT MAX(d2.detection_id)
                    FROM detections d2
                    JOIN scans sc2 ON d2.scan_id = sc2.scan_id
                    WHERE d2.sku_id = d.sku_id
                        AND sc2.store_id = :store_id
                    GROUP BY d2.sku_id
                )
        ),
        shelf_info AS (
            -- Get shelf metadata
            SELECT
                shelf_id,
                aisle,
                category,
                rows as total_rows
            FROM shelves
        ),
        slot_positions AS (
            -- Extract slot positions from planogram JSON
            SELECT
                p.shelf_id,
                json_extract(slot.value, '$.slot_id') as slot_id,
                CAST(json_extract(slot.value, '$.row') AS INTEGER) as row_num
            FROM planograms p,
            json_each(p.slots) as slot
            WHERE json_extract(slot.value, '$.slot_id') IS NOT NULL
        ),
        current_sales AS (
            -- Current period sales
            SELECT
                lp.sku_id,
                lp.shelf_id,
                lp.aisle,
                lp.category,
                sp.row_num,
                si.total_rows,
                SUM(dss.quantity_sold) as units_sold,
                SUM(dss.total_revenue) as sales_amount
            FROM daily_sales_summary dss
            JOIN latest_positions lp ON dss.sku_id = lp.sku_id
            JOIN slot_positions sp ON lp.slot_id = sp.slot_id AND lp.shelf_id = sp.shelf_id
            JOIN shelf_info si ON lp.shelf_id = si.shelf_id
            WHERE dss.date BETWEEN :start_date AND :end_date
                AND dss.store_id = :store_id
            GROUP BY lp.sku_id, lp.shelf_id, lp.aisle, lp.category, sp.row_num, si.total_rows
        ),
        previous_sales AS (
            -- Previous period sales for growth calculation
            SELECT
                lp.sku_id,
                lp.shelf_id,
                SUM(dss.quantity_sold) as prev_units_sold,
                SUM(dss.total_revenue) as prev_sales_amount
            FROM daily_sales_summary dss
            JOIN latest_positions lp ON dss.sku_id = lp.sku_id
            WHERE dss.date BETWEEN :prev_start_date AND :prev_end_date
                AND dss.store_id = :store_id
            GROUP BY lp.sku_id, lp.shelf_id
        )
        SELECT
            cs.aisle,
            cs.shelf_id,
            cs.row_num,
            cs.total_rows,
            cs.category,
            SUM(cs.units_sold) as units_sold,
            SUM(cs.sales_amount) as sales_amount,
            COALESCE(SUM(ps.prev_units_sold), 0) as prev_units_sold,
            COALESCE(SUM(ps.prev_sales_amount), 0) as prev_sales_amount
        FROM current_sales cs
        LEFT JOIN previous_sales ps ON cs.sku_id = ps.sku_id AND cs.shelf_id = ps.shelf_id
        GROUP BY cs.aisle, cs.shelf_id, cs.row_num, cs.total_rows, cs.category
        ORDER BY cs.aisle, cs.shelf_id, cs.row_num
        """

        # Execute query using custom Database class
        # Replace named parameters with ? in order of appearance
        # Parameters in query: :store_id, :store_id, :start_date, :end_date, :store_id, :prev_start_date, :prev_end_date, :store_id
        query_with_placeholders = query.replace(":store_id", "?").replace(":start_date", "?").replace(":end_date", "?").replace(":prev_start_date", "?").replace(":prev_end_date", "?")

        rows = db.execute_query(query_with_placeholders, (
            store_id,       # 1st ? - latest_positions WHERE
            store_id,       # 2nd ? - subquery WHERE
            start_date,     # 3rd ? - current_sales BETWEEN start
            end_date,       # 4th ? - current_sales BETWEEN end
            store_id,       # 5th ? - current_sales WHERE
            prev_start_dt.strftime("%Y-%m-%d"),  # 6th ? - previous_sales BETWEEN start
            prev_end_dt.strftime("%Y-%m-%d"),    # 7th ? - previous_sales BETWEEN end
            store_id        # 8th ? - previous_sales WHERE
        ))

        # Process results and aggregate by aisle, shelf, and position
        position_service = ShelfPositionService()

        # First, add position labels to each row
        rows_with_positions = []
        for row in rows:
            row_num = row.get('row_num')
            total_rows = row.get('total_rows')
            position = position_service.get_position_label(row_num, total_rows)
            rows_with_positions.append({
                **row,
                'position': position
            })

        # Now aggregate by aisle, shelf_id, and position
        aggregated = {}
        for row in rows_with_positions:
            key = (row['aisle'], row['shelf_id'], row['position'], row['category'])

            if key not in aggregated:
                aggregated[key] = {
                    'aisle': row['aisle'],
                    'shelf': row['shelf_id'],
                    'position': row['position'],
                    'category': row['category'],
                    'units_sold': 0,
                    'sales_amount': 0.0,
                    'prev_units_sold': 0,
                    'prev_sales_amount': 0.0
                }

            aggregated[key]['units_sold'] += row.get('units_sold', 0) or 0
            aggregated[key]['sales_amount'] += row.get('sales_amount', 0.0) or 0.0
            aggregated[key]['prev_units_sold'] += row.get('prev_units_sold', 0) or 0
            aggregated[key]['prev_sales_amount'] += row.get('prev_sales_amount', 0.0) or 0.0

        # Calculate growth percentages
        shelf_analytics = []
        for data in aggregated.values():
            units_growth = 0
            if data['prev_units_sold'] > 0:
                units_growth = ((data['units_sold'] - data['prev_units_sold']) / data['prev_units_sold']) * 100

            sales_growth = 0
            if data['prev_sales_amount'] > 0:
                sales_growth = ((data['sales_amount'] - data['prev_sales_amount']) / data['prev_sales_amount']) * 100

            shelf_analytics.append({
                "aisle": data['aisle'],
                "shelf": data['shelf'],
                "position": data['position'],
                "category": data['category'],
                "units_sold": int(data['units_sold']),
                "units_sold_change_pct": round(units_growth, 1),
                "sales_amount": round(data['sales_amount'], 2),
                "sales_amount_change_pct": round(sales_growth, 1)
            })

        # Sort by aisle, shelf, then position (Eye Level > Top > Bottom)
        position_order = {'Eye Level': 0, 'Top': 1, 'Bottom': 2}
        shelf_analytics.sort(key=lambda x: (x['aisle'], x['shelf'], position_order.get(x['position'], 99)))

        # Calculate totals
        total_units = sum(item["units_sold"] for item in shelf_analytics)
        total_sales = sum(item["sales_amount"] for item in shelf_analytics)

        return {
            "store_id": store_id,
            "start_date": start_date,
            "end_date": end_date,
            "shelf_performance": shelf_analytics,
            "totals": {
                "total_units_sold": total_units,
                "total_sales_amount": round(total_sales, 2)
            }
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {str(e)}")
    except Exception as e:
        print(f"Error in shelf performance analytics: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error fetching shelf analytics: {str(e)}")


@router.get("/position-summary")
async def get_position_summary(
    store_id: Optional[str] = Query(None),
    start_date: str = Query(...),
    end_date: str = Query(...),
    db: Database = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Get summary statistics by shelf position (Eye Level, Top, Bottom).

    Returns aggregated totals for each position type.
    """
    # Get full performance data
    performance_data = await get_shelf_performance(store_id, start_date, end_date, db, current_user)

    # Aggregate by position
    position_summary = {}
    for item in performance_data["shelf_performance"]:
        position = item["position"]
        if position not in position_summary:
            position_summary[position] = {
                "position": position,
                "total_units_sold": 0,
                "total_sales_amount": 0.0,
                "shelf_count": 0
            }

        position_summary[position]["total_units_sold"] += item["units_sold"]
        position_summary[position]["total_sales_amount"] += item["sales_amount"]
        position_summary[position]["shelf_count"] += 1

    # Convert to list and sort
    summary_list = list(position_summary.values())
    position_order = ["Eye Level", "Top", "Bottom"]
    summary_list.sort(key=lambda x: position_order.index(x["position"]) if x["position"] in position_order else 999)

    return {
        "store_id": performance_data["store_id"],
        "start_date": start_date,
        "end_date": end_date,
        "position_summary": summary_list
    }
