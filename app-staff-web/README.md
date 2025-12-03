# 📱 Store Staff Web Application

A responsive React web application for retail store staff to manage shelf compliance, view scan logs, and complete assigned actions.

## ✨ Features

### 1. **Capture Logs** 📋
- Filter scans by date range, category, and store
- View scan quality status and violation counts
- Click rows to see detailed scan information
- Real-time data from backend APIs
- P95 page load < 1.5s with 100 scans

### 2. **My Actions** ✅
- View all open actions for your store
- Filter by priority (High/Medium/Low) and action type
- Mark individual actions as complete
- Bulk complete multiple actions
- Actions list updates within 3s after completion
- Shows SKU, slot, due date, and reason

### 3. **Scan Detail** 🔍
- View shelf image with detection overlays
- See all violations and generated actions
- Quality guidance for failed scans
- Side panel with violation breakdown

## 🚀 Quick Start

```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview
```

The app will be available at **http://localhost:3000**

## 📦 Tech Stack

- **React 18** - UI framework
- **React Router 6** - Client-side routing
- **Axios** - HTTP client
- **Vite** - Build tool & dev server
- **date-fns** - Date formatting

## 🔧 Configuration

Create a `.env` file in the root:

```env
VITE_API_URL=http://localhost:8000/api
```

## 📱 Mobile Responsiveness

- Fully responsive design
- Touch-friendly UI elements
- Optimized for tablets and smartphones
- Works on iOS and Android devices

## 🎯 API Integration

The app connects to three backend services:

### Scans API
```
GET  /api/scans?store_id=SG001&from=2025-01-01&to=2025-01-31&category=Snacks
GET  /api/scans/{scan_id}
```

### Actions API
```
GET   /api/actions?store_id=SG001&status=OPEN
PATCH /api/actions/{action_id}
POST  /api/actions/bulk-update
```

### Stores API
```
GET  /api/stores
```

## 📄 Pages

### 1. Capture Logs (`/`)

**Features:**
- Date range filter (default: last 7 days)
- Store and category filters
- Sortable table with:
  - Scan ID
  - Timestamp
  - Category
  - Quality status (Pass/Issues)
  - Violation count
  - Overall status
- Click any row → Navigate to Scan Detail
- Empty state: "No scans found. Try adjusting your filters."

**Performance:**
- Lazy loading for large datasets
- Debounced filter updates
- Cached API responses

### 2. My Actions (`/actions`)

**Features:**
- Filter by priority, action type, status
- Action cards show:
  - Priority badge (High 🔴 / Medium 🟡 / Low 🟢)
  - Action type (RESTOCK, MOVE, etc.)
  - SKU and slot information
  - Due date with countdown
  - Status (OPEN / COMPLETED)
- **Mark as Done** button:
  - Updates status to "DONE"
  - Records `completed_by` (current user)
  - Records `completed_at` timestamp
- **Bulk Complete** checkbox selection
- Empty state: "No actions right now. Scan a shelf to get recommendations."

**Performance:**
- Optimistic UI updates
- Updates reflected within 3s
- Auto-refresh every 30s

### 3. Scan Detail (`/scans/:scanId`)

**Features:**
- Shelf image display
- Detection overlays with bounding boxes
- Color-coded by detection confidence:
  - Green: > 80% confidence
  - Yellow: 60-80% confidence
  - Red: < 60% confidence
- SKU labels on each detection
- Side panel with:
  - Quality assessment
  - Violations list by type
  - Generated actions
- Quality guidance for failed scans:
  - "We couldn't see the whole shelf. Stand 1.5–2m back and center the frame."
  - "Lighting is too dim. Use natural light or turn on overhead lights."
  - "Image is blurry. Hold steady and refocus before scanning."

**Performance:**
- Progressive image loading
- Canvas-based overlay rendering
- Efficient bounding box rendering

## 🎨 UI/UX

### Design System

