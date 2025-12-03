# Sales & Revenue Tab Troubleshooting Guide

## Current Status

✅ **Database**: 5,879 transactions, $107,799.64 total revenue
✅ **API Server**: Running on port 8000
✅ **Sales Endpoints**: Registered and working
✅ **Data Range**: 2025-11-13 to 2025-11-19 (7 days)
✅ **Store SG001**: 2,049 transactions, $37,401.85 revenue

## Quick Diagnostic Steps

### Step 1: Check Browser Console

1. Open browser **Developer Tools** (`F12` or `Cmd+Option+I`)
2. Go to **Console** tab
3. **Refresh the page** while logged in as `manager@retail.com`
4. Look for these messages:
   - `🛒 Fetching sales data with params:` - Shows what parameters are being sent
   - `✅ Sales KPIs received:` - Shows the response data
   - `❌ Error fetching sales data:` - Shows any errors

### Step 2: Check Network Tab

1. In Developer Tools, go to **Network** tab
2. **Refresh the page**
3. Filter for "sales" in the request list
4. Look for these requests:
   - `GET /sales/kpis?...`
   - `GET /sales/revenue-trends?...`
   - `GET /sales/product-performance?...`
5. Click on each request and check:
   - **Status**: Should be `200 OK`
   - **Response** tab: Should show JSON data with numbers
   - **Headers** tab: Check `Authorization: Bearer ...` is present

### Step 3: Test API Directly

Run this in terminal:

```bash
cd /Users/abinayavelusamy/Documents/AI\ Hackathon/RetailShelf/svc-api
python3 test_sales_debug.py
```

Should show:
- ✅ 5,879 transactions
- ✅ $37,401.85 for SG001
- ✅ 7 days of data

### Step 4: Check Date Range

The data is for dates: **2025-11-13 to 2025-11-19**

Make sure:
1. Your system date is set to **November 2025** (or later)
2. The Dashboard date picker shows this range
3. The console log shows `start_date` and `end_date` covering this range

## Common Issues & Fixes

### Issue 1: "All tabs showing 0"

**Cause**: Date range mismatch - Dashboard is querying dates that don't have data

**Fix**:
```bash
# Check your system date
date

# The data is from Nov 13-19, 2025
# If your system date is before Nov 13, 2025, the "last 7 days" won't include the data
```

**Solution**: Adjust the date filter in the Dashboard to cover 2025-11-13 to 2025-11-19

### Issue 2: "Tab is empty / no charts"

**Cause**: Frontend JavaScript error or API not responding

**Fix**:
1. Check browser console for errors (red text)
2. Hard refresh: `Cmd+Shift+R` (Mac) or `Ctrl+Shift+R` (Windows)
3. Clear browser cache
4. Restart dev server:
   ```bash
   # In the terminal running npm
   Ctrl+C
   npm run dev
   ```

### Issue 3: "Authorization errors in console"

**Cause**: Token expired or invalid

**Fix**:
1. Log out
2. Log back in as `manager@retail.com` / `manager123`
3. Go to Sales & Revenue tab

### Issue 4: "Network request fails"

**Cause**: API server not running or wrong port

**Fix**:
```bash
# Check if API is running
lsof -i :8000

# If not, start it:
cd /Users/abinayavelusamy/Documents/AI\ Hackathon/RetailShelf/svc-api
source venv/bin/activate
python3 main.py
```

## Manual API Test

Test the API endpoint manually with curl:

```bash
# 1. Login to get token
TOKEN=$(curl -s -X POST "http://localhost:8000/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"manager@retail.com","password":"manager123"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 2. Test KPIs endpoint
curl -X GET "http://localhost:8000/sales/kpis?store_ids=SG001&start_date=2025-11-13&end_date=2025-11-19" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

# Should output:
# {
#   "total_revenue": 37401.85,
#   "total_transactions": 2049,
#   "avg_transaction_value": 18.25,
#   ...
# }
```

## What Should Appear

When working correctly, the **Sales & Revenue** tab should show:

### KPI Cards (Top Row):
- **Total Revenue**: ~$37,401.85
- **Transactions**: 2,049
- **Avg Transaction**: ~$18.25
- **Units Sold**: 4,714

### Revenue Trend Chart:
- 7-day line chart
- Blue line: Revenue per day ($4,000-$7,000 range)
- Green line: Transactions per day (250-360 range)

### Top Products Chart:
- Horizontal bars
- Shows products like:
  - Weet-Bix Original
  - Honey Bunches of Oats variants
  - Great Grains variants

## Debug Checklist

- [ ] API server running on port 8000
- [ ] Logged in as `manager@retail.com`
- [ ] Browser console shows "Fetching sales data" log
- [ ] Network tab shows 200 OK responses
- [ ] test_sales_debug.py shows data exists
- [ ] Date range covers 2025-11-13 to 2025-11-19
- [ ] Hard refreshed browser (Cmd+Shift+R)
- [ ] Checked for JavaScript errors in console

## Need More Help?

1. **Take a screenshot** of:
   - The empty Sales & Revenue tab
   - Browser Console tab (showing any errors)
   - Browser Network tab (showing API requests)

2. **Check** what `console.log` shows for:
   - `salesParams` - What parameters are being sent
   - `kpisData` - What response is received
   - Any error messages

3. **Verify** the system date:
   ```bash
   date
   ```
   Should be November 2025 or later for the data to appear in "last 7 days"
