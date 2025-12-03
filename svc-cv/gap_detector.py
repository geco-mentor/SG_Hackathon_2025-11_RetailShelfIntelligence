"""
Physical Gap Detection Module

Analyzes shelf images to detect physical empty spaces between products
"""
import logging
from typing import List, Dict, Tuple

logger = logging.getLogger(__name__)


class GapDetector:
    """Detects physical gaps/empty spaces on shelves"""

    def __init__(self, config: Dict = None):
        """
        Initialize gap detector

        Args:
            config: Configuration dict with gap detection settings
        """
        config = config or {}
        self.min_gap_width = config.get('min_gap_width', 0.05)  # 5% of image width
        self.row_height_threshold = config.get('row_height_threshold', 0.15)  # For grouping into rows

        logger.info(f"GapDetector initialized: min_gap_width={self.min_gap_width}, "
                   f"row_height_threshold={self.row_height_threshold}")

    def detect_gaps(
        self,
        detections: List[Dict],
        planogram_data: Dict = None,
        image_shape: Tuple[int, int] = None
    ) -> List[Dict]:
        """
        Detect physical gaps between products on the shelf

        Args:
            detections: List of detection dicts with 'bbox' [x, y, w, h] normalized
            planogram_data: Optional planogram data to identify expected products in gaps
            image_shape: Optional (height, width) for better gap analysis

        Returns:
            List of gap dicts with position, size, row information, and expected SKU
        """
        if not detections:
            logger.warning("No detections provided for gap analysis")
            return []

        # Group detections by row based on vertical position
        rows = self._group_into_rows(detections)

        logger.info(f"Grouped {len(detections)} detections into {len(rows)} rows")

        # Find gaps within each row
        # Assign actual row numbers based on vertical position (1=top, 2=bottom)
        all_gaps = []
        for row_detections in rows:
            # Determine actual row number from vertical position
            avg_y = sum(self._get_center_y(d['bbox']) for d in row_detections) / len(row_detections)
            actual_row_num = 1 if avg_y < 0.5 else 2

            row_gaps = self._find_gaps_in_row(row_detections, actual_row_num)
            all_gaps.extend(row_gaps)

        # Match gaps to expected products from planogram
        if planogram_data:
            all_gaps = self._match_gaps_to_planogram(all_gaps, planogram_data)

        logger.info(f"✅ Detected {len(all_gaps)} physical gaps on shelf")

        return all_gaps

    def _group_into_rows(self, detections: List[Dict]) -> List[List[Dict]]:
        """
        Group detections into horizontal rows based on vertical position

        Args:
            detections: List of detection dicts

        Returns:
            List of rows, where each row is a list of detections
        """
        if not detections:
            return []

        # Sort by vertical center position
        sorted_dets = sorted(detections, key=lambda d: self._get_center_y(d['bbox']))

        # Group into rows using vertical clustering
        rows = []
        current_row = [sorted_dets[0]]
        current_row_y = self._get_center_y(sorted_dets[0]['bbox'])

        for det in sorted_dets[1:]:
            det_y = self._get_center_y(det['bbox'])

            # Check if this detection is in the same row
            if abs(det_y - current_row_y) < self.row_height_threshold:
                current_row.append(det)
            else:
                # Start new row
                rows.append(current_row)
                current_row = [det]
                current_row_y = det_y

        # Add the last row
        if current_row:
            rows.append(current_row)

        return rows

    def _find_gaps_in_row(self, row_detections: List[Dict], row_num: int) -> List[Dict]:
        """
        Find horizontal gaps within a single row

        Args:
            row_detections: List of detections in this row
            row_num: Row number (1-indexed)

        Returns:
            List of gap dicts
        """
        if len(row_detections) < 2:
            logger.debug(f"Row {row_num} has only {len(row_detections)} detection(s), no gaps to find")
            return []

        # Sort detections left to right by horizontal position
        sorted_dets = sorted(row_detections, key=lambda d: d['bbox'][0])

        # Log the products in this row for debugging
        logger.debug(f"Row {row_num} products (left to right): " +
                    ", ".join([f"{d.get('sku', 'UNKNOWN')} at x={d['bbox'][0]:.2f}" for d in sorted_dets]))

        gaps = []

        # Check gaps between consecutive products
        for i in range(len(sorted_dets) - 1):
            current_det = sorted_dets[i]
            next_det = sorted_dets[i + 1]

            # Get bounding boxes
            curr_bbox = current_det['bbox']  # [x, y, w, h]
            next_bbox = next_det['bbox']

            # Calculate gap
            curr_right_edge = curr_bbox[0] + curr_bbox[2]  # x + width
            next_left_edge = next_bbox[0]

            gap_width = next_left_edge - curr_right_edge

            # Check if gap is significant
            if gap_width >= self.min_gap_width:
                # Calculate gap center position
                gap_center_x = (curr_right_edge + next_left_edge) / 2
                gap_center_y = (self._get_center_y(curr_bbox) + self._get_center_y(next_bbox)) / 2

                # Determine column position
                col_num = self._position_to_column(gap_center_x)

                gap_info = {
                    'type': 'physical_gap',
                    'row': row_num,
                    'column': col_num,
                    'position': {
                        'row_num': row_num,
                        'column_num': col_num,
                        'center_x': gap_center_x,
                        'center_y': gap_center_y
                    },
                    'gap_width': gap_width,
                    'gap_bbox': [curr_right_edge, gap_center_y - 0.1, gap_width, 0.2],  # Approximate bbox
                    'between_skus': {
                        'left': current_det.get('sku', 'UNKNOWN'),
                        'right': next_det.get('sku', 'UNKNOWN')
                    },
                    'severity': 'high' if gap_width > 0.15 else 'medium'
                }

                gaps.append(gap_info)
                logger.debug(f"Gap detected in row {row_num}, col {col_num}: "
                           f"width={gap_width:.3f} (between {gap_info['between_skus']['left']} and {gap_info['between_skus']['right']})")

        return gaps

    def _get_center_y(self, bbox: List[float]) -> float:
        """Get vertical center of bounding box"""
        return bbox[1] + bbox[3] / 2

    def _position_to_column(self, center_x: float) -> int:
        """Convert horizontal position to column number (1-5)"""
        # Default to 5 columns (20% width each) to match POG_SG001_CEREAL_001
        # Column boundaries: 0.2, 0.4, 0.6, 0.8
        if center_x < 0.2:
            return 1
        elif center_x < 0.4:
            return 2
        elif center_x < 0.6:
            return 3
        elif center_x < 0.8:
            return 4
        else:
            return 5

    def _match_gaps_to_planogram(self, gaps: List[Dict], planogram_data: Dict) -> List[Dict]:
        """
        Match detected gaps to expected products from planogram using IoU-based spatial matching

        Args:
            gaps: List of detected gap dicts
            planogram_data: Planogram data with expected products

        Returns:
            Updated gaps list with expected SKU information
        """
        expected_products = planogram_data.get('expected_products', [])

        if not expected_products:
            logger.debug("No expected products in planogram data")
            return gaps

        # Match each gap to expected product using spatial overlap
        for gap in gaps:
            gap_bbox = gap['gap_bbox']  # [x, y, w, h] approximate bbox of the gap
            best_match = None
            best_iou = 0

            # Check overlap with all expected product slots
            for ep in expected_products:
                position = ep.get('position', {})
                slot_bbox_dict = position.get('bbox')

                if not slot_bbox_dict or not isinstance(slot_bbox_dict, dict):
                    continue

                # Convert slot bbox dict to list format
                slot_bbox = [
                    slot_bbox_dict['x'],
                    slot_bbox_dict['y'],
                    slot_bbox_dict['w'],
                    slot_bbox_dict['h']
                ]

                # Calculate IoU between gap and slot
                iou = self._calculate_iou(gap_bbox, slot_bbox)

                if iou > best_iou:
                    best_iou = iou
                    best_match = {
                        'sku_id': ep['sku_id'],
                        'position': position,
                        'iou': iou
                    }

            # Use a lower threshold for gaps (0.2) since gaps are approximate
            if best_match and best_iou >= 0.2:
                gap['expected_sku'] = best_match['sku_id']
                gap['has_planogram_match'] = True
                gap['match_iou'] = best_iou
                row = gap['position']['row_num']
                col = gap['position']['column_num']
                logger.debug(f"Gap at row {row}, col {col} matched to expected SKU {best_match['sku_id']} (IoU: {best_iou:.3f})")
            else:
                gap['expected_sku'] = None
                gap['has_planogram_match'] = False
                row = gap['position']['row_num']
                col = gap['position']['column_num']
                logger.debug(f"Gap at row {row}, col {col} has no planogram match (best IoU: {best_iou:.3f})")

        return gaps

    def _calculate_iou(self, bbox1: List[float], bbox2: List[float]) -> float:
        """Calculate IoU between two bboxes in [x, y, w, h] format"""
        # Convert to [x1, y1, x2, y2]
        x1_1, y1_1 = bbox1[0], bbox1[1]
        x2_1, y2_1 = bbox1[0] + bbox1[2], bbox1[1] + bbox1[3]

        x1_2, y1_2 = bbox2[0], bbox2[1]
        x2_2, y2_2 = bbox2[0] + bbox2[2], bbox2[1] + bbox2[3]

        # Calculate intersection
        x1_i = max(x1_1, x1_2)
        y1_i = max(y1_1, y1_2)
        x2_i = min(x2_1, x2_2)
        y2_i = min(y2_1, y2_2)

        if x2_i < x1_i or y2_i < y1_i:
            return 0.0

        intersection = (x2_i - x1_i) * (y2_i - y1_i)

        # Calculate union
        area1 = bbox1[2] * bbox1[3]
        area2 = bbox2[2] * bbox2[3]
        union = area1 + area2 - intersection

        if union <= 0:
            return 0.0

        return intersection / union

    def generate_gap_recommendations(self, gaps: List[Dict], product_catalog: Dict = None) -> List[Dict]:
        """
        Generate recommendations to fill detected gaps

        Args:
            gaps: List of gap dicts from detect_gaps()
            product_catalog: Optional product catalog to get product names

        Returns:
            List of recommendation dicts
        """
        recommendations = []

        for gap in gaps:
            row = gap['position']['row_num']
            col = gap['position']['column_num']
            width = gap['gap_width']
            expected_sku = gap.get('expected_sku')

            # Estimate how many products are missing based on gap width
            estimated_missing = max(1, int(width / 0.15))  # Assume ~15% width per product

            # Build recommendation based on whether we know the expected SKU
            if expected_sku:
                # We know which product should be there from planogram
                product_name = expected_sku
                if product_catalog and expected_sku in product_catalog:
                    product_name = product_catalog[expected_sku].get('name', expected_sku)

                rec = {
                    'type': 'restock',
                    'priority': 'high',
                    'sku_id': expected_sku,
                    'product_name': product_name,
                    'position': f"row {row}, column {col}",
                    'action': f"Restock {product_name} at row {row}, column {col} (physical gap detected)",
                    'details': {
                        'gap_width': width,
                        'estimated_missing_products': estimated_missing,
                        'between_products': gap['between_skus'],
                        'source': 'physical_gap_with_planogram'
                    }
                }
            else:
                # Gap detected but no planogram match - generic recommendation
                rec = {
                    'type': 'fill_gap',
                    'priority': gap['severity'],
                    'sku_id': None,
                    'product_name': 'Unknown',
                    'position': f"row {row}, column {col}",
                    'action': f"Fill empty space at row {row}, column {col} (gap width: {width:.1%})",
                    'details': {
                        'gap_width': width,
                        'estimated_missing_products': estimated_missing,
                        'between_products': gap['between_skus'],
                        'source': 'physical_gap_no_planogram'
                    }
                }

            recommendations.append(rec)

        logger.info(f"Generated {len(recommendations)} gap-filling recommendations")
        return recommendations
