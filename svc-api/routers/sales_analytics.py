"""
Sales Analytics API Router
Provides revenue and sales performance endpoints for store managers
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from datetime import datetime, timedelta
import sqlite3
from auth import get_current_user
from models import User

router = APIRouter()


def get_db():
    """Get database connection"""
    conn = sqlite3.connect('metadata.db')
    conn.row_factory = sqlite3.Row
    return conn


@router.get("/sales/kpis")
async def get_sales_kpis(
    store_ids: Optional[str] = Query(None, description="Comma-separated store IDs"),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user)
):
    """
    Get key sales KPIs including:
    - Total revenue
    - Total transactions
    - Average transaction value
    - Total units sold
    - Total discounts given
    - Revenue growth rate (compared to previous period)
    """
    conn = get_db()
    cursor = conn.cursor()

    # Parse filters
    store_list = store_ids.split(',') if store_ids else None

    # Default to last 7 days if not specified
    if not end_date:
        end_date = datetime.now().strftime('%Y-%m-%d')
    if not start_date:
        start_dt = datetime.now() - timedelta(days=7)
        start_date = start_dt.strftime('%Y-%m-%d')

    # Build query
    where_clauses = ["DATE(timestamp) BETWEEN ? AND ?"]
    params = [start_date, end_date]

    if store_list:
        placeholders = ','.join(['?' for _ in store_list])
        where_clauses.append(f"store_id IN ({placeholders})")
        params.extend(store_list)

    where_sql = " AND ".join(where_clauses)

    # Current period KPIs
    cursor.execute(f"""
        SELECT
            COUNT(DISTINCT transaction_id) as total_transactions,
            SUM(total_amount) as total_revenue,
            AVG(total_amount) as avg_transaction_value,
            SUM(discount_amount) as total_discounts,
            SUM(tax_amount) as total_tax
        FROM sales_transactions
        WHERE {where_sql}
    """, params)

    current_period = dict(cursor.fetchone())

    # Get total units sold
    cursor.execute(f"""
        SELECT SUM(sli.quantity) as total_units
        FROM sales_line_items sli
        JOIN sales_transactions st ON sli.transaction_id = st.transaction_id
        WHERE {where_sql}
    """, params)

    units_row = cursor.fetchone()
    current_period['total_units_sold'] = units_row['total_units'] or 0

    # Calculate previous period for growth rate
    start_dt = datetime.strptime(start_date, '%Y-%m-%d')
    end_dt = datetime.strptime(end_date, '%Y-%m-%d')
    period_days = (end_dt - start_dt).days + 1

    prev_start_date = (start_dt - timedelta(days=period_days)).strftime('%Y-%m-%d')
    prev_end_date = (start_dt - timedelta(days=1)).strftime('%Y-%m-%d')

    prev_params = [prev_start_date, prev_end_date]
    if store_list:
        prev_params.extend(store_list)

    # Get previous period metrics for all KPIs
    cursor.execute(f"""
        SELECT
            SUM(total_amount) as prev_revenue,
            COUNT(DISTINCT transaction_id) as prev_transactions,
            AVG(total_amount) as prev_avg_transaction
        FROM sales_transactions
        WHERE {where_sql}
    """, prev_params)

    prev_row = cursor.fetchone()
    prev_revenue = prev_row['prev_revenue'] or 0
    prev_transactions = prev_row['prev_transactions'] or 0
    prev_avg_transaction = prev_row['prev_avg_transaction'] or 0

    # Get previous period units sold
    cursor.execute(f"""
        SELECT SUM(sli.quantity) as prev_units
        FROM sales_line_items sli
        JOIN sales_transactions st ON sli.transaction_id = st.transaction_id
        WHERE {where_sql}
    """, prev_params)

    prev_units_row = cursor.fetchone()
    prev_units = prev_units_row['prev_units'] or 0

    # Calculate growth rates
    revenue_growth = ((current_period['total_revenue'] or 0) - prev_revenue) / prev_revenue * 100 if prev_revenue > 0 else 0
    transactions_growth = ((current_period['total_transactions'] or 0) - prev_transactions) / prev_transactions * 100 if prev_transactions > 0 else 0
    avg_transaction_growth = ((current_period['avg_transaction_value'] or 0) - prev_avg_transaction) / prev_avg_transaction * 100 if prev_avg_transaction > 0 else 0
    units_growth = ((current_period['total_units_sold'] or 0) - prev_units) / prev_units * 100 if prev_units > 0 else 0

    conn.close()

    return {
        "total_revenue": round(current_period['total_revenue'] or 0, 2),
        "total_transactions": current_period['total_transactions'] or 0,
        "avg_transaction_value": round(current_period['avg_transaction_value'] or 0, 2),
        "total_units_sold": current_period['total_units_sold'],
        "total_discounts": round(current_period['total_discounts'] or 0, 2),
        "total_tax": round(current_period['total_tax'] or 0, 2),
        "revenue_growth_rate": round(revenue_growth, 2),
        "transactions_growth_rate": round(transactions_growth, 2),
        "avg_transaction_growth_rate": round(avg_transaction_growth, 2),
        "units_sold_growth_rate": round(units_growth, 2),
        "period": {
            "start_date": start_date,
            "end_date": end_date,
            "days": period_days
        }
    }


@router.get("/sales/revenue-trends")
async def get_revenue_trends(
    store_ids: Optional[str] = Query(None, description="Comma-separated store IDs"),
    days: int = Query(7, description="Number of days to include"),
    current_user: User = Depends(get_current_user)
):
    """
    Get daily revenue trends for the specified period
    Returns daily aggregated revenue, transactions, and units sold
    """
    conn = get_db()
    cursor = conn.cursor()

    store_list = store_ids.split(',') if store_ids else None

    # Build query
    where_clauses = ["DATE(timestamp) >= DATE('now', ?||' days')"]
    params = [f'-{days}']

    if store_list:
        placeholders = ','.join(['?' for _ in store_list])
        where_clauses.append(f"store_id IN ({placeholders})")
        params.extend(store_list)

    where_sql = " AND ".join(where_clauses)

    cursor.execute(f"""
        SELECT
            DATE(timestamp) as date,
            COUNT(DISTINCT transaction_id) as transaction_count,
            SUM(total_amount) as revenue,
            AVG(total_amount) as avg_transaction_value,
            SUM(discount_amount) as total_discounts
        FROM sales_transactions
        WHERE {where_sql}
        GROUP BY DATE(timestamp)
        ORDER BY date ASC
    """, params)

    daily_data = []
    for row in cursor.fetchall():
        date = row['date']

        # Get units sold for this date
        unit_params = [date]
        if store_list:
            unit_params.extend(store_list)

        unit_where = "DATE(st.timestamp) = ?"
        if store_list:
            unit_where += f" AND st.store_id IN ({placeholders})"

        cursor.execute(f"""
            SELECT SUM(sli.quantity) as units
            FROM sales_line_items sli
            JOIN sales_transactions st ON sli.transaction_id = st.transaction_id
            WHERE {unit_where}
        """, unit_params)

        units_row = cursor.fetchone()

        # Get compliance score for this date
        compliance_params = [date]
        if store_list:
            compliance_params.extend(store_list)

        compliance_where = "DATE(created_at) = ?"
        if store_list:
            compliance_where += f" AND store_id IN ({placeholders})"

        cursor.execute(f"""
            SELECT
                COUNT(*) as total_actions,
                COUNT(CASE WHEN status = 'DONE' THEN 1 END) as completed_actions
            FROM actions
            WHERE {compliance_where}
        """, compliance_params)

        compliance_row = cursor.fetchone()
        total_actions = compliance_row['total_actions'] or 0
        completed_actions = compliance_row['completed_actions'] or 0
        compliance_score = (completed_actions / total_actions * 100) if total_actions > 0 else 0

        daily_data.append({
            "date": date,
            "revenue": round(row['revenue'], 2),
            "transaction_count": row['transaction_count'],
            "avg_transaction_value": round(row['avg_transaction_value'], 2),
            "units_sold": units_row['units'] or 0,
            "total_discounts": round(row['total_discounts'], 2),
            "compliance_score": round(compliance_score, 1)
        })

    conn.close()
    return daily_data


@router.get("/sales/product-performance")
async def get_product_performance(
    store_ids: Optional[str] = Query(None, description="Comma-separated store IDs"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    limit: int = Query(10, description="Number of top products to return"),
    sort_by: str = Query("revenue", description="Sort by: revenue, units, transactions"),
    current_user: User = Depends(get_current_user)
):
    """
    Get top performing products by revenue or units sold
    """
    conn = get_db()
    cursor = conn.cursor()

    store_list = store_ids.split(',') if store_ids else None

    # Default to last 7 days
    if not end_date:
        end_date = datetime.now().strftime('%Y-%m-%d')
    if not start_date:
        start_dt = datetime.now() - timedelta(days=7)
        start_date = start_dt.strftime('%Y-%m-%d')

    # Build query
    where_clauses = ["dss.date BETWEEN ? AND ?"]
    params = [start_date, end_date]

    if store_list:
        placeholders = ','.join(['?' for _ in store_list])
        where_clauses.append(f"dss.store_id IN ({placeholders})")
        params.extend(store_list)

    where_sql = " AND ".join(where_clauses)

    # Determine sort column
    sort_map = {
        "revenue": "total_revenue DESC",
        "units": "total_quantity DESC",
        "transactions": "total_transactions DESC"
    }
    order_by = sort_map.get(sort_by, "total_revenue DESC")

    cursor.execute(f"""
        SELECT
            p.sku_id,
            p.name as product_name,
            p.brand,
            p.category,
            SUM(dss.quantity_sold) as total_quantity,
            SUM(dss.total_revenue) as total_revenue,
            SUM(dss.transaction_count) as total_transactions,
            AVG(dss.avg_transaction_value) as avg_transaction_value,
            SUM(dss.total_discount) as total_discounts
        FROM daily_sales_summary dss
        JOIN products p ON dss.sku_id = p.sku_id
        WHERE {where_sql}
        GROUP BY p.sku_id
        ORDER BY {order_by}
        LIMIT ?
    """, params + [limit])

    products = []
    for row in cursor.fetchall():
        products.append({
            "sku_id": row['sku_id'],
            "product_name": row['product_name'],
            "brand": row['brand'],
            "category": row['category'],
            "total_quantity": row['total_quantity'],
            "total_revenue": round(row['total_revenue'], 2),
            "total_transactions": row['total_transactions'],
            "avg_transaction_value": round(row['avg_transaction_value'] or 0, 2),
            "total_discounts": round(row['total_discounts'] or 0, 2)
        })

    conn.close()
    return products


@router.get("/sales/revenue-by-store")
async def get_revenue_by_store(
    store_ids: Optional[str] = Query(None, description="Comma-separated store IDs"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user)
):
    """
    Compare revenue performance across stores
    """
    conn = get_db()
    cursor = conn.cursor()

    store_list = store_ids.split(',') if store_ids else None

    # Default to last 7 days
    if not end_date:
        end_date = datetime.now().strftime('%Y-%m-%d')
    if not start_date:
        start_dt = datetime.now() - timedelta(days=7)
        start_date = start_dt.strftime('%Y-%m-%d')

    # Build query
    where_clauses = ["DATE(st.timestamp) BETWEEN ? AND ?"]
    params = [start_date, end_date]

    if store_list:
        placeholders = ','.join(['?' for _ in store_list])
        where_clauses.append(f"st.store_id IN ({placeholders})")
        params.extend(store_list)

    where_sql = " AND ".join(where_clauses)

    cursor.execute(f"""
        SELECT
            s.store_id,
            s.store_name,
            s.city,
            s.country,
            COUNT(DISTINCT st.transaction_id) as transaction_count,
            SUM(st.total_amount) as total_revenue,
            AVG(st.total_amount) as avg_transaction_value,
            SUM(st.discount_amount) as total_discounts
        FROM sales_transactions st
        JOIN stores s ON st.store_id = s.store_id
        WHERE {where_sql}
        GROUP BY s.store_id, s.store_name, s.city, s.country
        ORDER BY total_revenue DESC
    """, params)

    stores = []
    for row in cursor.fetchall():
        # Get units sold for this store
        unit_params = [start_date, end_date, row['store_id']]
        cursor.execute("""
            SELECT SUM(sli.quantity) as units
            FROM sales_line_items sli
            JOIN sales_transactions st ON sli.transaction_id = st.transaction_id
            WHERE DATE(st.timestamp) BETWEEN ? AND ?
            AND st.store_id = ?
        """, unit_params)

        units_row = cursor.fetchone()

        stores.append({
            "store_id": row['store_id'],
            "store_name": row['store_name'],
            "city": row['city'],
            "country": row['country'],
            "transaction_count": row['transaction_count'],
            "total_revenue": round(row['total_revenue'], 2),
            "avg_transaction_value": round(row['avg_transaction_value'], 2),
            "total_units_sold": units_row['units'] or 0,
            "total_discounts": round(row['total_discounts'], 2)
        })

    conn.close()
    return stores


@router.get("/sales/hourly-patterns")
async def get_hourly_patterns(
    store_ids: Optional[str] = Query(None, description="Comma-separated store IDs"),
    days: int = Query(7, description="Number of days to analyze"),
    current_user: User = Depends(get_current_user)
):
    """
    Analyze hourly sales patterns to identify peak hours
    """
    conn = get_db()
    cursor = conn.cursor()

    store_list = store_ids.split(',') if store_ids else None

    # Build query
    where_clauses = ["DATE(timestamp) >= DATE('now', ?||' days')"]
    params = [f'-{days}']

    if store_list:
        placeholders = ','.join(['?' for _ in store_list])
        where_clauses.append(f"store_id IN ({placeholders})")
        params.extend(store_list)

    where_sql = " AND ".join(where_clauses)

    cursor.execute(f"""
        SELECT
            CAST(strftime('%H', timestamp) AS INTEGER) as hour,
            COUNT(DISTINCT transaction_id) as transaction_count,
            SUM(total_amount) as revenue,
            AVG(total_amount) as avg_transaction_value
        FROM sales_transactions
        WHERE {where_sql}
        GROUP BY hour
        ORDER BY hour ASC
    """, params)

    hourly_data = []
    for row in cursor.fetchall():
        hourly_data.append({
            "hour": row['hour'],
            "transaction_count": row['transaction_count'],
            "revenue": round(row['revenue'], 2),
            "avg_transaction_value": round(row['avg_transaction_value'], 2)
        })

    conn.close()
    return hourly_data


@router.get("/sales/payment-methods")
async def get_payment_method_breakdown(
    store_ids: Optional[str] = Query(None, description="Comma-separated store IDs"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user)
):
    """
    Get breakdown of sales by payment method
    """
    conn = get_db()
    cursor = conn.cursor()

    store_list = store_ids.split(',') if store_ids else None

    # Default to last 7 days
    if not end_date:
        end_date = datetime.now().strftime('%Y-%m-%d')
    if not start_date:
        start_dt = datetime.now() - timedelta(days=7)
        start_date = start_dt.strftime('%Y-%m-%d')

    # Build query
    where_clauses = ["DATE(timestamp) BETWEEN ? AND ?"]
    params = [start_date, end_date]

    if store_list:
        placeholders = ','.join(['?' for _ in store_list])
        where_clauses.append(f"store_id IN ({placeholders})")
        params.extend(store_list)

    where_sql = " AND ".join(where_clauses)

    cursor.execute(f"""
        SELECT
            payment_method,
            COUNT(DISTINCT transaction_id) as transaction_count,
            SUM(total_amount) as revenue,
            AVG(total_amount) as avg_transaction_value
        FROM sales_transactions
        WHERE {where_sql}
        GROUP BY payment_method
        ORDER BY revenue DESC
    """, params)

    payment_data = []
    for row in cursor.fetchall():
        payment_data.append({
            "payment_method": row['payment_method'],
            "transaction_count": row['transaction_count'],
            "revenue": round(row['revenue'], 2),
            "avg_transaction_value": round(row['avg_transaction_value'], 2)
        })

    conn.close()
    return payment_data


@router.get("/sales/promotion-effectiveness")
async def get_promotion_effectiveness(
    store_ids: Optional[str] = Query(None, description="Comma-separated store IDs"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user)
):
    """
    Analyze effectiveness of promotions and discounts
    """
    conn = get_db()
    cursor = conn.cursor()

    store_list = store_ids.split(',') if store_ids else None

    # Default to last 7 days
    if not end_date:
        end_date = datetime.now().strftime('%Y-%m-%d')
    if not start_date:
        start_dt = datetime.now() - timedelta(days=7)
        start_date = start_dt.strftime('%Y-%m-%d')

    # Build query
    where_clauses = ["DATE(st.timestamp) BETWEEN ? AND ?"]
    params = [start_date, end_date]

    if store_list:
        placeholders = ','.join(['?' for _ in store_list])
        where_clauses.append(f"st.store_id IN ({placeholders})")
        params.extend(store_list)

    where_sql = " AND ".join(where_clauses)

    # Get promotion breakdown
    cursor.execute(f"""
        SELECT
            sli.discount_reason,
            COUNT(DISTINCT sli.transaction_id) as transaction_count,
            SUM(sli.quantity) as units_sold,
            SUM(sli.line_total) as revenue,
            SUM(sli.discount_amount) as total_discount,
            AVG(sli.discount_amount) as avg_discount
        FROM sales_line_items sli
        JOIN sales_transactions st ON sli.transaction_id = st.transaction_id
        WHERE {where_sql}
        AND sli.discount_reason IS NOT NULL
        GROUP BY sli.discount_reason
        ORDER BY total_discount DESC
    """, params)

    promotions = []
    for row in cursor.fetchall():
        promotions.append({
            "promotion_type": row['discount_reason'],
            "transaction_count": row['transaction_count'],
            "units_sold": row['units_sold'],
            "revenue": round(row['revenue'], 2),
            "total_discount": round(row['total_discount'], 2),
            "avg_discount": round(row['avg_discount'], 2)
        })

    conn.close()
    return promotions


@router.get("/sales/regional-benchmarks")
async def get_sales_regional_benchmarks(
    store_id: Optional[str] = Query(None, description="Store ID to compare (for store managers)"),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    current_user: User = Depends(get_current_user)
):
    """
    Get regional sales benchmarks comparing store performance to regional average

    Returns:
    - regional_revenue: Average revenue across all stores
    - regional_transactions: Average transactions across all stores
    - regional_avg_transaction: Average transaction value across all stores
    - regional_units_sold: Average units sold across all stores
    - regional_compliance: Regional average compliance %
    - store_revenue: Store's revenue (if store_id provided)
    - store_transactions: Store's transactions (if store_id provided)
    - store_avg_transaction: Store's avg transaction value (if store_id provided)
    - store_units_sold: Store's units sold (if store_id provided)
    - store_compliance: Store's compliance % (if store_id provided)
    - revenue_vs_regional: % difference from regional average
    - transactions_vs_regional: % difference from regional average
    - avg_transaction_vs_regional: % difference from regional average
    - units_vs_regional: % difference from regional average
    - compliance_vs_regional: Percentage point difference from regional average
    """
    conn = get_db()
    cursor = conn.cursor()

    # Default to last 7 days
    if not end_date:
        end_date = datetime.now().strftime('%Y-%m-%d')
    if not start_date:
        start_dt = datetime.now() - timedelta(days=7)
        start_date = start_dt.strftime('%Y-%m-%d')

    # Get regional averages (all stores in the system)
    # Regional averages should be calculated across ALL stores to provide meaningful benchmarks
    # Otherwise, if a manager only has 1 store, regional avg = store value (not useful)
    regional_where_clauses = ["DATE(st.timestamp) BETWEEN ? AND ?"]
    regional_params = [start_date, end_date]
    regional_where_sql = " AND ".join(regional_where_clauses)

    # Calculate regional averages (per-store averages, not total)
    cursor.execute(f"""
        SELECT
            AVG(store_revenue) as regional_revenue,
            AVG(store_transactions) as regional_transactions,
            AVG(store_avg_transaction) as regional_avg_transaction,
            AVG(store_units_sold) as regional_units_sold
        FROM (
            SELECT
                st.store_id,
                COALESCE(SUM(st.total_amount), 0) as store_revenue,
                COUNT(DISTINCT st.transaction_id) as store_transactions,
                COALESCE(AVG(st.total_amount), 0) as store_avg_transaction,
                COALESCE(SUM(sli.quantity), 0) as store_units_sold
            FROM sales_transactions st
            LEFT JOIN sales_line_items sli ON st.transaction_id = sli.transaction_id
            WHERE {regional_where_sql}
            GROUP BY st.store_id
        )
    """, regional_params)

    regional_result = cursor.fetchone()

    # Calculate regional compliance average
    cursor.execute("""
        SELECT
            AVG(store_compliance) as regional_compliance
        FROM (
            SELECT
                store_id,
                ROUND(COUNT(CASE WHEN status = 'DONE' THEN 1 END) * 100.0 / COUNT(*), 1) as store_compliance
            FROM actions
            WHERE DATE(created_at) BETWEEN ? AND ?
            GROUP BY store_id
        )
    """, [start_date, end_date])

    compliance_result = cursor.fetchone()

    response = {
        "regional_revenue": round(regional_result['regional_revenue'] or 0, 2),
        "regional_transactions": round(regional_result['regional_transactions'] or 0, 0),
        "regional_avg_transaction": round(regional_result['regional_avg_transaction'] or 0, 2),
        "regional_units_sold": round(regional_result['regional_units_sold'] or 0, 0),
        "regional_compliance": round(compliance_result['regional_compliance'] or 0, 1)
    }

    # If store_id provided, get store-specific metrics and comparisons
    if store_id:
        store_where_clauses = ["DATE(timestamp) BETWEEN ? AND ?", "store_id = ?"]
        store_params = [start_date, end_date, store_id]
        store_where_sql = " AND ".join(store_where_clauses)

        # Get store revenue and transactions (without JOIN to avoid duplicates)
        cursor.execute(f"""
            SELECT
                COALESCE(SUM(total_amount), 0) as store_revenue,
                COUNT(DISTINCT transaction_id) as store_transactions,
                COALESCE(AVG(total_amount), 0) as store_avg_transaction
            FROM sales_transactions
            WHERE {store_where_sql}
        """, store_params)

        revenue_result = cursor.fetchone()

        # Get units sold separately (requires JOIN with line items)
        cursor.execute(f"""
            SELECT
                COALESCE(SUM(sli.quantity), 0) as store_units_sold
            FROM sales_transactions st
            LEFT JOIN sales_line_items sli ON st.transaction_id = sli.transaction_id
            WHERE {store_where_sql}
        """, store_params)

        units_result = cursor.fetchone()

        # Get store compliance
        cursor.execute("""
            SELECT
                COUNT(*) as total_actions,
                COUNT(CASE WHEN status = 'DONE' THEN 1 END) as completed_actions
            FROM actions
            WHERE DATE(created_at) BETWEEN ? AND ? AND store_id = ?
        """, [start_date, end_date, store_id])

        store_compliance_result = cursor.fetchone()
        total_actions = store_compliance_result['total_actions'] or 0
        completed_actions = store_compliance_result['completed_actions'] or 0
        store_compliance = (completed_actions / total_actions * 100) if total_actions > 0 else 0

        # Combine results
        store_revenue = revenue_result['store_revenue'] or 0
        store_transactions = revenue_result['store_transactions'] or 0
        store_avg_transaction = revenue_result['store_avg_transaction'] or 0
        store_units_sold = units_result['store_units_sold'] or 0

        # Calculate percentage differences
        revenue_vs_regional = 0
        if response['regional_revenue'] > 0:
            revenue_vs_regional = round(((store_revenue - response['regional_revenue']) / response['regional_revenue']) * 100, 1)

        transactions_vs_regional = 0
        if response['regional_transactions'] > 0:
            transactions_vs_regional = round(((store_transactions - response['regional_transactions']) / response['regional_transactions']) * 100, 1)

        avg_transaction_vs_regional = 0
        if response['regional_avg_transaction'] > 0:
            avg_transaction_vs_regional = round(((store_avg_transaction - response['regional_avg_transaction']) / response['regional_avg_transaction']) * 100, 1)

        units_vs_regional = 0
        if response['regional_units_sold'] > 0:
            units_vs_regional = round(((store_units_sold - response['regional_units_sold']) / response['regional_units_sold']) * 100, 1)

        # Compliance difference (percentage points, not percentage change)
        compliance_vs_regional = round(store_compliance - response['regional_compliance'], 1)

        response.update({
            "store_id": store_id,
            "store_revenue": round(store_revenue, 2),
            "store_transactions": store_transactions,
            "store_avg_transaction": round(store_avg_transaction, 2),
            "store_units_sold": store_units_sold,
            "store_compliance": round(store_compliance, 1),
            "revenue_vs_regional": revenue_vs_regional,
            "transactions_vs_regional": transactions_vs_regional,
            "avg_transaction_vs_regional": avg_transaction_vs_regional,
            "units_vs_regional": units_vs_regional,
            "compliance_vs_regional": compliance_vs_regional
        })

    conn.close()
    return response
