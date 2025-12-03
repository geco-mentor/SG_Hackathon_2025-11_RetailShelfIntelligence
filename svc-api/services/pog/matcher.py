"""
Planogram matching logic using Hungarian algorithm for optimal assignment
"""
import numpy as np
from scipy.optimize import linear_sum_assignment
from typing import List, Dict, Tuple, Any, Optional
from collections import Counter
import logging

logger = logging.getLogger(__name__)

# Threshold for detecting empty slots (max IoU below this = likely empty)
# Increased to 0.30 to better detect empty slots even with minor false detections
EMPTY_SLOT_THRESHOLD = 0.30


def compute_iou(bbox1: List[float], bbox2: List[float]) -> float:
    """
    Compute IoU between two bounding boxes in [x, y, w, h] format (normalized 0-1)

    Args:
        bbox1: [x, y, w, h] - first box
        bbox2: [x, y, w, h] - second box

    Returns:
        IoU score (0-1)
    """
    # Convert from [x, y, w, h] to [x1, y1, x2, y2]
    x1_1, y1_1 = bbox1[0], bbox1[1]
    x2_1, y2_1 = bbox1[0] + bbox1[2], bbox1[1] + bbox1[3]

    x1_2, y1_2 = bbox2[0], bbox2[1]
    x2_2, y2_2 = bbox2[0] + bbox2[2], bbox2[1] + bbox2[3]

    # Compute intersection
    x1_i = max(x1_1, x1_2)
    y1_i = max(y1_1, y1_2)
    x2_i = min(x2_1, x2_2)
    y2_i = min(y2_1, y2_2)

    if x2_i < x1_i or y2_i < y1_i:
        return 0.0

    intersection = (x2_i - x1_i) * (y2_i - y1_i)

    # Compute union
    area1 = bbox1[2] * bbox1[3]
    area2 = bbox2[2] * bbox2[3]
    union = area1 + area2 - intersection

    if union <= 0:
        return 0.0

    return intersection / union


def compute_coverage(detection_bbox: List[float], slot_bbox: List[float]) -> float:
    """
    Compute how much of the slot is covered by the detection

    Args:
        detection_bbox: Detection bbox [x, y, w, h]
        slot_bbox: Slot bbox [x, y, w, h]

    Returns:
        Coverage ratio (0-1)
    """
    # Convert to [x1, y1, x2, y2]
    d_x1, d_y1 = detection_bbox[0], detection_bbox[1]
    d_x2, d_y2 = detection_bbox[0] + detection_bbox[2], detection_bbox[1] + detection_bbox[3]

    s_x1, s_y1 = slot_bbox[0], slot_bbox[1]
    s_x2, s_y2 = slot_bbox[0] + slot_bbox[2], slot_bbox[1] + slot_bbox[3]

    # Compute intersection
    x1_i = max(d_x1, s_x1)
    y1_i = max(d_y1, s_y1)
    x2_i = min(d_x2, s_x2)
    y2_i = min(d_y2, s_y2)

    if x2_i < x1_i or y2_i < y1_i:
        return 0.0

    intersection = (x2_i - x1_i) * (y2_i - y1_i)
    slot_area = slot_bbox[2] * slot_bbox[3]

    if slot_area <= 0:
        return 0.0

    return intersection / slot_area


def detect_empty_slots(
    detections: List[Dict[str, Any]],
    slots: List[Dict[str, Any]],
    empty_threshold: float = EMPTY_SLOT_THRESHOLD
) -> Tuple[List[Dict], List[Dict]]:
    """
    Detect likely empty slots by checking max IoU with all detections.
    If a slot has very low IoU with all detections, it's likely empty.

    Args:
        detections: List of detection dicts with 'bbox'
        slots: List of slot dicts with 'slot_id', 'bbox'
        empty_threshold: Max IoU threshold below which slot is considered empty

    Returns:
        Tuple of (non_empty_slots, empty_slots)
    """
    if not detections:
        # All slots are empty if no detections
        return [], slots

    empty_slots = []
    non_empty_slots = []

    for slot in slots:
        # Calculate max IoU with any detection
        max_iou = 0.0
        for detection in detections:
            iou = compute_iou(detection['bbox'], slot['bbox'])
            max_iou = max(max_iou, iou)

        if max_iou < empty_threshold:
            # Very low overlap with all detections → likely empty
            empty_slots.append(slot)
            logger.debug(f"Slot {slot['slot_id']} likely empty (max IoU: {max_iou:.3f})")
        else:
            non_empty_slots.append(slot)

    if empty_slots:
        logger.info(f"Detected {len(empty_slots)} likely empty slots "
                   f"(max IoU < {empty_threshold})")

    return non_empty_slots, empty_slots


