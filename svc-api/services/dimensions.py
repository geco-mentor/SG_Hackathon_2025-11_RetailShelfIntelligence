"""
Dimension Analysis Module for Shelf Space Calculations

This module provides:
1. Shelf calibration from reference objects
2. Real-world dimension calculations from pixel measurements
3. Product depth counting
4. Gap dimension analysis
5. Restock capacity recommendations
"""
import logging
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
import sqlite3

logger = logging.getLogger(__name__)

# Default calibration values (pixels per cm) for different image resolutions
DEFAULT_PIXELS_PER_CM = {
    '1920x1080': 28.5,  # Typical smartphone photo at 1m distance
    '1280x720': 19.0,
    '640x480': 14.2
}


@dataclass
class ProductDimensions:
    """Product physical dimensions"""
    sku_id: str
    width_cm: float
    height_cm: float
    depth_cm: float
    weight_g: float
    source: str


@dataclass
class ShelfCalibration:
    """Shelf calibration data"""
    pixels_per_cm_x: float
    pixels_per_cm_y: float
    image_width_px: int
    image_height_px: int
    shelf_width_cm: Optional[float] = None
    shelf_height_cm: Optional[float] = None
    calibration_method: str = 'default'
    reference_sku: Optional[str] = None


@dataclass
class GapDimensions:
    """Gap physical dimensions"""
    gap_id: str
    width_cm: float
    height_cm: float
    depth_cm: float  # Estimated depth based on shelf depth
    x_start_cm: float
    x_end_cm: float
    y_start_cm: float
    y_end_cm: float


@dataclass
class RestockRecommendation:
    """Restock recommendation for a specific gap"""
    gap_id: str
    sku_id: str
    product_name: str
    max_units_width: int
    max_units_height: int
    max_units_depth: int
    total_capacity: int
    gap_width_cm: float
    gap_height_cm: float
    product_width_cm: float
    product_height_cm: float
    product_depth_cm: float
    confidence: str  # 'high', 'medium', 'low'


