"""Mock database for demo purposes"""
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Optional
from pathlib import Path
import os
from models import (
    Scan, Action, Store, Detection, Violation, Recommendation, QualityMetrics,
    QualityStatus, ActionType, Priority, ActionStatus
)

def parse_timestamp(ts_string: str) -> datetime:
    """Parse timestamp string, handling both timezone-aware and naive formats"""
    # Replace 'Z' with '+00:00' for Python's fromisoformat
    ts_string = ts_string.replace('Z', '+00:00')
    dt = datetime.fromisoformat(ts_string)
    # If timezone-naive, make it UTC-aware
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

# Get real images from uploads directory
UPLOAD_DIR = Path(__file__).parent.parent / "data" / "uploads"
REAL_IMAGES = []
if UPLOAD_DIR.exists():
    # Get all potential image files
    potential_images = [f.name for f in UPLOAD_DIR.glob("*.jpg")] + \
                       [f.name for f in UPLOAD_DIR.glob("*.jpeg")] + \
                       [f.name for f in UPLOAD_DIR.glob("*.png")]

    # Filter out files that are too small (likely corrupted)
    for img_name in potential_images:
        img_path = UPLOAD_DIR / img_name
        # Only include files larger than 1KB (valid images should be much larger)
        if img_path.stat().st_size > 1024:
            REAL_IMAGES.append(img_name)

    REAL_IMAGES.sort()  # Sort for consistent ordering
print(f"Found {len(REAL_IMAGES)} real images in uploads directory")


# Store data
STORES: List[Store] = [
    Store(store_id="SG001", store_name="Singapore - Orchard", location="Orchard Road", region="Singapore"),
    Store(store_id="SG002", store_name="Singapore - Marina", location="Marina Bay", region="Singapore"),
    Store(store_id="MY001", store_name="Malaysia - KL Central", location="KL Sentral", region="Malaysia"),
]

