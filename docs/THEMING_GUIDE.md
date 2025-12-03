# Persona Theming System - Developer Guide

## Overview

The ReSI Staff Web Dashboard implements a role-based visual theming system that automatically applies color schemes based on the authenticated user's role. This system separates visual styling from functional logic, allowing three distinct personas to share identical layouts while displaying different color identities.

---

## Quick Start

### Using Theme in Components

```javascript
import { useTheme } from '../context/ThemeContext';
import { getGradient, getCardShadow } from '../constants/personaThemes';

function MyComponent() {
  const { personaTheme } = useTheme();

  return (
    <div
      style={{
        background: getGradient(personaTheme, 'primary'),
        boxShadow: getCardShadow(personaTheme),
        borderColor: personaTheme.primary
      }}
    >
      Content here
    </div>
  );
}
```

---

## Architecture

### File Structure

```
app-staff-web/src/
├── constants/
│   └── personaThemes.js          # Theme configuration and helper functions
├── context/
│   ├── AuthContext.jsx           # User authentication (provides user.role)
│   └── ThemeContext.jsx          # Theme provider (consumes user.role)
└── App.jsx                       # Provider wiring
```

### Provider Hierarchy

```
<Router>
  <AuthProvider>               ← Provides user.role
    <ThemeProvider>            ← Consumes user.role, provides personaTheme
      <AppContent />           ← All components access personaTheme
    </ThemeProvider>
  </AuthProvider>
</Router>
```

**Important:** ThemeProvider MUST be nested inside AuthProvider because it depends on the authenticated user's role.

---

## Theme Configuration

### Role-to-Theme Mapping

| Backend Role         | Theme Key      | Color Family | Use Case                    |
|---------------------|----------------|--------------|------------------------------|
| `store_staff`       | `storeStaff`   | Red/Rose     | Store-level staff actions    |
| `store_manager`     | `storeManager` | Orange       | Store/multi-store management |
| `regional_manager`  | `storeManager` | Orange       | Regional oversight           |
| `brand_manager`     | `brandManager` | Blue         | Brand analytics              |

### Theme Token Reference

Each theme object contains these properties:

#### Gradient Tokens
```javascript
personaTheme.gradientPrimary.start    // e.g., '#e11d48'
personaTheme.gradientPrimary.end      // e.g., '#f43f5e'
personaTheme.gradientDark.start       // e.g., '#dc2626'
personaTheme.gradientDark.end         // e.g., '#991b1b'
```

**Usage:** Primary buttons, active tabs, highlighted sections
**Helper:** `getGradient(personaTheme, 'primary')` or `getGradient(personaTheme, 'dark')`

#### Solid Color Tokens
```javascript
personaTheme.primary          // Main action color (e.g., #ef4444)
personaTheme.primaryHover     // Hover state (e.g., #dc2626)
personaTheme.primaryLight     // Light variant (e.g., #f87171)
personaTheme.primaryDark      // Dark variant (e.g., #991b1b)
```

**Usage:** Borders, text colors, solid backgrounds

#### Background Tokens
```javascript
personaTheme.primaryBg        // Pale background (e.g., #fee2e2)
personaTheme.primaryBgLight   // Lighter background (e.g., #fecaca)
```

**Usage:** Badge backgrounds, highlight backgrounds

#### Shadow/Glow Tokens (RGBA)
```javascript
personaTheme.shadowPrimary       // rgba(225, 29, 72, 0.4)
personaTheme.shadowPrimaryLight  // rgba(225, 29, 72, 0.2)
personaTheme.shadowDark          // rgba(220, 38, 38, 0.35)
personaTheme.shadowDarkMedium    // rgba(220, 38, 38, 0.25)
```

**Usage:** Box shadows, glows, depth effects
**Helpers:**
- `getCardShadow(personaTheme)` - Standard card shadow
- `getCardHoverShadow(personaTheme)` - Card hover shadow
- `getDashboardContainerShadow(personaTheme)` - Multi-layer container shadow

#### Pattern Tokens (for complex backgrounds)
```javascript
personaTheme.patternLight       // rgba(220, 38, 38, 0.04)
personaTheme.patternMedium      // rgba(220, 38, 38, 0.1)
personaTheme.patternDark        // rgba(153, 27, 27, 0.02)
personaTheme.patternDarkMedium  // rgba(153, 27, 27, 0.08)
```

**Usage:** Radial/linear background patterns in AI Insights container

#### Focus Ring Token
```javascript
personaTheme.focusRing  // rgba(220, 38, 38, 0.1)
```

