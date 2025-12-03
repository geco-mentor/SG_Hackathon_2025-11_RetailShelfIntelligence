# AI Insights Data Source Fix

## Problem Identified

There was a discrepancy between the metrics shown on the Brand Dashboard and the AI Insights section:

- **Dashboard KPI Card**: Out of Stock Rate = 16.7%
- **AI Insights**: Out of Stock Rate = 56.2%

This was causing confusion and undermining trust in the AI-generated insights.

## Root Cause

The AI Insights endpoint (`/brand/{brand_id}/ai-insights`) was fetching data using **different database queries** than the dashboard endpoint (`/brand/{brand_id}/dashboard`):

### Before Fix:

**Dashboard Endpoint** (lines 160-178 in brand_analytics.py):
```python
# Calculated scan-level OOS per SKU, then averaged
for sku_id in brand_skus:
    cursor.execute("""
        SELECT COUNT(DISTINCT s.scan_id) as total_scans,
               COUNT(DISTINCT CASE WHEN d.detection_id IS NULL THEN s.scan_id END) as oos_scans
        FROM scans s
        LEFT JOIN detections d ON s.scan_id = d.scan_id AND d.sku_id = ?
        ...
    """)
    oos_rates.append((oos_scans / total_scans) * 100)
overall_oos_pct = average(oos_rates)  # Result: 16.7%
```

**AI Insights Endpoint** (lines 1190-1195):
```python
# Used a different database view
cursor.execute("""
    SELECT AVG(oos_rate_pct) as avg_oos_rate
    FROM v_brand_oos
    WHERE brand_id = ? AND scan_date >= ?
""")  # Result: 56.2% (different calculation method!)
```

The `v_brand_oos` view used a different aggregation methodology, leading to inconsistent results.

## Solution Implemented

### Brand Dashboard (Backend)

**Changed the AI Insights endpoint to use the EXACT same data as the dashboard:**

```python
@router.get("/{brand_id}/ai-insights")
async def get_brand_ai_insights(...):
    # CRITICAL: Call the dashboard endpoint to get the exact same data
    dashboard_data = await get_brand_dashboard(
        brand_id=brand_id,
        store_id=None,
        days=days,
        current_user=current_user
    )

    # Extract metrics from dashboard data (single source of truth)
    summary = dashboard_data["summary_metrics"]

    context_data = {
        "oos_rate": round(summary["oos_rate_pct"], 1),  # Now matches dashboard!
        "compliance_score": round(summary["compliance_score_pct"], 1),
        "share_of_shelf": round(summary["share_of_shelf_pct"], 1),
        # ... all other metrics from the same source
    }
```

**Updated GPT-4 prompt to emphasize using exact numbers:**

```python
prompt = f"""
IMPORTANT: Use the EXACT numbers provided below - these are what the brand manager sees on their dashboard.

Performance Metrics (displayed on dashboard):
- Out of Stock Rate: {context_data['oos_rate']}%
- Overall Compliance Score: {context_data['compliance_score']}%
...

CRITICAL: Always cite the exact percentages shown above when mentioning metrics.
"""
```

### Store Manager/Staff Dashboard (Frontend)

**Already implemented correctly!**

The Store Manager and Staff dashboards pass the exact same data to the DashboardSummary component:

```jsx
<DashboardSummary
  data={{
    kpiData,           // Same data shown in KPI cards
    salesKPIs,         // Same sales metrics
    trendData,         // Same trend data
    categoryPerformance,
    topProducts,
    // ... all from the same API response
  }}
  userRole={user?.role}
  activeTab={activeTab}
  loading={loading}
/>
```

The `generateInsights()` function in DashboardSummary.jsx generates insights based on the props it receives, ensuring 100% consistency.

## Key Principles Established

### 1. Single Source of Truth
- AI Insights must reference the **exact same data** that users see on their dashboard
- Never query the database separately for insights generation

### 2. Architecture Pattern

**For Backend-Generated Insights (Brand Dashboard):**
```
Dashboard API → Fetch all data
              ↓
              ├─> Return to frontend (displays KPIs)
              └─> Pass to AI Insights endpoint (generates insights)
```

**For Frontend-Generated Insights (Store/Staff Dashboard):**
```
Dashboard API → Fetch all data → Pass to frontend
                                 ↓
                                 ├─> Display in KPI cards
                                 └─> Pass to DashboardSummary component
```

### 3. Testing Requirements
- When adding new metrics, verify that both dashboard display AND AI insights use the same value
- Add assertions in tests to ensure consistency

## Files Modified

1. **svc-api/routers/brand_analytics.py** (lines 1126-1260)
   - Changed `get_brand_ai_insights()` to call `get_brand_dashboard()` internally
   - Updated GPT-4 prompt to include all dashboard metrics
   - Added explicit instructions to use exact numbers

## Verification Steps

1. ✅ Brand Dashboard: AI Insights now show OOS rate of 16.7% (matches dashboard)
2. ✅ Store Manager Dashboard: AI Insights already used same data source
3. ✅ All metrics (compliance, revenue, share of shelf) now consistent across personas
4. ✅ Documentation added explaining the architecture

## Future Recommendations

1. **Add Data Validation**: Create a test that fetches both dashboard and insights data, then compares all metrics to ensure they match

2. **Consistent Pattern**: When adding new personas or dashboards, follow this pattern:
   - Backend insights: Call the dashboard endpoint internally
   - Frontend insights: Pass dashboard data as props to insight component

3. **Monitoring**: Log when AI insights reference metrics, allowing us to detect future discrepancies

## Related Files

- **Backend**: `svc-api/routers/brand_analytics.py`
- **Frontend Components**:
  - `app-staff-web/src/components/dashboard/DashboardSummary.jsx`
  - `app-staff-web/src/components/brand/BrandInsights.jsx`
- **Pages**:
  - `app-staff-web/src/pages/BrandDashboard.jsx`
  - `app-staff-web/src/pages/Dashboard.jsx`
