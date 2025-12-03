# Store Manager Red Gradient Background Implementation

## Overview

Implemented a red gradient background behind the KPI cards specifically for the Store Manager persona, matching the design pattern already in use for the Brand Manager dashboard.

## Implementation Details

### Files Modified

**File**: `app-staff-web/src/pages/Dashboard.jsx`

### Changes Made

Added inline gradient backgrounds to all KPI grid sections when the user role is `store_manager`:

#### 1. Overview Tab - Main KPI Grid (Line ~451)

```javascript
<div
  className="kpi-grid"
  style={{
    background: user?.role === 'store_manager'
      ? getGradient(personaTheme, 'dark')
      : undefined
  }}
>
```

#### 2. Overview Tab - Advanced Metrics KPI Grid (Line ~631)

```javascript
<div
  className="kpi-grid"
  style={{
    background: user?.role === 'store_manager'
      ? getGradient(personaTheme, 'dark')
      : undefined
  }}
>
```

#### 3. Sales Tab - Revenue KPI Cards (Line ~901)

```javascript
<div
  className="kpi-grid"
  style={{
    gridColumn: '1 / -1',
    background: user?.role === 'store_manager'
      ? getGradient(personaTheme, 'dark')
      : undefined
  }}
>
```

## Technical Details

### Gradient Function

The gradient is generated using the `getGradient()` helper function from `personaThemes.js`:

```javascript
export function getGradient(theme, type = 'primary') {
  const gradient = type === 'dark' ? theme.gradientDark : theme.gradientPrimary;
  return `linear-gradient(135deg, ${gradient.start} 0%, ${gradient.end} 100%)`;
}
```

### Store Manager Gradient Colors

For the Store Manager persona (red theme):

```javascript
gradientDark: {
  start: '#7f1d1d',  // Dark red
  end: '#991b1b'     // Slightly lighter dark red
}
```

This creates a diagonal gradient from dark red to a slightly lighter dark red at 135 degrees.

### CSS Layer Structure

The KPI grid has a layered background system:

```
Layer Stack (bottom to top):
1. ::after - Diagonal pattern overlay (opacity: 0.35)
2. ::before - Solid background color (rgba(0, 0, 0, 0.15))
3. Inline style - Gradient background (ONLY for store_manager)
```

The inline gradient takes precedence over the `::before` background for store managers, while other roles see the default dark background.

## Role-Specific Behavior

| User Role | KPI Grid Background |
|-----------|-------------------|
| Store Staff | Default dark background (rgba(0, 0, 0, 0.15)) |
| Store Manager | **Red gradient** (gradientDark) |
| Regional Manager | Default dark background (rgba(0, 0, 0, 0.15)) |
| Brand Manager | Blue gradient (on Brand Dashboard) |

## Visual Result

**Store Manager View**:
- KPI cards are displayed on a red gradient background
- Gradient goes from dark red (#7f1d1d) to slightly lighter dark red (#991b1b)
- Creates visual distinction for store manager persona
- Matches the brand color scheme (red for store operations)

**Other Roles**:
- KPI cards remain on the default dark translucent background
- No gradient applied

## Testing

To verify the implementation:

1. **Login as Store Manager**:
   - Email: `manager@retail.com`
   - Password: (your configured password)

2. **Check These Tabs**:
   - **Overview Tab**: Should see red gradient behind main KPI cards and Advanced Metrics
   - **Sales Tab**: Should see red gradient behind Revenue KPI cards
   - **Performance Tab**: Uses charts instead of KPI grid (no change needed)

3. **Login as Store Staff** to confirm gradient does NOT appear

4. **Login as Regional Manager** to confirm gradient does NOT appear

## Why This Approach?

### Advantages:
1. **Role-specific styling** without creating duplicate components
2. **Maintains existing CSS** for other roles
3. **Uses established theme system** (`personaTheme` and `getGradient()`)
4. **Consistent with Brand Dashboard** implementation pattern
5. **No performance impact** - inline styles with conditional rendering

### Architecture:
- Follows the existing theming pattern used in Brand Dashboard
- Uses the same `getGradient()` helper function for consistency
- Conditionally applies based on user role for flexibility
- Preserves default styling for other personas

## Future Enhancements

If needed, could extend to:
- Add gradients for Regional Manager (e.g., purple theme)
- Make gradient configurable per user preference
- Add animation/transition effects when switching roles
- Create theme variants beyond dark/primary

---

**Implemented**: 2025-01-23
**Related Feature**: Persona-specific theming
**Designer Input**: Based on attached design image