**Usage:** Input focus states

---

## Implementation Patterns

### Pattern 1: Inline Styles (Recommended for Gradients)

```javascript
// ❌ BEFORE: Hardcoded red gradient
<div style={{
  background: 'linear-gradient(135deg, #e11d48 0%, #f43f5e 100%)'
}}>

// ✅ AFTER: Theme-aware gradient
import { useTheme } from '../context/ThemeContext';
import { getGradient } from '../constants/personaThemes';

const { personaTheme } = useTheme();

<div style={{
  background: getGradient(personaTheme, 'primary')
}}>
```

### Pattern 2: CSS Variables (Recommended for Simple Colors)

```css
/* File: MyComponent.css */

/* ❌ BEFORE: Hardcoded red */
.my-button {
  background: #ef4444;
  border-color: #dc2626;
}

/* ✅ AFTER: CSS variable */
.my-button {
  background: var(--persona-primary);
  border-color: var(--persona-primary-hover);
}
```

**Note:** CSS variables must be injected by ThemeProvider (future enhancement)

### Pattern 3: Dynamic Styles Object

```javascript
// ❌ BEFORE: Hardcoded RGBA shadow
const styles = {
  card: {
    boxShadow: '0 4px 20px rgba(225, 29, 72, 0.4)'
  }
};

// ✅ AFTER: Theme-aware shadow
import { useTheme } from '../context/ThemeContext';
import { getCardShadow } from '../constants/personaThemes';

const { personaTheme } = useTheme();

const styles = {
  card: {
    boxShadow: getCardShadow(personaTheme)
  }
};
```

### Pattern 4: Conditional Class Names (For Hover States)

```javascript
// ❌ BEFORE: Fixed red hover class
<button className="btn-primary">

// ✅ AFTER: Dynamic class based on theme
const { themeKey } = useTheme();

<button className={`btn-primary btn-primary--${themeKey}`}>
```

```css
/* CSS file */
.btn-primary--storeStaff:hover {
  background: linear-gradient(135deg, #e11d48 0%, #f43f5e 100%);
}

.btn-primary--storeManager:hover {
  background: linear-gradient(135deg, #ea580c 0%, #f97316 100%);
}

.btn-primary--brandManager:hover {
  background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%);
}
```

---

## Helper Functions Reference

### `getGradient(theme, type)`

Returns a CSS `linear-gradient` string.

**Parameters:**
- `theme` - PersonaTheme object
- `type` - `'primary'` (default) or `'dark'`

**Returns:** `"linear-gradient(135deg, #start 0%, #end 100%)"`

**Example:**
```javascript
const gradient = getGradient(personaTheme, 'primary');
// "linear-gradient(135deg, #e11d48 0%, #f43f5e 100%)" for red theme
```

### `getCardShadow(theme)`

Returns a standard card box-shadow string.

**Returns:** `"0 4px 20px rgba(...)"`

### `getCardHoverShadow(theme)`

Returns a card hover box-shadow string.

**Returns:** `"0 6px 24px rgba(...)"`

### `getDashboardContainerShadow(theme)`

Returns a multi-layer box-shadow string for dashboard containers.

**Returns:** Multi-line shadow string with 3 layers

---

## Component Refactoring Checklist

When migrating a component to use persona theming:

### 1. Import Required Utilities
```javascript
import { useTheme } from '../context/ThemeContext';
import { getGradient, getCardShadow } from '../constants/personaThemes';
```

### 2. Extract Theme from Hook
```javascript
const { personaTheme, themeKey } = useTheme();
```

### 3. Identify Hardcoded Colors
Search for:
- Hex values: `#e11d48`, `#dc2626`, `#ef4444`, etc.
- RGBA values: `rgba(220, 38, 38, ...)`, `rgba(225, 29, 72, ...)`
- CSS class names with "red" or "danger"

### 4. Replace with Theme Tokens
- **Gradients** → `getGradient(personaTheme, 'primary' | 'dark')`
- **Shadows** → `getCardShadow(personaTheme)` or `personaTheme.shadowPrimary`
- **Solid colors** → `personaTheme.primary`
- **Borders** → `personaTheme.primaryHover`
- **Backgrounds** → `personaTheme.primaryBg`

### 5. Test Across All Three Personas
- Log in as `store_staff` → Verify red theme
- Log in as `store_manager` → Verify orange theme
- Log in as `brand_manager` → Verify blue theme

---

## Adding a New Persona

