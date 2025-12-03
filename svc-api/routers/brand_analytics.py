"""
Brand Analytics Router
Provides analytics endpoints for brand managers to track brand performance
across stores, compliance, shelf share, OOS, pricing, and sales.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from pydantic import BaseModel
import sqlite3
from auth import get_current_user, CurrentUser

router = APIRouter(prefix="/brand", tags=["Brand Analytics"])


def get_db():
    """Get database connection"""
    conn = sqlite3.connect("metadata.db")
    conn.row_factory = sqlite3.Row
    return conn


def verify_brand_access(brand_id: str, current_user: CurrentUser):
    """Verify user has access to this brand's data"""
    # For MVP, allow all authenticated users to access brand data
    # In production, implement brand_manager role check
    if not current_user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return True


@router.get("/{brand_id}/dashboard")
async def get_brand_dashboard(
    brand_id: str,
    store_id: Optional[str] = Query(None, description="Filter by specific store"),
    days: int = Query(7, description="Number of days to analyze"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get comprehensive brand dashboard with all key metrics

    Returns:
    - Brand info
    - Key metrics: share of shelf, overall compliance, restock compliance, planogram compliance, OOS rate, revenue
    - Top/bottom performing stores
    - Trend data

    Compliance Breakdown:
    - compliance_score_pct: Overall compliance percentage
    - restock_compliance_pct: Percentage of RESTOCK actions completed
    - planogram_compliance_pct: Percentage of planogram actions (MOVE, REMOVE_OR_RELOCATE, ADD_FACINGS) completed
    """
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        # Get brand metadata - accept either brand_id or brand_name
        cursor.execute("""
            SELECT * FROM brand_metadata WHERE brand_id = ? OR brand_name = ?
        """, (brand_id, brand_id))
        brand_info = cursor.fetchone()

        if not brand_info:
            raise HTTPException(status_code=404, detail=f"Brand {brand_id} not found")

        # Use the actual brand_id from the database for subsequent queries
        actual_brand_id = brand_info["brand_id"]

        from_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

        # Build store filter
        store_filter = f"AND store_id = '{store_id}'" if store_id else ""

        # Get latest share of shelf
        cursor.execute(f"""
            SELECT AVG(share_of_shelf_pct) as avg_share_of_shelf
            FROM v_brand_share_of_shelf
            WHERE brand_id = ? AND scan_date >= ? {store_filter}
        """, (actual_brand_id, from_date))
        share_data = cursor.fetchone()

        # Get latest compliance score
        cursor.execute(f"""
            SELECT AVG(compliance_score_pct) as avg_compliance
            FROM v_brand_compliance
            WHERE brand_id = ? AND scan_date >= ? {store_filter}
        """, (actual_brand_id, from_date))
        compliance_data = cursor.fetchone()

        # Get restock compliance (RESTOCK action type only)
        # Filter actions by brand products
        cursor.execute(f"""
            SELECT
                COUNT(*) as total_restock_actions,
                SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_restock_actions
            FROM actions a
            INNER JOIN scans s ON a.scan_id = s.scan_id
            INNER JOIN detections d ON a.scan_id = d.scan_id AND a.sku_id = d.sku_id
            INNER JOIN products p ON d.sku_id = p.sku_id
            WHERE a.action_type = 'RESTOCK'
              AND p.brand = ?
              AND date(s.timestamp) >= ?
              {store_filter}
        """, (brand_id, from_date))
        restock_result = cursor.fetchone()
        total_restock = restock_result['total_restock_actions'] or 0
        completed_restock = restock_result['completed_restock_actions'] or 0
        restock_compliance = round((completed_restock / total_restock * 100) if total_restock > 0 else 0, 1)

        # Get planogram compliance (MOVE, REPOSITION, REMOVE_OR_RELOCATE, ADD_FACINGS action types)
        # Filter actions by brand products
        cursor.execute(f"""
            SELECT
                COUNT(*) as total_planogram_actions,
                SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_planogram_actions
            FROM actions a
            INNER JOIN scans s ON a.scan_id = s.scan_id
            INNER JOIN detections d ON a.scan_id = d.scan_id AND a.sku_id = d.sku_id
            INNER JOIN products p ON d.sku_id = p.sku_id
            WHERE a.action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS')
              AND p.brand = ?
              AND date(s.timestamp) >= ?
              {store_filter}
        """, (brand_id, from_date))
        planogram_result = cursor.fetchone()
        total_planogram = planogram_result['total_planogram_actions'] or 0
        completed_planogram = planogram_result['completed_planogram_actions'] or 0
        planogram_compliance = round((completed_planogram / total_planogram * 100) if total_planogram > 0 else 0, 1)

        # Get sales metrics
        cursor.execute(f"""
            SELECT
                SUM(revenue) as total_revenue,
                SUM(units_sold) as total_units,
                SUM(transaction_count) as total_transactions,
                COUNT(DISTINCT store_id) as store_count
            FROM v_brand_sales
            WHERE brand_id = ? AND sale_date >= ? {store_filter}
        """, (actual_brand_id, from_date))
        sales_data = cursor.fetchone()

        # Get all stores for this brand to determine count
        cursor.execute("""
            SELECT COUNT(DISTINCT store_id) as store_count
            FROM v_brand_store_ranking
            WHERE brand_id = ?
        """, (actual_brand_id,))
        store_count_result = cursor.fetchone()
        total_stores = store_count_result["store_count"] if store_count_result else 0

        # Get brand products for OOS calculations
        cursor.execute("SELECT sku_id FROM products WHERE brand = ?", (brand_id,))
        brand_skus = [row["sku_id"] for row in cursor.fetchall()]

        # Calculate overall OOS rate across all scans (scan-level, not store-level)
        # This matches the SKU Performance table methodology
        overall_oos_pct = 0
        if brand_skus:
            oos_rates = []
            for sku_id in brand_skus:
                cursor.execute(f"""
                    SELECT
                        COUNT(DISTINCT s.scan_id) as total_scans,
                        COUNT(DISTINCT CASE WHEN d.detection_id IS NULL THEN s.scan_id END) as oos_scans
                    FROM scans s
                    LEFT JOIN detections d ON s.scan_id = d.scan_id AND d.sku_id = ?
                    WHERE date(s.timestamp) >= ? {store_filter}
                """, (sku_id, from_date))
                oos_data = cursor.fetchone()
                total_scans = oos_data["total_scans"] if oos_data else 0
                oos_scans = oos_data["oos_scans"] if oos_data else 0
                if total_scans > 0:
                    oos_rates.append((oos_scans / total_scans) * 100)

            overall_oos_pct = round(sum(oos_rates) / len(oos_rates), 2) if oos_rates else 0

        # Get top performing stores (limit to 1 for small datasets)
        top_limit = 1 if total_stores <= 3 else 5
        cursor.execute(f"""
            SELECT
                store_id,
                store_name,
                compliance_score,
                share_of_shelf,
                0 as oos_rate,
                revenue_7d,
                overall_score,
                compliance_rank
            FROM v_brand_store_ranking
            WHERE brand_id = ?
            ORDER BY overall_score DESC
            LIMIT {top_limit}
        """, (actual_brand_id,))
        top_stores = [dict(row) for row in cursor.fetchall()]

        # Calculate OOS rate per store for display (but not used in dashboard KPI)
        for store in top_stores:
            if brand_skus:
                oos_rates = []
                for sku_id in brand_skus:
                    cursor.execute("""
                        SELECT
                            COUNT(DISTINCT s.scan_id) as total_scans,
                            COUNT(DISTINCT CASE WHEN d.detection_id IS NULL THEN s.scan_id END) as oos_scans
                        FROM scans s
                        LEFT JOIN detections d ON s.scan_id = d.scan_id AND d.sku_id = ?
                        WHERE s.store_id = ? AND date(s.timestamp) >= ?
                    """, (sku_id, store["store_id"], from_date))
                    oos_data = cursor.fetchone()
                    total_scans = oos_data["total_scans"] if oos_data else 0
                    oos_scans = oos_data["oos_scans"] if oos_data else 0
                    if total_scans > 0:
                        oos_rates.append((oos_scans / total_scans) * 100)

                store["oos_rate"] = round(sum(oos_rates) / len(oos_rates), 2) if oos_rates else 0
            else:
                store["oos_rate"] = 0

        # Get bottom performing stores (limit to 1 for small datasets)
        # Show bottom performers if we have at least 2 stores
        if total_stores >= 2:
            bottom_limit = 1 if total_stores <= 3 else 5
            cursor.execute(f"""
                SELECT
                    store_id,
                    store_name,
                    compliance_score,
                    share_of_shelf,
                    0 as oos_rate,
                    revenue_7d,
                    overall_score,
                    compliance_rank
                FROM v_brand_store_ranking
                WHERE brand_id = ?
                ORDER BY overall_score ASC
                LIMIT {bottom_limit}
            """, (actual_brand_id,))
            bottom_stores = [dict(row) for row in cursor.fetchall()]

            # Calculate OOS rate per store for display (but not used in dashboard KPI)
            for store in bottom_stores:
                if brand_skus:
                    oos_rates = []
                    for sku_id in brand_skus:
                        cursor.execute("""
                            SELECT
                                COUNT(DISTINCT s.scan_id) as total_scans,
                                COUNT(DISTINCT CASE WHEN d.detection_id IS NULL THEN s.scan_id END) as oos_scans
                            FROM scans s
                            LEFT JOIN detections d ON s.scan_id = d.scan_id AND d.sku_id = ?
                            WHERE s.store_id = ? AND date(s.timestamp) >= ?
                        """, (sku_id, store["store_id"], from_date))
                        oos_data = cursor.fetchone()
                        total_scans = oos_data["total_scans"] if oos_data else 0
                        oos_scans = oos_data["oos_scans"] if oos_data else 0
                        if total_scans > 0:
                            oos_rates.append((oos_scans / total_scans) * 100)

                    store["oos_rate"] = round(sum(oos_rates) / len(oos_rates), 2) if oos_rates else 0
                else:
                    store["oos_rate"] = 0

            # Filter out any stores that appear in top_stores
            top_store_ids = {store["store_id"] for store in top_stores}
            bottom_stores = [store for store in bottom_stores if store["store_id"] not in top_store_ids]
        else:
            # Only 1 store or less, no bottom performers to show
            bottom_stores = []

        # Get daily trend data including revenue
        cursor.execute(f"""
            SELECT
                scan_date,
                AVG(share_of_shelf_pct) as avg_share,
                AVG(compliance_score_pct) as avg_compliance,
                AVG(oos_rate_pct) as avg_oos,
                SUM(revenue) as revenue
            FROM (
                SELECT scan_date, share_of_shelf_pct, NULL as compliance_score_pct, NULL as oos_rate_pct, NULL as revenue
                FROM v_brand_share_of_shelf
                WHERE brand_id = ? AND scan_date >= ? {store_filter}

                UNION ALL

                SELECT scan_date, NULL, compliance_score_pct, NULL, NULL
                FROM v_brand_compliance
                WHERE brand_id = ? AND scan_date >= ? {store_filter}

                UNION ALL

                SELECT scan_date, NULL, NULL, oos_rate_pct, NULL
                FROM v_brand_oos
                WHERE brand_id = ? AND scan_date >= ? {store_filter}

                UNION ALL

                SELECT sale_date as scan_date, NULL, NULL, NULL, revenue
                FROM v_brand_sales
                WHERE brand_id = ? AND sale_date >= ? {store_filter}
            )
            GROUP BY scan_date
            ORDER BY scan_date
        """, (actual_brand_id, from_date, actual_brand_id, from_date, actual_brand_id, from_date, actual_brand_id, from_date))
        trends = [dict(row) for row in cursor.fetchall()]

        # Get competitor shelf share data (average across date range)
        cursor.execute(f"""
            SELECT
                brand_name,
                AVG(share_of_shelf_pct) as avg_share_of_shelf_pct
            FROM v_brand_share_of_shelf
            WHERE scan_date >= ? {store_filter}
            GROUP BY brand_name
            ORDER BY avg_share_of_shelf_pct DESC
        """, (from_date,))
        competitor_data = [dict(row) for row in cursor.fetchall()]

        # Get violation breakdown
        cursor.execute(f"""
            SELECT
                v.violation_type,
                COUNT(*) as count
            FROM violations v
            JOIN scans s ON v.scan_id = s.scan_id
            JOIN products p ON v.sku_id = p.sku_id
            WHERE p.brand_id = ?
            AND date(s.timestamp) >= ? {store_filter.replace('store_id', 's.store_id') if store_filter else ""}
            GROUP BY v.violation_type
        """, (actual_brand_id, from_date))
        violations = [dict(row) for row in cursor.fetchall()]

        # Calculate violation percentages
        total_violations = sum(v["count"] for v in violations)
        violation_breakdown = {
            "missing_sku_pct": 0,
            "facing_loss_pct": 0,
            "misplaced_sku_pct": 0,
            "price_mismatch_pct": 0,
            "other_pct": 0
        }

        if total_violations > 0:
            for v in violations:
                pct = round((v["count"] / total_violations) * 100, 1)
                if v["violation_type"] == "missing_product":
                    violation_breakdown["missing_sku_pct"] = pct
                elif v["violation_type"] == "insufficient_quantity":
                    violation_breakdown["facing_loss_pct"] = pct
                elif v["violation_type"] == "misplaced_product":
                    violation_breakdown["misplaced_sku_pct"] = pct
                elif v["violation_type"] == "excess_quantity":
                    violation_breakdown["other_pct"] += pct
                else:
                    violation_breakdown["other_pct"] += pct

        return {
            "brand": dict(brand_info),
            "date_range": {
                "from": from_date,
                "to": datetime.now().strftime('%Y-%m-%d'),
                "days": days
            },
            "store_filter": store_id,
            "summary_metrics": {
                "share_of_shelf_pct": round(share_data["avg_share_of_shelf"] or 0, 2),
                "compliance_score_pct": round(compliance_data["avg_compliance"] or 0, 2),
                "restock_compliance_pct": restock_compliance,
                "planogram_compliance_pct": planogram_compliance,
                "oos_rate_pct": overall_oos_pct,  # Use scan-level OOS calculation (single source of truth)
                "total_revenue": round(sales_data["total_revenue"] or 0, 2),
                "total_units_sold": sales_data["total_units"] or 0,
                "total_transactions": sales_data["total_transactions"] or 0,
                "store_count": sales_data["store_count"] or 0
            },
            "top_performing_stores": top_stores,
            "bottom_performing_stores": bottom_stores,
            "competitor_shelf_share": competitor_data,
            "violation_breakdown": violation_breakdown,
            "trends": trends
        }

    finally:
        conn.close()


@router.get("/{brand_id}/sku-performance")
async def get_brand_sku_performance(
    brand_id: str,
    store_id: Optional[str] = Query(None, description="Filter by specific store"),
    days: int = Query(7, description="Number of days for revenue calculation"),
    sort_by: str = Query("revenue", description="Sort by: revenue, facing_loss, oos_pct"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get SKU-level performance metrics for a brand

    Returns:
    - SKU name, expected facings, actual facings, facing loss
    - OOS percentage, price accuracy, revenue (7d default)
    """
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        import json

        # Get brand metadata
        cursor.execute("""
            SELECT * FROM brand_metadata WHERE brand_id = ? OR brand_name = ?
        """, (brand_id, brand_id))
        brand_info = cursor.fetchone()

        if not brand_info:
            raise HTTPException(status_code=404, detail=f"Brand {brand_id} not found")

        actual_brand_id = brand_info["brand_id"]
        from_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')

        # Get all products for this brand
        cursor.execute("""
            SELECT sku_id, name, brand FROM products WHERE brand = ?
        """, (brand_id,))
        brand_products = [dict(row) for row in cursor.fetchall()]

        if not brand_products:
            return {"skus": []}

        # Get violations for expected facings calculation
        store_filter_sql = ""
        store_params = [actual_brand_id, from_date]
        if store_id:
            store_filter_sql = "AND s.store_id = ?"
            store_params.append(store_id)

        results = []

        for product in brand_products:
            sku_id = product["sku_id"]

            # Get violations to calculate expected vs actual facings
            cursor.execute(f"""
                SELECT
                    v.violation_type,
                    COUNT(*) as count
                FROM violations v
                JOIN scans s ON v.scan_id = s.scan_id
                WHERE v.sku_id = ?
                AND v.brand = ?
                AND date(s.timestamp) >= ?
                {store_filter_sql}
                GROUP BY v.violation_type
            """, [sku_id, brand_id, from_date] + ([store_id] if store_id else []))
            violations = [dict(row) for row in cursor.fetchall()]

            # Calculate metrics from violations
            missing_count = sum(v["count"] for v in violations if v["violation_type"] == "missing_product")
            insufficient_count = sum(v["count"] for v in violations if v["violation_type"] == "insufficient_quantity")

            # Get actual facings from detections table (count of detected items for this SKU)
            cursor.execute(f"""
                SELECT COUNT(*) as actual_facings
                FROM detections d
                JOIN scans s ON d.scan_id = s.scan_id
                WHERE d.sku_id = ?
                AND date(s.timestamp) >= ?
                {store_filter_sql}
            """, [sku_id, from_date] + ([store_id] if store_id else []))
            actual_result = cursor.fetchone()
            actual_facings = actual_result["actual_facings"] if actual_result else 0

            # Expected facings: Use a heuristic based on actual + violations
            # If we have insufficient_quantity violations, expected should be higher than actual
            # Otherwise, estimate based on typical shelf configuration (2-4 facings per SKU)
            if insufficient_count > 0:
                # If we have insufficient violations, expected was higher
                # Estimate: actual + insufficient violations gives us closer to expected
                expected_facings = actual_facings + insufficient_count
            else:
                # No insufficient violations means we're likely meeting expectations
                # Use actual as a baseline, or minimum of 2 facings
                expected_facings = max(actual_facings, 2)

            # Facing loss: difference between expected and actual
            facing_loss = max(0, expected_facings - actual_facings)

            # Calculate OOS percentage
            cursor.execute(f"""
                SELECT
                    COUNT(DISTINCT s.scan_id) as total_scans,
                    COUNT(DISTINCT CASE WHEN d.detection_id IS NULL THEN s.scan_id END) as oos_scans
                FROM scans s
                LEFT JOIN detections d ON s.scan_id = d.scan_id AND d.sku_id = ?
                WHERE date(s.timestamp) >= ?
                {store_filter_sql}
            """, [sku_id, from_date] + ([store_id] if store_id else []))
            oos_result = cursor.fetchone()
            total_scans = oos_result["total_scans"] if oos_result else 0
            oos_scans = oos_result["oos_scans"] if oos_result else 0
            oos_pct = (oos_scans / total_scans * 100) if total_scans > 0 else 0

            # Get price accuracy from violations
            cursor.execute(f"""
                SELECT COUNT(*) as price_violations
                FROM violations v
                JOIN scans s ON v.scan_id = s.scan_id
                WHERE v.sku_id = ?
                AND v.violation_type = 'price_mismatch'
                AND date(s.timestamp) >= ?
                {store_filter_sql}
            """, [sku_id, from_date] + ([store_id] if store_id else []))
            price_result = cursor.fetchone()
            price_violations = price_result["price_violations"] if price_result else 0
            price_accuracy_pct = max(0, 100 - (price_violations / max(total_scans, 1) * 100))

            # Get revenue from sales
            revenue_filter = ""
            revenue_params = [sku_id, from_date]
            if store_id:
                revenue_filter = "AND store_id = ?"
                revenue_params.append(store_id)

            cursor.execute(f"""
                SELECT COALESCE(SUM(total_revenue), 0) as revenue
                FROM daily_sales_summary
                WHERE sku_id = ?
                AND date >= ?
                {revenue_filter}
            """, revenue_params)
            revenue_result = cursor.fetchone()
            revenue_7d = revenue_result["revenue"] if revenue_result else 0

            results.append({
                "sku_id": sku_id,
                "sku_name": product["name"],
                "expected_facings": expected_facings,
                "actual_facings": actual_facings,
                "facing_loss": facing_loss,
                "oos_pct": round(oos_pct, 1),
                "price_accuracy_pct": round(price_accuracy_pct, 1),
                "revenue_7d": round(revenue_7d, 2)
            })

        # Sort results
        sort_columns = {
            "revenue": lambda x: x.get("revenue_7d", 0),
            "facing_loss": lambda x: x.get("facing_loss", 0),
            "oos_pct": lambda x: x.get("oos_pct", 0)
        }

        if sort_by in sort_columns:
            results.sort(key=sort_columns[sort_by], reverse=True)

        return {
            "brand_id": actual_brand_id,
            "brand_name": brand_info["brand_name"],
            "date_range": {
                "from": from_date,
                "to": datetime.now().strftime('%Y-%m-%d'),
                "days": days
            },
            "store_filter": store_id,
            "sort_by": sort_by,
            "skus": results
        }

    finally:
        conn.close()


@router.get("/{brand_id}/shelf-share")
async def get_brand_shelf_share(
    brand_id: str,
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None, description="YYYY-MM-DD"),
    to_date: Optional[str] = Query(None, description="YYYY-MM-DD"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """Get brand share of shelf metrics by store and date"""
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        # Set defaults
        if not from_date:
            from_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        if not to_date:
            to_date = datetime.now().strftime('%Y-%m-%d')

        store_filter = f"AND store_id = '{store_id}'" if store_id else ""

        cursor.execute(f"""
            SELECT
                scan_date,
                store_id,
                brand_name,
                brand_facings,
                total_facings,
                share_of_shelf_pct,
                scan_id
            FROM v_brand_share_of_shelf
            WHERE brand_id = ?
            AND scan_date BETWEEN ? AND ?
            {store_filter}
            ORDER BY scan_date DESC, share_of_shelf_pct DESC
        """, (brand_id, from_date, to_date))

        results = [dict(row) for row in cursor.fetchall()]

        # Calculate summary stats
        if results:
            avg_share = sum(r["share_of_shelf_pct"] for r in results) / len(results)
            max_share = max(r["share_of_shelf_pct"] for r in results)
            min_share = min(r["share_of_shelf_pct"] for r in results)
        else:
            avg_share = max_share = min_share = 0

        return {
            "brand_id": brand_id,
            "date_range": {"from": from_date, "to": to_date},
            "store_filter": store_id,
            "summary": {
                "avg_share_of_shelf_pct": round(avg_share, 2),
                "max_share_of_shelf_pct": round(max_share, 2),
                "min_share_of_shelf_pct": round(min_share, 2),
                "total_scans": len(results)
            },
            "data": results
        }
    finally:
        conn.close()


@router.get("/{brand_id}/oos")
async def get_brand_oos(
    brand_id: str,
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user)
):
    """Get brand out-of-stock metrics"""
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        if not from_date:
            from_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        if not to_date:
            to_date = datetime.now().strftime('%Y-%m-%d')

        store_filter = f"AND store_id = '{store_id}'" if store_id else ""

        cursor.execute(f"""
            SELECT
                scan_date,
                store_id,
                brand_name,
                total_skus,
                shelf_oos_skus,
                inventory_oos_skus,
                total_oos_skus,
                oos_rate_pct,
                scan_id
            FROM v_brand_oos
            WHERE brand_id = ?
            AND scan_date BETWEEN ? AND ?
            {store_filter}
            ORDER BY scan_date DESC, oos_rate_pct DESC
        """, (brand_id, from_date, to_date))

        results = [dict(row) for row in cursor.fetchall()]

        # Calculate summary
        if results:
            avg_oos_rate = sum(r["oos_rate_pct"] for r in results) / len(results)
            max_oos_rate = max(r["oos_rate_pct"] for r in results)
        else:
            avg_oos_rate = max_oos_rate = 0

        return {
            "brand_id": brand_id,
            "date_range": {"from": from_date, "to": to_date},
            "store_filter": store_id,
            "summary": {
                "avg_oos_rate_pct": round(avg_oos_rate, 2),
                "max_oos_rate_pct": round(max_oos_rate, 2),
                "total_scans": len(results)
            },
            "data": results
        }
    finally:
        conn.close()


@router.get("/{brand_id}/price-accuracy")
async def get_brand_price_accuracy(
    brand_id: str,
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user)
):
    """Get brand price accuracy metrics"""
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        if not from_date:
            from_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        if not to_date:
            to_date = datetime.now().strftime('%Y-%m-%d')

        store_filter = f"AND store_id = '{store_id}'" if store_id else ""

        cursor.execute(f"""
            SELECT
                scan_date,
                store_id,
                sku_id,
                product_name,
                expected_price,
                current_price,
                price_variance,
                is_accurate,
                scan_id
            FROM v_brand_price_accuracy
            WHERE brand_id = ?
            AND scan_date BETWEEN ? AND ?
            {store_filter}
            ORDER BY scan_date DESC, ABS(price_variance) DESC
        """, (brand_id, from_date, to_date))

        results = [dict(row) for row in cursor.fetchall()]

        # Calculate accuracy percentage
        if results:
            accurate_count = sum(1 for r in results if r["is_accurate"] == 1.0)
            accuracy_pct = (accurate_count / len(results)) * 100
            avg_variance = sum(abs(r["price_variance"]) for r in results) / len(results)
        else:
            accuracy_pct = 0
            avg_variance = 0

        return {
            "brand_id": brand_id,
            "date_range": {"from": from_date, "to": to_date},
            "store_filter": store_id,
            "summary": {
                "price_accuracy_pct": round(accuracy_pct, 2),
                "avg_price_variance": round(avg_variance, 2),
                "total_products_checked": len(results)
            },
            "data": results
        }
    finally:
        conn.close()


@router.get("/{brand_id}/compliance")
async def get_brand_compliance(
    brand_id: str,
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user)
):
    """Get brand compliance metrics"""
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        if not from_date:
            from_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        if not to_date:
            to_date = datetime.now().strftime('%Y-%m-%d')

        store_filter = f"AND store_id = '{store_id}'" if store_id else ""

        cursor.execute(f"""
            SELECT
                scan_date,
                store_id,
                brand_name,
                total_detections,
                total_violations,
                compliant_detections,
                compliance_score_pct,
                scan_id
            FROM v_brand_compliance
            WHERE brand_id = ?
            AND scan_date BETWEEN ? AND ?
            {store_filter}
            ORDER BY scan_date DESC, compliance_score_pct ASC
        """, (brand_id, from_date, to_date))

        results = [dict(row) for row in cursor.fetchall()]

        # Calculate summary
        if results:
            avg_compliance = sum(r["compliance_score_pct"] for r in results) / len(results)
            min_compliance = min(r["compliance_score_pct"] for r in results)
        else:
            avg_compliance = min_compliance = 0

        return {
            "brand_id": brand_id,
            "date_range": {"from": from_date, "to": to_date},
            "store_filter": store_id,
            "summary": {
                "avg_compliance_score_pct": round(avg_compliance, 2),
                "min_compliance_score_pct": round(min_compliance, 2),
                "total_scans": len(results)
            },
            "data": results
        }
    finally:
        conn.close()


