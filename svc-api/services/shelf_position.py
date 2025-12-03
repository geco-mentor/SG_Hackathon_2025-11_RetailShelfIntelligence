"""
Shelf Position Mapping Service

Converts row numbers in planogram slots to human-readable position labels
(Eye Level, Top Shelf, Bottom Shelf) based on shelf configuration.
"""

from typing import Dict, Optional


class ShelfPositionService:
    """Service for mapping shelf rows to position labels"""

    # Position constants
    POSITION_EYE_LEVEL = "Eye Level"
    POSITION_TOP = "Top"
    POSITION_BOTTOM = "Bottom"

    @staticmethod
    def get_position_label(row: int, total_rows: int) -> str:
        """
        Convert row number to position label based on total shelf rows.

        Args:
            row: Row number (1-based indexing, 1 is top)
            total_rows: Total number of rows in the shelf

        Returns:
            Position label: "Eye Level", "Top", or "Bottom"

        Logic:
            - 2-row shelves: ROW1=Top, ROW2=Eye Level
            - 3-row shelves: ROW1=Top, ROW2=Eye Level, ROW3=Bottom
            - 4+ row shelves: Top rows=Top, Middle=Eye Level, Bottom rows=Bottom
        """
        if total_rows <= 0 or row <= 0 or row > total_rows:
            return ShelfPositionService.POSITION_EYE_LEVEL  # Default fallback

        if total_rows == 1:
            # Single row is always eye level
            return ShelfPositionService.POSITION_EYE_LEVEL

        elif total_rows == 2:
            # 2 rows: top and eye level
            if row == 1:
                return ShelfPositionService.POSITION_TOP
            else:  # row == 2
                return ShelfPositionService.POSITION_EYE_LEVEL

        elif total_rows == 3:
            # 3 rows: top, eye level, bottom
            if row == 1:
                return ShelfPositionService.POSITION_TOP
            elif row == 2:
                return ShelfPositionService.POSITION_EYE_LEVEL
            else:  # row == 3
                return ShelfPositionService.POSITION_BOTTOM

        else:
            # 4+ rows: divide into thirds
            # Top third = Top, Middle third = Eye Level, Bottom third = Bottom
            top_boundary = total_rows // 3
            bottom_boundary = 2 * (total_rows // 3)

            if row <= top_boundary:
                return ShelfPositionService.POSITION_TOP
            elif row <= bottom_boundary:
                return ShelfPositionService.POSITION_EYE_LEVEL
            else:
                return ShelfPositionService.POSITION_BOTTOM

    @staticmethod
    def get_shelf_position_mapping(total_rows: int) -> Dict[int, str]:
        """
        Get complete mapping of all rows to position labels for a shelf.

        Args:
            total_rows: Total number of rows in the shelf

        Returns:
            Dictionary mapping row numbers to position labels
            Example: {1: "Top", 2: "Eye Level", 3: "Bottom"}
        """
        return {
            row: ShelfPositionService.get_position_label(row, total_rows)
            for row in range(1, total_rows + 1)
        }

    @staticmethod
    def get_position_badge_color(position: str) -> str:
        """
        Get CSS badge color class for a position label.

        Args:
            position: Position label

        Returns:
            Color name for badge styling
        """
        if position == ShelfPositionService.POSITION_EYE_LEVEL:
            return "success"  # Green
        elif position == ShelfPositionService.POSITION_TOP:
            return "info"  # Blue
        else:  # Bottom
            return "secondary"  # Gray
