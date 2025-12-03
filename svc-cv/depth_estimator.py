"""
Monocular Depth Estimation for Shelf Analysis
Uses Depth Anything V2 for 3D scene understanding and product depth counting
"""
import numpy as np
import cv2
from typing import Tuple, Optional, Dict, List
import logging
import os

logger = logging.getLogger(__name__)

# Depth model will be loaded lazily on first use
_depth_model = None
_model_loaded = False


class DepthEstimator:
    """
    Monocular depth estimation for retail shelf scenes

    Uses Depth Anything V2 for accurate depth map generation.
    Falls back to heuristic-based estimation if model not available.
    """

    def __init__(self, model_size: str = 'small', use_gpu: bool = True):
        """
        Initialize depth estimator

        Args:
            model_size: Model size - 'small', 'base', or 'large'
                       small: Fastest, good for real-time (vitS)
                       base: Balanced (vitB)
                       large: Most accurate (vitL)
            use_gpu: Whether to use GPU acceleration
        """
        self.model_size = model_size
        self.use_gpu = use_gpu
        self.model = None
        self.model_available = False

        # Try to load model
        try:
            self._load_model()
            self.model_available = True
            logger.info(f"✅ DepthEstimator initialized with {model_size} model on {'GPU' if use_gpu else 'CPU'}")
        except Exception as e:
            logger.warning(f"⚠️  Could not load depth model: {e}")
            logger.warning("   Will use heuristic-based depth estimation as fallback")
            self.model_available = False

    def _load_model(self):
        """
        Load Depth Anything V2 model

        Installation:
            pip install depth-anything-v2
            pip install torch torchvision
            pip install timm
        """
        try:
            import torch
            from depth_anything_v2.dpt import DepthAnythingV2

            model_configs = {
                'small': 'vits',
                'base': 'vitb',
                'large': 'vitl'
            }

            encoder = model_configs.get(self.model_size, 'vits')

            # Initialize model
            self.model = DepthAnythingV2(encoder=encoder)

            # Try to load pretrained weights if available
            checkpoint_path = f'./models/depth_anything_v2_{encoder}.pth'
            if os.path.exists(checkpoint_path):
                logger.info(f"Loading depth model weights from {checkpoint_path}")
                self.model.load_state_dict(torch.load(checkpoint_path, map_location='cpu'))
            else:
                logger.warning(f"⚠️  Pretrained weights not found at {checkpoint_path}, using random initialization")
                logger.warning("   Download weights from: https://github.com/DepthAnything/Depth-Anything-V2")

            self.model.eval()

            # Move to GPU if available and requested
            if self.use_gpu and torch.cuda.is_available():
                self.model = self.model.cuda()
                logger.info("✅ Depth model loaded on GPU")
            else:
                logger.info("✅ Depth model loaded on CPU")

        except ImportError as e:
            raise ImportError(
                "Depth Anything V2 not available. Install with:\n"
                "  pip install depth-anything-v2 torch torchvision timm\n"
                f"Error: {e}"
            )

    def estimate_depth(
        self,
        image: np.ndarray,
        max_depth_m: float = 0.5
    ) -> Tuple[np.ndarray, float]:
        """
        Estimate depth map from RGB image

        Args:
            image: Input RGB image (H, W, 3)
            max_depth_m: Expected maximum depth in meters (default 0.5m = 50cm)

        Returns:
            depth_map: Depth map (H, W) - normalized 0-1, where 1 is furthest
            estimated_max_depth: Estimated maximum depth in meters
        """
        if self.model_available and self.model is not None:
            return self._estimate_depth_ml(image, max_depth_m)
        else:
            return self._estimate_depth_heuristic(image, max_depth_m)

    def _estimate_depth_ml(
        self,
        image: np.ndarray,
        max_depth_m: float
    ) -> Tuple[np.ndarray, float]:
        """
        ML-based depth estimation using Depth Anything V2
        """
        import torch

        # Prepare image for model
        # Depth Anything V2 expects RGB image
        h, w = image.shape[:2]

        # Convert BGR to RGB (OpenCV uses BGR)
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

        # Resize to model input size (typically 518x518 for vits)
        input_size = 518
        image_resized = cv2.resize(image_rgb, (input_size, input_size))

        # Normalize and convert to tensor
        image_tensor = torch.from_numpy(image_resized).permute(2, 0, 1).float() / 255.0
        image_tensor = image_tensor.unsqueeze(0)  # Add batch dimension

        # Move to GPU if available
        if self.use_gpu and torch.cuda.is_available():
            image_tensor = image_tensor.cuda()

        # Run inference
        with torch.no_grad():
            depth_prediction = self.model(image_tensor)

        # Convert back to numpy and resize to original size
        depth_map = depth_prediction.squeeze().cpu().numpy()
        depth_map = cv2.resize(depth_map, (w, h))

        # Normalize to 0-1 range (0 = closest, 1 = furthest)
        depth_min = depth_map.min()
        depth_max = depth_map.max()
        if depth_max > depth_min:
            depth_map = (depth_map - depth_min) / (depth_max - depth_min)
        else:
            depth_map = np.zeros_like(depth_map)

        return depth_map, max_depth_m

    def _estimate_depth_heuristic(
        self,
        image: np.ndarray,
        max_depth_m: float
    ) -> Tuple[np.ndarray, float]:
        """
        Heuristic-based depth estimation fallback

        Uses gradient analysis and vertical position to estimate depth:
        - Products lower in image are assumed to be further back on shelf
        - Darker/blurred regions assumed to be in back
        - Vertical gradient indicates depth layers
        """
        h, w = image.shape[:2]

        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Create basic depth map based on vertical position
        # Top of shelf (y=0) is closer, bottom (y=h) is further
        y_coords = np.linspace(0, 1, h)
        depth_map = np.tile(y_coords[:, np.newaxis], (1, w))

        # Add texture/edge information (blurry = far)
        edges = cv2.Canny(gray, 50, 150)
        edge_density = cv2.GaussianBlur(edges.astype(float), (15, 15), 0)
        edge_density = edge_density / (edge_density.max() + 1e-6)

        # Combine: low edge density = far away
        depth_map = 0.7 * depth_map + 0.3 * (1 - edge_density)

        # Normalize to 0-1
        depth_map = (depth_map - depth_map.min()) / (depth_map.max() - depth_map.min() + 1e-6)

        return depth_map, max_depth_m

    def count_product_depth(
        self,
        depth_map: np.ndarray,
        bbox: List[float],
        product_depth_cm: float = 7.0,
        shelf_depth_cm: float = 30.0
    ) -> Dict[str, any]:
        """
        Count how many products are stacked in depth at a given position

        Args:
            depth_map: Depth map from estimate_depth (0-1, where 1 is furthest)
            bbox: Product bbox [x, y, w, h] in normalized coordinates
            product_depth_cm: Expected single product depth in cm (default: 7cm for cereal)
            shelf_depth_cm: Total shelf depth in cm (default: 30cm)

        Returns:
            Dict with:
                - depth_count: Estimated number of products (1-4)
                - confidence: Confidence score (0-1)
                - depth_range_cm: Estimated depth range in cm
                - analysis_method: 'ml' or 'heuristic'
        """
        h, w = depth_map.shape

        # Convert normalized bbox to pixels
        x1 = int(bbox[0] * w)
        y1 = int(bbox[1] * h)
        x2 = int((bbox[0] + bbox[2]) * w)
        y2 = int((bbox[1] + bbox[3]) * h)

        # Ensure bounds
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)

        if x2 <= x1 or y2 <= y1:
            return {
                'depth_count': 1,
                'confidence': 0.3,
                'depth_range_cm': product_depth_cm,
                'analysis_method': 'fallback'
            }

        # Extract depth region for this product
        depth_region = depth_map[y1:y2, x1:x2]

        if depth_region.size == 0:
            return {
                'depth_count': 1,
                'confidence': 0.3,
                'depth_range_cm': product_depth_cm,
                'analysis_method': 'fallback'
            }

        # Analyze depth variation
        depth_min = depth_region.min()
        depth_max = depth_region.max()
        depth_range_normalized = depth_max - depth_min

        # Convert to centimeters
        # Assume shelf depth is 30cm and map normalized depth to real depth
        depth_range_cm = depth_range_normalized * shelf_depth_cm

        # Estimate count based on depth range
        # Conservative estimate: need at least 70% of product depth to count
        raw_count = depth_range_cm / (product_depth_cm * 0.7)

        # Round and clamp
        depth_count = max(1, min(4, int(np.round(raw_count))))

        # Calculate confidence based on depth variation clarity
        # High variation = high confidence in multiple products
        # Low variation = likely just one product
        if depth_range_normalized > 0.3:
            confidence = 0.8  # Clear depth variation
        elif depth_range_normalized > 0.15:
            confidence = 0.6  # Moderate variation
        else:
            confidence = 0.4  # Low variation, probably one product

        # If only 1 counted but high variation, increase confidence
        if depth_count == 1 and depth_range_normalized < 0.1:
            confidence = 0.9  # Very confident it's only one

        analysis_method = 'ml' if self.model_available else 'heuristic'

        result = {
            'depth_count': depth_count,
            'confidence': confidence,
            'depth_range_cm': float(depth_range_cm),
            'depth_range_normalized': float(depth_range_normalized),
            'analysis_method': analysis_method
        }

        logger.debug(f"Depth analysis: {depth_count} products, "
                    f"confidence={confidence:.2f}, "
                    f"range={depth_range_cm:.1f}cm "
                    f"(method={analysis_method})")

        return result

    def enhance_vlm_depth_count(
        self,
        vlm_depth: int,
        ml_analysis: Dict[str, any],
        blend_mode: str = 'conservative'
    ) -> int:
        """
        Combine VLM visual depth count with ML depth analysis

        Args:
            vlm_depth: Depth count from VLM visual analysis
            ml_analysis: Result from count_product_depth()
            blend_mode: How to combine estimates:
                       'conservative' - Take minimum (default)
                       'aggressive' - Take maximum
                       'weighted' - Weight by confidence
                       'ml_priority' - Prefer ML if confidence > 0.6

        Returns:
            Final depth count estimate
        """
        ml_depth = ml_analysis['depth_count']
        ml_confidence = ml_analysis['confidence']

        if blend_mode == 'conservative':
            # Take minimum to avoid over-counting
            return min(vlm_depth, ml_depth)

        elif blend_mode == 'aggressive':
            # Take maximum to capture all products
            return max(vlm_depth, ml_depth)

        elif blend_mode == 'ml_priority':
            # Trust ML if confident, otherwise use VLM
            if ml_confidence > 0.6:
                return ml_depth
            else:
                return vlm_depth

        elif blend_mode == 'weighted':
            # Weight by confidence (assume VLM confidence = 0.7)
            vlm_confidence = 0.7
            total_conf = vlm_confidence + ml_confidence

            weighted = (vlm_depth * vlm_confidence + ml_depth * ml_confidence) / total_conf
            return int(np.round(weighted))

        else:
            # Default to conservative
            return min(vlm_depth, ml_depth)

    def analyze_shelf_depth(
        self,
        image: np.ndarray,
        detections: List[Dict],
        product_dimensions: Dict[str, Tuple[float, float, float]]
    ) -> List[Dict]:
        """
        Analyze depth for all products on shelf

        Args:
            image: Shelf image
            detections: List of detections with bbox and sku
            product_dimensions: Dict of {sku: (width, height, depth)} in cm

        Returns:
            Enhanced detections with depth analysis
        """
        # Generate depth map once for entire shelf
        depth_map, max_depth = self.estimate_depth(image)

        enhanced_detections = []

        for detection in detections:
            sku = detection.get('sku')
            bbox = detection.get('bbox')
            vlm_depth = detection.get('depth_count', 1)

            if not bbox:
                enhanced_detections.append(detection)
                continue

            # Get product depth from dimensions
            product_depth_cm = 7.0  # Default
            if sku in product_dimensions:
                _, _, product_depth_cm = product_dimensions[sku]

            # Analyze depth for this product
            ml_analysis = self.count_product_depth(
                depth_map, bbox, product_depth_cm
            )

            # Combine with VLM estimate
            final_depth = self.enhance_vlm_depth_count(
                vlm_depth, ml_analysis, blend_mode='conservative'
            )

            # Enhance detection
            enhanced = detection.copy()
            enhanced['depth_count'] = final_depth
            enhanced['depth_analysis'] = ml_analysis
            enhanced['total_units'] = final_depth  # For inventory calculations

            enhanced_detections.append(enhanced)

        logger.info(f"Analyzed depth for {len(detections)} products")

        return enhanced_detections


