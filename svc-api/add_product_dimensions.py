#!/usr/bin/env python3
"""
Migration: Add product physical dimensions for shelf space calculations
Purpose: Enable auto-calculation of shelf capacity and restock recommendations

Adds columns to products table:
- width_cm: Product width in centimeters
- height_cm: Product height in centimeters
- depth_cm: Product depth in centimeters
- weight_g: Product weight in grams
- dimension_source: Source of dimension data (manual, measured, manufacturer, estimated)
- dimension_updated_at: When dimensions were last updated
"""
import sqlite3
import sys

DB_PATH = '/data/metadata.db'

def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        print("📊 Adding product dimensions columns to database...")

        # Check if columns already exist
        cursor.execute("PRAGMA table_info(products)")
        columns = [row[1] for row in cursor.fetchall()]

        if 'width_cm' in columns:
            print("  ⚠️  Columns already exist, skipping migration")
            return

        # Add dimension columns to products table
        print("  ✅ Adding width_cm, height_cm, depth_cm columns...")
        cursor.executescript("""
            ALTER TABLE products ADD COLUMN width_cm REAL;
            ALTER TABLE products ADD COLUMN height_cm REAL;
            ALTER TABLE products ADD COLUMN depth_cm REAL;
            ALTER TABLE products ADD COLUMN weight_g REAL;
            ALTER TABLE products ADD COLUMN dimension_source TEXT;
            ALTER TABLE products ADD COLUMN dimension_updated_at TEXT;
        """)

        conn.commit()
        print("✅ Product dimensions migration complete!")
        print("   Added columns: width_cm, height_cm, depth_cm, weight_g, dimension_source, dimension_updated_at")

    except Exception as e:
        print(f"❌ Error adding product dimensions: {e}")
        conn.rollback()
        sys.exit(1)
    finally:
        conn.close()

if __name__ == '__main__':
    main()