class DimensionAnalyzer:
    """Analyzes shelf and product dimensions from images"""

    def __init__(self, db_path: str = '/data/metadata.db'):
        """
        Initialize dimension analyzer

        Args:
            db_path: Path to SQLite database with product dimensions
        """
        self.db_path = db_path
        self.product_dims_cache: Dict[str, ProductDimensions] = {}
        self._load_product_dimensions()

    def _load_product_dimensions(self):
        """Load product dimensions from database into cache"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("""
                SELECT sku_id, width_cm, height_cm, depth_cm, weight_g, dimension_source
                FROM products
                WHERE width_cm IS NOT NULL
                  AND height_cm IS NOT NULL
                  AND depth_cm IS NOT NULL
            """)

            for row in cursor.fetchall():
                self.product_dims_cache[row[0]] = ProductDimensions(
                    sku_id=row[0],
                    width_cm=row[1],
                    height_cm=row[2],
                    depth_cm=row[3],
                    weight_g=row[4] or 0.0,
                    source=row[5] or 'unknown'
                )

            conn.close()
            logger.info(f"Loaded dimensions for {len(self.product_dims_cache)} products")

        except Exception as e:
            logger.error(f"Error loading product dimensions: {e}")

    def get_product_dimensions(self, sku_id: str) -> Optional[ProductDimensions]:
        """Get dimensions for a specific product"""
        return self.product_dims_cache.get(sku_id)

    def calibrate_from_reference_product(
        self,
        detection: Dict[str, Any],
        image_width_px: int,
        image_height_px: int
    ) -> Optional[ShelfCalibration]:
        """
        Calibrate shelf dimensions using a detected product as reference

        Args:
            detection: Detection dict with 'sku' and 'bbox' [x, y, w, h] in normalized coordinates
            image_width_px: Image width in pixels
            image_height_px: Image height in pixels

        Returns:
            ShelfCalibration object or None if product dimensions not available
        """
        sku_id = detection.get('sku')
        bbox = detection.get('bbox')  # [x, y, w, h] normalized 0-1

        if not sku_id or not bbox:
            return None

        # Get product dimensions from database
        product_dims = self.get_product_dimensions(sku_id)
        if not product_dims:
            logger.warning(f"No dimensions available for SKU {sku_id}")
            return None

        # Convert normalized bbox to pixels
        bbox_width_px = bbox[2] * image_width_px
        bbox_height_px = bbox[3] * image_height_px

        # Calculate pixels per cm based on reference product
        # Use the product's width and height as calibration reference
        pixels_per_cm_x = bbox_width_px / product_dims.width_cm
        pixels_per_cm_y = bbox_height_px / product_dims.height_cm

        # Estimate shelf dimensions from image size
        shelf_width_cm = image_width_px / pixels_per_cm_x
        shelf_height_cm = image_height_px / pixels_per_cm_y

        calibration = ShelfCalibration(
            pixels_per_cm_x=pixels_per_cm_x,
            pixels_per_cm_y=pixels_per_cm_y,
            image_width_px=image_width_px,
            image_height_px=image_height_px,
            shelf_width_cm=shelf_width_cm,
            shelf_height_cm=shelf_height_cm,
            calibration_method='reference_product',
            reference_sku=sku_id
        )

        logger.info(f"Calibrated using {sku_id}: "
                   f"{pixels_per_cm_x:.2f} px/cm (X), "
                   f"{pixels_per_cm_y:.2f} px/cm (Y), "
                   f"Shelf: {shelf_width_cm:.1f}cm x {shelf_height_cm:.1f}cm")

        return calibration

    def calibrate_from_best_detection(
        self,
        detections: List[Dict[str, Any]],
        image_width_px: int,
        image_height_px: int
    ) -> ShelfCalibration:
        """
        Automatically calibrate using the best available detection

        Strategy:
        1. Use largest detection with known dimensions
        2. Prefer high-confidence detections
        3. Fallback to default calibration if no suitable detection

        Args:
            detections: List of detection dicts
            image_width_px: Image width in pixels
            image_height_px: Image height in pixels

        Returns:
            ShelfCalibration object
        """
        best_detection = None
        best_score = 0.0

        for detection in detections:
            sku_id = detection.get('sku')
            conf = detection.get('conf', 0.0)
            bbox = detection.get('bbox', [0, 0, 0, 0])

            # Check if we have dimensions for this product
            if sku_id not in self.product_dims_cache:
                continue

            # Score based on confidence and bbox size (larger is better for calibration)
            bbox_area = bbox[2] * bbox[3]  # Normalized area
            score = conf * bbox_area

            if score > best_score:
                best_score = score
                best_detection = detection

        if best_detection:
            calibration = self.calibrate_from_reference_product(
                best_detection, image_width_px, image_height_px
            )
            if calibration:
                return calibration

        # Fallback to default calibration
        logger.warning("No suitable detection for calibration, using default")
        resolution_key = f"{image_width_px}x{image_height_px}"
        pixels_per_cm = DEFAULT_PIXELS_PER_CM.get(resolution_key, 20.0)

        return ShelfCalibration(
            pixels_per_cm_x=pixels_per_cm,
            pixels_per_cm_y=pixels_per_cm,
            image_width_px=image_width_px,
            image_height_px=image_height_px,
            shelf_width_cm=image_width_px / pixels_per_cm,
            shelf_height_cm=image_height_px / pixels_per_cm,
            calibration_method='default'
        )

    def calculate_gap_dimensions(
        self,
        gap: Dict[str, Any],
        calibration: ShelfCalibration,
        shelf_depth_cm: float = 30.0
    ) -> GapDimensions:
        """
        Calculate physical dimensions of a gap

        Args:
            gap: Gap dict with 'bbox' [x, y, w, h] in normalized coordinates
            calibration: Shelf calibration data
            shelf_depth_cm: Assumed shelf depth in cm (default: 30cm)

        Returns:
            GapDimensions object
        """
        bbox = gap.get('bbox', [0, 0, 0, 0])  # [x, y, w, h] normalized

        # Convert to pixels
        x_px = bbox[0] * calibration.image_width_px
        y_px = bbox[1] * calibration.image_height_px
        w_px = bbox[2] * calibration.image_width_px
        h_px = bbox[3] * calibration.image_height_px

        # Convert to centimeters
        width_cm = w_px / calibration.pixels_per_cm_x
        height_cm = h_px / calibration.pixels_per_cm_y
        x_start_cm = x_px / calibration.pixels_per_cm_x
        y_start_cm = y_px / calibration.pixels_per_cm_y
        x_end_cm = x_start_cm + width_cm
        y_end_cm = y_start_cm + height_cm

        gap_id = gap.get('gap_id', f"gap_{int(x_start_cm)}_{int(y_start_cm)}")

        return GapDimensions(
            gap_id=gap_id,
            width_cm=width_cm,
            height_cm=height_cm,
            depth_cm=shelf_depth_cm,  # Assume full shelf depth
            x_start_cm=x_start_cm,
            x_end_cm=x_end_cm,
            y_start_cm=y_start_cm,
            y_end_cm=y_end_cm
        )

    def calculate_restock_capacity(
        self,
        gap_dims: GapDimensions,
        sku_id: str,
        product_name: str
    ) -> Optional[RestockRecommendation]:
        """
        Calculate how many units of a product can fit in a gap

        Args:
            gap_dims: Gap dimensions
            sku_id: Product SKU to fit
            product_name: Product name for display

        Returns:
            RestockRecommendation or None if product dimensions not available
        """
        product_dims = self.get_product_dimensions(sku_id)
        if not product_dims:
            return None

        # Calculate max units in each dimension with 0.5cm margin
        margin_cm = 0.5

        max_units_width = max(0, int((gap_dims.width_cm - margin_cm) / product_dims.width_cm))
        max_units_height = max(0, int((gap_dims.height_cm - margin_cm) / product_dims.height_cm))
        max_units_depth = max(0, int((gap_dims.depth_cm - margin_cm) / product_dims.depth_cm))

        # Total capacity (units that can be stocked)
        total_capacity = max_units_width * max_units_height * max_units_depth

        # Determine confidence based on gap size and fit
        if total_capacity == 0:
            confidence = 'low'
        elif max_units_width >= 1 and max_units_height >= 1 and max_units_depth >= 1:
            confidence = 'high'
        else:
            confidence = 'medium'

        return RestockRecommendation(
            gap_id=gap_dims.gap_id,
            sku_id=sku_id,
            product_name=product_name,
            max_units_width=max_units_width,
            max_units_height=max_units_height,
            max_units_depth=max_units_depth,
            total_capacity=total_capacity,
            gap_width_cm=gap_dims.width_cm,
            gap_height_cm=gap_dims.height_cm,
            product_width_cm=product_dims.width_cm,
            product_height_cm=product_dims.height_cm,
            product_depth_cm=product_dims.depth_cm,
            confidence=confidence
        )

    def analyze_shelf_capacity(
        self,
        gaps: List[Dict[str, Any]],
        missing_skus: Dict[str, str],  # {sku_id: product_name}
        calibration: ShelfCalibration,
        shelf_depth_cm: float = 30.0
    ) -> List[RestockRecommendation]:
        """
        Analyze all gaps and generate restock recommendations

        Args:
            gaps: List of gap dicts with bbox
            missing_skus: Dict of missing SKUs to recommend
            calibration: Shelf calibration
            shelf_depth_cm: Shelf depth in cm

        Returns:
            List of RestockRecommendation objects
        """
        recommendations = []

        for gap in gaps:
            gap_dims = self.calculate_gap_dimensions(gap, calibration, shelf_depth_cm)

            # Try to fit each missing SKU into this gap
            for sku_id, product_name in missing_skus.items():
                recommendation = self.calculate_restock_capacity(
                    gap_dims, sku_id, product_name
                )

                if recommendation and recommendation.total_capacity > 0:
                    recommendations.append(recommendation)

        # Sort by total capacity (descending) and confidence
        recommendations.sort(
            key=lambda r: (
                {'high': 3, 'medium': 2, 'low': 1}.get(r.confidence, 0),
                r.total_capacity
            ),
            reverse=True
        )

        return recommendations
