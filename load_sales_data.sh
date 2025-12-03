#!/bin/bash

# Load Sales Data Script
# Runs migration and generates synthetic sales data for RetailShelf

set -e  # Exit on error

echo "🛒 RetailShelf Sales Data Loader"
echo "=================================="
echo ""

# Check if we're in the right directory
if [ ! -f "svc-api/main.py" ]; then
    echo "❌ Error: Please run this script from the RetailShelf root directory"
    exit 1
fi

# Step 1: Run Migration
echo "📊 Step 1: Running database migration..."
cd svc-api

if [ ! -f "metadata.db" ]; then
    echo "❌ Error: metadata.db not found. Please run setup scripts first."
    exit 1
fi

# Apply migration
echo "   Applying migration 007_add_sales_tables.sql..."
sqlite3 metadata.db < database/migrations/007_add_sales_tables.sql

if [ $? -eq 0 ]; then
    echo "   ✅ Migration applied successfully"
else
    echo "   ⚠️  Migration may have already been applied (this is OK if tables exist)"
fi

echo ""

# Step 2: Generate Synthetic Data
echo "📈 Step 2: Generating synthetic sales data..."
echo "   This will create 7 days of realistic sales transactions..."
echo ""

python3 generate_sales_data.py

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ Sales data generated successfully!"
else
    echo ""
    echo "❌ Error generating sales data"
    exit 1
fi

echo ""

# Step 3: Verify Data
echo "🔍 Step 3: Verifying data..."
echo ""

# Check sales_transactions count
TRANSACTIONS_COUNT=$(sqlite3 metadata.db "SELECT COUNT(*) FROM sales_transactions;")
echo "   📊 Sales Transactions: $TRANSACTIONS_COUNT"

# Check sales_line_items count
ITEMS_COUNT=$(sqlite3 metadata.db "SELECT COUNT(*) FROM sales_line_items;")
echo "   📦 Line Items: $ITEMS_COUNT"

# Check daily_sales_summary count
SUMMARY_COUNT=$(sqlite3 metadata.db "SELECT COUNT(*) FROM daily_sales_summary;")
echo "   📅 Daily Summaries: $SUMMARY_COUNT"

# Show total revenue
TOTAL_REVENUE=$(sqlite3 metadata.db "SELECT ROUND(SUM(total_amount), 2) FROM sales_transactions;")
echo "   💰 Total Revenue: \$$TOTAL_REVENUE"

echo ""
echo "=================================="
echo "✨ Sales data ready!"
echo ""
echo "Next steps:"
echo "1. Restart the API server if it's running:"
echo "   cd svc-api && python3 main.py"
echo ""
echo "2. Log in to the staff web dashboard as a store manager:"
echo "   Email: manager@retail.com"
echo "   Password: manager123"
echo ""
echo "3. Click on the 'Sales & Revenue' tab to view the data"
echo ""
echo "=================================="

cd ..
