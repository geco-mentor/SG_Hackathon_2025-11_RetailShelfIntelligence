# RetailShelf Analytics Dashboard - Calculation Logic

## Overview
This document explains how all metrics and charts in the RetailShelf Analytics Dashboard are calculated. The dashboard provides insights into store performance, compliance, and action resolution.

---

## 🎯 Key Performance Indicators (KPIs)

### 1. **Total Actions**
- **Calculation**: `COUNT(*) FROM actions`
- **Logic**: Total number of action items generated from shelf scans
- **Includes**: All actions regardless of status (OPEN, IN_PROGRESS, DONE)
- **Purpose**: Shows overall workload and issue detection volume

### 2. **Pending Actions**
- **Calculation**: `COUNT(*) FROM actions WHERE status IN ('OPEN', 'IN_PROGRESS')`
- **Logic**: Actions that still need attention or are being worked on
- **Purpose**: Indicates current workload requiring staff attention

### 3. **Completed Actions**
- **Calculation**: `COUNT(*) FROM actions WHERE status = 'DONE'`
- **Logic**: Actions that have been resolved
- **Purpose**: Shows productivity and problem resolution rate

### 4. **Compliance Score**
- **Calculation**: `(compliant_scans / total_scans) * 100`
- **Logic**:
  - A scan is "compliant" if it has NO pending actions (all violations resolved)
  - Formula: `compliant_scans = scans with 0 pending actions`
- **Purpose**: Overall store compliance health indicator
- **Scale**: 0-100%
- **Example**:
  - 100 total scans
  - 85 scans have all violations resolved
  - Compliance Score = 85%

---

## 📊 Chart Calculations

### **Actions Trend Chart** (Last 7 Days)
**Endpoint**: `/analytics/trends`

**Data Points**:
- **Date**: Each of the last 7 days
- **Completed**: `COUNT(*) WHERE status = 'DONE' AND DATE(created_at) = date`
- **Pending**: `COUNT(*) WHERE status IN ('OPEN', 'IN_PROGRESS') AND DATE(created_at) = date`
- **Total**: `completed + pending`

**Purpose**: Shows daily action volume and completion trends

---

### **Actions by Type Chart** (Pie/Bar Chart)
**Endpoint**: `/analytics/actions-by-type`

**Calculation**: Groups pending actions by action type
```sql
SELECT
  action_type,
  COUNT(*) as count
FROM actions
WHERE status IN ('OPEN', 'IN_PROGRESS')
GROUP BY action_type
```

**Action Types**:
- **RESTOCK**: Items need to be restocked
- **MOVE**: Products in wrong location
- **REORDER**: Items need to be ordered from supplier
- **REMOVE_EXCESS**: Too many items on shelf
- **ADD_FACINGS**: More product facings needed
- **REPRINT_LABEL**: Price label needs replacement

**Purpose**: Identifies most common types of issues

---

### **Actions by Priority Chart** (Compliance Chart)
**Endpoint**: `/analytics/compliance`

**Calculation**: Groups violations by severity level
```sql
SELECT
  severity,
  COUNT(*) as count,
  (COUNT(*) / total_violations * 100) as percentage
FROM violations
WHERE EXISTS (SELECT 1 FROM actions WHERE actions.scan_id = violations.scan_id
              AND status IN ('OPEN', 'IN_PROGRESS'))
GROUP BY severity
```

**Priority Levels**:
- **High Priority**: Critical issues requiring immediate attention
- **Medium Priority**: Important but not urgent
- **Low Priority**: Minor issues, can be addressed when convenient

**Purpose**: Helps prioritize staff workload

---

### **Category Performance Chart** (Dual Y-Axis Bar Chart)
**Endpoint**: `/analytics/category-performance`

**Metrics per Category**:
1. **Compliance %** (Left Y-Axis, Green bars):
   ```sql
   (SUM(CASE WHEN total_violations = 0 THEN 1 ELSE 0 END) / COUNT(scans)) * 100
   ```
   - Shows what % of scans in that category had no violations

2. **Violations** (Right Y-Axis, Red bars):
   ```sql
   SUM(total_violations)
   ```
   - Total violation count for that category

**Why Two Y-Axes?**
- Compliance is a percentage (0-100%)
- Violations are absolute counts (can be 0-1000+)
- Different scales need separate axes for proper visualization

**Purpose**: Identifies which product categories have the most issues

---

### **Aisle Performance Chart** (Color-Coded Bar Chart)
**Endpoint**: `/analytics/aisle-performance`

