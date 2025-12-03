#!/usr/bin/env python3
"""
Export all tables from SQLite database to CSV files
"""
import sqlite3
import csv
import os
from pathlib import Path

# Configuration
DB_PATH = '/Users/abinayavelusamy/Documents/AI Hackathon/RetailShelf/svc-api/metadata.db'
EXPORT_DIR = '/Users/abinayavelusamy/Documents/AI Hackathon/RetailShelf/database_export'

def export_table_to_csv(cursor, table_name, output_dir):
    """Export a single table to CSV"""
    try:
        # Get all data from table
        cursor.execute(f"SELECT * FROM {table_name}")
        rows = cursor.fetchall()

        # Get column names
        column_names = [description[0] for description in cursor.description]

        # Write to CSV
        csv_path = os.path.join(output_dir, f"{table_name}.csv")
        with open(csv_path, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(column_names)  # Write header
            writer.writerows(rows)  # Write data

        print(f"✅ Exported {table_name}: {len(rows)} rows")
        return len(rows)
    except Exception as e:
        print(f"❌ Failed to export {table_name}: {e}")
        return 0

def main():
    # Ensure export directory exists
    Path(EXPORT_DIR).mkdir(parents=True, exist_ok=True)

    # Connect to database
    print(f"📦 Connecting to database: {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Get list of all tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = [row[0] for row in cursor.fetchall()]

    print(f"\n📊 Found {len(tables)} tables to export\n")

    # Export each table
    total_rows = 0
    for table in tables:
        rows = export_table_to_csv(cursor, table, EXPORT_DIR)
        total_rows += rows

    # Get list of all views
    cursor.execute("SELECT name FROM sqlite_master WHERE type='view' ORDER BY name")
    views = [row[0] for row in cursor.fetchall()]

    if views:
        print(f"\n📊 Found {len(views)} views to export\n")
        for view in views:
            rows = export_table_to_csv(cursor, view, EXPORT_DIR)
            total_rows += rows

    # Close connection
    conn.close()

    print(f"\n✅ Export complete!")
    print(f"📁 Location: {EXPORT_DIR}")
    print(f"📄 Total files: {len(tables) + len(views)}")
    print(f"📊 Total rows: {total_rows:,}")

if __name__ == "__main__":
    main()
