#!/usr/bin/env python3
"""
Create Great Grains brand data for SG002 and MY001 stores
with different violation types and performance characteristics
"""

import sqlite3
from datetime import datetime, timedelta
import random
import uuid

DB_PATH = "metadata.db"

# Great Grains SKUs
GREAT_GRAINS_SKUS = [
    "13018680",  # Blueberry Nut Crunch
    "13020957",  # Banana Nut Crunch
    "13224255",  # Red Berry Almond Crunch
    "13021288"   # Crunchy Pecan
]

def create_violations_for_store(conn, store_id, num_violations=40, violation_mix=None):
    """
    Create violations for a store with specific mix
    violation_mix: dict with keys 'missing_product', 'insufficient_quantity', 'misplaced_product', 'excess_quantity'
    """
    cursor = conn.cursor()

    if violation_mix is None:
        # Default balanced mix
        violation_mix = {
            'missing_product': 0.2,
            'insufficient_quantity': 0.4,
            'misplaced_product': 0.3,
            'excess_quantity': 0.1
        }

    # Get scan_id for this store (we'll create a fake scan)
    scan_id = f"SCAN_{store_id}_{datetime.now().strftime('%Y%m%d')}"
    scan_timestamp = (datetime.now() - timedelta(days=random.randint(0, 3))).isoformat()

    # Create a scan entry
    cursor.execute("""
        INSERT OR REPLACE INTO scans (
            scan_id, store_id, shelf_id, timestamp
        ) VALUES (?, ?, ?, ?)
    """, (scan_id, store_id, "SHELF_SN_A1", scan_timestamp))

    print(f"\nCreating {num_violations} violations for {store_id}")

    # Generate violations based on mix
    violation_types = []
    for vtype, ratio in violation_mix.items():
        count = int(num_violations * ratio)
        violation_types.extend([vtype] * count)

    # Fill remaining to reach num_violations
    while len(violation_types) < num_violations:
        violation_types.append(random.choice(list(violation_mix.keys())))

    random.shuffle(violation_types)

    for idx, vtype in enumerate(violation_types):
        sku_id = random.choice(GREAT_GRAINS_SKUS)
        cursor.execute("SELECT name FROM products WHERE sku_id = ?", (sku_id,))
        product_name = cursor.fetchone()[0]

        violation_id = f"VIO_{store_id}_{vtype[:3].upper()}_{idx:04d}"

        cursor.execute("""
            INSERT OR REPLACE INTO violations (
                violation_id, scan_id, violation_type, sku_id, slot_id,
                severity, product_name, brand, details, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            violation_id,
            scan_id,
            vtype,
            sku_id,
            f"ROW{random.randint(1,3)}_COL{random.randint(1,5)}",
            random.choice(['high', 'medium', 'low']),
            product_name,
            "Great Grains",
            f"{vtype.replace('_', ' ').title()} detected",
            scan_timestamp
        ))

    violation_counts = {v: violation_types.count(v) for v in set(violation_types)}
    print(f"Created {len(violation_types)} violations: {violation_counts}")

    conn.commit()

def create_sales_for_store(conn, store_id, daily_revenue_range=(15000, 25000)):
    """Create sales transactions for Great Grains"""
    cursor = conn.cursor()

    print(f"\nCreating sales for {store_id}")

    total_revenue = 0
    transaction_count = 0

    # Create sales for last 7 days
    for days_ago in range(7):
        date = (datetime.now() - timedelta(days=days_ago)).replace(hour=random.randint(8, 20))

        # Random daily revenue within range
        daily_revenue = random.uniform(*daily_revenue_range)

        # Create 20-40 transactions per day
        num_transactions = random.randint(20, 40)
        avg_per_transaction = daily_revenue / num_transactions

        for trans_idx in range(num_transactions):
            trans_id = f"TXN_{store_id}_{date.strftime('%Y%m%d')}_{trans_idx:04d}"
            trans_time = date + timedelta(minutes=random.randint(0, 600))

            # Pick 1-2 Great Grains SKUs for this transaction
            num_items = random.randint(1, 2)
            selected_skus = random.sample(GREAT_GRAINS_SKUS, num_items)

            trans_total = 0
            line_items = []

            for sku_id in selected_skus:
                quantity = random.randint(1, 3)
                unit_price = random.uniform(3.5, 5.5)  # typical cereal price
                line_total = quantity * unit_price
                discount = 0 if random.random() > 0.2 else line_total * random.uniform(0.05, 0.15)

                line_items.append((sku_id, quantity, unit_price, line_total, discount))
                trans_total += (line_total - discount)

            # Insert transaction
            cursor.execute("""
                INSERT OR REPLACE INTO sales_transactions (
                    transaction_id, store_id, timestamp, total_amount, payment_method, customer_id
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                trans_id,
                store_id,
                trans_time.isoformat(),
                trans_total,
                random.choice(['cash', 'card', 'mobile']),
                None
            ))

            # Insert line items
            for sku_id, qty, unit_price, line_total, discount in line_items:
                cursor.execute("""
                    INSERT OR REPLACE INTO sales_line_items (
                        line_item_id, transaction_id, sku_id, quantity,
                        unit_price, line_total, discount_amount
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    f"LI_{trans_id}_{sku_id}",
                    trans_id,
                    sku_id,
                    qty,
                    unit_price,
                    line_total,
                    discount
                ))

            total_revenue += trans_total
            transaction_count += 1

    print(f"Created {transaction_count} transactions, total revenue: ${total_revenue:,.2f}")

    conn.commit()

def main():
    print("Creating Great Grains brand data for multiple stores...\n")
    conn = sqlite3.connect(DB_PATH)

    try:
        # SG002: Good performer (fewer violations, higher revenue)
        print("=" * 60)
        print("SG002 - Singapore Store 002 (HIGH PERFORMER)")
        print("=" * 60)
        create_violations_for_store(conn, "SG002", num_violations=25, violation_mix={
            'missing_product': 0.15,
            'insufficient_quantity': 0.25,
            'misplaced_product': 0.40,
            'excess_quantity': 0.20
        })
        create_sales_for_store(conn, "SG002", daily_revenue_range=(18000, 26000))

        # MY001: Poor performer (more violations, lower revenue)
        print("\n" + "=" * 60)
        print("MY001 - Malaysia Store 001 (NEEDS ATTENTION)")
        print("=" * 60)
        create_violations_for_store(conn, "MY001", num_violations=55, violation_mix={
            'missing_product': 0.35,
            'insufficient_quantity': 0.40,
            'misplaced_product': 0.15,
            'excess_quantity': 0.10
        })
        create_sales_for_store(conn, "MY001", daily_revenue_range=(10000, 16000))

        print("\n" + "=" * 60)
        print("✅ Brand data creation complete!")
        print("=" * 60)

        # Verify
        cursor = conn.cursor()
        for store in ["SG001", "SG002", "MY001"]:
            cursor.execute("""
                SELECT COUNT(*) FROM violations v
                JOIN scans s ON v.scan_id = s.scan_id
                WHERE s.store_id = ? AND v.brand = 'Great Grains'
            """, (store,))
            vio_count = cursor.fetchone()[0]

            cursor.execute("""
                SELECT COUNT(*), COALESCE(SUM(total_amount), 0)
                FROM sales_transactions st
                JOIN sales_line_items sli ON st.transaction_id = sli.transaction_id
                JOIN products p ON sli.sku_id = p.sku_id
                WHERE st.store_id = ? AND p.brand = 'Great Grains'
                AND date(st.timestamp) >= date('now', '-7 days')
            """, (store,))
            sales_result = cursor.fetchone()

            print(f"\n{store}:")
            print(f"  Violations: {vio_count}")
            print(f"  Transactions: {sales_result[0]}")
            print(f"  Revenue (7d): ${sales_result[1]:,.2f}")

    finally:
        conn.close()

if __name__ == "__main__":
    main()
