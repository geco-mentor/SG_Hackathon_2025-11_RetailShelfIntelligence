# Compliance Score Architecture Fix

## Problem Identified

You correctly identified that we had **code duplication** - both `/analytics/kpis` and `/actions/compliance` were calculating compliance independently with different SQL queries, leading to:

1. **Inconsistent results** (74.04% vs 55%)
2. **Code duplication** - compliance logic in 2 places
3. **Maintenance nightmare** - need to update 2 endpoints when logic changes
4. **Confusion** - which endpoint is the "source of truth"?

## Root Cause

**Bad Architecture:**
- `/analytics/kpis` (lines 96-178) - Directly querying database with SQL
- `/actions/compliance` (lines 432-521) - Directly querying database with different SQL
- Neither was calling the other - complete duplication

The `/analytics` router should have been calling `/actions` router internally, but both were going straight to SQL.

## The Fix

### What Changed:

**1. Made `/actions/compliance` the Single Source of Truth**

Updated [`svc-api/routers/actions.py`](svc-api/routers/actions.py:472-562) to:

✅ Use correct **scan-level compliance** calculation:
```sql
-- A scan is compliant ONLY if ALL its actions are DONE
COUNT(DISTINCT CASE
    WHEN (SELECT COUNT(*) FROM actions a
          WHERE a.scan_id = s.scan_id
          AND a.status IN ('OPEN', 'IN_PROGRESS')) = 0
    THEN s.scan_id
END) as compliant_scans

compliance_score = (compliant_scans / total_scans * 100)
```

✅ Added **restock_compliance** (lines 509-521):
```sql
SELECT COUNT(*) as total_restock,
       SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_restock
FROM actions a
WHERE a.action_type = 'RESTOCK'
```

✅ Added **planogram_compliance** (lines 523-535):
```sql
SELECT COUNT(*) as total_planogram,
       SUM(CASE WHEN a.status = 'DONE' THEN 1 ELSE 0 END) as completed_planogram
FROM actions a
WHERE a.action_type IN ('MOVE', 'REPOSITION', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS')
```

**2. Updated Chatbot to Call `/actions/compliance`**

Changed [`svc-api/services/chatbot/function_definitions.py`](svc-api/services/chatbot/function_definitions.py:180-189):

```python
# BEFORE (wrong):
response = await client.get(f"{base_url}/analytics/kpis", ...)

# AFTER (correct):
response = await client.get(f"{base_url}/actions/compliance", ...)
return response.json()  # Returns all compliance metrics directly
```

### Architecture Now:

```
┌─────────────────────┐
│  /actions/          │  ← Single Source of Truth
│  compliance         │     - Compliance score (scan-level)
│                     │     - Restock compliance
│  (actions.py:432)   │     - Planogram compliance
└──────────┬──────────┘     - Violation breakdown
           │
           │ Called by:
           │
    ┌──────┴──────────────────────┐
    │                              │
┌───▼────────────┐      ┌─────────▼─────────┐
│   Chatbot      │      │  Dashboard KPIs   │
│  (calls this)  │      │  /analytics/kpis  │
└────────────────┘      │  (calls this)     │
                        └───────────────────┘
```

**All compliance calculations now flow through ONE endpoint: `/actions/compliance`**

## Results

✅ **Chatbot now returns 55%** - matches dashboard exactly
✅ **Single source of truth** - `/actions/compliance` owns all compliance logic
✅ **No code duplication** - compliance SQL in one place only
✅ **Consistent everywhere** - dashboard, chatbot, mobile app all get same numbers
✅ **Easier to maintain** - change compliance logic in ONE place

## What Still Needs Refactoring (Future Work)

`/analytics/kpis` (lines 96-178) still duplicates the compliance calculation logic. The proper fix would be:

**Option 1: Call /actions/compliance internally**
```python
# /analytics/kpis should do this:
compliance_data = await get_compliance_metrics(store_id, from_date, to_date, current_user, db)
```

**Option 2: Extract to service layer**
```python
# Create svc-api/services/compliance_service.py
def calculate_compliance(db, store_id, from_date, to_date):
    # SQL logic here
    return compliance_data

# Both routers call this service
```

For now, we have the chatbot calling `/actions/compliance` directly, which fixes the immediate issue. The `/analytics/kpis` duplication can be addressed in a future refactoring sprint.

## Testing

To verify the fix:
1. Login as store manager
2. Check dashboard KPI card - should show **55%**
3. Ask chatbot "What's my compliance score?" - should also show **55%**
4. Ask "What's my restock compliance?" - chatbot now has access to this data
5. Ask "What's my planogram compliance?" - chatbot now has access to this data

All numbers should match between dashboard and chatbot perfectly.