# Generate sample scans
def generate_mock_scans() -> List[Scan]:
    scans = []
    now = datetime.now()

    categories = ["Snacks", "Beverages", "Dairy", "Frozen"]
    aisles = ["A1", "A2", "B1", "B2", "C1"]

    for i in range(50):
        days_ago = i // 10
        scan_date = now - timedelta(days=days_ago, hours=i % 24)
        store = STORES[i % len(STORES)]
        category = categories[i % len(categories)]
        aisle = aisles[i % len(aisles)]

        scan_id = f"SCAN{scan_date.strftime('%Y%m%d%H%M%S')}_{store.store_id}_{i:03d}"

        # Quality varies
        if i % 5 == 0:
            quality_status = QualityStatus.POOR
            quality_hints = [
                "Lighting is too dim - Use natural light or turn on overhead lights",
                "Image is blurry - Hold device steady and ensure focus"
            ]
        elif i % 3 == 0:
            quality_status = QualityStatus.FAIR
            quality_hints = ["Shelf not fully visible - Stand back 1.5-2m and center the frame"]
        else:
            quality_status = QualityStatus.GOOD
            quality_hints = None

        # Generate detections
        num_detections = 8 + (i % 5)
        detections = []
        for j in range(num_detections):
            detections.append(Detection(
                sku=f"SKU{(i * 10 + j) % 100:03d}",
                bbox=[0.1 + (j % 3) * 0.3, 0.2 + (j // 3) * 0.25, 0.15, 0.2],
                conf=0.65 + (i % 30) / 100,
                label=f"Product {(i * 10 + j) % 100}"
            ))

        # Generate violations
        violations = []
        if i % 4 == 0:
            violations.append(Violation(
                type="missing",
                sku=f"SKU{i % 100:03d}",
                slot_id=f"SLOT_{i % 20}",
                details={"expected_count": 3, "found_count": 0}
            ))
        if i % 5 == 0:
            violations.append(Violation(
                type="misplaced",
                sku=f"SKU{(i + 1) % 100:03d}",
                slot_id=f"SLOT_{(i + 1) % 20}",
                details={"expected_position": "A1-TOP", "found_position": "A1-MIDDLE"}
            ))

        # Generate recommendations based on violations
        recommendations = []
        if violations:
            for violation in violations:
                if violation.type == "missing":
                    recommendations.append(Recommendation(
                        type="restock",
                        priority="HIGH",
                        sku_id=violation.sku,
                        product_name=f"Product {violation.sku}",
                        action=f"Restock {violation.sku} in {violation.slot_id}"
                    ))
                elif violation.type == "misplaced":
                    recommendations.append(Recommendation(
                        type="reorganize",
                        priority="MEDIUM",
                        sku_id=violation.sku,
                        product_name=f"Product {violation.sku}",
                        action=f"Move {violation.sku} to correct position"
                    ))

        # Add some general recommendations for variety
        if i % 3 == 0 and not recommendations:
            recommendations.append(Recommendation(
                type="optimize",
                priority="LOW",
                sku_id=None,
                product_name=None,
                action="Consider rearranging products for better visibility"
            ))

        # Use real image if available, otherwise use placeholder
        # Use relative URLs so they work through Vite proxy or direct access
        if REAL_IMAGES and i < len(REAL_IMAGES):
            real_image = REAL_IMAGES[i % len(REAL_IMAGES)]
            image_url = f"/images/{real_image}"
            thumbnail_url = f"/images/{real_image}"
        else:
            image_url = f"https://via.placeholder.com/800x600.png?text=Shelf+{scan_id}"
            thumbnail_url = f"https://via.placeholder.com/200x150.png?text=Shelf+{scan_id}"

        scans.append(Scan(
            scan_id=scan_id,
            store_id=store.store_id,
            store_name=store.store_name,
            aisle=aisle,
            category=category,
            timestamp=scan_date.isoformat(),
            image_url=image_url,
            thumbnail_url=thumbnail_url,
            quality_status=quality_status,
            quality_metrics=QualityMetrics(
                lighting=0.5 if quality_status == QualityStatus.POOR else 0.85,
                blur=0.7 if quality_status == QualityStatus.POOR else 0.15,
                coverage=0.6 if quality_status == QualityStatus.FAIR else 0.95
            ),
            quality_hints=quality_hints,
            detections=detections,
            violations=violations,
            recommendations=recommendations,
            total_detections=len(detections),
            total_violations=len(violations)
        ))

    return scans


# Generate sample actions
def generate_mock_actions(scans: List[Scan]) -> List[Action]:
    actions = []
    action_counter = 0

    for scan in scans:
        if not scan.violations:
            continue

        for violation in scan.violations:
            action_counter += 1
            action_id = f"ACT{action_counter:05d}"

            # Determine action type based on violation
            if violation.type == "missing":
                action_type = ActionType.RESTOCK
                description = f"Restock {violation.sku} in {scan.aisle}"
                priority = Priority.HIGH
            elif violation.type == "misplaced":
                action_type = ActionType.MOVE
                description = f"Move {violation.sku} to correct position in {scan.aisle}"
                priority = Priority.MEDIUM
            elif violation.type == "facings_short":
                action_type = ActionType.ADD_FACINGS
                description = f"Add more facings of {violation.sku} in {scan.aisle}"
                priority = Priority.LOW
            else:
                action_type = ActionType.REMOVE_OR_RELOCATE
                description = f"Remove unexpected item {violation.sku} from {scan.aisle}"
                priority = Priority.LOW

            # Randomly mark some as completed
            if action_counter % 7 == 0:
                status = ActionStatus.DONE
                completed_at = (datetime.fromisoformat(scan.timestamp) + timedelta(hours=2)).isoformat()
                completed_by = "John Tan"
            elif action_counter % 13 == 0:
                status = ActionStatus.IN_PROGRESS
                completed_at = None
                completed_by = None
            else:
                status = ActionStatus.PENDING
                completed_at = None
                completed_by = None

            due_at = (datetime.fromisoformat(scan.timestamp) + timedelta(hours=24)).isoformat()

            actions.append(Action(
                action_id=action_id,
                scan_id=scan.scan_id,
                store_id=scan.store_id,
                store_name=scan.store_name,
                aisle=scan.aisle,
                action_type=action_type,
                priority=priority,
                status=status,
                sku=violation.sku,
                slot_id=violation.slot_id,
                description=description,
                details=violation.details,
                created_at=scan.timestamp,
                due_at=due_at,
                completed_at=completed_at,
                completed_by=completed_by
            ))

    return actions


# Initialize mock database
# Start with empty scans - real scans will be added via uploads
# Note: Scans are in-memory only and will be lost on restart
MOCK_SCANS = []  # Real scans added via /api/v1/images/upload
MOCK_ACTIONS = []


# Database functions
def get_stores() -> List[Store]:
    """Get all stores"""
    return STORES


def get_scans(
    store_id: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    category: Optional[str] = None
) -> List[Scan]:
    """Get scans with optional filtering"""
    filtered = MOCK_SCANS

    if store_id:
        filtered = [s for s in filtered if s.store_id == store_id]

    if from_date:
        from_dt = parse_timestamp(from_date)
        filtered = [s for s in filtered if parse_timestamp(s.timestamp) >= from_dt]

    if to_date:
        to_dt = parse_timestamp(to_date)
        filtered = [s for s in filtered if parse_timestamp(s.timestamp) <= to_dt]

    if category:
        filtered = [s for s in filtered if s.category == category]

    # Sort by timestamp descending (newest first)
    filtered.sort(key=lambda s: parse_timestamp(s.timestamp), reverse=True)

    return filtered


def get_scan_by_id(scan_id: str) -> Optional[Scan]:
    """Get a specific scan by ID"""
    for scan in MOCK_SCANS:
        if scan.scan_id == scan_id:
            return scan
    return None


def get_actions(
    store_id: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    action_type: Optional[str] = None
) -> List[Action]:
    """Get actions with optional filtering"""
    filtered = MOCK_ACTIONS

    if store_id:
        filtered = [a for a in filtered if a.store_id == store_id]

    if status:
        filtered = [a for a in filtered if a.status == status]

    if priority:
        filtered = [a for a in filtered if a.priority == priority]

    if action_type:
        filtered = [a for a in filtered if a.action_type == action_type]

    # Sort by priority (HIGH first) and created_at descending
    priority_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    filtered.sort(key=lambda a: (priority_order.get(a.priority, 3), a.created_at), reverse=True)

    return filtered


def get_action_by_id(action_id: str) -> Optional[Action]:
    """Get a specific action by ID"""
    for action in MOCK_ACTIONS:
        if action.action_id == action_id:
            return action
    return None


def update_action(action_id: str, updates: Dict) -> Optional[Action]:
    """Update an action"""
    for i, action in enumerate(MOCK_ACTIONS):
        if action.action_id == action_id:
            # Update fields
            updated_data = action.dict()
            updated_data.update(updates)
            updated_action = Action(**updated_data)
            MOCK_ACTIONS[i] = updated_action
            return updated_action
    return None


def bulk_update_actions(action_ids: List[str], updates: Dict) -> int:
    """Bulk update actions"""
    updated_count = 0
    for action_id in action_ids:
        if update_action(action_id, updates):
            updated_count += 1
    return updated_count
