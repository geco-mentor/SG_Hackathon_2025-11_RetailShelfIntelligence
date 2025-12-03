#!/usr/bin/env python3
"""
Analyze bbox overlap issues for scan 20251119_033535_SG001
"""
import sqlite3
import json

DB_PATH = '/Users/abinayavelusamy/Documents/AI Hackathon/RetailShelf/svc-api/metadata.db'
SCAN_ID = '20251119_033535_SG001'

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Get detections
cursor.execute("""
    SELECT slot_id, sku_id, label, bbox_x1, bbox_y1, bbox_x2, bbox_y2
    FROM detections
    WHERE scan_id = ?
    ORDER BY bbox_y1, bbox_x1
""", (SCAN_ID,))

detections = cursor.fetchall()

# Get planogram slots
cursor.execute("SELECT slots FROM planograms WHERE shelf_id = 'SHELF_SN_A1'")
slots = json.loads(cursor.fetchone()[0])

conn.close()

print("=" * 80)
print("BBOX OVERLAP ANALYSIS")
print("=" * 80)

print("\n📦 DETECTIONS (sorted by position):")
print(f"{'Assigned Slot':<15} {'Product':<40} {'Y-range':<20} {'Center Y':<10}")
print("-" * 85)

for slot_id, sku, label, x1, y1, x2, y2 in detections:
    center_y = (y1 + y2) / 2
    y_range = f"[{y1:.3f}, {y2:.3f}]"
    print(f"{slot_id:<15} {label[:38]:<40} {y_range:<20} {center_y:.3f}")

print("\n" + "=" * 80)
print("PLANOGRAM SLOTS (ROW1 and ROW2):")
print("=" * 80)

row1_slots = [s for s in slots if s.get('row') == 1]
row2_slots = [s for s in slots if s.get('row') == 2]

print(f"\nROW1 Slots (expected y_range):")
for slot in row1_slots:
    y_range = slot.get('y_range', [])
    print(f"  {slot['slot_id']:<15} y_range: {y_range}")

print(f"\nROW2 Slots (expected y_range):")
for slot in row2_slots:
    y_range = slot.get('y_range', [])
    print(f"  {slot['slot_id']:<15} y_range: {y_range}")

print("\n" + "=" * 80)
print("PROBLEM ANALYSIS:")
print("=" * 80)

print("\n1. BBOX SIZE ISSUE:")
print("   ROW1 products: y=0.214-0.488 (height = 0.274 or 27.4% of image)")
print("   ROW2 products: y=0.47-0.74 (height = 0.27 or 27% of image)")
print("   → Bboxes are very tall, causing overlap between rows")

print("\n2. OVERLAP:")
print("   ROW1 bottom edge: 0.488")
print("   ROW2 top edge: 0.47")
print("   → 1.8% overlap between ROW1 and ROW2 detections!")

print("\n3. PLANOGRAM MISMATCH:")
print("   Planogram ROW2 y_range starts at: 0.6")
print("   Actual ROW2 detections start at: 0.47")
print("   → 13% gap between actual detections and planogram expectations")

print("\n4. CENTER POINT ISSUE:")
for slot_id, sku, label, x1, y1, x2, y2 in detections:
    if 'Great Grains' in label:
        center_y = (y1 + y2) / 2
        assigned_row = "ROW1" if "ROW1" in slot_id else "ROW2"
        expected_row = "ROW1" if center_y < 0.5 else "ROW2"
        status = "✅" if assigned_row == expected_row else "❌"
        print(f"   {status} {label[:30]:<32} center_y={center_y:.3f} → assigned={assigned_row}, expected={expected_row}")

print("\n" + "=" * 80)
print("RECOMMENDED SOLUTIONS:")
print("=" * 80)

print("""
Option 1: FIX VLM BBOX DETECTION (BEST)
----------------------------------------
• The VLM is generating bboxes that are too large and overlapping
• Bboxes should NOT overlap between rows
• Improve VLM prompt or post-processing to generate tighter bboxes
• Expected: ROW1 y ≈ [0.2, 0.5], ROW2 y ≈ [0.5, 0.9]

Option 2: ADJUST PLANOGRAM Y_RANGE (WORKAROUND)
-----------------------------------------------
• Update planogram ROW2 y_range from [0.6, 0.94] to [0.45, 0.94]
• This accommodates the current VLM bbox behavior
• Downside: Overlapping slots in planogram (not ideal)

Option 3: BBOX POST-PROCESSING (MEDIUM)
---------------------------------------
• Add bbox refinement step after VLM detection
• Clip bboxes to avoid row overlap (split at y=0.5)
• Adjust bbox heights to be more reasonable
• Example: If bbox is [0.25, 0.2, 0.15, 0.3], clip to [0.25, 0.2, 0.15, 0.28]

Option 4: CHANGE POSITION MAPPING LOGIC (RISKY)
-----------------------------------------------
• Instead of center point, use bbox top edge for row assignment
• If bbox_top < 0.5 → ROW1, else ROW2
• Downside: May cause issues with edge cases

RECOMMENDATION:
Option 1 (fix VLM) + Option 2 (temporary planogram adjustment)
""")

print("\n" + "=" * 80)