**Calculation per Aisle**:
```sql
compliance = (compliant_scans / total_scans) * 100
violations = SUM(total_violations)
pending_actions = COUNT(actions WHERE status IN ('OPEN', 'IN_PROGRESS'))
```

**Color Coding**:
- 🟢 **Green**: Compliance ≥ 80% (Good)
- 🟠 **Orange**: 60% ≤ Compliance < 80% (Needs Attention)
- 🔴 **Red**: Compliance < 60% (Critical)

**Purpose**: Identifies problem aisles requiring focused attention

---

### **Average Resolution Time Chart**
**Endpoint**: `/analytics/average-resolution-time`

**Calculation**:
```sql
avg_resolution_hours = AVG((julianday(completed_at) - julianday(created_at)) * 24)
```

**Logic**:
- Only includes completed actions (`status = 'DONE'`)
- Measures time from action creation to completion
- Converts SQLite Julian day difference to hours (* 24)

**Grouping Options**:
- By store
- By priority
- By action type

**Purpose**: Identifies bottlenecks and measures team efficiency

**Example**:
- Action created: 2025-01-10 10:00 AM
- Action completed: 2025-01-10 2:00 PM
- Resolution time: 4 hours

---

### **Scan Quality Trend Chart** (Last 7 Days)
**Endpoint**: `/analytics/scan-quality-trends`

**Quality Levels**:
- **High Quality**: Clear images, good lighting, proper angle
- **Medium Quality**: Acceptable but not ideal
- **Low Quality**: Poor images, may need retake

**Calculation per Day**:
```sql
high_quality = COUNT(*) WHERE quality_status = 'high'
medium_quality = COUNT(*) WHERE quality_status = 'medium'
low_quality = COUNT(*) WHERE quality_status = 'low'
avg_quality_score = AVG(CASE quality_status
  WHEN 'high' THEN 90
  WHEN 'medium' THEN 60
  WHEN 'low' THEN 30
END)
```

**Purpose**: Monitors scan quality over time to ensure AI detection accuracy

---

### **Violations Breakdown Chart**
**Endpoint**: `/analytics/violation-breakdown`

**Calculation**:
```sql
SELECT
  violation_type,
  COUNT(*) as count,
  (COUNT(*) * 100.0 / SUM(COUNT(*)) OVER ()) as percentage
FROM violations
GROUP BY violation_type
```

**Violation Types**:
- **misaligned**: Products not properly aligned
- **out_of_stock**: Empty shelf space
- **overstocked**: Too many products on shelf
- **wrong_location**: Product in incorrect location
- **damaged**: Damaged packaging visible
- **expired**: Expired products on shelf

**Purpose**: Identifies most common violation types for training and prevention

---

### **Store Performance Chart** (Regional Manager Only)
**Endpoint**: `/analytics/store-performance`

**Calculation per Store**:
```sql
total_scans = COUNT(DISTINCT scan_id)
violations = SUM(total_violations)
compliance = (compliant_scans / total_scans) * 100
```

**Sorting**: Ordered by compliance DESC (best to worst)

**Purpose**: Compare stores in the region to identify best practices and problem locations

---

## 📈 Advanced Metrics (Manager-Only)

### **Action Completion Rate**
**Endpoint**: `/analytics/action-completion-rate`

**Calculation**:
```sql
completion_rate = (completed_actions / total_actions) * 100
where:
  completed_actions = COUNT(*) WHERE status = 'DONE'
  total_actions = COUNT(*)
```

**Purpose**: Measures overall team productivity

---

### **Staff Productivity**
**Endpoint**: `/analytics/staff-productivity`

**Metrics per Staff Member**:
```sql
completed_actions = COUNT(*) WHERE completed_by = user_id
avg_resolution_hours = AVG((completed_at - created_at) in hours)
```

**Purpose**: Individual performance tracking and workload distribution

---

### **Inventory Efficiency**
**Endpoint**: `/analytics/inventory-efficiency`

**Specific to RESTOCK actions**:
```sql
total_restock_actions = COUNT(*) WHERE action_type = 'RESTOCK'
completed_restock_actions = COUNT(*) WHERE action_type = 'RESTOCK' AND status = 'DONE'
restock_completion_rate = (completed / total) * 100
avg_qty_estimate = AVG(qty_estimate) for restock actions
```

**Purpose**: Tracks inventory management effectiveness

---

### **Regional Benchmarks**
**Endpoint**: `/analytics/regional-benchmarks`

