"""
Synthetic Sales Data Generator for RetailShelf Intelligence Platform
Generates realistic sales transactions for the past 7 days based on:
- Product catalog and pricing
- Store characteristics
- Temporal patterns (hourly, daily, weekend effects)
- Shelf compliance correlation
"""

import sqlite3
import random
from datetime import datetime, timedelta
from typing import List, Dict, Tuple
import uuid

# Database connection
DB_PATH = 'metadata.db'

# Store profiles - Different shopping patterns per store
STORE_PROFILES = {
    'SG001': {  # Orchard - Tourist/Premium area
        'name': 'Singapore - Orchard',
        'daily_traffic': 450,
        'avg_basket_size': 2.3,
        'premium_preference': 1.3,  # 30% more likely to buy premium
        'discount_sensitivity': 0.8,  # Less price sensitive
        'peak_hours': [(8, 10), (17, 20)],  # Commuter peaks
        'weekend_lift': 1.35  # 35% more on weekends
    },
    'SG002': {  # Marina Bay - Business district
        'name': 'Singapore - Marina',
        'daily_traffic': 380,
        'avg_basket_size': 2.0,
        'premium_preference': 1.0,  # Balanced
        'discount_sensitivity': 1.0,
        'peak_hours': [(7, 9), (18, 19)],  # Early commuters
        'weekend_lift': 1.15  # Less weekend traffic (business area)
    },
    'MY001': {  # KL Central - Local market
        'name': 'Malaysia - KL Central',
        'daily_traffic': 520,
        'avg_basket_size': 2.5,
        'premium_preference': 0.7,  # Prefer value
        'discount_sensitivity': 1.4,  # Very price sensitive
        'peak_hours': [(9, 11), (16, 19)],
        'weekend_lift': 1.25
    }
}

# Product popularity and sales velocity (units per 1000 customers)
PRODUCT_PROFILES = {
    # Weet-Bix - Local favorite, value brand
    '12620098': {'velocity': 85, 'premium_factor': 0.8, 'weekend_boost': 1.2},  # Original 1.2kg
    '12620717': {'velocity': 45, 'premium_factor': 0.7, 'weekend_boost': 1.4},  # Kids Low Sugar

    # Honey Bunches of Oats - Mid-range, popular
    '13220512': {'velocity': 70, 'premium_factor': 1.0, 'weekend_boost': 1.1},  # Almonds
    '13220513': {'velocity': 75, 'premium_factor': 1.0, 'weekend_boost': 1.1},  # Honey Roasted
    '13220514': {'velocity': 65, 'premium_factor': 1.0, 'weekend_boost': 1.15}, # Strawberries

    # Great Grains - Premium segment
    '13020957': {'velocity': 55, 'premium_factor': 1.4, 'weekend_boost': 1.0},  # Banana Nut
    '13018680': {'velocity': 60, 'premium_factor': 1.4, 'weekend_boost': 1.0},  # Blueberry Nut
    '13021288': {'velocity': 52, 'premium_factor': 1.4, 'weekend_boost': 1.0},  # Crunchy Pecan
    '13224255': {'velocity': 58, 'premium_factor': 1.4, 'weekend_boost': 1.05}, # Red Berry Almond
}

# Payment methods distribution
PAYMENT_METHODS = [
    ('card', 0.55),
    ('ewallet', 0.35),
    ('cash', 0.10)
]

# Promotional calendar (day offset -> discount percentage)
PROMOTIONS = {
    0: {'skus': ['13220512', '13220513', '13220514'], 'discount': 0.15, 'reason': 'weekend_promo'},
    1: {'skus': ['13220512', '13220513', '13220514'], 'discount': 0.15, 'reason': 'weekend_promo'},
    5: {'skus': ['12620098', '12620717'], 'discount': 0.12, 'reason': 'flash_sale'},
}


def get_db_connection():
    """Create database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def load_products() -> Dict[str, Dict]:
    """Load product catalog with current pricing"""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            p.sku_id,
            p.name as product_name,
            p.brand,
            p.category,
            pr.price
        FROM products p
        JOIN pricing pr ON p.sku_id = pr.sku_id
        WHERE pr.effective_from <= date('now')
        ORDER BY pr.effective_from DESC
    """)

    products = {}
    seen = set()
    for row in cursor.fetchall():
        sku = row['sku_id']
        if sku not in seen:  # Take most recent price
            products[sku] = dict(row)
            seen.add(sku)

    conn.close()
    return products


