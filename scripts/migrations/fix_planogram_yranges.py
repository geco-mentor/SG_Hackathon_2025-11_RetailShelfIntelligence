#!/usr/bin/env python3
"""
Fix planogram y_ranges to match clipped bbox behavior
"""
import sqlite3
import json

DB_PATH = '/Users/abinayavelusamy/Documents/AI Hackathon/RetailShelf/svc-api/metadata.db'

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

# Get current planogram
cursor.execute("SELECT slots FROM planograms WHERE shelf_id = 'SHELF_SN_A1'")
slots = json.loads(cursor.fetchone()[0])

print("Updating planogram y_ranges to match bbox clipping...")
print("\nBefore:")

for slot in slots:
    slot_id = slot.get('slot_id')
    row = slot.get('row')
    old_y_range = slot.get('y_range', [])

    if row == 1:
        # ROW1: Products with center_y < 0.5, clipped to end at y=0.5
        # Typical: y starts at ~0.21-0.26, clipped to end at 0.5
        # Center of clipped bbox: ~0.35-0.38
        slot['y_range'] = [0.2, 0.5]
        print(f"  {slot_id}: {old_y_range} → [0.2, 0.5]")

    elif row == 2:
        # ROW2: Products with center_y >= 0.5, clipped to start at y=0.5
        # Typical: starts at 0.5, ends at ~0.75-0.78
        # Center of clipped bbox: ~0.625
        slot['y_range'] = [0.5, 0.8]
        print(f"  {slot_id}: {old_y_range} → [0.5, 0.8]")

# Update database
slots_json = json.dumps(slots)
cursor.execute("UPDATE planograms SET slots = ? WHERE shelf_id = 'SHELF_SN_A1'", (slots_json,))
conn.commit()
conn.close()

print("\n✅ Planogram y_ranges updated successfully!")
print("\nNew configuration:")
print("  ROW1: y_range = [0.2, 0.5] (no overlap)")
print("  ROW2: y_range = [0.5, 0.8] (no overlap)")
print("\nThis matches the bbox clipping logic:")
print("  - ROW1 bboxes clipped to max y=0.5")
print("  - ROW2 bboxes clipped to min y=0.5")
