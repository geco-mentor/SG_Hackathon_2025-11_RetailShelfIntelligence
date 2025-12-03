# Media Playground - Test Checklist

## Quick Verification Steps

### 1. Restart Expo with Clean Cache
```bash
cd app-mobile
npx expo start --clear
```

### 2. Visual Checks

Open the app and verify:

- [ ] **Login works** (no timeout errors)
- [ ] **Hamburger menu opens** (tap top-left icon)
- [ ] **"Media Playground" appears** in menu (4th item)
- [ ] **Screen loads** without errors when tapped

### 3. Playground Screen Checks

Once in Media Playground:

- [ ] **Header displays**: "Media Playground"
- [ ] **Blue info banner** shows at top
- [ ] **"Sample Images" section** has 3 cereal shelf images
- [ ] **"Sample Videos" section** has 1 video with play icon
- [ ] **All thumbnails load** correctly (no broken images)
- [ ] **Each card shows**:
  - Sample title
  - Description
  - Expected products count (15, 15, 14, 15)
  - Expected violations count (2, 1, 2, 3)

### 4. Interaction Checks

- [ ] **Tap on an image card**
  - Alert shows with sample details
  - "Go to Camera" and "Cancel" buttons appear
- [ ] **Tap "Go to Camera"**
  - Navigates to Camera screen
- [ ] **Video thumbnail** shows play icon overlay
- [ ] **Tap on video card**
  - Shows video sample info

### 5. Expected Appearance

**Sample Images (3 cards):**
1. "Cereal Aisle - View 1" - Post Honey Bunches, Weet-Bix, Great Grains
2. "Cereal Aisle - View 2" - Different angle
3. "Cereal Aisle - View 3" - Another perspective

**Sample Videos (1 card):**
1. "Cereal Shelf Video" - With play icon overlay

### 6. Instructions Section

At bottom of screen:

- [ ] **"How to Add Sample Media"** section visible
- [ ] Instructions show 4 steps
- [ ] Code snippet is readable

## If Something Doesn't Work

### Assets not showing?
```bash
# 1. Check assets exist
ls -la app-mobile/assets/samples/

# 2. Restart Expo with clear cache
cd app-mobile
npx expo start --clear

# 3. On phone, shake device > "Reload"
```

### Module not found error?
```bash
# Check file names match exactly:
# - cereals1.jpeg (not cereals1.jpg)
# - cereals2.jpeg
# - cereals3.jpeg
# - ceralsvideo.mp4
# - video_thumb_1.jpg
```

### Navigation error?
- Make sure App.tsx has PlaygroundScreen imported
- Check menu items array has 'Playground' screen
- Verify Stack.Navigator has Playground route

## Success Criteria

✅ All 5 verification sections checked
✅ No console errors
✅ Images load smoothly
✅ Tapping cards shows alerts
✅ Navigation works

## Notes for Demo

During the actual demo presentation:

1. **Show Media Playground first** to demonstrate sample media
2. **Explain** these are examples of what can be tested
3. **Navigate to Camera** to show actual photo/video upload
4. **Take a real photo** of a shelf (or use existing one)
5. **Show results** in Upload History and My Actions

The Playground serves as a **visual catalog** while the Camera screen handles **actual uploads**.