To add a fourth persona (e.g., "Vendor"):

### Step 1: Add Theme to Configuration

Edit `/constants/personaThemes.js`:

```javascript
const PERSONA_THEMES = {
  // ... existing themes ...

  vendor: {
    gradientPrimary: {
      start: '#059669',  // Emerald-600
      end: '#10b981',    // Emerald-500
    },
    gradientDark: {
      start: '#047857',  // Emerald-700
      end: '#065f46',    // Emerald-800
    },
    primary: '#10b981',
    // ... complete all other tokens ...
  }
};
```

### Step 2: Add Role Mapping

Edit `/context/ThemeContext.jsx`:

```javascript
function getRoleThemeKey(role) {
  const roleThemeMap = {
    // ... existing mappings ...
    'vendor': 'vendor',  // Add new mapping
  };
  return roleThemeMap[role] || 'storeStaff';
}
```

### Step 3: Test
- Create a user with `role: 'vendor'` in backend
- Log in with vendor credentials
- Verify green theme appears

---

## Modifying Existing Theme Colors

To adjust colors for an existing persona:

### Step 1: Edit Theme Configuration

Edit `/constants/personaThemes.js`:

```javascript
storeManager: {
  // Change from orange to purple
  gradientPrimary: {
    start: '#9333ea',  // Purple-600
    end: '#a855f7',    // Purple-500
  },
  primary: '#a855f7',
  // ... update all other tokens consistently ...
}
```

### Step 2: Ensure Contrast and Accessibility

- Verify text remains readable on colored backgrounds
- Check WCAG contrast ratios (minimum 4.5:1 for normal text)
- Test with browser dev tools color picker

### Step 3: Update Documentation

Update this file's "Theme Token Reference" section if you add new token types.

---

## Troubleshooting

### Issue: Theme not updating after login

**Cause:** ThemeProvider not re-rendering when user changes

**Solution:** Check that ThemeProvider uses `useMemo` with `[user]` dependency

```javascript
const personaTheme = useMemo(() => {
  if (!user || !user.role) return PERSONA_THEMES.storeStaff;
  const themeKey = getRoleThemeKey(user.role);
  return PERSONA_THEMES[themeKey];
}, [user]); // ← Ensure user is in dependency array
```

### Issue: Component still shows red instead of persona color

**Cause:** Component uses hardcoded color instead of theme token

**Solution:** Search component file for hex/rgba values and replace with theme references

### Issue: ThemeProvider throws "useAuth must be used within AuthProvider"

**Cause:** Provider order is incorrect

**Solution:** Ensure ThemeProvider is INSIDE AuthProvider:

```javascript
// ✅ CORRECT
<AuthProvider>
  <ThemeProvider>
    <App />
  </ThemeProvider>
</AuthProvider>

// ❌ WRONG
<ThemeProvider>
  <AuthProvider>
    <App />
  </AuthProvider>
</ThemeProvider>
```

### Issue: CSS variables not working

**Cause:** CSS custom properties not injected into :root

**Solution:** Either:
1. Use inline styles with theme tokens (recommended for now)
2. OR implement CSS variable injection in ThemeProvider (future enhancement)

---

## Best Practices

### ✅ DO:
- Use helper functions for gradients and shadows
- Test all three personas before merging changes
- Keep theme token names semantic (e.g., `primary`, not `redColor`)
- Document any new token types you add

### ❌ DON'T:
- Hardcode hex/rgba values directly in components
- Mix theme-aware and hardcoded styles in the same component
- Change layout/spacing when applying themes
- Modify chart data logic when applying themes

---

## Future Enhancements

Potential improvements to the theming system:

1. **CSS Variable Injection**
   - Automatically inject theme tokens as CSS custom properties
   - Enables pure CSS approach without inline styles

2. **Theme Preview Tool**
   - Admin panel to preview all three themes side-by-side
   - Visual diff tool to ensure consistency

3. **Dynamic Theme Customization**
   - Allow users to customize colors within their persona
   - Save preferences to database

4. **Theme Animations**
   - Smooth color transitions when switching personas
   - Avoid jarring instant color changes

5. **Accessibility Checker**
   - Automated contrast ratio validation
   - Warning if theme violates WCAG guidelines

---

## Support

For questions or issues with the theming system:

1. Review this guide's troubleshooting section
2. Check `/PERSONA_THEMING_IMPLEMENTATION.md` for implementation details
3. Examine `/constants/personaThemes.js` for available tokens
4. Test in browser dev tools with different user roles

