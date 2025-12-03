#!/usr/bin/env python3
"""
Populate sample inventory data for testing
Creates realistic inventory levels for SG001 store and SG_WAREHOUSE_01
"""
import sqlite3
import sys
from datetime import datetime

DB_PATH = '/data/metadata.db'

def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        print("📦 Populating sample inventory data...")

        # Check if data already exists
        cursor.execute("SELECT COUNT(*) FROM store_inventory")
        existing_count = cursor.fetchone()[0]

        if existing_count > 0:
            print(f"  ⚠️  Found {existing_count} existing inventory records")
            response = input("  Clear and repopulate? (y/n): ")
            if response.lower() != 'y':
                print("  Skipping inventory population")
                return

            print("  🔄 Clearing existing inventory...")
            cursor.execute("DELETE FROM store_inventory")
            cursor.execute("DELETE FROM warehouse_inventory")
            cursor.execute("DELETE FROM store_warehouse_map")

        # 1. Create warehouse
        print("  ✅ Creating warehouse SG_WAREHOUSE_01...")

        # 2. Map store to warehouse
        print("  ✅ Mapping SG001 to warehouse...")
        cursor.execute("""
            INSERT INTO store_warehouse_map (store_id, warehouse_id, priority, distance_km, avg_delivery_hours, is_active)
            VALUES ('SG001', 'SG_WAREHOUSE_01', 1, 15.5, 4, 1)
        """)

        # 3. Populate store inventory (backroom stock)
        print("  ✅ Populating store backroom inventory...")

        store_inventory_data = [
            # SKU, On Hand, Reserved, Min, Max
            ('12620098', 25, 0, 10, 50),   # Weet-Bix Original - Good stock
            ('12620717', 8, 0, 10, 50),    # Weet-Bix Kids - LOW STOCK
            ('13018680', 15, 2, 10, 40),   # Blueberry - Decent
            ('13020957', 5, 0, 10, 40),    # Banana Nut - LOW STOCK
            ('13021288', 20, 3, 10, 40),   # Crunchy Pecan - Good
            ('13220512', 12, 0, 10, 45),   # Almonds - Decent
            ('13220513', 18, 0, 10, 45),   # Honey Roasted - Good
            ('13220514', 3, 0, 10, 45),    # Strawberries - CRITICAL LOW
            ('13224255', 10, 1, 10, 40),   # Red Berry - At minimum
        ]

        for sku_id, on_hand, reserved, min_level, max_level in store_inventory_data:
            cursor.execute("""
                INSERT INTO store_inventory
                (store_id, sku_id, quantity_on_hand, quantity_reserved, min_stock_level, max_stock_level, last_updated)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, ('SG001', sku_id, on_hand, reserved, min_level, max_level, datetime.now().isoformat()))

        # 4. Populate warehouse inventory
        print("  ✅ Populating warehouse inventory...")

        warehouse_inventory_data = [
            # SKU, Available, Reorder Point, Reorder Qty, Location
            ('12620098', 150, 50, 200, 'A-12-3'),   # Weet-Bix Original - Plenty
            ('12620717', 80, 50, 150, 'A-12-4'),    # Weet-Bix Kids - Good
            ('13018680', 45, 40, 100, 'B-05-2'),    # Blueberry - Decent
            ('13020957', 120, 50, 150, 'B-05-3'),   # Banana Nut - Plenty
            ('13021288', 90, 40, 120, 'B-05-4'),    # Crunchy Pecan - Good
            ('13220512', 110, 50, 150, 'C-08-1'),   # Almonds - Good
            ('13220513', 95, 50, 150, 'C-08-2'),    # Honey Roasted - Good
            ('13220514', 0, 50, 150, 'C-08-3'),     # Strawberries - OUT OF STOCK (realistic scenario)
            ('13224255', 60, 40, 100, 'B-06-1'),    # Red Berry - Decent
        ]

        for sku_id, available, reorder_point, reorder_qty, location in warehouse_inventory_data:
            cursor.execute("""
                INSERT INTO warehouse_inventory
                (warehouse_id, sku_id, quantity_available, reorder_point, reorder_quantity, location, last_updated)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, ('SG_WAREHOUSE_01', sku_id, available, reorder_point, reorder_qty, location, datetime.now().isoformat()))

        conn.commit()

        # Print summary
        print("\n✅ Sample inventory data populated successfully!")
        print("\n📊 Inventory Summary:")
        print("\nStore SG001 Backroom:")
        cursor.execute("""
            SELECT p.name, si.quantity_on_hand, si.quantity_reserved,
                   (si.quantity_on_hand - si.quantity_reserved) as available,
                   si.min_stock_level,
                   CASE
                       WHEN si.quantity_on_hand < si.min_stock_level THEN '⚠️  LOW'
                       WHEN si.quantity_on_hand < (si.min_stock_level * 1.5) THEN '⚡ OK'
                       ELSE '✅ GOOD'
                   END as status
            FROM store_inventory si
            JOIN products p ON si.sku_id = p.sku_id
            WHERE si.store_id = 'SG001'
            ORDER BY (si.quantity_on_hand - si.quantity_reserved) ASC
        """)

        print(f"{'Product':<35} {'On Hand':>8} {'Reserved':>8} {'Available':>9} {'Min':>5} {'Status':>8}")
        print("-" * 90)
        for row in cursor.fetchall():
            name, on_hand, reserved, available, min_level, status = row
            print(f"{name[:34]:<35} {on_hand:>8} {reserved:>8} {available:>9} {min_level:>5} {status:>8}")

        print("\nWarehouse SG_WAREHOUSE_01:")
        cursor.execute("""
            SELECT p.name, wi.quantity_available, wi.location,
                   CASE
                       WHEN wi.quantity_available = 0 THEN '❌ OUT'
                       WHEN wi.quantity_available < wi.reorder_point THEN '⚠️  LOW'
                       ELSE '✅ GOOD'
                   END as status
            FROM warehouse_inventory wi
            JOIN products p ON wi.sku_id = p.sku_id
            WHERE wi.warehouse_id = 'SG_WAREHOUSE_01'
            ORDER BY wi.quantity_available ASC
        """)

        print(f"{'Product':<35} {'Available':>9} {'Location':>10} {'Status':>8}")
        print("-" * 70)
        for row in cursor.fetchall():
            name, available, location, status = row
            print(f"{name[:34]:<35} {available:>9} {location:>10} {status:>8}")

        print("\n💡 Test Scenarios:")
        print("  1. Strawberries (13220514): Critical low in store (3 units), OUT OF STOCK in warehouse")
        print("  2. Banana Nut (13020957): Low in store (5 units), but plenty in warehouse (120 units)")
        print("  3. Weet-Bix Kids (12620717): Low in store (8 units), good in warehouse (80 units)")
        print("  4. Others: Various levels for testing different restock scenarios")

    except Exception as e:
        print(f"❌ Error populating inventory: {e}")
        import traceback
        traceback.print_exc()
        conn.rollback()
        sys.exit(1)
    finally:
        conn.close()

if __name__ == '__main__':
    main()