def create_depth_visualization(
    image: np.ndarray,
    depth_map: np.ndarray,
    detections: List[Dict] = None
) -> np.ndarray:
    """
    Create visualization of depth map with detections

    Args:
        image: Original RGB image
        depth_map: Depth map (0-1)
        detections: Optional list of detections to overlay

    Returns:
        Visualization image
    """
    # Colorize depth map
    depth_colored = cv2.applyColorMap(
        (depth_map * 255).astype(np.uint8),
        cv2.COLORMAP_TURBO
    )

    # Blend with original image
    alpha = 0.6
    blended = cv2.addWeighted(image, 1-alpha, depth_colored, alpha, 0)

    # Draw detections if provided
    if detections:
        h, w = image.shape[:2]
        for det in detections:
            bbox = det.get('bbox')
            depth_count = det.get('depth_count', 1)

            if bbox:
                x1 = int(bbox[0] * w)
                y1 = int(bbox[1] * h)
                x2 = int((bbox[0] + bbox[2]) * w)
                y2 = int((bbox[1] + bbox[3]) * h)

                # Draw box
                cv2.rectangle(blended, (x1, y1), (x2, y2), (0, 255, 0), 2)

                # Draw depth count
                label = f"x{depth_count}"
                cv2.putText(blended, label, (x1, y1-5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

    return blended