@router.get("/{brand_id}/sales")
async def get_brand_sales(
    brand_id: str,
    store_id: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    current_user: CurrentUser = Depends(get_current_user)
):
    """Get brand sales metrics"""
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        if not from_date:
            from_date = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')
        if not to_date:
            to_date = datetime.now().strftime('%Y-%m-%d')

        store_filter = f"AND store_id = '{store_id}'" if store_id else ""

        cursor.execute(f"""
            SELECT
                sale_date,
                store_id,
                brand_name,
                category,
                revenue,
                units_sold,
                transaction_count,
                avg_transaction_value,
                avg_price_per_unit,
                sku_count
            FROM v_brand_sales
            WHERE brand_id = ?
            AND sale_date BETWEEN ? AND ?
            {store_filter}
            ORDER BY sale_date DESC, revenue DESC
        """, (brand_id, from_date, to_date))

        results = [dict(row) for row in cursor.fetchall()]

        # Calculate summary
        if results:
            total_revenue = sum(r["revenue"] for r in results)
            total_units = sum(r["units_sold"] for r in results)
            total_transactions = sum(r["transaction_count"] for r in results)
            avg_daily_revenue = total_revenue / len(set(r["sale_date"] for r in results))
        else:
            total_revenue = total_units = total_transactions = avg_daily_revenue = 0

        return {
            "brand_id": brand_id,
            "date_range": {"from": from_date, "to": to_date},
            "store_filter": store_id,
            "summary": {
                "total_revenue": round(total_revenue, 2),
                "total_units_sold": total_units,
                "total_transactions": total_transactions,
                "avg_daily_revenue": round(avg_daily_revenue, 2),
                "total_days": len(set(r["sale_date"] for r in results))
            },
            "data": results
        }
    finally:
        conn.close()


