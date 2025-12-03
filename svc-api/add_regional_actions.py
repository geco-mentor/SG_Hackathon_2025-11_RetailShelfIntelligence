"""
Add actions for SG002 and MY001 stores with higher completion rates
to create meaningful regional benchmarks
"""
import sqlite3
import random
from datetime import datetime, timedelta
import uuid

DB_PATH = 'metadata.db'

# Action templates
ACTION_TYPES = ['RESTOCK', 'MOVE', 'REMOVE_OR_RELOCATE', 'ADD_FACINGS']
PRIORITIES = ['HIGH', 'MEDIUM', 'LOW']
AISLES = ['A1', 'A2', 'B1', 'B2', 'C1', 'C2']
SKUS = ['SKU001', 'SKU002', 'SKU003', 'SKU005', 'SKU008', 'SKU013', 'SKU021']

# Staff names by store
STAFF_NAMES = {
    'SG002': ['Mary Lim', 'James Koh', 'Linda Chen', 'Peter Tan'],
    'MY001': ['Ahmad Hassan', 'Siti Nurhaliza', 'Raj Kumar', 'Wei Ling']
}

def generate_actions_for_store(store_id: str, num_actions: int, completion_rate: float):
    """
    Generate actions for a store with specified completion rate
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Get existing scans for this store
    cursor.execute("""
        SELECT scan_id, aisle, timestamp
        FROM scans
        WHERE store_id = ?
        ORDER BY timestamp DESC
    """, (store_id,))

    scans = cursor.fetchall()

    if not scans:
        print(f"❌ No scans found for {store_id}, creating generic actions...")
        # Create generic actions without scan_id
        now = datetime.now()
        for i in range(num_actions):
            days_ago = random.randint(0, 6)
            created_at = now - timedelta(days=days_ago, hours=random.randint(0, 23))

            action_id = f"ACT{uuid.uuid4().hex[:8].upper()}"
            action_type = random.choice(ACTION_TYPES)
            priority = random.choice(PRIORITIES)
            aisle = random.choice(AISLES)
            sku = random.choice(SKUS)

            # Determine if this action should be completed
            is_completed = random.random() < completion_rate

            if is_completed:
                status = 'DONE'
                hours_to_complete = random.randint(1, 8)
                completed_at = (created_at + timedelta(hours=hours_to_complete)).isoformat()
                completed_by = random.choice(STAFF_NAMES[store_id])
            else:
                status = 'PENDING' if random.random() < 0.7 else 'IN_PROGRESS'
                completed_at = None
                completed_by = None

            description = f"{action_type.replace('_', ' ').title()} {sku} in {aisle}"
            due_by = (created_at + timedelta(hours=24)).isoformat()

            cursor.execute("""
                INSERT INTO actions (
                    action_id, scan_id, store_id, aisle, action_type,
                    priority, description, status, details, created_at,
                    due_by, completed_at, completed_by
                ) VALUES (?, NULL, ?, ?, ?, ?, ?, ?, '{}', ?, ?, ?, ?)
            """, (
                action_id, store_id, aisle, action_type, priority,
                description, status, created_at.isoformat(), due_by,
                completed_at, completed_by
            ))
    else:
        # Create actions based on existing scans
        for i in range(num_actions):
            scan_id, aisle, timestamp_str = random.choice(scans)
            created_at = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00')).replace(tzinfo=None)

            action_id = f"ACT{uuid.uuid4().hex[:8].upper()}"
            action_type = random.choice(ACTION_TYPES)
            priority = random.choice(PRIORITIES)
            sku = random.choice(SKUS)

            # Determine if this action should be completed
            is_completed = random.random() < completion_rate

            if is_completed:
                status = 'DONE'
                hours_to_complete = random.randint(1, 8)
                completed_at = (created_at + timedelta(hours=hours_to_complete)).isoformat()
                completed_by = random.choice(STAFF_NAMES[store_id])
            else:
                status = 'PENDING' if random.random() < 0.7 else 'IN_PROGRESS'
                completed_at = None
                completed_by = None

            description = f"{action_type.replace('_', ' ').title()} {sku} in {aisle}"
            due_by = (created_at + timedelta(hours=24)).isoformat()

            cursor.execute("""
                INSERT INTO actions (
                    action_id, scan_id, store_id, aisle, action_type,
                    priority, description, status, details, created_at,
                    due_by, completed_at, completed_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '{}', ?, ?, ?, ?)
            """, (
                action_id, scan_id, store_id, aisle, action_type, priority,
                description, status, created_at.isoformat(), due_by,
                completed_at, completed_by
            ))

    conn.commit()

    # Verify the results
    cursor.execute("""
        SELECT
            COUNT(*) as total,
            COUNT(CASE WHEN status = 'DONE' THEN 1 END) as completed,
            ROUND(COUNT(CASE WHEN status = 'DONE' THEN 1 END) * 100.0 / COUNT(*), 1) as rate
        FROM actions
        WHERE store_id = ?
    """, (store_id,))

    result = cursor.fetchone()
    conn.close()

    return result

if __name__ == '__main__':
    print("🏪 Adding actions for regional stores...")
    print("=" * 60)

    # SG002: 90% completion rate (best performer)
    print("\n📍 SG002 (Singapore - Marina)")
    print("   Target: 90% completion rate")
    total, completed, rate = generate_actions_for_store('SG002', 60, 0.90)
    print(f"   ✅ {total} actions created, {completed} completed ({rate}%)")

    # MY001: 85% completion rate (good performer)
    print("\n📍 MY001 (Malaysia - KL Central)")
    print("   Target: 85% completion rate")
    total, completed, rate = generate_actions_for_store('MY001', 55, 0.85)
    print(f"   ✅ {total} actions created, {completed} completed ({rate}%)")

    # Calculate regional average
    print("\n" + "=" * 60)
    print("📊 Regional Statistics:")

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Per-store breakdown
    cursor.execute("""
        SELECT
            store_id,
            COUNT(*) as total,
            COUNT(CASE WHEN status = 'DONE' THEN 1 END) as completed,
            ROUND(COUNT(CASE WHEN status = 'DONE' THEN 1 END) * 100.0 / COUNT(*), 1) as rate
        FROM actions
        GROUP BY store_id
        ORDER BY store_id
    """)

    print("\nStore-by-Store:")
    for row in cursor.fetchall():
        print(f"   {row[0]}: {row[2]}/{row[1]} completed ({row[3]}%)")

    # Regional average
    cursor.execute("""
        SELECT
            COUNT(*) as total,
            COUNT(CASE WHEN status = 'DONE' THEN 1 END) as completed,
            ROUND(COUNT(CASE WHEN status = 'DONE' THEN 1 END) * 100.0 / COUNT(*), 1) as rate
        FROM actions
    """)

    result = cursor.fetchone()
    print(f"\n🌏 Regional Average: {result[1]}/{result[0]} completed ({result[2]}%)")
    print(f"   SG001 vs Regional: 76.8% vs {result[2]}% (underperforming by {result[2] - 76.8:.1f}%)")

    conn.close()

    print("\n✅ Regional actions added successfully!")
