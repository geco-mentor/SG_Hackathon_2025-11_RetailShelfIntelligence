#!/usr/bin/env python3
"""
Duplicate Great Grains data from SG001 to SG002 and MY001
to populate brand dashboard with multiple stores
"""

import sqlite3
from datetime import datetime, timedelta
import random

DB_PATH = "metadata.db"

def duplicate_violations(conn, source_store="SG001", target_stores=["SG002", "MY001"]):
    """Duplicate Great Grains violations from source to target stores"""
    cursor = conn.cursor()

    # Get all Great Grains violations from SG001
    cursor.execute("""
        SELECT v.*
        FROM violations v
        JOIN scans s ON v.scan_id = s.scan_id
        WHERE s.store_id = ?
        AND v.brand = 'Great Grains'
    """, (source_store,))

    source_violations = cursor.fetchall()
    print(f"Found {len(source_violations)} Great Grains violations in {source_store}")

    for target_store in target_stores:
        # Get scans for target store
        cursor.execute("""
            SELECT scan_id, timestamp
            FROM scans
            WHERE store_id = ?
            ORDER BY timestamp DESC
            LIMIT 10
        """, (target_store,))

        target_scans = cursor.fetchall()
        if not target_scans:
            print(f"No scans found for {target_store}, skipping...")
            continue

        print(f"\nDuplicating to {target_store} ({len(target_scans)} scans available)")

        # For each violation, create a copy with random target scan
        for idx, violation in enumerate(source_violations):
            # Pick a random scan from target store
            target_scan = random.choice(target_scans)

            # Generate new violation_id
            new_violation_id = f"VIO_{target_store}_{datetime.now().strftime('%Y%m%d')}_{idx:04d}"

            # Insert new violation
            cursor.execute("""
                INSERT INTO violations (
                    violation_id, scan_id, violation_type, sku_id, slot_id,
                    severity, product_name, brand, details, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                new_violation_id,
                target_scan[0],  # scan_id from target store
                violation[2],    # violation_type
                violation[3],    # sku_id
                violation[4],    # slot_id
                violation[5],    # severity
                violation[6],    # product_name
                violation[7],    # brand
                violation[8],    # details
                target_scan[1]   # created_at (use scan timestamp)
            ))

        print(f"Created {len(source_violations)} violations for {target_store}")

    conn.commit()

def duplicate_sales(conn, source_store="SG001", target_stores=["SG002", "MY001"]):
    """Duplicate Great Grains sales from source to target stores"""
    cursor = conn.cursor()

    # Get Great Grains SKU IDs
    cursor.execute("SELECT sku_id FROM products WHERE brand = 'Great Grains'")
    great_grains_skus = [row[0] for row in cursor.fetchall()]

    # Get sales transactions for Great Grains from SG001
    cursor.execute("""
        SELECT st.*, sli.*
        FROM sales_transactions st
        JOIN sales_line_items sli ON st.transaction_id = sli.transaction_id
        WHERE st.store_id = ?
        AND sli.sku_id IN ({})
        AND date(st.transaction_timestamp) >= date('now', '-7 days')
    """.format(','.join(['?'] * len(great_grains_skus))),
    [source_store] + great_grains_skus)

    source_sales = cursor.fetchall()
    print(f"\nFound {len(source_sales)} Great Grains sales transactions in {source_store}")

    for target_store in target_stores:
        print(f"\nDuplicating sales to {target_store}")

        # Adjust revenue by +/- 15% for variety
        revenue_multiplier = random.uniform(0.85, 1.15)

        created_transactions = set()

        for sale in source_sales:
            # sale structure: transaction_id, store_id, timestamp, total_amount, payment_method, ...
            # followed by line item fields

            trans_id_orig = sale[0]
            if trans_id_orig in created_transactions:
                continue  # Already created this transaction

            new_trans_id = f"TXN_{target_store}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{random.randint(1000, 9999)}"

            # Get full transaction details
            cursor.execute("""
                SELECT * FROM sales_transactions WHERE transaction_id = ?
            """, (trans_id_orig,))

            trans = cursor.fetchone()

            # Insert new transaction
            cursor.execute("""
                INSERT INTO sales_transactions (
                    transaction_id, store_id, transaction_timestamp,
                    total_amount, payment_method, customer_id
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                new_trans_id,
                target_store,
                trans[2],  # timestamp
                float(trans[3]) * revenue_multiplier,  # adjusted total
                trans[4],  # payment_method
                trans[5]   # customer_id
            ))

            # Get all line items for this transaction
            cursor.execute("""
                SELECT * FROM sales_line_items
                WHERE transaction_id = ?
                AND sku_id IN ({})
            """.format(','.join(['?'] * len(great_grains_skus))),
            [trans_id_orig] + great_grains_skus)

            line_items = cursor.fetchall()

            # Insert line items
            for li in line_items:
                cursor.execute("""
                    INSERT INTO sales_line_items (
                        line_item_id, transaction_id, sku_id, quantity,
                        unit_price, subtotal, discount_amount
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    f"LI_{new_trans_id}_{li[2]}",  # new line_item_id
                    new_trans_id,                   # new transaction_id
                    li[2],                          # sku_id
                    li[3],                          # quantity
                    float(li[4]) * revenue_multiplier,  # adjusted unit_price
                    float(li[5]) * revenue_multiplier,  # adjusted subtotal
                    float(li[6]) * revenue_multiplier if li[6] else 0  # adjusted discount
                ))

            created_transactions.add(trans_id_orig)

        print(f"Created {len(created_transactions)} transactions for {target_store}")

    conn.commit()

def main():
    print("Duplicating Great Grains data to additional stores...")
    conn = sqlite3.connect(DB_PATH)

    try:
        # Duplicate violations
        duplicate_violations(conn, "SG001", ["SG002", "MY001"])

        # Duplicate sales
        duplicate_sales(conn, "SG001", ["SG002", "MY001"])

        print("\n✅ Data duplication complete!")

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
                SELECT COUNT(*) FROM sales_transactions st
                JOIN sales_line_items sli ON st.transaction_id = sli.transaction_id
                JOIN products p ON sli.sku_id = p.sku_id
                WHERE st.store_id = ? AND p.brand = 'Great Grains'
            """, (store,))
            sales_count = cursor.fetchone()[0]

            print(f"{store}: {vio_count} violations, {sales_count} sales")

    finally:
        conn.close()

if __name__ == "__main__":
    main()