def load_shelf_compliance() -> Dict[str, List[Tuple[datetime, int]]]:
    """Load scan history to correlate with sales (good shelf = higher sales)"""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get scans from last 7 days
    cursor.execute("""
        SELECT
            store_id,
            timestamp,
            total_violations as violation_count,
            total_detections as total_products_detected
        FROM scans
        WHERE timestamp >= datetime('now', '-7 days')
        ORDER BY timestamp DESC
    """)

    compliance = {}
    for row in cursor.fetchall():
        store_id = row['store_id']
        timestamp_str = row['timestamp']
        # Parse timestamp and make it timezone-naive
        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00')).replace(tzinfo=None)
        violation_count = row['violation_count']

        if store_id not in compliance:
            compliance[store_id] = []
        compliance[store_id].append((timestamp, violation_count))

    conn.close()
    return compliance


def get_compliance_multiplier(store_id: str, timestamp: datetime, compliance_data: Dict) -> float:
    """
    Calculate sales multiplier based on shelf compliance at the time
    Good shelf compliance (recent scan with 0 violations) = +15% sales
    Recent violations = -10% sales
    """
    if store_id not in compliance_data:
        return 1.0

    # Find most recent scan before this timestamp
    recent_scans = [
        (scan_time, violations)
        for scan_time, violations in compliance_data[store_id]
        if scan_time <= timestamp
    ]

    if not recent_scans:
        return 1.0

    # Get most recent scan within 4 hours
    recent_scans.sort(key=lambda x: x[0], reverse=True)
    scan_time, violations = recent_scans[0]

    hours_ago = (timestamp - scan_time).total_seconds() / 3600
    if hours_ago > 4:
        return 1.0  # Scan too old to influence

    if violations == 0:
        return 1.15  # Perfect shelf = +15%
    elif violations <= 2:
        return 1.05  # Few violations = +5%
    elif violations <= 5:
        return 0.95  # Some issues = -5%
    else:
        return 0.90  # Many issues = -10%


def get_hourly_traffic_multiplier(hour: int, store_profile: Dict) -> float:
    """Calculate traffic multiplier based on hour of day"""
    peak_hours = store_profile['peak_hours']

    for start_hour, end_hour in peak_hours:
        if start_hour <= hour < end_hour:
            return 1.8  # 80% more traffic during peak

    if 6 <= hour < 22:
        return 1.0  # Normal hours
    else:
        return 0.2  # Late night/early morning - very low traffic


def select_payment_method() -> str:
    """Randomly select payment method based on distribution"""
    rand = random.random()
    cumulative = 0
    for method, prob in PAYMENT_METHODS:
        cumulative += prob
        if rand <= cumulative:
            return method
    return 'card'


def generate_transaction(
    store_id: str,
    timestamp: datetime,
    products: Dict[str, Dict],
    store_profile: Dict,
    compliance_data: Dict,
    day_offset: int
) -> Tuple[Dict, List[Dict]]:
    """Generate a single transaction with line items"""

    transaction_id = f"TXN{uuid.uuid4().hex[:12].upper()}"

    # Determine basket size (how many products in this transaction)
    avg_basket = store_profile['avg_basket_size']
    basket_size = max(1, int(random.gauss(avg_basket, 0.7)))

    # Select products for basket
    available_skus = list(PRODUCT_PROFILES.keys())
    selected_skus = random.sample(available_skus, min(basket_size, len(available_skus)))

    line_items = []
    total_amount = 0
    total_discount = 0

    for sku_id in selected_skus:
        product = products[sku_id]
        profile = PRODUCT_PROFILES[sku_id]

        # Quantity (usually 1-2 per SKU)
        quantity = 1 if random.random() < 0.75 else 2

        # Base price
        unit_price = product['price']

        # Check for promotions
        discount_amount = 0
        discount_reason = None
        if day_offset in PROMOTIONS:
            promo = PROMOTIONS[day_offset]
            if sku_id in promo['skus']:
                discount_amount = unit_price * promo['discount'] * quantity
                discount_reason = promo['reason']

        line_total = (unit_price * quantity) - discount_amount

        line_items.append({
            'line_item_id': f"LI{uuid.uuid4().hex[:12].upper()}",
            'transaction_id': transaction_id,
            'sku_id': sku_id,
            'quantity': quantity,
            'unit_price': unit_price,
            'line_total': round(line_total, 2),
            'discount_amount': round(discount_amount, 2),
            'discount_reason': discount_reason
        })

        total_amount += line_total
        total_discount += discount_amount

    # Tax (GST 8% for Singapore, 0% for Malaysia in this simplified model)
    tax_amount = round(total_amount * 0.08, 2) if store_id.startswith('SG') else 0

    transaction = {
        'transaction_id': transaction_id,
        'store_id': store_id,
        'timestamp': timestamp.isoformat(),
        'total_amount': round(total_amount, 2),
        'currency': 'SGD' if store_id.startswith('SG') else 'MYR',
        'payment_method': select_payment_method(),
        'customer_id': None,  # Anonymous for now
        'staff_id': None,
        'discount_amount': round(total_discount, 2),
        'tax_amount': tax_amount
    }

    return transaction, line_items


