"""
Position Mapper - Maps detected products to planogram slots using actual positions
"""
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class PositionMapper:
    """Maps detected products to planogram slots based on IoU overlap"""

    def __init__(self, config: Dict = None):
        config = config or {}
        self.iou_threshold = config.get('iou_threshold', 0.15)  # Lower threshold for better matching
        logger.info(f"PositionMapper initialized with iou_threshold={self.iou_threshold}")

    def map_detection_to_slot(
        self,
        detection_bbox: List[float],
        planogram_slots: List[Dict],
        shelf_bbox: Dict = None
    ) -> Optional[Dict]:
        """
        Map a detection to a row/column position based on its bbox position

        This directly calculates which row and column the detection is in based on
        its spatial position, normalizing coordinates relative to the shelf bounds.

        Args:
            detection_bbox: [x, y, w, h] normalized bbox of detection
            planogram_slots: List of slot dicts (used to determine grid structure)
            shelf_bbox: Optional dict with 'x_min', 'x_max', 'y_min', 'y_max' to normalize coordinates

        Returns:
            Slot dict with calculated slot_id or None
        """
        # Calculate detection center
        det_center_x = detection_bbox[0] + detection_bbox[2] / 2
        det_center_y = detection_bbox[1] + detection_bbox[3] / 2

        # Normalize x-coordinate relative to shelf bounds if provided
        if shelf_bbox:
            x_min = shelf_bbox.get('x_min', 0.0)
            x_max = shelf_bbox.get('x_max', 1.0)
            shelf_width = x_max - x_min
            if shelf_width > 0:
                # Normalize: map shelf_bbox range to 0-1
                det_center_x_norm = (det_center_x - x_min) / shelf_width
                det_center_x = max(0.0, min(1.0, det_center_x_norm))  # Clamp to 0-1

        # Determine grid structure from slots
        if not planogram_slots:
            return None

        # Find unique rows and columns from slots
        rows = set()
        cols_per_row = {}

        for slot in planogram_slots:
            slot_id = slot.get('slot_id', '')
            if '_' in slot_id:
                parts = slot_id.split('_')
                row = parts[0]  # ROW1, ROW2, etc.
                col = parts[1]  # COL1, COL2, etc.
                rows.add(row)
                if row not in cols_per_row:
                    cols_per_row[row] = set()
                cols_per_row[row].add(col)

        # Determine which row based on y position
        # Row 1: y < 0.5, Row 2: y >= 0.5
        if det_center_y < 0.5:
            row_id = "ROW1"
            num_cols = len(cols_per_row.get("ROW1", [])) if "ROW1" in cols_per_row else 5
        else:
            row_id = "ROW2"
            num_cols = len(cols_per_row.get("ROW2", [])) if "ROW2" in cols_per_row else 6

        # Determine which column based on normalized x position
        # Divide the row into equal columns
        col_width = 1.0 / num_cols

        # REMOVED X-BUFFER: Use detection center directly for more accurate column assignment
        # The x-buffer was causing products at ROW2_COL4 to be incorrectly mapped to ROW2_COL3
        col_num = int(det_center_x / col_width) + 1  # +1 because columns start at 1
        col_num = max(1, min(col_num, num_cols))  # Clamp to valid range

        slot_id = f"{row_id}_COL{col_num}"
        logger.debug(f"Detection at ({det_center_x:.3f}, {det_center_y:.3f}) mapped to {slot_id}")

        # Return a synthetic slot dict
        return {
            'slot_id': slot_id,
            'position': {
                'x': (col_num - 1) * col_width,
                'y': 0.0 if row_id == "ROW1" else 0.5,
                'w': col_width,
                'h': 0.45
            }
        }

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

    def get_slot_position(self, slot: Dict) -> Dict:
        """
        Extract row and column from slot_id

        Args:
            slot: Slot dict with 'slot_id' like "ROW1_COL3"

        Returns:
            Dict with row_num and column_num
        """
        slot_id = slot.get('slot_id', '')
        parts = slot_id.split('_')

        row_num = None
        col_num = None

        if len(parts) >= 2:
            # Format: ROW1_COL3
            try:
                row_num = int(parts[0].replace('ROW', ''))
                col_num = int(parts[1].replace('COL', ''))
            except (ValueError, AttributeError):
                logger.warning(f"Could not parse slot_id: {slot_id}")

        return {
            'row_num': row_num,
            'column_num': col_num,
            'slot_id': slot_id
        }
