#!/usr/bin/env python3
"""
Clear Scan Data Script
Removes all scans, actions, recommendations, detections, and violations from the database.
This is useful for starting fresh with the new timezone-aware implementation.

CAUTION: This will delete all scan-related data!
"""

import sqlite3
import sys
from pathlib import Path

# Database path
DB_PATH = Path(__file__).parent / "metadata.db"


def clear_scan_data():
    """Clear all scan-related data from the database"""

    if not DB_PATH.exists():
        print(f"❌ Database not found at: {DB_PATH}")
        sys.exit(1)

    print(f"📊 Connecting to database: {DB_PATH}")
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    try:
        # Get counts before deletion
        print("\n📋 Current data counts:")

        cursor.execute("SELECT COUNT(*) FROM scans")
        scan_count = cursor.fetchone()[0]
        print(f"   Scans: {scan_count}")

        cursor.execute("SELECT COUNT(*) FROM actions")
        action_count = cursor.fetchone()[0]
        print(f"   Actions: {action_count}")

        cursor.execute("SELECT COUNT(*) FROM recommendations")
        recommendation_count = cursor.fetchone()[0]
        print(f"   Recommendations: {recommendation_count}")

        cursor.execute("SELECT COUNT(*) FROM detections")
        detection_count = cursor.fetchone()[0]
        print(f"   Detections: {detection_count}")

        cursor.execute("SELECT COUNT(*) FROM violations")
        violation_count = cursor.fetchone()[0]
        print(f"   Violations: {violation_count}")

        total_count = scan_count + action_count + recommendation_count + detection_count + violation_count

        if total_count == 0:
            print("\n✅ Database is already empty. Nothing to clear.")
            return

        # Confirm deletion
        print("\n" + "="*60)
        print("⚠️  WARNING: This will DELETE ALL scan-related data!")
        print("="*60)
        print("\nThis action cannot be undone.")
        print("Press Enter to continue, or Ctrl+C to cancel...")

        input()

        # Delete data in order (respecting foreign key constraints)
        print("\n🗑️  Clearing data...")

        # Delete actions first (references scans)
        cursor.execute("DELETE FROM actions")
        print(f"   ✅ Deleted {cursor.rowcount} actions")

        # Delete recommendations (references scans)
        cursor.execute("DELETE FROM recommendations")
        print(f"   ✅ Deleted {cursor.rowcount} recommendations")

        # Delete violations (references scans)
        cursor.execute("DELETE FROM violations")
        print(f"   ✅ Deleted {cursor.rowcount} violations")

        # Delete detections (references scans)
        cursor.execute("DELETE FROM detections")
        print(f"   ✅ Deleted {cursor.rowcount} detections")

        # Delete scans last
        cursor.execute("DELETE FROM scans")
        print(f"   ✅ Deleted {cursor.rowcount} scans")

        # Commit changes
        conn.commit()

        # Verify deletion
        print("\n📋 Verifying deletion...")

        cursor.execute("SELECT COUNT(*) FROM scans")
        remaining_scans = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM actions")
        remaining_actions = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM recommendations")
        remaining_recommendations = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM detections")
        remaining_detections = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM violations")
        remaining_violations = cursor.fetchone()[0]

        print(f"   Scans remaining: {remaining_scans}")
        print(f"   Actions remaining: {remaining_actions}")
        print(f"   Recommendations remaining: {remaining_recommendations}")
        print(f"   Detections remaining: {remaining_detections}")
        print(f"   Violations remaining: {remaining_violations}")

        if remaining_scans + remaining_actions + remaining_recommendations + remaining_detections + remaining_violations == 0:
            print("\n✅ All scan data successfully cleared!")
            print("\nYou can now upload new shelf images which will use the new")
            print("SGT timezone-aware implementation for consistent date filtering.")
        else:
            print("\n⚠️  Warning: Some data may remain in the database")

    except KeyboardInterrupt:
        print("\n\n❌ Operation cancelled by user")
        conn.rollback()
        sys.exit(0)
    except Exception as e:
        conn.rollback()
        print(f"\n❌ Error clearing data: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    print("="*60)
    print("CLEAR SCAN DATA")
    print("="*60)
    clear_scan_data()
    print("="*60)