@router.get("/{brand_id}/lost-sales")
async def get_brand_lost_sales(
    brand_id: str,
    store_id: Optional[str] = Query(None),
    days: int = Query(30, description="Number of days to analyze"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Estimate lost sales due to OOS events
    Uses average daily sales and OOS periods to calculate potential lost revenue
    """
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        from_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
        to_date = datetime.now().strftime('%Y-%m-%d')

        store_filter = f"AND v.store_id = '{store_id}'" if store_id else ""

        # Get OOS events
        cursor.execute(f"""
            SELECT
                v.scan_date,
                v.store_id,
                v.total_oos_skus,
                v.oos_rate_pct,
                COALESCE(s.revenue, 0) as same_day_revenue,
                COALESCE(s.units_sold, 0) as same_day_units
            FROM v_brand_oos v
            LEFT JOIN v_brand_sales s ON v.scan_date = s.sale_date AND v.store_id = s.store_id AND s.brand_id = ?
            WHERE v.brand_id = ?
            AND v.scan_date BETWEEN ? AND ?
            {store_filter}
            ORDER BY v.scan_date DESC
        """, (brand_id, brand_id, from_date, to_date))

        oos_events = [dict(row) for row in cursor.fetchall()]

        # Get average daily sales when in stock
        cursor.execute(f"""
            SELECT AVG(revenue) as avg_daily_revenue
            FROM v_brand_sales
            WHERE brand_id = ?
            AND sale_date BETWEEN ? AND ?
            {store_filter.replace('v.store_id', 'store_id') if store_filter else ""}
        """, (brand_id, from_date, to_date))

        avg_sales = cursor.fetchone()
        avg_daily_revenue = avg_sales["avg_daily_revenue"] or 0

        # Calculate estimated lost sales
        total_lost_revenue = 0
        for event in oos_events:
            # Estimate: OOS rate * average daily revenue
            lost_revenue = (event["oos_rate_pct"] / 100.0) * avg_daily_revenue
            event["estimated_lost_revenue"] = round(lost_revenue, 2)
            total_lost_revenue += lost_revenue

        return {
            "brand_id": brand_id,
            "date_range": {"from": from_date, "to": to_date, "days": days},
            "store_filter": store_id,
            "summary": {
                "total_estimated_lost_revenue": round(total_lost_revenue, 2),
                "avg_daily_revenue_when_in_stock": round(avg_daily_revenue, 2),
                "total_oos_events": len(oos_events)
            },
            "oos_events": oos_events
        }
    finally:
        conn.close()


@router.get("/{brand_id}/store-ranking")
async def get_brand_store_ranking(
    brand_id: str,
    sort_by: str = Query("overall_score", description="Sort by: overall_score, compliance, oos, share, revenue"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """Get stores ranked by various brand performance metrics"""
    verify_brand_access(brand_id, current_user)

    conn = get_db()
    cursor = conn.cursor()

    try:
        # Map sort parameter to column
        sort_columns = {
            "overall_score": "overall_score DESC",
            "compliance": "compliance_score DESC",
            "oos": "oos_rate ASC",
            "share": "share_of_shelf DESC",
            "revenue": "revenue_7d DESC"
        }

        if sort_by not in sort_columns:
            raise HTTPException(status_code=400, detail=f"Invalid sort_by parameter. Choose from: {list(sort_columns.keys())}")

        cursor.execute(f"""
            SELECT
                store_id,
                store_name,
                city,
                region,
                brand_name,
                compliance_score,
                oos_rate,
                share_of_shelf,
                revenue_7d,
                compliance_rank,
                oos_rank,
                share_rank,
                revenue_rank,
                overall_score
            FROM v_brand_store_ranking
            WHERE brand_id = ?
            ORDER BY {sort_columns[sort_by]}
        """, (brand_id,))

        results = [dict(row) for row in cursor.fetchall()]

        return {
            "brand_id": brand_id,
            "sorted_by": sort_by,
            "total_stores": len(results),
            "stores": results
        }
    finally:
        conn.close()


# ============================================================================
# AI CHATBOT AND INSIGHTS ENDPOINTS
# ============================================================================

class ChatMessage(BaseModel):
    """Single chat message"""
    role: str
    content: str


class BrandChatRequest(BaseModel):
    """Request to send a message to brand chatbot"""
    message: str
    conversation_history: Optional[List[ChatMessage]] = []


class BrandChatResponse(BaseModel):
    """Response from brand chatbot"""
    response: str
    data: Optional[Any] = None
    function_called: Optional[str] = None
    suggestions: List[str] = []


@router.post("/{brand_id}/chat", response_model=BrandChatResponse)
async def brand_chat(
    brand_id: str,
    request: BrandChatRequest,
    req: Request,
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Chat with AI assistant about brand performance and analytics.

    The chatbot can answer questions about:
    - Brand KPIs (share of shelf, compliance, OOS, revenue)
    - Store performance rankings and comparisons
    - SKU-level performance metrics
    - Lost sales estimates
    - Compliance issues and violations
    - Competitive shelf share

    **Example queries:**
    - "What's my overall OOS rate?"
    - "Which stores are underperforming?"
    - "Show me my top selling SKUs"
    - "How much revenue am I losing to OOS?"
    - "Compare my compliance across stores"
    """

    try:
        from services.chatbot.brand_chatbot import BrandChatbotService

        # Get access token from request header
        auth_header = req.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

        access_token = auth_header.replace("Bearer ", "")

        # Initialize brand chatbot service
        chatbot = BrandChatbotService(current_user, access_token, brand_id)

        # Convert Pydantic models to dicts
        history = [{"role": msg.role, "content": msg.content} for msg in request.conversation_history]

        # Process the message
        response = await chatbot.process_message(
            message=request.message,
            conversation_history=history
        )

        return BrandChatResponse(**response)

    except ValueError as e:
        # OpenAI API key not configured
        raise HTTPException(
            status_code=503,
            detail=f"Chatbot service not available: {str(e)}"
        )
    except Exception as e:
        print(f"[BRAND CHATBOT ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"An error occurred while processing your request: {str(e)}"
        )


@router.get("/{brand_id}/ai-insights")
async def get_brand_ai_insights(
    brand_id: str,
    days: int = Query(7, description="Number of days to analyze"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Generate AI-powered insights about brand performance using GPT-4.

    IMPORTANT: This endpoint uses the EXACT SAME data source as the dashboard
    to ensure consistency between displayed metrics and AI insights.

    Returns actionable insights based on:
    - Overall brand performance trends
    - Store-level execution issues
    - SKU performance and opportunities
    - OOS impact and recommendations
    - Competitive positioning
    """

    try:
        import os

        # Get a dummy request token - for insights we'll fetch data directly
        # In production, you might want to use a service account token
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise HTTPException(
                status_code=503,
                detail="AI Insights service not available: OPENAI_API_KEY not configured"
            )

        # ============================================================================
        # CRITICAL: Use the EXACT same data fetching logic as get_brand_dashboard
        # This ensures AI insights reference the same numbers shown on the dashboard
        # ============================================================================

        # Call the dashboard endpoint to get the exact same data
        dashboard_data = await get_brand_dashboard(
            brand_id=brand_id,
            store_id=None,
            days=days,
            current_user=current_user
        )

        # Extract metrics from dashboard data (single source of truth)
        brand_info = dashboard_data["brand"]
        summary = dashboard_data["summary_metrics"]
        top_stores = dashboard_data["top_performing_stores"]
        bottom_stores = dashboard_data["bottom_performing_stores"]

        # Generate AI insights using GPT-4
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=api_key)

        context_data = {
            "brand": brand_info["brand_name"],
            "days": days,
            "share_of_shelf": round(summary["share_of_shelf_pct"], 1),
            "compliance_score": round(summary["compliance_score_pct"], 1),
            "restock_compliance": round(summary["restock_compliance_pct"], 1),
            "planogram_compliance": round(summary["planogram_compliance_pct"], 1),
            "oos_rate": round(summary["oos_rate_pct"], 1),
            "total_revenue": round(summary["total_revenue"], 2),
            "total_units_sold": summary["total_units_sold"],
            "top_stores": top_stores[:3],
            "bottom_stores": bottom_stores[:3] if len(bottom_stores) > 0 else [],
            "total_stores": summary["store_count"]
        }

        prompt = f"""As a retail analytics AI, analyze this brand performance data and provide 3-4 concise, actionable insights for the brand manager.

CRITICAL RULE: You MUST use ONLY the exact numbers provided below. DO NOT calculate, estimate, or modify any percentages. These numbers are shown on the brand manager's dashboard and must match exactly.

Brand: {context_data['brand']}
Period: Last {days} days

Performance Metrics (EXACT VALUES from dashboard - DO NOT CHANGE):
- Share of Shelf: {context_data['share_of_shelf']}%
- Overall Compliance Score: {context_data['compliance_score']}%
- Restock Compliance: {context_data['restock_compliance']}%
- Planogram Compliance: {context_data['planogram_compliance']}%
- Out of Stock Rate: {context_data['oos_rate']}% (THIS IS THE CORRECT OOS RATE - USE THIS EXACT NUMBER)
- Total Revenue: ${context_data['total_revenue']:,.2f}
- Units Sold: {context_data['total_units_sold']:,}
- Stores: {context_data['total_stores']}

Top Performing Stores:
{chr(10).join([f"- {s['store_name']} (Overall Score: {s['overall_score']:.1f}, Compliance: {s['compliance_score']:.1f}%, Revenue: ${s['revenue_7d']:,.2f})" for s in context_data['top_stores']]) if context_data['top_stores'] else 'N/A'}

{f'''Bottom Performing Stores:
{chr(10).join([f"- {s['store_name']} (Overall Score: {s['overall_score']:.1f}, OOS Rate: {s['oos_rate']:.1f}%, Compliance: {s['compliance_score']:.1f}%)" for s in context_data['bottom_stores']])}''' if context_data['bottom_stores'] else ''}

Provide insights in this format:
1. Brief insight title
   → Specific metric or finding (COPY the exact numbers from above - do not recalculate)
   → Actionable recommendation

Focus on:
- Out-of-stock impact: If OOS rate is high (>10%), prioritize this. The OOS rate is {context_data['oos_rate']}% - use this number.
- Compliance gaps: Highlight restock vs planogram compliance differences
- Revenue opportunities: Store-level execution improvements
- Strategic priorities: Which stores need attention

CRITICAL: When mentioning OOS rate, you MUST say exactly "{context_data['oos_rate']}%" - do not use any other number.
Keep each insight under 3 lines."""

        response = await client.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[
                {"role": "system", "content": "You are a strategic retail analytics AI that provides data-driven, actionable insights for brand managers. Be concise, specific, and prioritize business impact. CRITICAL: You MUST use ONLY the exact numbers provided in the user message - never calculate, estimate, or modify any percentages. When you mention a metric like OOS rate, you must copy the exact percentage shown in the data. Do not perform any calculations or derive new numbers."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=800
        )

        insights_text = response.choices[0].message.content

        # Parse insights into structured format
        insights = []
        for line in insights_text.split('\n'):
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith('-') or line.startswith('→')):
                insights.append(line)

        return {
            "brand_id": brand_id,
            "brand_name": brand_info["brand_name"],
            "period_days": days,
            "generated_at": datetime.now().isoformat(),
            "metrics_summary": context_data,
            "insights": insights,
            "insights_text": insights_text
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"[AI INSIGHTS ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate insights: {str(e)}"
        )


@router.get("/{brand_id}/shelf-analytics")
async def get_brand_shelf_analytics(
    brand_id: str,
    start_date: str = Query(..., description="Start date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End date (YYYY-MM-DD)"),
    store_id: Optional[str] = Query(None, description="Filter by specific store"),
    current_user: CurrentUser = Depends(get_current_user)
):
    """
    Get shelf analytics for a specific brand across stores.

    Returns sales performance data grouped by shelf position (Eye Level, Top, Bottom).
    Includes:
    - Position summary (total sales by position)
    - Detailed breakdown by aisle, shelf, and position
    - Growth percentages vs previous period
    """
    try:
        verify_brand_access(brand_id, current_user)
        conn = get_db()

        try:
            # Parse dates
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")

            # Calculate previous period for growth comparison
            period_days = (end_dt - start_dt).days + 1
            prev_start_dt = start_dt - timedelta(days=7)
            prev_end_dt = end_dt - timedelta(days=7)

            # Get brand info
            brand_row = conn.execute(
                "SELECT * FROM products WHERE brand = ? LIMIT 1",
                (brand_id,)
            ).fetchone()

            if not brand_row:
                raise HTTPException(status_code=404, detail=f"Brand '{brand_id}' not found")

            # SQL query to get shelf performance for this brand
            query = """
            WITH latest_positions AS (
                -- Get most recent position for each SKU of this brand
                SELECT
                    d.sku_id,
                    d.slot_id,
                    sc.shelf_id,
                    sc.aisle,
                    sc.category,
                    sc.store_id
                FROM detections d
                JOIN scans sc ON d.scan_id = sc.scan_id
                JOIN products p ON d.sku_id = p.sku_id
                WHERE p.brand = ?
                    AND d.slot_id IS NOT NULL
                    AND sc.shelf_id IS NOT NULL
                    AND d.detection_id IN (
                        SELECT MAX(d2.detection_id)
                        FROM detections d2
                        JOIN scans sc2 ON d2.scan_id = sc2.scan_id
                        WHERE d2.sku_id = d.sku_id
                            AND (? IS NULL OR sc2.store_id = ?)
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
                    lp.store_id,
                    SUM(dss.quantity_sold) as units_sold,
                    SUM(dss.total_revenue) as sales_amount
                FROM daily_sales_summary dss
                JOIN latest_positions lp ON dss.sku_id = lp.sku_id AND dss.store_id = lp.store_id
                JOIN slot_positions sp ON lp.slot_id = sp.slot_id AND lp.shelf_id = sp.shelf_id
                JOIN shelf_info si ON lp.shelf_id = si.shelf_id
                WHERE dss.date BETWEEN ? AND ?
                    AND (? IS NULL OR dss.store_id = ?)
                GROUP BY lp.sku_id, lp.shelf_id, lp.aisle, lp.category, sp.row_num, si.total_rows, lp.store_id
            ),
            previous_sales AS (
                -- Previous period sales for growth calculation
                SELECT
                    lp.sku_id,
                    lp.shelf_id,
                    lp.store_id,
                    SUM(dss.quantity_sold) as prev_units_sold,
                    SUM(dss.total_revenue) as prev_sales_amount
                FROM daily_sales_summary dss
                JOIN latest_positions lp ON dss.sku_id = lp.sku_id AND dss.store_id = lp.store_id
                WHERE dss.date BETWEEN ? AND ?
                    AND (? IS NULL OR dss.store_id = ?)
                GROUP BY lp.sku_id, lp.shelf_id, lp.store_id
            )
            SELECT
                cs.aisle,
                cs.shelf_id,
                cs.row_num,
                cs.total_rows,
                cs.category,
                cs.store_id,
                SUM(cs.units_sold) as units_sold,
                SUM(cs.sales_amount) as sales_amount,
                COALESCE(SUM(ps.prev_units_sold), 0) as prev_units_sold,
                COALESCE(SUM(ps.prev_sales_amount), 0) as prev_sales_amount
            FROM current_sales cs
            LEFT JOIN previous_sales ps ON cs.sku_id = ps.sku_id AND cs.shelf_id = ps.shelf_id AND cs.store_id = ps.store_id
            GROUP BY cs.aisle, cs.shelf_id, cs.row_num, cs.total_rows, cs.category, cs.store_id
            ORDER BY cs.aisle, cs.shelf_id, cs.row_num
            """

            rows = conn.execute(query, (
                brand_id,                          # WHERE p.brand = ?
                store_id,                          # AND (? IS NULL OR sc2.store_id = ?)
                store_id,
                start_date,                        # WHERE dss.date BETWEEN ? AND ?
                end_date,
                store_id,                          # AND (? IS NULL OR dss.store_id = ?)
                store_id,
                prev_start_dt.strftime("%Y-%m-%d"),  # WHERE dss.date BETWEEN ? AND ?
                prev_end_dt.strftime("%Y-%m-%d"),
                store_id,                          # AND (? IS NULL OR dss.store_id = ?)
                store_id
            )).fetchall()

            # Process results
            from services.shelf_position import ShelfPositionService
            position_service = ShelfPositionService()

            # Add position labels
            rows_with_positions = []
            for row in rows:
                row_dict = dict(row)
                row_num = row_dict.get('row_num')
                total_rows = row_dict.get('total_rows')
                position = position_service.get_position_label(row_num, total_rows)
                rows_with_positions.append({
                    **row_dict,
                    'position': position
                })

            # Aggregate by aisle, shelf_id, and position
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

            # Sort by aisle, shelf, then position
            position_order = {'Eye Level': 0, 'Top': 1, 'Bottom': 2}
            shelf_analytics.sort(key=lambda x: (x['aisle'], x['shelf'], position_order.get(x['position'], 99)))

            # Calculate position summary
            position_summary = {}
            for item in shelf_analytics:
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
            summary_list.sort(key=lambda x: position_order.get(x["position"], 999))

            # Calculate totals
            total_units = sum(item["units_sold"] for item in shelf_analytics)
            total_sales = sum(item["sales_amount"] for item in shelf_analytics)

            return {
                "brand_id": brand_id,
                "brand_name": brand_row["brand"],
                "start_date": start_date,
                "end_date": end_date,
                "store_id": store_id,
                "shelf_performance": shelf_analytics,
                "position_summary": summary_list,
                "totals": {
                    "total_units_sold": total_units,
                    "total_sales_amount": round(total_sales, 2)
                }
            }

        finally:
            conn.close()

    except HTTPException:
        raise
    except Exception as e:
        print(f"[BRAND SHELF ANALYTICS ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch shelf analytics: {str(e)}"
        )
