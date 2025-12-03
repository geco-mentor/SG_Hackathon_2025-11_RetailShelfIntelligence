#!/usr/bin/env python3
"""
Database Analysis Script - Compare all SQLite databases
Shows tables, schemas, and record counts for each database
"""
import sqlite3
import json
from pathlib import Path

def analyze_database(db_path: str):
    """Analyze a single database and return comprehensive info"""
    if not Path(db_path).exists():
        return {"error": f"Database not found: {db_path}"}

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Get all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cursor.fetchall()]

    db_info = {
        "path": db_path,
        "size_kb": Path(db_path).stat().st_size // 1024,
        "tables": {}
    }

    for table in tables:
        # Get row count
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        count = cursor.fetchone()[0]

        # Get schema
        cursor.execute(f"PRAGMA table_info({table})")
        columns = cursor.fetchall()

        # Get sample data if table has records
        sample_data = []
        if count > 0 and count <= 5:
            cursor.execute(f"SELECT * FROM {table} LIMIT 5")
            sample_data = cursor.fetchall()

        db_info["tables"][table] = {
            "row_count": count,
            "columns": [{"name": col[1], "type": col[2]} for col in columns],
            "has_data": count > 0
        }

    conn.close()
    return db_info

def main():
    databases = {
        "retail_shelf.db": "data/retail_shelf.db",
        "metadata.db": "data/metadata.db",
        "retail.db": "data/retail.db"
    }

    print("=" * 100)
    print(" DATABASE ANALYSIS - RetailShelf Intelligence".center(100))
    print("=" * 100)
    print()

    all_db_info = {}
    for name, path in databases.items():
        print(f"\n{'='*100}")
        print(f" {name}".center(100))
        print(f"{'='*100}")

        info = analyze_database(path)
        all_db_info[name] = info

        if "error" in info:
            print(f"❌ {info['error']}")
            continue

        print(f"📁 Path: {info['path']}")
        print(f"📊 Size: {info['size_kb']} KB")
        print(f"📋 Tables: {len(info['tables'])}")
        print()

        # Group tables by whether they have data
        tables_with_data = {k: v for k, v in info['tables'].items() if v['has_data']}
        empty_tables = {k: v for k, v in info['tables'].items() if not v['has_data']}

        if tables_with_data:
            print(f"✅ TABLES WITH DATA ({len(tables_with_data)}):")
            print(f"{'Table Name':<40} {'Rows':<10} {'Columns':<10}")
            print("-" * 60)
            for table_name, table_info in sorted(tables_with_data.items()):
                print(f"{table_name:<40} {table_info['row_count']:<10} {len(table_info['columns']):<10}")

        if empty_tables:
            print(f"\n⚠️  EMPTY TABLES ({len(empty_tables)}):")
            print(", ".join(sorted(empty_tables.keys())))

    # Compare schemas
    print(f"\n\n{'='*100}")
    print(" SCHEMA COMPARISON".center(100))
    print(f"{'='*100}\n")

    # Find tables in metadata.db but not in retail_shelf.db
    if "metadata.db" in all_db_info and "retail_shelf.db" in all_db_info:
        metadata_tables = set(all_db_info["metadata.db"]["tables"].keys())
        retail_shelf_tables = set(all_db_info["retail_shelf.db"]["tables"].keys())

        only_in_metadata = metadata_tables - retail_shelf_tables
        only_in_retail_shelf = retail_shelf_tables - metadata_tables
        common_tables = metadata_tables & retail_shelf_tables

        if only_in_metadata:
            print(f"📦 TABLES ONLY IN metadata.db (need to migrate):")
            for table in sorted(only_in_metadata):
                count = all_db_info["metadata.db"]["tables"][table]["row_count"]
                print(f"  • {table}: {count} rows")

        if only_in_retail_shelf:
            print(f"\n📦 TABLES ONLY IN retail_shelf.db:")
            for table in sorted(only_in_retail_shelf):
                count = all_db_info["retail_shelf.db"]["tables"][table]["row_count"]
                print(f"  • {table}: {count} rows")

        if common_tables:
            print(f"\n🔄 COMMON TABLES (compare data counts):")
            print(f"{'Table Name':<40} {'metadata.db':<15} {'retail_shelf.db':<15} {'Diff':<10}")
            print("-" * 85)
            for table in sorted(common_tables):
                metadata_count = all_db_info["metadata.db"]["tables"][table]["row_count"]
                retail_count = all_db_info["retail_shelf.db"]["tables"][table]["row_count"]
                diff = metadata_count - retail_count
                diff_str = f"+{diff}" if diff > 0 else str(diff) if diff < 0 else "same"
                print(f"{table:<40} {metadata_count:<15} {retail_count:<15} {diff_str:<10}")

    # Check inventory tables specifically
    print(f"\n\n{'='*100}")
    print(" INVENTORY TABLES ANALYSIS".center(100))
    print(f"{'='*100}\n")

    inventory_tables = ["store_inventory", "warehouse_inventory", "inventory_transactions", "store_warehouse_map"]

    for db_name, db_info in all_db_info.items():
        if "error" in db_info:
            continue

        print(f"\n{db_name}:")
        for inv_table in inventory_tables:
            if inv_table in db_info["tables"]:
                count = db_info["tables"][inv_table]["row_count"]
                status = "✅ HAS DATA" if count > 0 else "⚠️  EMPTY"
                print(f"  {status} {inv_table}: {count} rows")
            else:
                print(f"  ❌ MISSING {inv_table}")

    print(f"\n\n{'='*100}")
    print(" RECOMMENDATION".center(100))
    print(f"{'='*100}\n")

    if "metadata.db" in all_db_info and "retail_shelf.db" in all_db_info:
        metadata_inv_count = sum(
            all_db_info["metadata.db"]["tables"].get(t, {}).get("row_count", 0)
            for t in inventory_tables
        )
        retail_inv_count = sum(
            all_db_info["retail_shelf.db"]["tables"].get(t, {}).get("row_count", 0)
            for t in inventory_tables
        )

        print(f"metadata.db has {metadata_inv_count} total inventory records")
        print(f"retail_shelf.db has {retail_inv_count} total inventory records")

        if metadata_inv_count > 0 and retail_inv_count == 0:
            print(f"\n✅ PROCEED: Need to migrate {metadata_inv_count} inventory records from metadata.db to retail_shelf.db")
        elif metadata_inv_count == 0 and retail_inv_count == 0:
            print(f"\n⚠️  NOTE: No inventory data in either database - will just add schema")
        elif retail_inv_count > 0:
            print(f"\n⚠️  WARNING: retail_shelf.db already has inventory data - review before migrating")

if __name__ == "__main__":
    main()
