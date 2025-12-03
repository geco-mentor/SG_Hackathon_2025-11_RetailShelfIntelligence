"""
Image quality assessment module
"""
import cv2
import numpy as np
from typing import Dict, List, Tuple


class QualityChecker:
    """Assess image quality for retake guidance"""
    
    def __init__(self, config: Dict):
        self.min_brightness = config.get('min_brightness', 0.25)
        self.max_brightness = config.get('max_brightness', 0.90)
        self.max_blur = config.get('max_blur', 2.0)
        self.min_coverage = config.get('min_coverage', 0.10)
    
    def check(self, image: np.ndarray, detections: List[Dict] = None) -> Tuple[bool, List[str], Dict[str, float]]:
        """
        Check image quality
        
        Args:
            image: BGR image array
            detections: List of detection dicts with normalized bboxes
            
        Returns:
            (is_ok, issues, metrics)
        """
        issues = []
        metrics = {}
        
        # Check brightness
        brightness = self._check_brightness(image)
        metrics['brightness'] = brightness
        
        if brightness < self.min_brightness:
            issues.append('low_brightness')
        elif brightness > self.max_brightness:
            issues.append('high_brightness')
        
        # Check blur
        blur_score = self._check_blur(image)
        metrics['blur_score'] = blur_score
        
        if blur_score < self.max_blur:
            issues.append('blurry')
        
        # Check coverage if detections provided
        if detections is not None:
            coverage = self._check_coverage(image.shape, detections)
            metrics['coverage'] = coverage
            
            if coverage < self.min_coverage:
                issues.append('low_coverage')
        
        is_ok = len(issues) == 0
        
        return is_ok, issues, metrics
    
    def _check_brightness(self, image: np.ndarray) -> float:
        """
        Calculate normalized brightness (0-1)
        """
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        brightness = np.mean(gray) / 255.0
        return float(brightness)
    
    def _check_blur(self, image: np.ndarray) -> float:
        """
        Calculate blur score using Laplacian variance
        Higher = sharper
        """
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        return float(laplacian_var)
    
    def _check_coverage(self, image_shape: Tuple, detections: List[Dict]) -> float:
        """
        Calculate detection coverage as % of image area
        
        Args:
            image_shape: (height, width, channels)
            detections: List of dicts with 'bbox' key [x, y, w, h] normalized
        """
        if not detections:
            return 0.0
        
        total_area = 0.0
        for det in detections:
            bbox = det.get('bbox', [])
            if len(bbox) >= 4:
                # bbox is [x, y, w, h] normalized
                area = bbox[2] * bbox[3]  # w * h
                total_area += area
        
        # Return coverage as % of total image
        return min(1.0, total_area)