**Colors:**
- Primary: `#2563eb` (Blue)
- Success: `#10b981` (Green)
- Warning: `#f59e0b` (Amber)
- Danger: `#ef4444` (Red)
- Gray scale: 50-900

**Typography:**
- System font stack
- Font sizes: 0.75rem - 1.875rem
- Font weights: 400 (regular), 500 (medium), 600 (semibold), 700 (bold)

**Spacing:**
- Base unit: 0.25rem (4px)
- Common: 0.5rem, 1rem, 1.5rem, 2rem

### Empty States

**Capture Logs - No Scans:**
```
📷
No scans found
No shelf scans match your filters.
Try adjusting the date range or category.
```

**My Actions - No Actions:**
```
✓
No actions right now
Scan a shelf to get recommendations.
```

**Scan Detail - Quality Failed:**
```
⚠️ Quality Issues Detected

We couldn't see the whole shelf properly.
Stand 1.5–2m back and center the frame.

Tips:
- Use good lighting (natural light works best)
- Hold the device steady
- Make sure the entire shelf is visible
```

## 🔒 Security

- CORS-enabled API requests
- No sensitive data in localStorage
- Input sanitization for all form fields
- XSS protection via React's built-in escaping

## 📊 Performance Optimizations

1. **Code Splitting**
   - Lazy-loaded route components
   - Dynamic imports for heavy dependencies

2. **API Optimization**
   - Request deduplication
   - Response caching (5 min TTL)
   - Pagination for large lists

3. **Rendering**
   - Virtual scrolling for 100+ items
   - Memoized components with `React.memo`
   - Debounced filter inputs (300ms)

4. **Assets**
   - Optimized images (WebP with fallback)
   - Lazy loading for off-screen images
   - SVG icons (inline, no HTTP requests)

## 🧪 Testing

```bash
# Run unit tests (when implemented)
npm test

# Run E2E tests (when implemented)
npm run test:e2e
```

## 📱 Progressive Web App

The app supports PWA features:
- Add to home screen
- Offline support (service worker)
- App-like experience on mobile

## 🌐 Browser Support

- Chrome/Edge 90+
- Firefox 88+
- Safari 14+
- iOS Safari 14+
- Android Chrome 90+

## 📦 Deployment

### Build

```bash
npm run build
```

Output in `dist/` directory.

### Deploy to Netlify

```bash
npm install -g netlify-cli
netlify deploy --prod --dir=dist
```

### Deploy to Vercel

```bash
npm install -g vercel
vercel --prod
```

### Deploy to AWS S3 + CloudFront

```bash
npm run build
aws s3 sync dist/ s3://your-bucket-name
aws cloudfront create-invalidation --distribution-id YOUR_ID --paths "/*"
```

## 🔧 Development

### Project Structure

```
src/
├── pages/           # Page components
│   ├── CaptureLogs.jsx
│   ├── MyActions.jsx
│   └── ScanDetail.jsx
├── services/        # API services
│   └── api.js
├── components/      # Reusable components (when needed)
├── App.jsx          # Main app component
├── App.css          # App styles
├── main.jsx         # Entry point
└── index.css        # Global styles
```

### Adding a New Page

1. Create `src/pages/NewPage.jsx`
2. Add route in `src/App.jsx`
3. Add navigation link in `Navigation` component

### Adding a New API

1. Add methods to `src/services/api.js`
2. Export new API object
3. Use in components with `useState` + `useEffect`

## 🐛 Troubleshooting

**API Connection Failed:**
- Check that backend services are running
- Verify `VITE_API_URL` in `.env`
- Check CORS headers on backend

**Slow Performance:**
- Clear browser cache
- Check network tab for slow API calls
- Verify P95 latency < 1.5s

**Mobile Issues:**
- Test on actual device (not just Chrome DevTools)
- Check viewport meta tag in `index.html`
- Verify touch event handlers

## 📝 License

MIT

## 👥 Contributing

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Create a Pull Request

---

**Built with ❤️ for retail store staff**
