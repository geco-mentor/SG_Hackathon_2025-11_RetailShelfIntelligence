"""
Seed database with mock data for testing/demo
"""
import json
from datetime import datetime
from database import db, init_db
import mock_db

def seed_stores():
    """Insert stores into database"""
    print("📦 Seeding stores...")
    for store in mock_db.STORES:
        try:
            query = """
                INSERT OR REPLACE INTO stores (store_id, store_name, location, region, is_active)
                VALUES (?, ?, ?, ?, ?)
            """
            with db.get_cursor() as cursor:
                cursor.execute(query, (
                    store.store_id,
                    store.store_name,
                    store.location,
                    store.region,
                    True
                ))
            print(f"  ✅ {store.store_id}: {store.store_name}")
        except Exception as e:
            print(f"  ❌ Failed to insert {store.store_id}: {e}")

def seed_scans():
    """Insert scans into database"""
    print("\n📷 Seeding scans...")
    scans = mock_db.generate_mock_scans()

    for scan in scans[:20]:  # Limit to 20 for testing
        try:
            # Insert scan
            query = """
                INSERT OR REPLACE INTO scans (
                    scan_id, store_id, aisle, category, timestamp,
                    image_url, thumbnail_url, quality_status, quality_metrics,
                    quality_hints, total_detections, total_violations, processing_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """

            quality_metrics_json = json.dumps(scan.quality_metrics.model_dump()) if scan.quality_metrics else None
            quality_hints_json = json.dumps(scan.quality_hints) if scan.quality_hints else None

            with db.get_cursor() as cursor:
                cursor.execute(query, (
                    scan.scan_id,
                    scan.store_id,
                    scan.aisle,
                    scan.category,
                    scan.timestamp.isoformat(),
                    scan.image_url,
                    scan.thumbnail_url,
                    scan.quality_status.value,
                    quality_metrics_json,
                    quality_hints_json,
                    len(scan.detections) if scan.detections else 0,
                    len(scan.violations) if scan.violations else 0,
                    'COMPLETED'
                ))

            # Insert detections
            if scan.detections:
                for detection in scan.detections:
                    det_query = """
                        INSERT OR REPLACE INTO detections (
                            detection_id, scan_id, sku_id, label, confidence,
                            bbox_x1, bbox_y1, bbox_x2, bbox_y2, slot_id
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    detection_id = f"{scan.scan_id}_DET_{detection.sku}"
                    bbox = detection.bbox if detection.bbox else [0, 0, 0, 0]

                    with db.get_cursor() as cursor:
                        cursor.execute(det_query, (
                            detection_id,
                            scan.scan_id,
                            detection.sku,
                            detection.label,
                            detection.conf,
                            bbox[0], bbox[1], bbox[2], bbox[3],
                            None
                        ))

            # Insert violations
            if scan.violations:
                for violation in scan.violations:
                    viol_query = """
                        INSERT OR REPLACE INTO violations (
                            violation_id, scan_id, violation_type, sku_id, slot_id,
                            severity, product_name, brand, details
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    violation_id = f"{scan.scan_id}_VIOL_{violation.violation_type}_{violation.sku_id}"
                    details_json = json.dumps(violation.details.model_dump()) if violation.details else '{}'

                    with db.get_cursor() as cursor:
                        cursor.execute(viol_query, (
                            violation_id,
                            scan.scan_id,
                            violation.violation_type,
                            violation.sku_id,
                            violation.slot_id or '',
                            violation.severity,
                            violation.product_name or '',
                            violation.brand or '',
                            details_json
                        ))

            # Insert recommendations
            if scan.recommendations:
                for rec in scan.recommendations:
                    rec_query = """
                        INSERT OR REPLACE INTO recommendations (
                            recommendation_id, scan_id, type, priority, sku_id,
                            product_name, action, details
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """
                    rec_id = f"{scan.scan_id}_REC_{rec.type}_{rec.sku_id or 'UNKNOWN'}"
                    details_json = json.dumps({}) if not hasattr(rec, 'details') else '{}'

                    with db.get_cursor() as cursor:
                        cursor.execute(rec_query, (
                            rec_id,
                            scan.scan_id,
                            rec.type,
                            rec.priority,
                            rec.sku_id,
                            rec.product_name,
                            rec.action,
                            details_json
                        ))

            print(f"  ✅ {scan.scan_id} ({len(scan.violations or [])} violations)")

        except Exception as e:
            print(f"  ❌ Failed to insert scan {scan.scan_id}: {e}")

def seed_actions():
    """Insert actions into database"""
    print("\n🎯 Seeding actions...")
    actions = mock_db.generate_mock_actions()

    for action in actions[:30]:  # Limit to 30 for testing
        try:
            query = """
                INSERT OR REPLACE INTO actions (
                    action_id, scan_id, store_id, aisle, action_type,
                    priority, description, status, details, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """

            details_json = json.dumps(action.details.model_dump()) if hasattr(action, 'details') and action.details else '{}'

            with db.get_cursor() as cursor:
                cursor.execute(query, (
                    action.action_id,
                    action.scan_id,
                    action.store_id,
                    action.aisle or '',
                    action.action_type.value,
                    action.priority.value,
                    action.description,
                    action.status.value,
                    details_json,
                    action.created_at.isoformat()
                ))

            print(f"  ✅ {action.action_id} ({action.action_type.value}, {action.priority.value})")

        except Exception as e:
            print(f"  ❌ Failed to insert action {action.action_id}: {e}")

if __name__ == "__main__":
    print("🌱 Starting database seeding...")
    print("=" * 60)

    # Initialize database (run migrations)
    print("📋 Running migrations...")
    init_db()

    # Run additional migrations
    import os
    migration_dir = os.path.join(os.path.dirname(__file__), 'database', 'migrations')
    for migration_file in ['003_create_analytics_tables.sql', '004_create_detections_recommendations.sql']:
        migration_path = os.path.join(migration_dir, migration_file)
        if os.path.exists(migration_path):
            try:
                db.run_migration(migration_path)
            except Exception as e:
                print(f"⚠️  Migration {migration_file} may already be applied: {e}")

    # Seed data
    seed_stores()
    seed_scans()
    seed_actions()

    print("\n" + "=" * 60)
    print("✅ Database seeding complete!")

    # Show counts
    counts = {
        'stores': db.execute_one("SELECT COUNT(*) as count FROM stores")['count'],
        'scans': db.execute_one("SELECT COUNT(*) as count FROM scans")['count'],
        'actions': db.execute_one("SELECT COUNT(*) as count FROM actions")['count'],
        'violations': db.execute_one("SELECT COUNT(*) as count FROM violations")['count'],
        'detections': db.execute_one("SELECT COUNT(*) as count FROM detections")['count'],
        'recommendations': db.execute_one("SELECT COUNT(*) as count FROM recommendations")['count'],
    }

    print("\n📊 Database Summary:")
    for table, count in counts.items():
        print(f"  {table.ljust(20)}: {count}")
