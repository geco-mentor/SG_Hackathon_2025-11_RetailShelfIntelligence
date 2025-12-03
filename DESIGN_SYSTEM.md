# RetailShelf Design System

> **Version 1.0** | Last Updated: 2025-01-18

This document defines the visual language and component standards for the RetailShelf web application.

---

## Table of Contents
1. [Color Palette](#color-palette)
2. [Typography](#typography)
3. [Spacing System](#spacing-system)
4. [Components](#components)
5. [Layout Patterns](#layout-patterns)
6. [Accessibility](#accessibility)
7. [Usage Guidelines](#usage-guidelines)

---

## Color Palette

All colors are defined as CSS variables in `src/styles/tokens.css`.

### Primary Colors

| Color | Variable | Hex | Usage |
|-------|----------|-----|-------|
| Primary | `--primary` | #2563eb | Primary actions, links, active states |
| Primary Hover | `--primary-hover` | #1e40af | Hover state for primary elements |
| Primary Light | `--primary-light` | #3b82f6 | Charts, lighter variants |

### Semantic Colors

| Color | Variable | Hex | Usage |
|-------|----------|-----|-------|
| Success | `--success` | #10b981 | Success messages, completed actions, positive metrics |
| Warning | `--warning` | #f59e0b | Warnings, pending actions, medium priority |
| Danger | `--danger` | #ef4444 | Errors, high priority, destructive actions |
| Info | `--info` | #3b82f6 | Informational messages |
| Secondary | `--secondary` | #8b5cf6 | Secondary actions, purple accents |

### Gray Scale

| Variable | Hex | Usage |
|----------|-----|-------|
| `--gray-50` | #f9fafb | Page background |
| `--gray-100` | #f3f4f6 | Card backgrounds, hover states |
| `--gray-200` | #e5e7eb | Borders, dividers |
| `--gray-300` | #d1d5db | Input borders, inactive elements |
| `--gray-500` | #6b7280 | Secondary text, placeholders |
| `--gray-700` | #374151 | Primary text |
| `--gray-900` | #111827 | Headings, emphasis text |

### Chart Colors

Defined in `src/constants/chartColors.js`:

**Action Types:**
- RESTOCK: #3b82f6 (Blue)
- MOVE: #8b5cf6 (Purple)
- REMOVE: #6b7280 (Gray)
- ADD_FACINGS: #10b981 (Green)
- REPRINT_LABEL: #f59e0b (Orange)

**Priority/Severity:**
- High: #ef4444 (Red)
- Medium: #f59e0b (Orange)
- Low: #10b981 (Green)

---

## Typography

### Font Family
```css
--font-sans: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Roboto', 'Oxygen', 'Ubuntu', 'Cantarell', 'Fira Sans', 'Droid Sans', 'Helvetica Neue', sans-serif
--font-mono: 'Monaco', 'Courier New', monospace
```

### Font Sizes

| Variable | Size | Usage |
|----------|------|-------|
| `--text-xs` | 12px | Chart labels, tiny text |
| `--text-sm` | 14px | Small text, captions |
| `--text-base` | 16px | Body text (default) |
| `--text-lg` | 18px | Section headings |
| `--text-xl` | 20px | Card titles |
| `--text-2xl` | 24px | Sub-headings |
| `--text-3xl` | 30px | Page titles |
| `--text-4xl` | 32px | Large metrics, KPIs |

### Font Weights

| Variable | Weight | Usage |
|----------|--------|-------|
| `--font-normal` | 400 | Body text |
| `--font-medium` | 500 | Labels, navigation |
| `--font-semibold` | 600 | Section headings, emphasis |
| `--font-bold` | 700 | Page titles, KPI values |

### Typography Examples

```css
/* Page Title */
font-size: var(--text-3xl);
font-weight: var(--font-bold);
color: var(--text-primary);

/* Section Heading */
font-size: var(--text-lg);
font-weight: var(--font-semibold);
color: var(--text-primary);

/* Body Text */
font-size: var(--text-base);
font-weight: var(--font-normal);
color: var(--text-secondary);
```

---

## Spacing System

Based on 4px grid system.

| Variable | Size | Usage |
|----------|------|-------|
| `--spacing-xs` | 4px | Tight spacing, icon gaps |
| `--spacing-sm` | 8px | Small gaps, button icons |
| `--spacing-md` | 12px | Form elements, small padding |
| `--spacing-lg` | 16px | Standard spacing, card padding |
| `--spacing-xl` | 24px | Section spacing, large padding |
| `--spacing-2xl` | 32px | Page sections, major spacing |
| `--spacing-3xl` | 48px | Extra large spacing |

### Usage Guidelines

- **Component Internal Spacing:** Use `--spacing-md` to `--spacing-lg`
- **Between Components:** Use `--spacing-lg` to `--spacing-xl`
- **Page Margins:** Use `--spacing-xl` to `--spacing-2xl`
- **Icon Gaps:** Use `--spacing-sm`

---

## Components

### Buttons

Component: `src/components/shared/Button.jsx`

#### Variants

1. **Primary** - Main actions
   ```jsx
   <Button variant="primary">Submit</Button>
   ```

2. **Secondary** - Secondary actions
   ```jsx
   <Button variant="secondary">Cancel</Button>
   ```

3. **Success** - Success/completion actions
   ```jsx
   <Button variant="success">Mark as Done</Button>
   ```

4. **Danger** - Destructive actions
   ```jsx
   <Button variant="danger">Delete</Button>
   ```

5. **Outline** - Transparent with border
   ```jsx
   <Button variant="outline">View Details</Button>
   ```

6. **Ghost** - Minimal style
   ```jsx
   <Button variant="ghost">Cancel</Button>
   ```

#### Sizes

- `size="sm"` - Small button (32px height)
- `size="md"` - Medium button (40px height) - default
- `size="lg"` - Large button (48px height)

#### Props

| Prop | Type | Default | Description |
|------|------|---------|-------------|
| variant | string | 'primary' | Button style variant |
| size | string | 'md' | Button size |
| disabled | boolean | false | Disabled state |
| loading | boolean | false | Shows loading spinner |
| fullWidth | boolean | false | Full width button |
| leftIcon | ReactNode | - | Icon on the left |
| rightIcon | ReactNode | - | Icon on the right |

#### Examples

```jsx
// Primary action with loading state
<Button variant="primary" loading>
  Saving...
</Button>

// Danger action with icon
<Button variant="danger" leftIcon={<Trash size={18} />}>
  Delete
</Button>

// Full width button
<Button variant="primary" fullWidth>
  Continue
</Button>
```

---

### Badges

Component: `src/components/shared/Badge.jsx`

#### Variants

1. **Priority Badges**
   ```jsx
   <PriorityBadge priority="high" />
   <PriorityBadge priority="medium" />
   <PriorityBadge priority="low" />
   ```

2. **Status Badges**
   ```jsx
   <StatusBadge status="completed" />
   <StatusBadge status="pending" />
   ```

3. **Generic Badges**
   ```jsx
   <Badge variant="success">Active</Badge>
   <Badge variant="warning">Warning</Badge>
   <Badge variant="danger">Error</Badge>
   <Badge variant="neutral">Inactive</Badge>
   ```

#### Sizes

- `size="sm"` - Small badge
- `size="md"` - Medium badge (default)
- `size="lg"` - Large badge

---

### Modal

Component: `src/components/shared/Modal.jsx`

#### Features

- ✅ Keyboard navigation (Escape to close, Tab trap)
- ✅ Focus management (auto-focus first element)
- ✅ Overlay click to close
- ✅ ARIA attributes
- ✅ Scroll lock on body

#### Sizes

- `size="sm"` - 400px max width
- `size="md"` - 600px max width (default)
- `size="lg"` - 800px max width
- `size="xl"` - 1000px max width

#### Example

```jsx
<Modal
  isOpen={isOpen}
  onClose={handleClose}
  title="Action Details"
  size="md"
  footer={
    <>
      <Button variant="ghost" onClick={handleClose}>Cancel</Button>
      <Button variant="primary" onClick={handleSave}>Save</Button>
    </>
  }
>
  <p>Modal content goes here...</p>
</Modal>
```

---

### Cards

Use the `.card` CSS class for standard card containers.

```css
.card {
  background: white;
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-sm);
  padding: var(--spacing-xl);
}
```

**Responsive Padding:**
- Desktop: 24px (`--spacing-xl`)
- Mobile: 16px (`--spacing-lg`)

---

### Tables

Use semantic HTML table elements with `.table` class.

```html
<table class="table">
  <thead>
    <tr>
      <th>Header 1</th>
      <th>Header 2</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Data 1</td>
      <td>Data 2</td>
    </tr>
  </tbody>
</table>
```

---

## Layout Patterns

### Grid Layouts

#### Filter Grids
```css
.filter-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: var(--spacing-lg);
}
```

#### KPI Cards Grid
```css
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
  gap: 20px;
}
```

#### Charts Grid
```css
.charts-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
  gap: 20px;
}
```

### Responsive Breakpoints

| Breakpoint | Value | Usage |
|------------|-------|-------|
| Mobile | < 768px | Single column, reduced spacing |
| Tablet | 768px - 1024px | 2 columns where appropriate |
| Desktop | > 1024px | Full layout, multiple columns |

---

## Accessibility

### WCAG Compliance

The design system follows **WCAG 2.1 Level AA** standards.

### Focus Indicators

All interactive elements have visible focus indicators:

```css
*:focus-visible {
  outline: 2px solid var(--primary);
  outline-offset: 2px;
}
```

### Color Contrast

- **Normal text:** Minimum 4.5:1 contrast ratio
- **Large text (18px+):** Minimum 3:1 contrast ratio
- **Interactive elements:** Minimum 3:1 contrast ratio

### Keyboard Navigation

✅ All interactive elements accessible via keyboard
✅ Tab order follows logical flow
✅ Escape key closes modals
✅ Enter/Space activates buttons and links

### ARIA Labels

All interactive elements without visible text have `aria-label`:

```html
<button aria-label="Close navigation menu">
  <X size={24} />
</button>
```

### Screen Reader Support

- Semantic HTML used throughout
- Proper heading hierarchy
- `alt` text for all images
- `aria-live` regions for dynamic content

---

## Usage Guidelines

### Color Usage

✅ **Do:**
- Use CSS variables for all colors
- Use semantic colors appropriately (green for success, red for danger)
- Ensure sufficient contrast

❌ **Don't:**
- Hardcode hex values
- Use color as the only indicator (add text/icons)
- Use too many colors in one view

### Typography

✅ **Do:**
- Use the type scale consistently
- Maintain clear hierarchy
- Use appropriate line heights (1.5 for body text)

❌ **Don't:**
- Use too many font sizes on one page
- Use font sizes outside the defined scale
- Use all caps for long text (only for labels/badges)

### Spacing

✅ **Do:**
- Use spacing variables
- Be consistent within similar components
- Use more spacing between major sections

❌ **Don't:**
- Use arbitrary pixel values
- Mix spacing systems
- Overcrowd the interface

### Components

✅ **Do:**
- Use shared components whenever possible
- Follow component API and props
- Test with keyboard navigation

❌ **Don't:**
- Create duplicate components
- Override component styles inline
- Ignore accessibility props

---

## File Structure

```
app-staff-web/
├── src/
│   ├── styles/
│   │   └── tokens.css          # Design tokens (colors, spacing, typography)
│   ├── constants/
│   │   └── chartColors.js      # Chart color constants
│   ├── components/
│   │   ├── shared/             # Shared reusable components
│   │   │   ├── Button.jsx
│   │   │   ├── Button.css
│   │   │   ├── Badge.jsx
│   │   │   ├── Badge.css
│   │   │   ├── Modal.jsx
│   │   │   └── Modal.css
│   │   └── dashboard/          # Dashboard-specific components
│   │       ├── KPICard.jsx
│   │       ├── ActionsTrendChart.jsx
│   │       ├── ActionsByTypeChart.jsx
│   │       └── ComplianceScoreChart.jsx
│   └── pages/                  # Page components
│       ├── Dashboard.jsx
│       ├── CaptureLogs.jsx
│       └── StoreConfig.jsx
└── DESIGN_SYSTEM.md            # This file
```

---

## Migration Guide

### Updating Existing Code

1. **Replace Hardcoded Colors**
   ```css
   /* Before */
   color: #2563eb;

   /* After */
   color: var(--primary);
   ```

2. **Replace Inline Styles**
   ```jsx
   /* Before */
   <button style={{ padding: '0.5rem 1rem', backgroundColor: '#2563eb' }}>

   /* After */
   <Button variant="primary">
   ```

3. **Use Spacing Variables**
   ```css
   /* Before */
   padding: 16px;

   /* After */
   padding: var(--spacing-lg);
   ```

4. **Import Shared Components**
   ```jsx
   import Button from '../components/shared/Button';
   import Badge, { PriorityBadge } from '../components/shared/Badge';
   import Modal from '../components/shared/Modal';
   ```

---

## Resources

- **CSS Variables Reference:** `src/styles/tokens.css`
- **Color Constants:** `src/constants/chartColors.js`
- **Component Examples:** `src/components/shared/`
- **Icons:** [Lucide React](https://lucide.dev/)
- **Charts:** [Recharts](https://recharts.org/)

---

## Changelog

### Version 1.0 (2025-01-18)
- Initial design system documentation
- Created design tokens CSS file
- Created Button, Badge, and Modal components
- Established color palette and typography scale
- Defined spacing system and layout patterns
- Added accessibility guidelines

---

**Questions?** Contact the development team or open an issue in the repository.