def generate_day_sales(
    date: datetime,
    day_offset: int,
    products: Dict[str, Dict],
    compliance_data: Dict
) -> Tuple[List[Dict], List[Dict]]:
    """Generate all sales for a specific day across all stores"""

    transactions = []
    line_items = []

    is_weekend = date.weekday() >= 5  # Saturday=5, Sunday=6

    for store_id, profile in STORE_PROFILES.items():
        # Calculate daily traffic
        base_traffic = profile['daily_traffic']
        if is_weekend:
            daily_traffic = int(base_traffic * profile['weekend_lift'])
        else:
            daily_traffic = base_traffic

        # Generate transactions throughout the day
        for _ in range(daily_traffic):
            # Random hour (weighted by traffic patterns)
            hour = random.randint(6, 22)
            traffic_mult = get_hourly_traffic_multiplier(hour, profile)

            # Skip if random sampling says no customer this slot
            if random.random() > traffic_mult / 2:
                continue

            minute = random.randint(0, 59)
            second = random.randint(0, 59)

            timestamp = date.replace(hour=hour, minute=minute, second=second)

            # Get compliance multiplier
            compliance_mult = get_compliance_multiplier(store_id, timestamp, compliance_data)

            # Decide if transaction happens based on all factors
            if random.random() > compliance_mult:
                continue

            # Generate transaction
            txn, items = generate_transaction(
                store_id, timestamp, products, profile, compliance_data, day_offset
            )

            transactions.append(txn)
            line_items.extend(items)

    return transactions, line_items


def calculate_daily_summary(transactions: List[Dict], line_items: List[Dict]) -> List[Dict]:
    """Aggregate daily sales by store and SKU"""

    summary_map = {}  # Key: (date, store_id, sku_id)

    # Group line items by transaction to get store and date
    txn_map = {t['transaction_id']: t for t in transactions}

    for item in line_items:
        txn = txn_map[item['transaction_id']]
        date = datetime.fromisoformat(txn['timestamp']).date()
        store_id = txn['store_id']
        sku_id = item['sku_id']

        key = (str(date), store_id, sku_id)

        if key not in summary_map:
            summary_map[key] = {
                'summary_id': f"SUM{uuid.uuid4().hex[:12].upper()}",
                'date': str(date),
                'store_id': store_id,
                'sku_id': sku_id,
                'quantity_sold': 0,
                'total_revenue': 0,
                'total_discount': 0,
                'transaction_count': 0,
                'transactions': set()
            }

        summary_map[key]['quantity_sold'] += item['quantity']
        summary_map[key]['total_revenue'] += item['line_total']
        summary_map[key]['total_discount'] += item['discount_amount']
        summary_map[key]['transactions'].add(item['transaction_id'])

    # Calculate averages and clean up
    summaries = []
    for key, data in summary_map.items():
        data['transaction_count'] = len(data['transactions'])
        data['avg_transaction_value'] = round(
            data['total_revenue'] / data['transaction_count'], 2
        ) if data['transaction_count'] > 0 else 0
        del data['transactions']
        summaries.append(data)

    return summaries


