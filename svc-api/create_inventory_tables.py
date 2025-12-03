#!/usr/bin/env python3
"""
Migration: Create inventory management tables
Purpose: Track store and warehouse inventory levels for restock feasibility

Tables created:
- store_inventory: Current stock levels at each store
- warehouse_inventory: Available stock at warehouses
- store_warehouse_map: Which warehouses serve which stores
- inventory_transactions: Historical inventory movements
"""
import sqlite3
import sys
from datetime import datetime

DB_PATH = '/data/metadata.db'

def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        print("📦 Creating inventory management tables...")

        # Check if tables already exist
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='store_inventory'")
        if cursor.fetchone():
            print("  ⚠️  Inventory tables already exist, skipping migration")
            return

        # Create store_inventory table
        print("  ✅ Creating store_inventory table...")
        cursor.execute("""
            CREATE TABLE store_inventory (
                store_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                quantity_on_hand INTEGER NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
                quantity_reserved INTEGER NOT NULL DEFAULT 0 CHECK (quantity_reserved >= 0),
                min_stock_level INTEGER DEFAULT 10,
                max_stock_level INTEGER DEFAULT 100,
                last_counted_at TEXT,
                last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (store_id, sku_id)
            )
        """)

        # Create warehouse_inventory table
        print("  ✅ Creating warehouse_inventory table...")
        cursor.execute("""
            CREATE TABLE warehouse_inventory (
                warehouse_id TEXT NOT NULL,
                sku_id TEXT NOT NULL,
                quantity_available INTEGER NOT NULL DEFAULT 0 CHECK (quantity_available >= 0),
                reorder_point INTEGER DEFAULT 50,
                reorder_quantity INTEGER DEFAULT 100,
                location TEXT,
                last_updated TEXT DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (warehouse_id, sku_id)
            )
        """)

        # Create store_warehouse_map table
        print("  ✅ Creating store_warehouse_map table...")
        cursor.execute("""
            CREATE TABLE store_warehouse_map (
                store_id TEXT NOT NULL,
                warehouse_id TEXT NOT NULL,
                priority INTEGER DEFAULT 1,
                distance_km REAL,
                avg_delivery_hours INTEGER,
                is_active INTEGER DEFAULT 1,
                PRIMARY KEY (store_id, warehouse_id)
            )
        """)

        # Create inventory_transactions table (for audit trail)
        print("  ✅ Creating inventory_transactions table...")
        cursor.execute("""
            CREATE TABLE inventory_transactions (
                transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_type TEXT NOT NULL CHECK (transaction_type IN ('restock', 'sale', 'adjustment', 'transfer', 'count')),
                store_id TEXT,
                warehouse_id TEXT,
                sku_id TEXT NOT NULL,
                quantity_change INTEGER NOT NULL,
                quantity_before INTEGER NOT NULL,
                quantity_after INTEGER NOT NULL,
                reference_id TEXT,
                notes TEXT,
                created_by TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Create indexes for performance
        print("  ✅ Creating indexes...")
        cursor.executescript("""
            CREATE INDEX idx_store_inv_sku ON store_inventory(sku_id);
            CREATE INDEX idx_store_inv_store ON store_inventory(store_id);

            CREATE INDEX idx_warehouse_inv_sku ON warehouse_inventory(sku_id);
            CREATE INDEX idx_warehouse_inv_warehouse ON warehouse_inventory(warehouse_id);

            CREATE INDEX idx_swmap_store ON store_warehouse_map(store_id);
            CREATE INDEX idx_swmap_warehouse ON store_warehouse_map(warehouse_id);

            CREATE INDEX idx_inv_trans_store_sku ON inventory_transactions(store_id, sku_id);
            CREATE INDEX idx_inv_trans_created ON inventory_transactions(created_at);
        """)

        conn.commit()
        print("✅ Inventory management tables created successfully!")
        print("   Tables: store_inventory, warehouse_inventory, store_warehouse_map, inventory_transactions")

    except Exception as e:
        print(f"❌ Error creating inventory tables: {e}")
        conn.rollback()
        sys.exit(1)
    finally:
        conn.close()

if __name__ == '__main__':
    main()
