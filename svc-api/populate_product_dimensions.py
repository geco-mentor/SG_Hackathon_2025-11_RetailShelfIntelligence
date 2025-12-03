#!/usr/bin/env python3
"""
Migration: Populate product dimensions with estimated measurements
Purpose: Provide initial dimension data for shelf space calculations

Dimensions are estimated based on typical cereal box sizes:
- Weet-Bix boxes: ~19.5cm x 26cm x 7cm
- Great Grains boxes: ~20cm x 27cm x 7.5cm
- Honey Bunches of Oats: ~20.5cm x 28cm x 7cm

Note: These should be updated with actual measurements from product images or manufacturer specs
"""
import sqlite3
import sys
from datetime import datetime

DB_PATH = '/data/metadata.db'

# Product dimensions (width x height x depth in cm, weight in grams)
# Source: Estimated from standard cereal box sizes
PRODUCT_DIMENSIONS = {
    '12620098': {  # Weet-Bix Original
        'width_cm': 19.5,
        'height_cm': 26.0,
        'depth_cm': 7.0,
        'weight_g': 575.0,
        'source': 'estimated'
    },
    '12620717': {  # Weet-Bix Kids - Low Sugar
        'width_cm': 19.5,
        'height_cm': 24.0,
        'depth_cm': 7.0,
        'weight_g': 510.0,
        'source': 'estimated'
    },
    '13018680': {  # Great Grains - Blueberry Nut Crunch
        'width_cm': 20.0,
        'height_cm': 27.0,
        'depth_cm': 7.5,
        'weight_g': 453.0,
        'source': 'estimated'
    },
    '13020957': {  # Great Grains - Banana Nut Crunch
        'width_cm': 20.0,
        'height_cm': 27.0,
        'depth_cm': 7.5,
        'weight_g': 453.0,
        'source': 'estimated'
    },
    '13021288': {  # Great Grains - Crunchy Pecan
        'width_cm': 20.0,
        'height_cm': 27.0,
        'depth_cm': 7.5,
        'weight_g': 453.0,
        'source': 'estimated'
    },
    '13220512': {  # Honey Bunches of Oats - Almonds
        'width_cm': 20.5,
        'height_cm': 28.0,
        'depth_cm': 7.0,
        'weight_g': 510.0,
        'source': 'estimated'
    },
    '13220513': {  # Honey Bunches of Oats - Honey Roasted
        'width_cm': 20.5,
        'height_cm': 28.0,
        'depth_cm': 7.0,
        'weight_g': 510.0,
        'source': 'estimated'
    },
    '13220514': {  # Honey Bunches of Oats - Strawberries
        'width_cm': 20.5,
        'height_cm': 28.0,
        'depth_cm': 7.0,
        'weight_g': 510.0,
        'source': 'estimated'
    },
    '13224255': {  # Great Grains - Red Berry Almond Crunch
        'width_cm': 20.0,
        'height_cm': 27.0,
        'depth_cm': 7.5,
        'weight_g': 453.0,
        'source': 'estimated'
    }
}

def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    try:
        print("📦 Populating product dimensions...")

        now = datetime.now().isoformat()
        updated_count = 0

        for sku_id, dims in PRODUCT_DIMENSIONS.items():
            cursor.execute("""
                UPDATE products
                SET width_cm = ?,
                    height_cm = ?,
                    depth_cm = ?,
                    weight_g = ?,
                    dimension_source = ?,
                    dimension_updated_at = ?
                WHERE sku_id = ?
            """, (
                dims['width_cm'],
                dims['height_cm'],
                dims['depth_cm'],
                dims['weight_g'],
                dims['source'],
                now,
                sku_id
            ))

            if cursor.rowcount > 0:
                updated_count += 1
                print(f"  ✅ Updated {sku_id}: {dims['width_cm']}cm x {dims['height_cm']}cm x {dims['depth_cm']}cm")

        conn.commit()
        print(f"\n✅ Updated dimensions for {updated_count} products!")
        print(f"   Source: estimated (should be refined with actual measurements)")

    except Exception as e:
        print(f"❌ Error populating product dimensions: {e}")
        conn.rollback()
        sys.exit(1)
    finally:
        conn.close()

if __name__ == '__main__':
    main()
