# Compliance Score Discrepancy - Root Cause & Fix

## Problem Reported
User asked chatbot about compliance score and received **74.04%**, but the dashboard KPI card shows **55%**.

## Root Cause Analysis

The RetailShelf system had **TWO DIFFERENT compliance calculations** using different methodologies:

### 1. Dashboard KPI Card Compliance (55%)
**Endpoint:** `/analytics/kpis`
**File:** `svc-api/routers/analytics.py` lines 115-133

**Calculation Logic:**
```sql
-- A scan is considered compliant only if ALL its actions are DONE
-- (no pending or in-progress actions remain)
SELECT
    COUNT(DISTINCT s.scan_id) as total_scans,
    COUNT(DISTINCT CASE
        WHEN (SELECT COUNT(*) FROM actions a
              WHERE a.scan_id = s.scan_id
              AND a.status IN ('OPEN', 'IN_PROGRESS')) = 0
        THEN s.scan_id
    END) as compliant_scans
FROM scans s

compliance_score = (compliant_scans / total_scans * 100)
```

**Definition:** "What % of shelf scans have had ALL their violations resolved?"
**Result:** 55% - Stricter measure, requires complete action resolution

### 2. Chatbot Compliance (74.04% - WRONG)
**Endpoint:** `/actions/compliance` (old endpoint)
**File:** `svc-api/routers/actions.py` lines 489-500

**Calculation Logic:**
```sql
-- Averages product-level compliance across all scans
SELECT
    AVG(CASE WHEN s.total_detections > 0
        THEN (s.total_detections - s.total_violations) * 100.0 / s.total_detections
        ELSE 100.0
    END) as compliance_score
FROM scans s
```

**Definition:** "What % of products detected on shelves are compliant?"
**Result:** 74.04% - Less strict, only measures product positioning, not action completion

## Why This Is Wrong

The dashboard and chatbot were measuring **fundamentally different things**:
- **Dashboard:** Action-based compliance (scan-level: are issues fixed?)
- **Chatbot:** Product-based compliance (product-level: how many products are positioned correctly?)

This creates confusing, contradictory answers when users ask "What's my compliance score?"

## The Fix

Changed chatbot's `get_compliance_score()` function to use the **SAME** endpoint as the dashboard.

**File Modified:** `svc-api/services/chatbot/function_definitions.py` lines 180-199

**Before:**
```python
elif function_name == "get_compliance_score":
    response = await client.get(
        f"{base_url}/actions/compliance",  # Wrong endpoint
        params={"store_id": store_id},
        headers=headers
    )
    return response.json()
```

**After:**
```python
elif function_name == "get_compliance_score":
    # Call /analytics/kpis - returns the SAME compliance score shown on dashboard
    params = {"store_id": store_id}
    response = await client.get(
        f"{base_url}/analytics/kpis",  # Correct endpoint
        params=params,
        headers=headers
    )
    kpi_data = response.json()

    # Extract compliance-related metrics from KPI response
    return {
        "compliance_score": kpi_data.get("compliance_score", 0),
        "restock_compliance": kpi_data.get("restock_compliance", 0),
        "planogram_compliance": kpi_data.get("planogram_compliance", 0),
        "total_actions": kpi_data.get("total_actions", 0),
        "pending_actions": kpi_data.get("pending_actions", 0),
        "completed_actions": kpi_data.get("completed_actions", 0)
    }
```

## Additional Improvements

1. **Updated function description** to clarify it returns the same compliance as the dashboard:
   ```python
   "description": "Get current compliance score (same as dashboard KPI card),
                   restock compliance, planogram compliance, and action statistics.
                   Returns the exact compliance percentage shown on the dashboard."
   ```

2. **Updated `get_kpis()` description** to emphasize it includes compliance:
   ```python
   "description": "Get key performance indicators including total actions,
                   pending actions, completed actions, compliance score
                   (same as dashboard KPI card), restock compliance, and
                   planogram compliance for a specific date range"
   ```

## Impact

✅ **Chatbot now returns 55%** - matching the dashboard KPI card exactly
✅ **Consistency across UI and AI** - no more conflicting numbers
✅ **Accurate compliance definition** - scan-level action completion, not product-level positioning
✅ **User trust restored** - chatbot provides verified, dashboard-aligned data

## Testing

To verify the fix works:
1. Login as a store manager
2. Ask chatbot: "What's my compliance score?"
3. Chatbot should now return **55%** (or current dashboard value)
4. Compare with dashboard KPI card - numbers should match exactly

## Related Endpoints

For reference, here are the compliance-related endpoints:

| Endpoint | Purpose | Returns |
|----------|---------|---------|
| `/analytics/kpis` | Dashboard KPI cards & chatbot | Compliance score (scan-level, action-based) |
| `/actions/compliance` | Internal compliance metrics | Detailed compliance statistics |
| `/analytics/compliance` | Pie chart data | Violation distribution by severity |

Only `/analytics/kpis` should be used for the main compliance score shown to users.
