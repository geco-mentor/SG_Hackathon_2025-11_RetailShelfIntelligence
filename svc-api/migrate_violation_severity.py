#!/usr/bin/env python3
"""
Migration Script: Update Violation Severity
Updates existing violations in the database with correct severity values based on violation type.

Severity Mapping:
- High: missing, out_of_stock
- Medium: misplaced, unexpected, unexpected_product, facings_short
- Low: (none by default, but preserved if exists)
"""

import sqlite3
import sys
from pathlib import Path

# Database path
DB_PATH = Path(__file__).parent / "metadata.db"


def migrate_violation_severity():
    """Update violation severity based on violation type"""

    if not DB_PATH.exists():
        print(f"❌ Database not found at: {DB_PATH}")
        sys.exit(1)

    print(f"📊 Connecting to database: {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    try:
        # Get current severity distribution
        print("\n📈 Current severity distribution:")
        cursor.execute("SELECT severity, COUNT(*) as count FROM violations GROUP BY severity ORDER BY count DESC")
        current_dist = cursor.fetchall()
        for severity, count in current_dist:
            print(f"   {severity}: {count}")

        # Get current violation type distribution
        print("\n📋 Violation type distribution:")
        cursor.execute("SELECT violation_type, COUNT(*) as count FROM violations GROUP BY violation_type ORDER BY count DESC")
        type_dist = cursor.fetchall()
        for vtype, count in type_dist:
            print(f"   {vtype}: {count}")

        print("\n🔄 Starting migration...")

        # Update high severity violations (missing, out_of_stock)
        cursor.execute("""
            UPDATE violations
            SET severity = 'high'
            WHERE LOWER(violation_type) IN ('missing', 'out_of_stock')
        """)
        high_updated = cursor.rowcount
        print(f"   ✅ Updated {high_updated} violations to 'high' severity (missing, out_of_stock)")

        # Update medium severity violations (misplaced, unexpected, unexpected_product, facings_short)
        cursor.execute("""
            UPDATE violations
            SET severity = 'medium'
            WHERE LOWER(violation_type) IN ('misplaced', 'unexpected', 'unexpected_product', 'facings_short')
        """)
        medium_updated = cursor.rowcount
        print(f"   ✅ Updated {medium_updated} violations to 'medium' severity (misplaced, unexpected, facings_short)")

        # Set any unknown types to medium as default
        cursor.execute("""
            UPDATE violations
            SET severity = 'medium'
            WHERE severity IS NULL
               OR severity = ''
               OR LOWER(violation_type) NOT IN ('missing', 'out_of_stock', 'misplaced', 'unexpected', 'unexpected_product', 'facings_short')
        """)
        default_updated = cursor.rowcount
        if default_updated > 0:
            print(f"   ✅ Updated {default_updated} unknown/null violations to 'medium' severity (default)")

        # Commit changes
        conn.commit()

        # Get new severity distribution
        print("\n📊 New severity distribution:")
        cursor.execute("SELECT severity, COUNT(*) as count FROM violations GROUP BY severity ORDER BY count DESC")
        new_dist = cursor.fetchall()
        for severity, count in new_dist:
            print(f"   {severity}: {count}")

        # Show mapping summary
        print("\n📋 Applied Severity Mapping:")
        print("   High Severity:")
        print("     - missing")
        print("     - out_of_stock")
        print("   Medium Severity:")
        print("     - misplaced")
        print("     - unexpected")
        print("     - unexpected_product")
        print("     - facings_short")

        total_updated = high_updated + medium_updated + default_updated
        print(f"\n✅ Migration completed successfully!")
        print(f"   Total violations updated: {total_updated}")

    except Exception as e:
        conn.rollback()
        print(f"\n❌ Migration failed: {str(e)}")
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    print("=" * 60)
    print("VIOLATION SEVERITY MIGRATION")
    print("=" * 60)
    migrate_violation_severity()
    print("=" * 60)
