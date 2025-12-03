#!/usr/bin/env python3
"""
Database Inspector for RetailShelf
Quick script to view database contents
"""
import sqlite3
import sys
from datetime import datetime

DB_PATH = "svc-api/metadata.db"

def print_table_info(cursor, table_name):
    """Print table schema and row count"""
    print(f"\n{'='*80}")
    print(f"TABLE: {table_name}")
    print(f"{'='*80}")

    # Get row count
    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
    count = cursor.fetchone()[0]
    print(f"Total Rows: {count}")

    # Get schema
    cursor.execute(f"PRAGMA table_info({table_name})")
    columns = cursor.fetchall()
    print(f"\nColumns:")
    for col in columns:
        print(f"  - {col[1]} ({col[2]})")

    # Show sample data
    if count > 0:
        cursor.execute(f"SELECT * FROM {table_name} LIMIT 5")
        rows = cursor.fetchall()
        print(f"\nSample Data (first 5 rows):")
        col_names = [col[1] for col in columns]
        print(f"  {col_names}")
        for row in rows:
            print(f"  {row}")

def main():
    try:
        # Connect to database
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()

        print(f"Connected to: {DB_PATH}")

        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        tables = [row[0] for row in cursor.fetchall()]

        print(f"\nAvailable Tables: {', '.join(tables)}")

        # If specific table requested
        if len(sys.argv) > 1:
            table_name = sys.argv[1]
            if table_name in tables:
                print_table_info(cursor, table_name)
            else:
                print(f"Error: Table '{table_name}' not found")
                print(f"Available tables: {', '.join(tables)}")
        else:
            # Show info for all tables
            for table in tables:
                print_table_info(cursor, table)

        conn.close()

    except sqlite3.Error as e:
        print(f"Database error: {e}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    print("RetailShelf Database Inspector")
    print("Usage: python inspect_database.py [table_name]")
    print()
    main()
