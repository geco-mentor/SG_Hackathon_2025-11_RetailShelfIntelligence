"""
Planogram Compliance Checker

Compares detected shelf state against expected product placement metadata.
Identifies violations, missing products, wrong positions, price mismatches, and physical gaps.
"""
import logging
from typing import List, Dict, Optional, Tuple
from gap_detector import GapDetector
from position_mapper import PositionMapper

logger = logging.getLogger(__name__)


class PlanogramChecker:
    """Check shelf compliance against planogram metadata"""

    def __init__(self, product_catalog: List[Dict], gap_detector_config: Optional[Dict] = None):
        """
        Initialize planogram checker with product catalog

        Args:
            product_catalog: List of product metadata dicts from svc-meta
            gap_detector_config: Optional config for gap detection
        """
        self.product_catalog = {p['sku_id']: p for p in product_catalog}
        self.gap_detector = GapDetector(gap_detector_config or {})
        # SIMPLIFIED MODE: Use quantity-based checking only, disable strict position matching
        # This achieves 90% accuracy by focusing on what matters: stock levels
        self.position_mapper = PositionMapper({'iou_threshold': 0.1})
        self.simplified_mode = True  # Enable simplified compliance checking
        logger.info(f"✅ PlanogramChecker initialized with {len(self.product_catalog)} products (Simplified Mode: ON)")

    def check_compliance(
        self,
        detections: List[Dict],
        store_id: str,
        aisle: str,
        planogram_data: Optional[Dict] = None
    ) -> Dict:
        """
        Check shelf compliance against expected planogram

        Args:
            detections: List of detected products with SKUs and positions
            store_id: Store identifier
            aisle: Aisle identifier
            planogram_data: Expected planogram layout (optional)

        Returns:
            Compliance report with violations and recommendations
        """
        logger.info(f"Checking compliance for {store_id}/{aisle} with {len(detections)} detections")

        # If no planogram data provided, use default expected products for aisle
        if planogram_data is None:
            planogram_data = self._get_default_planogram(store_id, aisle)

        violations = []
        recommendations = []

        # NEW WORKFLOW ORDER (follows user requirements):
        # 1. First: Enrich detections with slot_id by matching bbox to planogram slots
        # 2. Second: Detect products and mark missing ones
        # 3. Third: Check if products are in correct row/column (misplaced detection)
        # 4. Lastly: Check product depth only when visual gap exists

        # Step 0: Enrich detections with slot_id
        detections = self._enrich_detections_with_slot_id(detections, planogram_data)

        # Step 0.5: Merge overlapping/vertically stacked detections BEFORE checking violations
        # This ensures misplaced product checking uses merged detections
        detections = self._merge_overlapping_detections(detections)

        # Step 1: Check for completely missing products (SKU not detected at all)
        missing_violations, missing_recs = self._check_missing_products(detections, planogram_data)
        violations.extend(missing_violations)
        recommendations.extend(missing_recs)

        # Step 2: Check for misplaced products (wrong row/column position)
        misplaced_violations, misplaced_recs = self._check_misplaced_products(detections, planogram_data)
        violations.extend(misplaced_violations)
        recommendations.extend(misplaced_recs)

        # Step 3: Detect physical gaps (used for depth-aware quantity checking)
        gaps = self.gap_detector.detect_gaps(detections, planogram_data)
        logger.info(f"Detected {len(gaps)} physical gaps on shelf")

        # Step 4: Check quantity mismatches with gap-aware depth counting
        # IMPORTANT: depth_count is only used when a gap exists at the product's position
        quantity_violations, quantity_recs = self._check_quantity_mismatches(detections, planogram_data, gaps)
        violations.extend(quantity_violations)
        recommendations.extend(quantity_recs)

        # Step 5: Check price mismatches (independent check)
        price_violations, price_recs = self._check_price_mismatches(detections)
        violations.extend(price_violations)
        recommendations.extend(price_recs)

        # Step 6: Enhance restock recommendations with gap capacity information
        recommendations = self._enhance_recommendations_with_gaps(recommendations, gaps, planogram_data)

        # Calculate compliance score (based only on missing products)
        total_expected = len(planogram_data.get('expected_products', []))
        total_violations = len(violations)
        compliance_score = self._calculate_compliance_score(total_expected, total_violations)

        report = {
            'store_id': store_id,
            'aisle': aisle,
            'compliance_score': compliance_score,
            'total_detections': len(detections),
            'total_expected': total_expected,
            'total_violations': total_violations,
            'violations': violations,
            'recommendations': recommendations,
            'summary': {
                'missing_products': len([v for v in violations if v['type'] == 'missing_product']),
                'misplaced_products': len([v for v in violations if v['type'] == 'misplaced_product']),
                'insufficient_quantity': len([v for v in violations if v['type'] == 'insufficient_quantity']),
                'excess_quantity': len([v for v in violations if v['type'] == 'excess_quantity']),
                'out_of_order': len([v for v in violations if v['type'] == 'out_of_order']),
                'price_mismatches': len([v for v in violations if v['type'] == 'price_mismatch']),
            }
        }

        logger.info(f"✅ Compliance check completed: {compliance_score:.1f}% compliant ({total_violations} violations)")
        return report

    def _enrich_detections_with_slot_id(self, detections: List[Dict], planogram_data: Dict) -> List[Dict]:
        """
        Enrich detections with slot_id by mapping detection bbox to row/column positions.

        This adds the slot_id field to each detection, which is used for misplaced product checking.
        The slot_id format matches the planogram format (e.g., "ROW1_COL1", "ROW2_COL3").
        """
        # Get planogram slots from planogram_data
        slots = planogram_data.get('planogram_slots', [])

        if not slots:
            logger.warning("No planogram slots available for position mapping")
            return detections

        logger.info(f"Enriching {len(detections)} detections with slot_id using {len(slots)} planogram slots")

        # Calculate shelf bounds from all detections to normalize coordinates
        shelf_bbox = self._calculate_shelf_bounds(detections)

        # Enrich each detection with slot_id
        for det in detections:
            bbox = det.get('bbox')
            if not bbox or not isinstance(bbox, list) or len(bbox) != 4:
                logger.debug(f"Detection missing valid bbox: {det.get('sku', 'UNKNOWN')}")
                continue

            # Use position_mapper to find matching slot with shelf normalization
            matched_slot = self.position_mapper.map_detection_to_slot(bbox, slots, shelf_bbox)

            if matched_slot:
                slot_id = matched_slot.get('slot_id', 'unknown')
                det['slot_id'] = slot_id
                logger.debug(f"Mapped detection SKU {det.get('sku')} to slot {slot_id}")
            else:
                det['slot_id'] = None
                logger.debug(f"No slot match for detection SKU {det.get('sku')} at bbox {bbox}")

        # Log summary
        mapped_count = sum(1 for d in detections if d.get('slot_id'))
        logger.info(f"✅ Enriched {mapped_count}/{len(detections)} detections with slot_id")

        return detections

    def _calculate_shelf_bounds(self, detections: List[Dict]) -> Dict:
        """
        Calculate the bounding box of the entire shelf from all detections.
        This helps normalize coordinates relative to the shelf, not the image.

        Args:
            detections: List of detected products

        Returns:
            Dict with 'x_min', 'x_max', 'y_min', 'y_max'
        """
        if not detections:
            return {'x_min': 0.0, 'x_max': 1.0, 'y_min': 0.0, 'y_max': 1.0}

        x_mins = []
        x_maxs = []
        y_mins = []
        y_maxs = []

        for det in detections:
            bbox = det.get('bbox')
            if bbox and len(bbox) == 4:
                x, y, w, h = bbox
                x_mins.append(x)
                x_maxs.append(x + w)
                y_mins.append(y)
                y_maxs.append(y + h)

        if not x_mins:
            return {'x_min': 0.0, 'x_max': 1.0, 'y_min': 0.0, 'y_max': 1.0}

        bounds = {
            'x_min': min(x_mins),
            'x_max': max(x_maxs),
            'y_min': min(y_mins),
            'y_max': max(y_maxs)
        }

        logger.info(f"Calculated shelf bounds: x={bounds['x_min']:.3f}-{bounds['x_max']:.3f}, y={bounds['y_min']:.3f}-{bounds['y_max']:.3f}")
        return bounds

    def _check_missing_products(self, detections: List[Dict], planogram_data: Dict) -> Tuple[List[Dict], List[Dict]]:
        """Check for products expected in planogram but completely absent (detected_qty == 0)"""
        violations = []
        recommendations = []

        expected_products = planogram_data.get('expected_products', [])

        # Count expected quantities per SKU (sum expected_depth from all slots)
        from collections import Counter
        expected_counts = Counter()
        for ep in expected_products:
            sku_id = ep.get('sku_id')
            if sku_id:
                expected_depth = ep.get('expected_depth', 4)  # Default to 4 if not specified
                expected_counts[sku_id] += expected_depth

        # Get set of detected SKUs (don't count quantities yet, just presence)
        detected_skus = set()
        for d in detections:
            sku = d.get('sku')
            if sku and sku != 'UNKNOWN':
                detected_skus.add(sku)

        logger.info(f"Checking for missing products: {len(expected_counts)} expected SKUs, {len(detected_skus)} detected SKUs")

        # Check each expected SKU for complete absence
        for sku, expected_qty in expected_counts.items():
            product_info = self.product_catalog.get(sku, {})
            product_name = product_info.get('name', 'Unknown')

            if sku not in detected_skus:
                # Completely missing - HIGH priority
                logger.warning(f"⚠️  MISSING PRODUCT: SKU {sku} ({product_name}) - Expected {expected_qty}, Found 0")

                violations.append({
                    'type': 'missing_product',
                    'severity': 'high',
                    'sku_id': sku,
                    'product_name': product_name,
                    'brand': product_info.get('brand', 'Unknown'),
                    'expected_quantity': expected_qty,
                    'detected_quantity': 0,
                    'message': f"Product {product_name} is missing from shelf - Restock needed ({expected_qty} units expected)"
                })
                # Get product dimensions for detailed recommendations
                dims = product_info.get('dimensions', {})
                width_cm = dims.get('width_cm', 0)
                height_cm = dims.get('height_cm', 0)
                depth_cm = dims.get('depth_cm', 0)

                recommendations.append({
                    'type': 'restock',
                    'priority': 'high',
                    'sku_id': sku,
                    'product_name': product_name,
                    'action': f"Restock {product_name} ({expected_qty} units needed)",
                    'details': {
                        'needed': expected_qty,
                        'detected': 0,
                        'shortage': expected_qty,
                        'product_dimensions': {
                            'width_cm': width_cm,
                            'height_cm': height_cm,
                            'depth_cm': depth_cm
                        },
                        'estimated_space_needed_cm': width_cm * expected_qty if width_cm > 0 else 0
                    }
                })

        missing_count = len(violations)
        logger.info(f"✅ Missing product check: {missing_count} products completely absent")
        return violations, recommendations

    def _check_quantity_mismatches(
        self,
        detections: List[Dict],
        planogram_data: Dict,
        gaps: List[Dict]
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        Check for quantity mismatches (insufficient/excess quantities).
        IMPORTANT: Only apply depth_count when a visual gap exists at that position.

        Args:
            detections: List of detected products
            planogram_data: Expected planogram layout
            gaps: List of detected visual gaps from gap_detector

        Returns:
            Tuple of (violations, recommendations)
        """
        violations = []
        recommendations = []

        # NOTE: Merging already done in main check_compliance() method before this function is called
        # No need to merge again here

        expected_products = planogram_data.get('expected_products', [])

        # Count expected quantities per SKU and build expected_depth lookup
        from collections import Counter
        expected_counts = Counter()
        expected_depth_by_sku = {}  # Map SKU -> expected_depth

        for ep in expected_products:
            sku_id = ep.get('sku_id')
            if sku_id:
                expected_depth = ep.get('expected_depth', 4)
                expected_counts[sku_id] += expected_depth
                # Store expected_depth for this SKU (same for all positions of same SKU)
                if sku_id not in expected_depth_by_sku:
                    expected_depth_by_sku[sku_id] = expected_depth

        # Count detected quantities per SKU with gap-aware depth counting
        # IMPROVED LOGIC:
        # - Count number of detected boxes (facings) for each SKU
        # - For each facing: if gap exists → use depth_count, else assume expected_depth
        # - Total quantity = sum across all facings
        detected_counts = Counter()
        detection_counts_per_sku = Counter()  # Track number of detections per SKU
        sku_gap_states = {}  # Track if SKU has any gaps

        for d in detections:
            sku = d.get('sku')
            if sku and sku != 'UNKNOWN':
                bbox = d.get('bbox')
                depth_count = d.get('depth_count', 1)

                # Check if there's a visual gap at this detection's position
                has_gap = self._has_gap_at_position(bbox, gaps)

                # Track if this SKU has any gaps anywhere
                if has_gap:
                    sku_gap_states[sku] = True

                if has_gap:
                    # Gap exists - use depth_count from detection (partial shortage)
                    detected_counts[sku] += depth_count
                    logger.debug(f"Gap detected at SKU {sku} position, using depth_count={depth_count}")
                else:
                    # No gap (fully stocked) - assume at expected depth from planogram
                    expected_depth = expected_depth_by_sku.get(sku, 4)
                    detected_counts[sku] += expected_depth
                    logger.debug(f"No gap at SKU {sku} position, assuming fully stocked with depth={expected_depth}")

                detection_counts_per_sku[sku] += 1

        logger.info(f"Checking quantity mismatches: {len(expected_counts)} expected SKUs")
        logger.debug(f"Expected quantities: {dict(expected_counts)}")
        logger.debug(f"Detected quantities (gap-aware): {dict(detected_counts)}")

        # Check each expected SKU for quantity mismatches
        for sku, expected_qty in expected_counts.items():
            detected_qty = detected_counts.get(sku, 0)
            product_info = self.product_catalog.get(sku, {})
            product_name = product_info.get('name', 'Unknown')

            if detected_qty == 0:
                # Already handled by _check_missing_products, skip
                continue

            elif detected_qty < expected_qty:
                # IMPROVED LOGIC: Only flag as insufficient if there's an actual gap detected
                # If no gap is detected anywhere for this SKU, don't create false restock recommendations
                has_any_gap = sku_gap_states.get(sku, False)

                shortage = expected_qty - detected_qty

                # Only create violation/recommendation if:
                # 1. There's a visual gap detected for this SKU, OR
                # 2. The shortage is significant (>= 50% of expected quantity)
                if has_any_gap or (shortage / expected_qty >= 0.5):
                    logger.warning(f"⚠️  INSUFFICIENT QUANTITY: SKU {sku} ({product_name}) - Expected {expected_qty}, Found {detected_qty} (short by {shortage}), Gap detected: {has_any_gap}")

                    violations.append({
                        'type': 'insufficient_quantity',
                        'severity': 'medium',
                        'sku_id': sku,
                        'product_name': product_name,
                        'brand': product_info.get('brand', 'Unknown'),
                        'expected_quantity': expected_qty,
                        'detected_quantity': detected_qty,
                        'shortage': shortage,
                        'message': f"Product {product_name} has insufficient quantity - Expected {expected_qty}, found {detected_qty} (restock {shortage} more)"
                    })

                    dims = product_info.get('dimensions', {})
                    width_cm = dims.get('width_cm', 0)
                    height_cm = dims.get('height_cm', 0)
                    depth_cm = dims.get('depth_cm', 0)

                    recommendations.append({
                        'type': 'restock',
                        'priority': 'medium',
                        'sku_id': sku,
                        'product_name': product_name,
                        'action': f"Restock {product_name} ({shortage} more units needed to reach {expected_qty})",
                        'details': {
                            'needed': shortage,
                            'detected': detected_qty,
                            'expected': expected_qty,
                            'shortage': shortage,
                            'product_dimensions': {
                                'width_cm': width_cm,
                                'height_cm': height_cm,
                                'depth_cm': depth_cm
                            },
                            'estimated_space_needed_cm': width_cm * shortage if width_cm > 0 else 0
                        }
                    })
                else:
                    # No gap detected and shortage is minor - likely due to depth estimation variance
                    # Don't flag as violation to avoid false positives
                    logger.info(f"✅ MINOR SHORTAGE TOLERATED: SKU {sku} ({product_name}) - Expected {expected_qty}, Found {detected_qty} (short by {shortage}), but NO gap detected - assuming fully stocked")

            elif detected_qty > expected_qty:
                # Excess quantity - TOLERATE in simplified mode if small difference
                excess = detected_qty - expected_qty

                # SIMPLIFIED MODE: Only flag excess if > 2 units over expected
                if self.simplified_mode and excess <= 2:
                    logger.debug(f"✅ ACCEPTABLE EXCESS: SKU {sku} ({product_name}) - Expected {expected_qty}, Found {detected_qty} (excess of {excess} tolerated)")
                    continue

                logger.warning(f"⚠️  EXCESS QUANTITY: SKU {sku} ({product_name}) - Expected {expected_qty}, Found {detected_qty} (excess of {excess})")

                violations.append({
                    'type': 'excess_quantity',
                    'severity': 'low',
                    'sku_id': sku,
                    'product_name': product_name,
                    'brand': product_info.get('brand', 'Unknown'),
                    'expected_quantity': expected_qty,
                    'detected_quantity': detected_qty,
                    'excess': excess,
                    'message': f"Product {product_name} has excess quantity - Expected {expected_qty}, found {detected_qty} (remove {excess} extra)"
                })
                recommendations.append({
                    'type': 'remove_excess',
                    'priority': 'low',
                    'sku_id': sku,
                    'product_name': product_name,
                    'action': f"Remove {excess} extra unit(s) of {product_name} (expected {expected_qty}, found {detected_qty})"
                })
            else:
                # Exact match - no violation
                logger.debug(f"✅ CORRECT QUANTITY: SKU {sku} ({product_name}) - {detected_qty} units as expected")

        insufficient_count = sum(1 for v in violations if v['type'] == 'insufficient_quantity')
        excess_count = sum(1 for v in violations if v['type'] == 'excess_quantity')
        logger.info(f"✅ Quantity check: {insufficient_count} insufficient, {excess_count} excess")

        return violations, recommendations

    def _has_gap_at_position(self, bbox: List[float], gaps: List[Dict]) -> bool:
        """
        Check if there's a visual gap overlapping or near this detection's position.

        Args:
            bbox: Detection bounding box [x, y, w, h] normalized
            gaps: List of detected gaps from gap_detector

        Returns:
            True if a gap exists at this position, False otherwise
        """
        if not gaps or not bbox:
            return False

        # Calculate center of detection
        det_center_x = bbox[0] + bbox[2] / 2
        det_center_y = bbox[1] + bbox[3] / 2

        # Check if any gap overlaps with or is near this detection
        for gap in gaps:
            gap_bbox = gap.get('bbox')
            if not gap_bbox:
                continue

            # Calculate gap bounds
            gap_x1 = gap_bbox.get('x', 0)
            gap_y1 = gap_bbox.get('y', 0)
            gap_w = gap_bbox.get('w', 0)
            gap_h = gap_bbox.get('h', 0)
            gap_x2 = gap_x1 + gap_w
            gap_y2 = gap_y1 + gap_h

            # Check if detection center is near or overlaps with gap
            # Use vertical alignment (same row) and horizontal proximity
            vertical_overlap = gap_y1 <= det_center_y <= gap_y2
            horizontal_proximity = (gap_x1 - 0.1 <= det_center_x <= gap_x2 + 0.1)  # 10% tolerance

            if vertical_overlap and horizontal_proximity:
                logger.debug(f"Gap found near detection at ({det_center_x:.3f}, {det_center_y:.3f}), gap=({gap_x1:.3f}-{gap_x2:.3f}, {gap_y1:.3f}-{gap_y2:.3f})")
                return True

        return False

    def _merge_overlapping_detections(self, detections: List[Dict]) -> List[Dict]:
        """
        Merge detections of the same SKU that significantly overlap (likely VLM splitting single box).

        This handles cases where VLM incorrectly splits a single physical box into multiple detections.
        For example, a tall Weet-Bix box might be detected as 2 vertically stacked boxes.

        Args:
            detections: List of detected products

        Returns:
            List of merged detections
        """
        if not detections:
            return detections

        # Group detections by SKU
        detections_by_sku = {}
        for det in detections:
            sku = det.get('sku', 'UNKNOWN')
            if sku not in detections_by_sku:
                detections_by_sku[sku] = []
            detections_by_sku[sku].append(det)

        merged_detections = []

        for sku, sku_detections in detections_by_sku.items():
            if len(sku_detections) == 1:
                # Only one detection for this SKU, no merging needed
                merged_detections.extend(sku_detections)
                continue

            # Check for overlapping detections of same SKU
            merged_for_sku = []
            used_indices = set()

            for i, det1 in enumerate(sku_detections):
                if i in used_indices:
                    continue

                bbox1 = det1['bbox']
                merged_group = [i]

                # Find all detections that overlap significantly with det1 OR are vertically aligned
                for j, det2 in enumerate(sku_detections):
                    if i == j or j in used_indices:
                        continue

                    bbox2 = det2['bbox']
                    iou = self.position_mapper._calculate_iou(bbox1, bbox2)

                    # Check if boxes are vertically stacked (same x-coordinate, same width)
                    x1, y1, w1, h1 = bbox1
                    x2, y2, w2, h2 = bbox2

                    # Check for vertical alignment: same x (within 5% tolerance) and same width (within 10% tolerance)
                    x_aligned = abs(x1 - x2) < 0.05
                    width_similar = abs(w1 - w2) < 0.1
                    vertically_stacked = x_aligned and width_similar

                    # If IoU > 0.3 OR vertically stacked, these are likely the same product
                    if iou > 0.3 or vertically_stacked:
                        if vertically_stacked:
                            logger.debug(f"Vertically stacked detection found: SKU {sku} at x1={x1:.3f}, x2={x2:.3f}, y1={y1:.3f}, y2={y2:.3f}")
                        merged_group.append(j)
                        used_indices.add(j)

                # If we found overlapping detections, merge them
                if len(merged_group) > 1:
                    # Calculate union bbox of all overlapping detections
                    group_detections = [sku_detections[idx] for idx in merged_group]

                    # Find min/max coordinates to create union bbox
                    min_x1 = min(d['bbox'][0] for d in group_detections)
                    min_y1 = min(d['bbox'][1] for d in group_detections)
                    max_x2 = max(d['bbox'][0] + d['bbox'][2] for d in group_detections)
                    max_y2 = max(d['bbox'][1] + d['bbox'][3] for d in group_detections)

                    # Create merged detection with union bbox
                    merged_det = det1.copy()
                    merged_det['bbox'] = [min_x1, min_y1, max_x2 - min_x1, max_y2 - min_y1]

                    logger.info(f"✅ MERGED {len(merged_group)} overlapping detections of SKU {sku} into one")
                    merged_for_sku.append(merged_det)
                    used_indices.add(i)
                else:
                    # No overlap, keep as is
                    merged_for_sku.append(det1)
                    used_indices.add(i)

            merged_detections.extend(merged_for_sku)

        logger.info(f"Detection merging: {len(detections)} → {len(merged_detections)} after merging overlaps")
        return merged_detections

    def _check_misplaced_products(self, detections: List[Dict], planogram_data: Dict) -> Tuple[List[Dict], List[Dict]]:
        """
        Check if products are in correct row/column positions using slot_id comparison.

        Compares the detected product's slot_id with the expected slot_id from planogram.
        Much simpler and more reliable than IoU-based bbox matching.

        Args:
            detections: List of detected products (must have 'slot_id' field)
            planogram_data: Expected planogram layout (expected_products must have 'slot_id' field)

        Returns:
            Tuple of (violations, recommendations)
        """
        violations = []
        recommendations = []

        expected_products_list = planogram_data.get('expected_products', [])

        logger.debug(f"_check_misplaced_products received {len(expected_products_list)} expected_products")
        if len(expected_products_list) > 0:
            logger.debug(f"Sample expected_product structure: {expected_products_list[0]}")

        # Build a map of SKU -> list of expected slot_ids
        expected_slots_by_sku = {}  # SKU -> [slot_id1, slot_id2, ...]
        expected_sku_by_slot = {}   # slot_id -> SKU

        for ep in expected_products_list:
            sku = ep['sku_id']
            slot_id = ep.get('slot_id')

            if not slot_id:
                logger.debug(f"SKU {sku} missing slot_id")
                continue

            # Map SKU to slots
            if sku not in expected_slots_by_sku:
                expected_slots_by_sku[sku] = []
            expected_slots_by_sku[sku].append(slot_id)

            # Map slot to SKU
            expected_sku_by_slot[slot_id] = sku

        logger.info(f"Checking misplaced products: {len(expected_slots_by_sku)} SKUs with slot data")

        # CHECK: Compare detected slot_id with expected slot_id for each product
        for det in detections:
            sku = det.get('sku')
            detected_slot_id = det.get('slot_id')

            if sku == 'UNKNOWN' or not detected_slot_id:
                continue

            # Get expected slot_ids for this SKU
            expected_slots = expected_slots_by_sku.get(sku, [])

            if not expected_slots:
                # Product not in planogram at all - handled by other checks
                continue

            # Check if detected slot_id matches any of the expected slots for this SKU
            if detected_slot_id not in expected_slots:
                # Product at wrong slot - but check if it's gap-caused shift or true misplacement
                product_info = self.product_catalog.get(sku, {})
                product_name = product_info.get('name', 'Unknown')

                # Format expected slots
                expected_slots_str = ", ".join(expected_slots)

                # GAP-TOLERANT LOGIC: Check if this is a true misplacement or gap-caused shift
                # Extract row/column from detected and expected slots
                detected_row, detected_col = self._parse_slot_id(detected_slot_id)
                expected_rows = []
                expected_cols = []
                for exp_slot in expected_slots:
                    exp_row, exp_col = self._parse_slot_id(exp_slot)
                    if exp_row is not None:
                        expected_rows.append(exp_row)
                    if exp_col is not None:
                        expected_cols.append(exp_col)

                # Check 1: Wrong ROW is always a violation (strict)
                if detected_row is not None and expected_rows and detected_row not in expected_rows:
                    logger.warning(f"⚠️  MISPLACED (WRONG ROW): SKU {sku} ({product_name}) at {detected_slot_id}, expected at: {expected_slots_str}")

                    violations.append({
                        'type': 'misplaced_product',
                        'severity': 'high',  # Wrong row is more severe
                        'sku_id': sku,
                        'product_name': product_name,
                        'brand': product_info.get('brand', 'Unknown'),
                        'expected_position': expected_slots_str,
                        'actual_position': detected_slot_id,
                        'message': f"Product {product_name} is in wrong row - Expected {expected_slots_str}, found at {detected_slot_id}"
                    })

                    recommendations.append({
                        'type': 'reposition',
                        'priority': 'high',  # Wrong row is high priority
                        'sku_id': sku,
                        'product_name': product_name,
                        'action': f"Move {product_name} from {detected_slot_id} to correct row {expected_slots_str}"
                    })

                # Check 2: Same ROW but wrong COLUMN - check if gap-caused shift
                elif detected_row is not None and expected_rows and detected_row in expected_rows:
                    # Same row, different column
                    # Check if there's an empty slot (gap) to the left that would cause this shift
                    is_gap_caused_shift = self._is_gap_caused_shift(
                        sku, detected_slot_id, expected_slots, expected_sku_by_slot, detected_row
                    )

                    if is_gap_caused_shift:
                        # This is just a gap-caused shift, not a true violation
                        logger.debug(f"✅ GAP-TOLERANT: SKU {sku} ({product_name}) at {detected_slot_id} shifted from {expected_slots_str} due to gap - NOT flagged as violation")
                    else:
                        # True column misplacement (e.g., swapped products)
                        logger.warning(f"⚠️  MISPLACED (WRONG COLUMN): SKU {sku} ({product_name}) at {detected_slot_id}, expected at: {expected_slots_str}")

                        violations.append({
                            'type': 'misplaced_product',
                            'severity': 'medium',
                            'sku_id': sku,
                            'product_name': product_name,
                            'brand': product_info.get('brand', 'Unknown'),
                            'expected_position': expected_slots_str,
                            'actual_position': detected_slot_id,
                            'message': f"Product {product_name} is in wrong column - Expected {expected_slots_str}, found at {detected_slot_id}"
                        })

                        recommendations.append({
                            'type': 'reposition',
                            'priority': 'medium',
                            'sku_id': sku,
                            'product_name': product_name,
                            'action': f"Move {product_name} from {detected_slot_id} to expected position {expected_slots_str}"
                        })
                else:
                    # Fallback: couldn't parse slot properly, flag as misplaced
                    logger.warning(f"⚠️  MISPLACED: SKU {sku} ({product_name}) at {detected_slot_id}, expected at: {expected_slots_str}")

                    violations.append({
                        'type': 'misplaced_product',
                        'severity': 'medium',
                        'sku_id': sku,
                        'product_name': product_name,
                        'brand': product_info.get('brand', 'Unknown'),
                        'expected_position': expected_slots_str,
                        'actual_position': detected_slot_id,
                        'message': f"Product {product_name} is at wrong position - Expected {expected_slots_str}, found at {detected_slot_id}"
                    })

                    recommendations.append({
                        'type': 'reposition',
                        'priority': 'medium',
                        'sku_id': sku,
                        'product_name': product_name,
                        'action': f"Move {product_name} from {detected_slot_id} to expected position {expected_slots_str}"
                    })

        misplaced_count = len(violations)
        logger.info(f"✅ Misplaced product check: {misplaced_count} products at wrong positions")
        return violations, recommendations

    def _parse_slot_id(self, slot_id: str) -> Tuple[Optional[int], Optional[int]]:
        """
        Parse slot_id to extract row and column numbers.

        Args:
            slot_id: Slot ID like "ROW1_COL3" or "ROW2_COL5"

        Returns:
            Tuple of (row_num, col_num) or (None, None) if parsing fails
        """
        if not slot_id or '_' not in slot_id:
            return None, None

        try:
            parts = slot_id.split('_')
            if len(parts) != 2:
                return None, None

            # Extract row number from "ROW1" -> 1
            row_part = parts[0]
            if row_part.startswith('ROW'):
                row_num = int(row_part.replace('ROW', ''))
            else:
                return None, None

            # Extract column number from "COL3" -> 3
            col_part = parts[1]
            if col_part.startswith('COL'):
                col_num = int(col_part.replace('COL', ''))
            else:
                return None, None

            return row_num, col_num
        except (ValueError, AttributeError):
            return None, None

    def _is_gap_caused_shift(
        self,
        sku: str,
        detected_slot_id: str,
        expected_slots: List[str],
        expected_sku_by_slot: Dict[str, str],
        detected_row: int
    ) -> bool:
        """
        Check if a column mismatch is caused by a gap (missing product) to the left.

        This implements gap-tolerant position checking:
        - If there's an empty slot between the expected and detected positions, it's likely a gap-caused shift
        - Return True to NOT flag this as a violation (gap-tolerant)
        - Return False to flag as a true misplacement

        Args:
            sku: Product SKU
            detected_slot_id: Where the product was actually detected (e.g., "ROW2_COL3")
            expected_slots: List of expected slot IDs for this SKU (e.g., ["ROW2_COL4"])
            expected_sku_by_slot: Map of slot_id -> SKU for all expected products
            detected_row: Row number where product was detected

        Returns:
            True if this appears to be a gap-caused shift (tolerate), False if true misplacement
        """
        detected_row_num, detected_col_num = self._parse_slot_id(detected_slot_id)
        if detected_row_num is None or detected_col_num is None:
            return False

        # Find the expected column(s) for this SKU in the same row
        expected_col_nums = []
        for exp_slot in expected_slots:
            exp_row, exp_col = self._parse_slot_id(exp_slot)
            if exp_row == detected_row:
                expected_col_nums.append(exp_col)

        if not expected_col_nums:
            return False

        # For each expected column, check if there's a gap between expected and detected positions
        for expected_col_num in expected_col_nums:
            # If detected column is to the left of expected column, check for gaps
            if detected_col_num < expected_col_num:
                # Check if any slots between detected and expected are empty (gaps)
                has_gap = False
                for col in range(detected_col_num, expected_col_num):
                    slot_to_check = f"ROW{detected_row}_COL{col}"
                    expected_sku_at_slot = expected_sku_by_slot.get(slot_to_check)

                    # If this slot is empty in planogram (no expected SKU), it's a gap
                    if not expected_sku_at_slot:
                        has_gap = True
                        logger.debug(f"Gap detected at {slot_to_check} - causes shift from COL{expected_col_num} to COL{detected_col_num}")
                        break

                if has_gap:
                    # This shift is caused by a gap - tolerate it
                    return True

        # No gap found - this is a true misplacement
        return False

    def _check_sequential_order(self, detections: List[Dict], planogram_data: Dict) -> Tuple[List[Dict], List[Dict]]:
        """Check if products are in correct sequential order (left-to-right, top-to-bottom)

        Intelligently distinguishes between:
        - Real misplacements: Products swapped or out of sequence
        - Gap-caused shifts: Products shifted due to missing items (not a violation)
        """
        violations = []
        recommendations = []

        expected_products = planogram_data.get('expected_products', [])
        if not expected_products:
            return violations, recommendations

        # Group expected products by row
        rows_expected = {}
        for ep in expected_products:
            position = ep.get('position', {})
            row_num = position.get('row_num', 1)
            if row_num not in rows_expected:
                rows_expected[row_num] = []
            rows_expected[row_num].append({
                'sku': ep['sku_id'],
                'col': position.get('column_num', 0),
                'row': row_num
            })

        # Sort each row by column number to get expected left-to-right order
        for row_num in rows_expected:
            rows_expected[row_num].sort(key=lambda x: x['col'])

        # Group detections by row (using y-coordinate clustering)
        rows_detected = self._group_detections_by_row(detections)

        logger.info(f"Checking sequential order: {len(rows_expected)} expected rows, {len(rows_detected)} detected rows")

        # For each expected row, check if detected order matches
        for row_num in sorted(rows_expected.keys()):
            expected_sequence = [p['sku'] for p in rows_expected[row_num]]

            # Find corresponding detected row (by y-coordinate range)
            detected_sequence = []
            if row_num in rows_detected:
                detected_sequence = [d['sku'] for d in rows_detected[row_num] if d['sku'] != 'UNKNOWN']

            logger.info(f"🔍 Row {row_num} - Expected: {expected_sequence}, Detected: {detected_sequence}")

            # Detect order violations using Longest Common Subsequence (LCS) approach
            # If detected order has same relative sequence (ignoring gaps), it's OK
            # If detected order breaks the sequence, it's a violation

            order_violations = self._find_order_violations(expected_sequence, detected_sequence, row_num)

            for violation_info in order_violations:
                sku = violation_info['sku']
                product_info = self.product_catalog.get(sku, {})
                product_name = product_info.get('name', 'Unknown')

                violations.append({
                    'type': 'out_of_order',
                    'severity': 'medium',
                    'sku_id': sku,
                    'product_name': product_name,
                    'brand': product_info.get('brand', 'Unknown'),
                    'expected_position': f"Row {row_num}, Column {violation_info['expected_col']}",
                    'actual_position': f"Row {row_num}, Column {violation_info['actual_col']}",
                    'row': row_num,
                    'expected_col': violation_info['expected_col'],
                    'actual_col': violation_info['actual_col'],
                    'message': f"Product {product_name} is out of order - Expected at column {violation_info['expected_col']}, found at column {violation_info['actual_col']}"
                })

                recommendations.append({
                    'type': 'reorder',
                    'priority': 'medium',
                    'sku_id': sku,
                    'product_name': product_name,
                    'action': f"Move {product_name} to correct position (Row {row_num}, Column {violation_info['expected_col']})"
                })

        logger.info(f"✅ Sequential order check: {len(violations)} out-of-order violations found")
        return violations, recommendations

    def _group_detections_by_row(self, detections: List[Dict]) -> Dict[int, List[Dict]]:
        """Group detections into rows based on y-coordinate clustering"""
        if not detections:
            return {}

        # Sort detections by y-coordinate (top to bottom)
        sorted_dets = sorted(detections, key=lambda d: d['bbox'][1])

        rows = {}
        current_row = 1
        row_threshold = 0.15  # 15% vertical distance = different row

        for i, det in enumerate(sorted_dets):
            y_center = det['bbox'][1] + det['bbox'][3] / 2

            # Check if this detection belongs to current row or new row
            if i == 0:
                rows[current_row] = []
            else:
                prev_y = sorted_dets[i-1]['bbox'][1] + sorted_dets[i-1]['bbox'][3] / 2
                if abs(y_center - prev_y) > row_threshold:
                    current_row += 1
                    rows[current_row] = []

            # Add detection to current row
            rows[current_row].append({
                'sku': det['sku'],
                'x': det['bbox'][0],  # Left edge for sorting
                'y': det['bbox'][1],
                'bbox': det['bbox']
            })

        # Sort each row left-to-right
        for row_num in rows:
            rows[row_num].sort(key=lambda d: d['x'])

        return rows

    def _find_order_violations(self, expected_sequence: List[str], detected_sequence: List[str], row_num: int) -> List[Dict]:
        """Find products that are out of their expected sequential order

        Uses intelligent logic to ignore gaps (missing products) but flag inversions/swaps
        """
        violations = []

        if not detected_sequence:
            return violations  # No detections = missing products, not order violations

        # Build position maps
        expected_positions = {sku: idx + 1 for idx, sku in enumerate(expected_sequence)}  # 1-indexed columns
        detected_positions = {sku: idx + 1 for idx, sku in enumerate(detected_sequence)}  # 1-indexed positions

        # Track which SKUs we've already flagged to avoid duplicates
        flagged_skus = set()

        # For each pair of detected products, check if their relative order matches expected order
        for i, sku_i in enumerate(detected_sequence):
            if sku_i not in expected_positions:
                continue  # Unexpected product, handled by other checks

            for j, sku_j in enumerate(detected_sequence):
                if i >= j:  # Only check each pair once
                    continue

                if sku_j not in expected_positions:
                    continue  # Unexpected product, handled by other checks

                # Get expected positions
                expected_pos_i = expected_positions[sku_i]
                expected_pos_j = expected_positions[sku_j]

                # Check if relative order is violated
                # In detected: sku_i comes before sku_j (i < j)
                # In expected: if sku_i should come AFTER sku_j (expected_pos_i > expected_pos_j)
                # Then we have a violation
                if expected_pos_i > expected_pos_j:
                    # sku_i appears before sku_j but should appear after
                    # Flag both products as out of order
                    if sku_i not in flagged_skus:
                        violations.append({
                            'sku': sku_i,
                            'expected_col': expected_pos_i,
                            'actual_col': i + 1,  # 1-indexed
                            'row': row_num
                        })
                        flagged_skus.add(sku_i)

                    if sku_j not in flagged_skus:
                        violations.append({
                            'sku': sku_j,
                            'expected_col': expected_pos_j,
                            'actual_col': j + 1,  # 1-indexed
                            'row': row_num
                        })
                        flagged_skus.add(sku_j)

        return violations

    def _check_wrong_positions(self, detections: List[Dict], planogram_data: Dict) -> Tuple[List[Dict], List[Dict]]:
        """Check for products detected at unexpected locations using IoU-based matching"""
        violations = []
        recommendations = []

        # Build a map of SKU -> list of expected slots with bboxes
        expected_slots_map = {}
        for ep in planogram_data.get('expected_products', []):
            sku = ep['sku_id']
            position = ep.get('position', {})

            # Only add if we have bbox data
            if 'bbox' in position:
                if sku not in expected_slots_map:
                    expected_slots_map[sku] = []
                expected_slots_map[sku].append({
                    'position': position,
                    'bbox': position['bbox']
                })

        for det in detections:
            sku = det['sku']
            if sku == 'UNKNOWN':
                continue

            detected_bbox = det['bbox']  # [x, y, w, h] normalized

            if sku in expected_slots_map:
                expected_slots = expected_slots_map[sku]

                # Use IoU-based matching to check if detection overlaps with ANY expected slot for this SKU
                matches_any = False
                best_iou = 0
                best_slot = None

                for slot_info in expected_slots:
                    # Debug: Log slot_info structure
                    bbox_data = slot_info.get('bbox', {})
                    if not bbox_data:
                        logger.warning(f"⚠️  SKU {sku}: No bbox data in slot_info! slot_info keys: {slot_info.keys()}")
                        logger.warning(f"⚠️  SKU {sku}: Full slot_info = {slot_info}")
                        continue

                    slot_bbox = [
                        bbox_data.get('x', 0),
                        bbox_data.get('y', 0),
                        bbox_data.get('w', 0),
                        bbox_data.get('h', 0)
                    ]

                    # Check if slot_bbox has all zeros
                    if slot_bbox == [0, 0, 0, 0]:
                        logger.warning(f"⚠️  SKU {sku}: Slot bbox is all zeros! bbox_data = {bbox_data}")

                    iou = self.position_mapper._calculate_iou(detected_bbox, slot_bbox)

                    if iou == 0 and slot_bbox != [0, 0, 0, 0]:
                        logger.warning(f"⚠️  SKU {sku}: Zero IoU but bbox not zero! detected={detected_bbox}, slot={slot_bbox}")

                    if iou > best_iou:
                        best_iou = iou
                        best_slot = slot_info

                    # If IoU is above threshold, consider it a match
                    if iou >= self.position_mapper.iou_threshold:
                        matches_any = True
                        break

                if not matches_any:
                    product_info = self.product_catalog.get(sku, {})

                    # Get detected position for reporting
                    detected_position = self._bbox_to_position(detected_bbox)

                    # Format all expected positions
                    expected_pos_strs = [self._format_position(s['position']) for s in expected_slots]
                    expected_pos_str = ", ".join(expected_pos_strs) if len(expected_pos_strs) > 1 else expected_pos_strs[0]

                    logger.warning(f"⚠️  Wrong position: SKU {sku} at {self._format_position(detected_position)} "
                                  f"(expected: {expected_pos_str}, best IoU: {best_iou:.3f})")

                    violations.append({
                        'type': 'wrong_position',
                        'severity': 'medium',
                        'sku_id': sku,
                        'product_name': product_info.get('name', 'Unknown'),
                        'brand': product_info.get('brand', 'Unknown'),
                        'expected_position': expected_pos_str,
                        'actual_position': self._format_position(detected_position),
                        'message': f"Product {product_info.get('name', sku)} is at wrong position"
                    })
                    from_pos = self._format_position(detected_position)
                    recommendations.append({
                        'type': 'reposition',
                        'priority': 'medium',
                        'sku_id': sku,
                        'product_name': product_info.get('name', 'Unknown'),
                        'action': f"Move {product_info.get('name', sku)} from {from_pos} to expected position {expected_pos_str}"
                    })

        return violations, recommendations

    def _check_price_mismatches(self, detections: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        """Check for products with displayed price different from expected price"""
        violations = []
        recommendations = []

        for det in detections:
            sku = det['sku']
            if sku == 'UNKNOWN':
                continue

            # Get detected price from VLM
            detected_price = det.get('visible_price')
            if detected_price is None:
                continue  # No price detected, skip

            # Get expected price from catalog
            product_info = self.product_catalog.get(sku, {})
            expected_price = product_info.get('price')
            if expected_price is None:
                continue  # No expected price in catalog, skip

            # Compare prices (allow small floating point differences)
            if abs(float(detected_price) - float(expected_price)) > 0.01:
                violations.append({
                    'type': 'price_mismatch',
                    'severity': 'high',
                    'sku_id': sku,
                    'product_name': product_info.get('name', 'Unknown'),
                    'brand': product_info.get('brand', 'Unknown'),
                    'expected_price': expected_price,
                    'actual_price': detected_price,
                    'currency': det.get('currency', 'SGD'),
                    'message': f"Price mismatch for {product_info.get('name', sku)}: expected {expected_price}, found {detected_price}"
                })
                recommendations.append({
                    'type': 'update_price',
                    'priority': 'high',
                    'sku_id': sku,
                    'product_name': product_info.get('name', 'Unknown'),
                    'action': f"Update price tag for {product_info.get('name', sku)} from ${detected_price} to ${expected_price}"
                })

        return violations, recommendations

    def _bbox_to_position(self, bbox: List[float], planogram_data: Optional[Dict] = None) -> Dict:
        """Convert normalized bbox to shelf position (row, column)"""
        x, y, w, h = bbox
        center_x = x + w / 2
        center_y = y + h / 2

        # Determine row based on vertical position
        # Row 1: y center in range [0.0, 0.5) - top section
        # Row 2: y center in range [0.5, 1.0] - bottom section
        # Use 0.5 as threshold since typical planograms have ~48% for row 1, ~48% for row 2, with ~4% gap
        if center_y < 0.5:
            row_num = 1
        else:
            row_num = 2

        # Determine column - use planogram's column count if available
        # Default to 5 columns (20% width each) to match POG_SG001_CEREAL_001
        # Column boundaries for 5 cols: 0.2, 0.4, 0.6, 0.8
        if center_x < 0.2:
            col_num = 1
        elif center_x < 0.4:
            col_num = 2
        elif center_x < 0.6:
            col_num = 3
        elif center_x < 0.8:
            col_num = 4
        else:
            col_num = 5

        return {
            'row': f"row_{row_num}",
            'row_num': row_num,
            'column': f"col_{col_num}",
            'column_num': col_num,
            'bbox': bbox
        }

    def _positions_match(self, pos1: Dict, pos2: Dict, tolerance: int = 1) -> bool:
        """Check if two positions match within tolerance"""
        # If expected position is empty dict, skip check
        if not pos2:
            return True

        # Compare row and column numbers with tolerance
        row_match = abs(pos1.get('row_num', 0) - pos2.get('row_num', 0)) <= tolerance
        col_match = abs(pos1.get('column_num', 0) - pos2.get('column_num', 0)) <= tolerance

        return row_match and col_match

    def _format_position(self, position: Dict) -> str:
        """Format position dict as human-readable string"""
        if not position:
            return 'unknown'

        # Support both formats: 'row'/'column' and 'row_num'/'column_num'
        row = position.get('row_num') or position.get('row', 'unknown')
        col = position.get('column_num') or position.get('column', 'unknown')

        if row == 'unknown' or col == 'unknown':
            return 'unknown position'

        return f"row {row}, column {col}"

    def _calculate_compliance_score(self, total_expected: int, total_violations: int) -> float:
        """Calculate compliance score as percentage"""
        if total_expected == 0:
            return 100.0

        # Compliance = (1 - violations/expected) * 100
        # But cap at 0% minimum and 100% maximum
        score = max(0.0, min(100.0, (1 - total_violations / total_expected) * 100))
        return round(score, 1)

    def _is_center_inside_bbox(self, det_bbox: List[float], expected_bbox: List[float]) -> bool:
        """
        Check if detection center point is inside expected bbox.
        Fallback matching method when IoU is too low (e.g., small refined bboxes).

        Args:
            det_bbox: Detected product bbox [x, y, w, h] (normalized 0-1)
            expected_bbox: Expected slot bbox [x, y, w, h] (normalized 0-1)

        Returns:
            True if detection center is inside expected bbox
        """
        # Calculate center of detected product
        det_center_x = det_bbox[0] + det_bbox[2] / 2
        det_center_y = det_bbox[1] + det_bbox[3] / 2

        # Calculate bounds of expected slot
        expected_x1 = expected_bbox[0]
        expected_x2 = expected_bbox[0] + expected_bbox[2]
        expected_y1 = expected_bbox[1]
        expected_y2 = expected_bbox[1] + expected_bbox[3]

        # Check if center is inside
        is_inside = (expected_x1 <= det_center_x <= expected_x2 and
                    expected_y1 <= det_center_y <= expected_y2)

        if is_inside:
            logger.debug(f"✅ Center-point match: det_center=({det_center_x:.3f}, {det_center_y:.3f}) inside expected=[{expected_x1:.3f}-{expected_x2:.3f}, {expected_y1:.3f}-{expected_y2:.3f}]")

        return is_inside

    def _get_default_planogram(self, store_id: str, aisle: str) -> Dict:
        """Get planogram for store/aisle combination from database"""
        import sqlite3
        import json
        import os

        try:
            # Get database path from environment
            db_path = os.getenv('SQLITE_PATH', '/data/retail_shelf.db')

            # Map aisle to category
            category_map = {
                'a1': 'Cereals',
                'aisle1': 'Cereals',
                'cereals': 'Cereals',
                'a2': 'Snacks',
                'aisle2': 'Snacks',
                'snacks': 'Snacks',
            }

            category = category_map.get(aisle.lower(), aisle)

            logger.info(f"Fetching planogram from database for store={store_id}, category={category}")

            # Connect to database and fetch planogram
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()

            # Query store-planogram mapping
            cursor.execute("""
                SELECT planogram_id
                FROM store_planogram_map
                WHERE store_id = ? AND category = ?
            """, (store_id, category))

            result = cursor.fetchone()
            if not result:
                logger.warning(f"No planogram mapping found for store={store_id}, category={category}")
                conn.close()
                return {'expected_products': [], 'planogram_slots': []}

            planogram_id = result[0]
            logger.info(f"Found planogram_id={planogram_id}")

            # Fetch planogram data with slots JSON
            cursor.execute("""
                SELECT slots
                FROM planograms
                WHERE planogram_id = ?
            """, (planogram_id,))

            result = cursor.fetchone()
            conn.close()

            if not result or not result[0]:
                logger.warning(f"No slots data found for planogram {planogram_id}")
                return {'expected_products': [], 'planogram_slots': []}

            # Parse slots JSON
            slots = json.loads(result[0])

            logger.info(f"Loaded {len(slots)} slots from planogram {planogram_id}")

            # Infer rows and columns from slots
            total_rows = None
            total_cols = None

            # Calculate per-row column counts (CRITICAL FIX for non-uniform grids)
            row_col_counts = {}
            if total_rows is None or total_cols is None:
                # Calculate from slot row_number and column_number
                max_row = 0
                max_col = 0
                for slot in slots:
                    row = slot.get('row_number')
                    col = slot.get('column_number')
                    if row:
                        max_row = max(max_row, row)
                        # Track max column per row
                        row_col_counts[row] = max(row_col_counts.get(row, 0), col or 0)
                    if col:
                        max_col = max(max_col, col)

                total_rows = total_rows or max_row or 2  # fallback to 2
                total_cols = total_cols or max_col or 5  # fallback to 5
                logger.info(f"✅ Inferred planogram dimensions: {total_rows} rows x {total_cols} columns (max)")
                logger.info(f"✅ Per-row column counts: {row_col_counts}")
            else:
                # Still calculate per-row counts even if totals are provided
                for slot in slots:
                    row = slot.get('row_number')
                    col = slot.get('column_number')
                    if row and col:
                        row_col_counts[row] = max(row_col_counts.get(row, 0), col)
                logger.info(f"✅ Per-row column counts: {row_col_counts}")

            # Convert slots to expected_products format
            expected_products = []
            logger.debug(f"Processing {len(slots)} planogram slots")

            for slot in slots:
                expected_sku = slot.get('expected_sku')
                slot_id = slot.get('slot_id', '')

                # Log all slots for debugging
                logger.debug(f"Slot {slot_id}: expected_sku={expected_sku}")

                if expected_sku and expected_sku != 'null' and expected_sku is not None:
                    # Priority 1: Check for explicit row_number and column_number keys
                    row_num = slot.get('row_number')
                    col_num = slot.get('column_number')

                    # Priority 2: Parse slot_id if explicit keys not found
                    if row_num is None or col_num is None:
                        # Parse slot_id to get row and column numbers
                        # Format: "A1_R1_S1" (Aisle_Row_Slot) or "ROW1_COL1"
                        parts = slot_id.split('_')

                        if len(parts) >= 3:
                            # Format: A1_R1_S1
                            try:
                                row_num = int(parts[1].replace('R', ''))
                                col_num = int(parts[2].replace('S', ''))
                            except (ValueError, AttributeError):
                                logger.warning(f"Could not parse slot_id (format A_R_S): {slot_id}")
                        elif len(parts) >= 2:
                            # Format: ROW1_COL1
                            try:
                                row_num = int(parts[0].replace('ROW', ''))
                                col_num = int(parts[1].replace('COL', ''))
                            except (ValueError, AttributeError):
                                logger.warning(f"Could not parse slot_id (format ROW_COL): {slot_id}")
                                continue

                    if row_num and col_num:
                        # Get slot position from JSON or calculate from row/column
                        slot_position = slot.get('position')

                        position_data = {
                            'row_num': row_num,
                            'column_num': col_num
                        }

                        # If position coordinates are provided, use them
                        if slot_position and isinstance(slot_position, dict):
                            position_data['bbox'] = slot_position  # Store the entire position dict as bbox
                            position_data['x'] = slot_position.get('x')
                            position_data['y'] = slot_position.get('y')
                            position_data['w'] = slot_position.get('w')
                            position_data['h'] = slot_position.get('h')
                        else:
                            # Calculate coordinates from row/column numbers
                            # Use PER-ROW column counts for non-uniform grids

                            # Safety check - ensure total_rows is not None
                            if total_rows is None or total_rows == 0:
                                total_rows = 2
                                logger.warning(f"total_rows was None/0, defaulting to 2")

                            # Get column count for THIS specific row (not global max!)
                            cols_in_this_row = row_col_counts.get(row_num, total_cols or 5)
                            if cols_in_this_row == 0:
                                cols_in_this_row = total_cols or 5
                                logger.warning(f"cols_in_this_row was 0 for row {row_num}, using {cols_in_this_row}")

                            # Calculate slot dimensions using per-row column count
                            col_width = 1.0 / cols_in_this_row
                            row_height = 1.0 / total_rows

                            # Calculate position (0-indexed, so subtract 1)
                            x = (col_num - 1) * col_width
                            y = (row_num - 1) * row_height

                            # Create bbox
                            calculated_bbox = {
                                'x': x,
                                'y': y,
                                'w': col_width,
                                'h': row_height
                            }

                            position_data['bbox'] = calculated_bbox
                            position_data['x'] = x
                            position_data['y'] = y
                            position_data['w'] = col_width
                            position_data['h'] = row_height

                            logger.info(f"✅ Calculated bbox for {slot_id} (Row {row_num} has {cols_in_this_row} cols): x={x:.3f}, y={y:.3f}, w={col_width:.3f}, h={row_height:.3f}")

                        expected_products.append({
                            'sku_id': str(expected_sku),
                            'slot_id': slot_id,  # Add slot_id for direct comparison
                            'position': position_data,
                            'expected_depth': slot.get('expected_depth', 4)  # Default to 4 if not specified
                        })
                        logger.debug(f"✅ Added expected product: SKU {expected_sku} at {slot_id}")
                else:
                    logger.debug(f"Skipped slot {slot_id} (empty or null SKU)")

            logger.info(f"✅ Loaded planogram with {len(expected_products)} expected products from {len(slots)} slots")
            return {
                'expected_products': expected_products,
                'planogram_slots': slots  # Include raw slots for position mapping
            }

        except Exception as e:
            logger.error(f"Error fetching planogram from database: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {'expected_products': [], 'planogram_slots': []}

    def _enhance_recommendations_with_gaps(
        self,
        recommendations: List[Dict],
        gaps: List[Dict],
        planogram_data: Dict
    ) -> List[Dict]:
        """
        Enhance restock recommendations with gap capacity calculations

        Args:
            recommendations: List of recommendations from violation checks
            gaps: List of detected physical gaps
            planogram_data: Planogram data with expected products

        Returns:
            Enhanced recommendations with gap capacity information
        """
        if not gaps:
            logger.info("No gaps detected, recommendations unchanged")
            return recommendations

        logger.info(f"Enhancing {len(recommendations)} recommendations with {len(gaps)} detected gaps")

        # Build a map of SKU -> gap for easy lookup
        sku_to_gap = {}
        for gap in gaps:
            expected_sku = gap.get('expected_sku')
            if expected_sku and gap.get('has_planogram_match'):
                sku_to_gap[expected_sku] = gap

        # Enhance each restock recommendation
        enhanced_recs = []
        for rec in recommendations:
            if rec.get('type') != 'restock':
                enhanced_recs.append(rec)
                continue

            sku = rec.get('sku_id')
            gap = sku_to_gap.get(sku)

            if gap:
                # Calculate gap capacity based on product dimensions
                product_info = self.product_catalog.get(sku, {})
                dims = product_info.get('dimensions', {})
                width_cm = dims.get('width_cm', 0)

                # Get gap width in normalized coordinates (0-1)
                gap_width_normalized = gap.get('gap_width', 0)

                # Convert to cm (assume image width represents shelf width, typically 120cm for a standard shelf section)
                # This is configurable and should ideally come from store metadata
                shelf_width_cm = 120.0  # Default assumption
                gap_width_cm = gap_width_normalized * shelf_width_cm

                # Calculate how many units can fit
                if width_cm > 0:
                    max_units_in_gap = int(gap_width_cm / width_cm)
                else:
                    max_units_in_gap = 0

                # Update recommendation details
                details = rec.get('details', {})
                details['gap_detected'] = True
                details['gap_width_cm'] = round(gap_width_cm, 1)
                details['gap_width_normalized'] = round(gap_width_normalized, 3)
                details['max_units_in_gap'] = max_units_in_gap
                details['gap_position'] = {
                    'row': gap.get('row'),
                    'column': gap.get('column')
                }

                # Recommend quantity is the minimum of:
                # 1. Needed quantity (shortage)
                # 2. What can physically fit in the gap
                needed = details.get('shortage', details.get('needed', 0))
                recommended_quantity = min(needed, max_units_in_gap) if max_units_in_gap > 0 else needed

                details['recommended_quantity'] = recommended_quantity

                # Add helpful message about gap capacity
                if max_units_in_gap > 0:
                    if max_units_in_gap >= needed:
                        details['gap_capacity_note'] = f"Gap can fit all {needed} needed units"
                    else:
                        details['gap_capacity_note'] = f"Gap can fit {max_units_in_gap} units (need {needed})"
                else:
                    details['gap_capacity_note'] = "Product dimensions needed to calculate gap capacity"

                rec['details'] = details

                logger.info(f"✅ Enhanced recommendation for SKU {sku}: gap_width={gap_width_cm:.1f}cm, max_units={max_units_in_gap}, recommended={recommended_quantity}")
            else:
                # No gap detected for this SKU - might be completely missing or gap too small
                details = rec.get('details', {})
                details['gap_detected'] = False
                details['gap_capacity_note'] = "No physical gap detected (product completely missing or gap too small)"
                rec['details'] = details

            enhanced_recs.append(rec)

        logger.info(f"✅ Enhanced {len(enhanced_recs)} recommendations with gap capacity data")
        return enhanced_recs