class PlanogramMatcher:
    """
    Matches detections to planogram slots using Hungarian algorithm
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize matcher with configuration

        Args:
            config: Configuration dictionary with matcher settings
        """
        self.conf_min = config.get('matcher', {}).get('conf_min', 0.70)
        self.iou_slot_min = config.get('matcher', {}).get('iou_slot_min', 0.40)
        self.min_slot_coverage = config.get('matcher', {}).get('min_slot_coverage', 0.35)

        logger.info(f"PlanogramMatcher initialized: conf_min={self.conf_min}, "
                   f"iou_min={self.iou_slot_min}, coverage_min={self.min_slot_coverage}")

    def match_detections_to_slots(
        self,
        detections: List[Dict[str, Any]],
        slots: List[Dict[str, Any]]
    ) -> Tuple[Dict[str, Dict], Dict[str, Dict], List[Dict]]:
        """
        Match detections to planogram slots using Hungarian algorithm

        Args:
            detections: List of detection dicts with 'sku', 'conf', 'bbox'
            slots: List of slot dicts with 'slot_id', 'sku', 'bbox', 'facings'

        Returns:
            Tuple of (matched_slots, unmatched_slots, unexpected_detections)
            - matched_slots: {slot_id: {detection, slot, iou, coverage}}
            - unmatched_slots: {slot_id: slot_dict}
            - unexpected_detections: [detection_dict]
        """
        # Filter detections by confidence
        valid_detections = [
            d for d in detections
            if d.get('conf', 0) >= self.conf_min
        ]

        logger.info(f"Matching {len(valid_detections)} detections (filtered from {len(detections)}) "
                   f"to {len(slots)} slots")

        if not valid_detections or not slots:
            unmatched_slots = {s['slot_id']: s for s in slots}
            return {}, unmatched_slots, valid_detections

        # Phase 1: Detect likely empty slots (before Hungarian matching)
        non_empty_slots, empty_slots = detect_empty_slots(valid_detections, slots)

        # Empty slots go directly to unmatched (they're missing products)
        unmatched_slots = {s['slot_id']: s for s in empty_slots}

        # Only match detections to non-empty slots
        if not non_empty_slots:
            return {}, unmatched_slots, valid_detections

        # Phase 2: Build cost matrix for non-empty slots only
        n_detections = len(valid_detections)
        n_slots = len(non_empty_slots)
        cost_matrix = np.zeros((n_detections, n_slots))

        for i, detection in enumerate(valid_detections):
            for j, slot in enumerate(non_empty_slots):
                iou = compute_iou(detection['bbox'], slot['bbox'])
                # Use negative IoU as cost (Hungarian minimizes)
                cost_matrix[i, j] = -iou

        # Run Hungarian algorithm
        row_indices, col_indices = linear_sum_assignment(cost_matrix)

        # Process assignments
        matched_slots = {}
        matched_detection_indices = set()
        matched_slot_indices = set()

        for det_idx, slot_idx in zip(row_indices, col_indices):
            detection = valid_detections[det_idx]
            slot = non_empty_slots[slot_idx]
            iou = -cost_matrix[det_idx, slot_idx]  # Convert back to positive
            coverage = compute_coverage(detection['bbox'], slot['bbox'])

            # Check if match meets thresholds
            if iou >= self.iou_slot_min and coverage >= self.min_slot_coverage:
                matched_slots[slot['slot_id']] = {
                    'detection': detection,
                    'slot': slot,
                    'iou': iou,
                    'coverage': coverage
                }
                matched_detection_indices.add(det_idx)
                matched_slot_indices.add(slot_idx)

                logger.debug(f"Matched detection {detection['sku']} to slot {slot['slot_id']} "
                           f"(expected {slot['sku']}) - IoU: {iou:.3f}, Coverage: {coverage:.3f}")

        # Add non-empty slots that weren't matched to unmatched_slots
        for idx, slot in enumerate(non_empty_slots):
            if idx not in matched_slot_indices:
                unmatched_slots[slot['slot_id']] = slot

        # Find unexpected detections
        unexpected_detections = [
            valid_detections[idx]
            for idx in range(n_detections)
            if idx not in matched_detection_indices
        ]

        logger.info(f"Matching complete: {len(matched_slots)} matched, "
                   f"{len(unmatched_slots)} unmatched slots, "
                   f"{len(unexpected_detections)} unexpected detections")

        return matched_slots, unmatched_slots, unexpected_detections

    def detect_violations(
        self,
        matched_slots: Dict[str, Dict],
        unmatched_slots: Dict[str, Dict],
        unexpected_detections: List[Dict],
        top_skus: Optional[List[str]] = None,
        all_detections: Optional[List[Dict]] = None,
        all_slots: Optional[List[Dict]] = None
    ) -> Tuple[List[Dict], Dict[str, int]]:
        """
        Detect violations based on matching results

        Args:
            matched_slots: Matched slot results
            unmatched_slots: Unmatched slots
            unexpected_detections: Unexpected detections
            top_skus: List of top-performing SKUs (for priority)
            all_detections: All detections (for SKU inventory check)
            all_slots: All slots (for SKU inventory check)

        Returns:
            Tuple of (violations list, summary dict)
        """
        violations = []
        top_skus = top_skus or []

        # 1. Check for MISSING products (unmatched slots)
        for slot_id, slot in unmatched_slots.items():
            violations.append({
                'type': 'missing',
                'slot_id': slot_id,
                'expected_sku': slot['sku'],
                'found_sku': None,
                'details': {
                    'expected_facings': slot.get('facings', 1),
                    'is_top_sku': slot['sku'] in top_skus
                }
            })

        # 2. Check for MISPLACED products (wrong SKU in slot)
        for slot_id, match_info in matched_slots.items():
            detection = match_info['detection']
            slot = match_info['slot']

            if detection['sku'] != slot['sku']:
                violations.append({
                    'type': 'misplaced',
                    'slot_id': slot_id,
                    'expected_sku': slot['sku'],
                    'found_sku': detection['sku'],
                    'details': {
                        'confidence': detection['conf'],
                        'iou': match_info['iou'],
                        'is_top_sku': slot['sku'] in top_skus
                    }
                })

        # 3. Check for FACINGS_SHORT (correct SKU but fewer facings)
        # Group matched slots by SKU to count facings
        sku_facings = {}
        for slot_id, match_info in matched_slots.items():
            detection = match_info['detection']
            slot = match_info['slot']

            # Only count if SKU matches
            if detection['sku'] == slot['sku']:
                if slot['sku'] not in sku_facings:
                    sku_facings[slot['sku']] = {
                        'found': 0,
                        'expected': 0,
                        'slots': []
                    }
                sku_facings[slot['sku']]['found'] += 1
                sku_facings[slot['sku']]['expected'] += slot.get('facings', 1)
                sku_facings[slot['sku']]['slots'].append(slot_id)

        # Check for shortage
        for sku, facings_info in sku_facings.items():
            if facings_info['found'] < facings_info['expected']:
                shortage = facings_info['expected'] - facings_info['found']
                violations.append({
                    'type': 'facings_short',
                    'slot_id': None,  # Multiple slots involved
                    'expected_sku': sku,
                    'found_sku': sku,
                    'details': {
                        'expected_facings': facings_info['expected'],
                        'found_facings': facings_info['found'],
                        'shortage': shortage,
                        'is_top_sku': sku in top_skus
                    }
                })

        # 4. Check for UNEXPECTED products (detections not matched to any slot)
        for detection in unexpected_detections:
            violations.append({
                'type': 'unexpected',
                'slot_id': None,
                'expected_sku': None,
                'found_sku': detection['sku'],
                'details': {
                    'confidence': detection['conf'],
                    'bbox': detection['bbox']
                }
            })

        # 5. SKU INVENTORY CHECK (Phase 2: detect missing SKUs regardless of spatial matching)
        if all_detections is not None and all_slots is not None:
            # Build expected SKU inventory from planogram
            expected_skus = Counter()
            for slot in all_slots:
                expected_skus[slot['sku']] += 1

            # Build detected SKU inventory from all detections (including low-confidence)
            detected_skus = Counter()
            for detection in all_detections:
                if detection.get('conf', 0) >= self.conf_min:
                    detected_skus[detection['sku']] += 1

            # Check for SKU shortages (missing products)
            for sku, expected_count in expected_skus.items():
                detected_count = detected_skus.get(sku, 0)
                if detected_count < expected_count:
                    shortage = expected_count - detected_count

                    # Check if we already have a "missing" violation for this SKU
                    # (from unmatched slots). If so, skip to avoid duplicates.
                    existing_missing = [
                        v for v in violations
                        if v['type'] == 'missing' and v['expected_sku'] == sku
                    ]

                    if len(existing_missing) < shortage:
                        # Add additional missing violations for SKU inventory shortage
                        violations.append({
                            'type': 'missing',
                            'slot_id': None,  # SKU-level violation, not slot-specific
                            'expected_sku': sku,
                            'found_sku': None,
                            'details': {
                                'expected_count': expected_count,
                                'detected_count': detected_count,
                                'shortage': shortage,
                                'is_top_sku': sku in top_skus,
                                'source': 'sku_inventory_check'
                            }
                        })
                        logger.debug(f"SKU inventory check: {sku} missing "
                                   f"(expected {expected_count}, found {detected_count})")

        # Build summary
        summary = {
            'total_slots': len(matched_slots) + len(unmatched_slots),
            'missing': len([v for v in violations if v['type'] == 'missing']),
            'misplaced': len([v for v in violations if v['type'] == 'misplaced']),
            'unexpected': len([v for v in violations if v['type'] == 'unexpected']),
            'facings_short': len([v for v in violations if v['type'] == 'facings_short'])
        }

        logger.info(f"Violations detected: {summary}")

        return violations, summary