def insert_sales_data(transactions: List[Dict], line_items: List[Dict], summaries: List[Dict]):
    """Insert generated data into database"""

    conn = get_db_connection()
    cursor = conn.cursor()

    # Insert transactions
    for txn in transactions:
        cursor.execute("""
            INSERT INTO sales_transactions
            (transaction_id, store_id, timestamp, total_amount, currency,
             payment_method, customer_id, staff_id, discount_amount, tax_amount)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            txn['transaction_id'], txn['store_id'], txn['timestamp'],
            txn['total_amount'], txn['currency'], txn['payment_method'],
            txn['customer_id'], txn['staff_id'], txn['discount_amount'],
            txn['tax_amount']
        ))

    # Insert line items
    for item in line_items:
        cursor.execute("""
            INSERT INTO sales_line_items
            (line_item_id, transaction_id, sku_id, quantity, unit_price,
             line_total, discount_amount, discount_reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item['line_item_id'], item['transaction_id'], item['sku_id'],
            item['quantity'], item['unit_price'], item['line_total'],
            item['discount_amount'], item['discount_reason']
        ))

    # Insert daily summaries
    for summary in summaries:
        cursor.execute("""
            INSERT OR REPLACE INTO daily_sales_summary
            (summary_id, date, store_id, sku_id, quantity_sold, total_revenue,
             total_discount, transaction_count, avg_transaction_value)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            summary['summary_id'], summary['date'], summary['store_id'],
            summary['sku_id'], summary['quantity_sold'], summary['total_revenue'],
            summary['total_discount'], summary['transaction_count'],
            summary['avg_transaction_value']
        ))

    conn.commit()
    conn.close()


def generate_sales_data(days: int = 7):
    """Main function to generate sales data for the past N days"""

    print(f"🛒 Generating {days} days of synthetic sales data...")
    print("=" * 70)

    # Load reference data
    print("📦 Loading product catalog...")
    products = load_products()
    print(f"   ✓ Loaded {len(products)} products")

    print("📊 Loading shelf compliance data...")
    compliance_data = load_shelf_compliance()
    print(f"   ✓ Loaded compliance data for {len(compliance_data)} stores")

    # Generate data day by day
    all_transactions = []
    all_line_items = []
    all_summaries = []

    end_date = datetime.now().replace(hour=23, minute=59, second=59, microsecond=0)

    for day_offset in range(days - 1, -1, -1):  # Go backwards from today
        date = end_date - timedelta(days=day_offset)
        date = date.replace(hour=0, minute=0, second=0, microsecond=0)

        print(f"\n📅 Generating sales for {date.strftime('%Y-%m-%d (%A)')}...")

        transactions, line_items = generate_day_sales(
            date, day_offset, products, compliance_data
        )

        all_transactions.extend(transactions)
        all_line_items.extend(line_items)

        print(f"   ✓ Generated {len(transactions)} transactions, {len(line_items)} items")

    # Calculate daily summaries
    print("\n📈 Calculating daily summaries...")
    all_summaries = calculate_daily_summary(all_transactions, all_line_items)
    print(f"   ✓ Created {len(all_summaries)} summary records")

    # Insert into database
    print("\n💾 Inserting data into database...")
    insert_sales_data(all_transactions, all_line_items, all_summaries)

    # Print summary statistics
    print("\n" + "=" * 70)
    print("✅ SALES DATA GENERATION COMPLETE")
    print("=" * 70)
    print(f"📊 Total Transactions: {len(all_transactions)}")
    print(f"📦 Total Items Sold: {sum(item['quantity'] for item in all_line_items)}")
    print(f"💰 Total Revenue: ${sum(txn['total_amount'] for txn in all_transactions):,.2f}")
    print(f"🎁 Total Discounts: ${sum(txn['discount_amount'] for txn in all_transactions):,.2f}")
    print(f"📍 Stores: {len(STORE_PROFILES)}")
    print(f"📅 Days: {days}")

    # Per-store breakdown
    print("\n🏪 Revenue by Store:")
    for store_id in STORE_PROFILES.keys():
        store_txns = [t for t in all_transactions if t['store_id'] == store_id]
        store_revenue = sum(t['total_amount'] for t in store_txns)
        print(f"   {store_id}: ${store_revenue:,.2f} ({len(store_txns)} transactions)")

    print("\n✨ Data ready for analytics dashboards!")


if __name__ == '__main__':
    generate_sales_data(days=14)  # Generate 14 days for accurate trend comparisons
