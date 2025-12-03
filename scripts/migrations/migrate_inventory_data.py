#!/usr/bin/env python3
"""
Migrate Inventory Data from metadata.db to retail_shelf.db
Migrates: store_inventory, warehouse_inventory, inventory_transactions, store_warehouse_map
"""
import sqlite3
from pathlib import Path

SOURCE_DB = "data/metadata.db"
TARGET_DB = "data/retail_shelf.db"

def migrate_table(source_conn, target_conn, table_name):
    """Migrate data from one table to another"""
    print(f"\n📦 Migrating table: {table_name}")

    # Get data from source
    source_cursor = source_conn.cursor()
    source_cursor.execute(f"SELECT * FROM {table_name}")
    rows = source_cursor.fetchall()

    if not rows:
        print(f"   ⚠️  No data to migrate (table is empty)")
        return 0

    # Get column names
    source_cursor.execute(f"PRAGMA table_info({table_name})")
    columns = [col[1] for col in source_cursor.fetchall()]

    # Prepare insert statement
    placeholders = ','.join(['?' for _ in columns])
    column_names = ','.join(columns)
    insert_sql = f"INSERT OR REPLACE INTO {table_name} ({column_names}) VALUES ({placeholders})"

    # Insert into target
    target_cursor = target_conn.cursor()
    target_cursor.executemany(insert_sql, rows)
    target_conn.commit()

    migrated_count = len(rows)
    print(f"   ✅ Migrated {migrated_count} rows")
    return migrated_count

def verify_migration(conn, table_name):
    """Verify data was migrated correctly"""
    cursor = conn.cursor()
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    count = cursor.fetchone()[0]
    return count

def main():
    print("=" * 80)
    print(" INVENTORY DATA MIGRATION".center(80))
    print(" metadata.db → retail_shelf.db".center(80))
    print("=" * 80)

    # Verify source database exists
    if not Path(SOURCE_DB).exists():
        print(f"❌ Source database not found: {SOURCE_DB}")
        return False

    # Verify target database exists
    if not Path(TARGET_DB).exists():
        print(f"❌ Target database not found: {TARGET_DB}")
        return False

    print(f"\n📁 Source: {SOURCE_DB}")
    print(f"📁 Target: {TARGET_DB}")

    # Connect to databases
    source_conn = sqlite3.connect(SOURCE_DB)
    target_conn = sqlite3.connect(TARGET_DB)

    # Tables to migrate (in order to respect potential foreign key constraints)
    tables_to_migrate = [
        'store_warehouse_map',
        'store_inventory',
        'warehouse_inventory',
        'inventory_transactions'
    ]

    print(f"\n{'='*80}")
    print(" MIGRATION PROCESS".center(80))
    print(f"{'='*80}")

    total_migrated = 0
    migration_summary = {}

    for table in tables_to_migrate:
        count = migrate_table(source_conn, target_conn, table)
        total_migrated += count
        migration_summary[table] = count

    # Verify migration
    print(f"\n{'='*80}")
    print(" VERIFICATION".center(80))
    print(f"{'='*80}\n")

    all_verified = True
    for table in tables_to_migrate:
        source_count = verify_migration(source_conn, table)
        target_count = verify_migration(target_conn, table)

        if source_count == target_count:
            print(f"✅ {table}: {target_count} rows (verified)")
        else:
            print(f"❌ {table}: source={source_count}, target={target_count} (MISMATCH!)")
            all_verified = False

    # Close connections
    source_conn.close()
    target_conn.close()

    # Summary
    print(f"\n{'='*80}")
    print(" MIGRATION SUMMARY".center(80))
    print(f"{'='*80}\n")

    print(f"Total records migrated: {total_migrated}")
    print(f"\nBreakdown:")
    for table, count in migration_summary.items():
        print(f"  • {table}: {count} rows")

    if all_verified:
        print(f"\n✅ ALL DATA VERIFIED - Migration successful!")
        return True
    else:
        print(f"\n❌ VERIFICATION FAILED - Check logs above")
        return False

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)