**Regional Averages**:
```sql
regional_compliance = AVG(store_compliance_scores)
regional_completion_rate = AVG(store_completion_rates)
regional_resolution_time = AVG(store_resolution_times)
```

**Store vs Regional**:
- Shows how a specific store compares to regional average
- Helps identify underperforming stores
- Useful for setting performance targets

---

## 🔄 Time Comparisons

### **Week-over-Week Change**
**Endpoint**: `/analytics/time-comparison`

**Calculation**:
```sql
current_week = COUNT(*) WHERE date >= now - 7 days
previous_week = COUNT(*) WHERE date >= now - 14 days AND date < now - 7 days
week_over_week_change = ((current_week - previous_week) / previous_week) * 100
```

**Applies to**:
- Actions count
- Compliance score
- Violations count
- Resolution time

**Purpose**: Identifies trends (improving or declining)

---

## 🎨 UI Fixes Applied

### **Category Performance Chart**
**Issues Fixed**:
- ✅ Added dual Y-axis (left for compliance %, right for violation counts)
- ✅ Increased bottom margin for angled labels
- ✅ Color-coded Y-axis labels (green for compliance, red for violations)

### **Aisle Performance Chart**
**Issues Fixed**:
- ✅ Set Y-axis domain to [0, 100] for consistent compliance scale
- ✅ Added minPointSize to ensure bars are always visible
- ✅ Improved bottom margin for better spacing

### **Resolution Time Chart**
**Issues Fixed**:
- ✅ Added minPointSize to ensure bars show even for small values
- ✅ Set domain to [0, 'auto'] for proper scaling
- ✅ Increased bottom margin for rotated labels

### **Scan Quality Trend Chart**
**Issues Fixed**:
- ✅ Added connectNulls prop to handle missing data points
- ✅ Added activeDot for better hover interaction
- ✅ Rotated X-axis labels at -45 degrees with proper spacing
- ✅ Increased bottom margin to 30px

### **Violations Breakdown Chart**
**Issues Fixed**:
- ✅ Set interval={0} to show all X-axis labels
- ✅ Increased bottom margin to 80px for long labels
- ✅ Reduced font size to 11px to fit more text
- ✅ Added minPointSize for visibility

---

## 📊 Data Flow

```
1. Mobile App Scan → Upload Image
                      ↓
2. CV Service → Detect Violations → Generate Actions
                      ↓
3. API Service → Store in Database
                      ↓
4. Staff Dashboard → Query Analytics Endpoints
                      ↓
5. React Charts → Visualize Data
```

---

## 🔒 Role-Based Access

### **Store Staff**
- Can see: Basic KPIs, their assigned store data
- Cannot see: Multi-store comparisons, staff productivity

### **Store Manager**
- Can see: All charts for their store, staff productivity
- Cannot see: Other stores' data

### **Regional Manager**
- Can see: All stores, regional benchmarks, comparative analytics
- Full access to all features

---

## 💡 Best Practices

1. **Regular Monitoring**: Check dashboard at least twice daily
2. **Address High Priority First**: Focus on red items in priority chart
3. **Track Trends**: Look for patterns in 7-day trends
4. **Compare to Benchmarks**: Use regional benchmarks to set targets
5. **Review Quality**: Maintain high scan quality for accurate detection
6. **Staff Training**: Use category/aisle data to focus training efforts

---

## 🐛 Common Data Scenarios

### No Data Showing
- **Cause**: No scans in selected date range
- **Solution**: Adjust date filters or perform new scans

### 0% Compliance
- **Cause**: All scans have pending violations
- **Solution**: Focus on resolving pending actions

### Missing Historical Data
- **Cause**: Actions created outside date range
- **Solution**: Expand date range in filters

### Spikes in Charts
- **Normal**: New store audit, seasonal changes
- **Investigate**: Sudden increase in violations may indicate product placement issues

---

## 📝 Technical Notes

- **Database**: SQLite
- **Chart Library**: Recharts
- **Date Handling**: date-fns library
- **Timezone**: Uses timezone_utils.py for consistent UTC handling
- **Refresh Rate**: Dashboard auto-refreshes every 30 seconds
- **Caching**: No caching - always fresh data

---

## 🚀 Performance Optimization

- **Parallel Queries**: Multiple analytics endpoints called in parallel
- **Indexed Fields**: `scan_id`, `store_id`, `status`, `created_at` are indexed
- **Filtered Queries**: Always includes store_id filter to reduce dataset
- **Materialized Views**: Consider for high-traffic deployments

---

*Last Updated: 2025-01-18*
*Version: 1.0*
