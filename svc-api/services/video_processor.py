"""
Video Processing Service
Handles video upload, frame extraction, quality scoring, and best-frame selection
"""

import cv2
import numpy as np
from typing import List, Dict, Tuple, Optional
from pathlib import Path
import tempfile
import shutil
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class FrameScore:
    """Score metrics for a single frame"""
    frame_index: int
    timestamp: float  # seconds
    sharpness: float  # Laplacian variance (higher is sharper)
    brightness: float  # Average brightness (0-255)
    contrast: float  # Std dev of brightness (higher is better)
    histogram_coverage: float  # How well distributed the histogram is
    composite_score: float  # Combined score for ranking
    frame_data: np.ndarray  # The actual frame


class VideoProcessor:
    """
    Processes uploaded videos to extract and score frames for shelf scanning.

    The goal is to select the single best frame from a short video (3-5 seconds)
    that will provide the clearest shelf image for object detection.
    """

    def __init__(
        self,
        max_frames: int = 30,
        min_sharpness: float = 100.0,
        min_brightness: float = 60.0,
        max_brightness: float = 200.0,
        target_fps: int = 3  # Extract 3 frames per second
    ):
        """
        Initialize video processor with quality thresholds.

        Args:
            max_frames: Maximum number of frames to extract from video
            min_sharpness: Minimum acceptable sharpness (Laplacian variance)
            min_brightness: Minimum acceptable average brightness
            max_brightness: Maximum acceptable average brightness
            target_fps: How many frames per second to sample
        """
        self.max_frames = max_frames
        self.min_sharpness = min_sharpness
        self.min_brightness = min_brightness
        self.max_brightness = max_brightness
        self.target_fps = target_fps

    def extract_frames(self, video_path: Path) -> List[Tuple[int, float, np.ndarray]]:
        """
        Extract frames from video at specified FPS rate.

        Args:
            video_path: Path to video file

        Returns:
            List of (frame_index, timestamp, frame_data) tuples
        """
        frames = []

        try:
            cap = cv2.VideoCapture(str(video_path))

            if not cap.isOpened():
                logger.error(f"Failed to open video: {video_path}")
                return frames

            # Get video properties
            fps = cap.get(cv2.CAP_PROP_FPS)
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            duration = total_frames / fps if fps > 0 else 0

            logger.info(f"Video properties: {fps} FPS, {total_frames} frames, {duration:.2f}s duration")

            # Calculate frame skip interval
            # Extract frames at target_fps rate
            frame_skip = max(1, int(fps / self.target_fps)) if fps > 0 else 1

            frame_index = 0
            extracted_count = 0

            while cap.isOpened() and extracted_count < self.max_frames:
                ret, frame = cap.read()

                if not ret:
                    break

                # Sample frame at intervals
                if frame_index % frame_skip == 0:
                    timestamp = frame_index / fps if fps > 0 else 0
                    frames.append((frame_index, timestamp, frame.copy()))
                    extracted_count += 1
                    logger.debug(f"Extracted frame {extracted_count} at index {frame_index}, time {timestamp:.2f}s")

                frame_index += 1

            cap.release()
            logger.info(f"Extracted {len(frames)} frames from video")

        except Exception as e:
            logger.error(f"Error extracting frames: {e}")

        return frames

    def score_frame(self, frame: np.ndarray) -> Dict[str, float]:
        """
        Score a single frame based on multiple quality metrics.

        Args:
            frame: OpenCV frame (BGR format)

        Returns:
            Dictionary with quality scores
        """
        try:
            # Convert to grayscale for analysis
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            # 1. Sharpness: Laplacian variance (higher = sharper)
            # Blurry images have low variance in edges
            laplacian = cv2.Laplacian(gray, cv2.CV_64F)
            sharpness = laplacian.var()

            # 2. Brightness: Average pixel value
            brightness = np.mean(gray)

            # 3. Contrast: Standard deviation of brightness
            # Higher contrast is generally better for detection
            contrast = np.std(gray)

            # 4. Histogram coverage: How well distributed the histogram is
            # Better coverage = more detail visible across brightness range
            hist = cv2.calcHist([gray], [0], None, [256], [0, 256])
            hist_normalized = hist / hist.sum()

            # Calculate histogram entropy as a measure of coverage
            # Higher entropy = more uniform distribution = better coverage
            hist_nonzero = hist_normalized[hist_normalized > 0]
            histogram_coverage = -np.sum(hist_nonzero * np.log2(hist_nonzero))

            # Normalize coverage to 0-1 range (max entropy for 256 bins is 8)
            histogram_coverage = histogram_coverage / 8.0

            return {
                'sharpness': float(sharpness),
                'brightness': float(brightness),
                'contrast': float(contrast),
                'histogram_coverage': float(histogram_coverage)
            }

        except Exception as e:
            logger.error(f"Error scoring frame: {e}")
            return {
                'sharpness': 0.0,
                'brightness': 0.0,
                'contrast': 0.0,
                'histogram_coverage': 0.0
            }

    def calculate_composite_score(self, metrics: Dict[str, float]) -> float:
        """
        Calculate composite score from individual metrics.

        Weights are tuned for shelf scanning scenarios where:
        - Sharpness is most important (clear product labels)
        - Balanced lighting is important (not too dark or bright)
        - Good coverage ensures all products are visible

        Args:
            metrics: Dictionary of quality metrics

        Returns:
            Composite score (0-1 range, higher is better)
        """
        # Sharpness weight (40%)
        # Normalize to 0-1 using sigmoid around typical values (100-1000)
        sharpness_normalized = 1 / (1 + np.exp(-(metrics['sharpness'] - 300) / 200))
        sharpness_score = sharpness_normalized * 0.40

        # Brightness weight (30%)
        # Penalize too dark (<60) or too bright (>200)
        brightness = metrics['brightness']
        if brightness < self.min_brightness:
            brightness_score = (brightness / self.min_brightness) * 0.30
        elif brightness > self.max_brightness:
            brightness_score = max(0, (255 - brightness) / (255 - self.max_brightness)) * 0.30
        else:
            # Ideal range: 60-200
            brightness_score = 0.30

        # Contrast weight (15%)
        # Higher is better, normalize to 0-1
        contrast_normalized = min(1.0, metrics['contrast'] / 100.0)
        contrast_score = contrast_normalized * 0.15

        # Histogram coverage weight (15%)
        # Already in 0-1 range
        coverage_score = metrics['histogram_coverage'] * 0.15

        composite = sharpness_score + brightness_score + contrast_score + coverage_score

        return float(composite)

    def pick_best_frame(
        self,
        frames: List[Tuple[int, float, np.ndarray]]
    ) -> Optional[FrameScore]:
        """
        Score all frames and select the best one.

        Args:
            frames: List of (frame_index, timestamp, frame_data) tuples

        Returns:
            FrameScore object for the best frame, or None if no frames
        """
        if not frames:
            logger.warning("No frames provided to pick_best_frame")
            return None

        scored_frames = []

        for frame_index, timestamp, frame_data in frames:
            metrics = self.score_frame(frame_data)
            composite_score = self.calculate_composite_score(metrics)

            frame_score = FrameScore(
                frame_index=frame_index,
                timestamp=timestamp,
                sharpness=metrics['sharpness'],
                brightness=metrics['brightness'],
                contrast=metrics['contrast'],
                histogram_coverage=metrics['histogram_coverage'],
                composite_score=composite_score,
                frame_data=frame_data
            )

            scored_frames.append(frame_score)

            logger.debug(
                f"Frame {frame_index} @ {timestamp:.2f}s: "
                f"score={composite_score:.3f}, "
                f"sharpness={metrics['sharpness']:.1f}, "
                f"brightness={metrics['brightness']:.1f}"
            )

        # Sort by composite score (descending)
        scored_frames.sort(key=lambda x: x.composite_score, reverse=True)

        best_frame = scored_frames[0]

        logger.info(
            f"Best frame: index {best_frame.frame_index} @ {best_frame.timestamp:.2f}s, "
            f"score={best_frame.composite_score:.3f}, "
            f"sharpness={best_frame.sharpness:.1f}, "
            f"brightness={best_frame.brightness:.1f}"
        )

        return best_frame

    def save_frame_as_image(
        self,
        frame: np.ndarray,
        output_path: Path,
        quality: int = 95
    ) -> bool:
        """
        Save a frame as a JPEG image.

        Args:
            frame: OpenCV frame (BGR format)
            output_path: Where to save the image
            quality: JPEG quality (0-100)

        Returns:
            True if successful, False otherwise
        """
        try:
            cv2.imwrite(
                str(output_path),
                frame,
                [cv2.IMWRITE_JPEG_QUALITY, quality]
            )
            logger.info(f"Saved frame to {output_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to save frame: {e}")
            return False

    def process_video(
        self,
        video_path: Path,
        output_image_path: Path
    ) -> Optional[Dict]:
        """
        Complete pipeline: extract frames, score, pick best, save as image.

        Args:
            video_path: Path to input video file
            output_image_path: Where to save the best frame as image

        Returns:
            Dictionary with processing results and metadata, or None if failed
        """
        logger.info(f"Processing video: {video_path}")

        # Step 1: Extract frames
        frames = self.extract_frames(video_path)

        if not frames:
            logger.error("No frames extracted from video")
            return None

        # Step 2: Pick best frame
        best_frame = self.pick_best_frame(frames)

        if not best_frame:
            logger.error("Failed to select best frame")
            return None

        # Step 3: Save best frame as image
        success = self.save_frame_as_image(best_frame.frame_data, output_image_path)

        if not success:
            logger.error("Failed to save best frame")
            return None

        # Return metadata
        result = {
            'success': True,
            'total_frames_extracted': len(frames),
            'best_frame_index': best_frame.frame_index,
            'best_frame_timestamp': best_frame.timestamp,
            'quality_metrics': {
                'sharpness': best_frame.sharpness,
                'brightness': best_frame.brightness,
                'contrast': best_frame.contrast,
                'histogram_coverage': best_frame.histogram_coverage,
                'composite_score': best_frame.composite_score
            },
            'output_image_path': str(output_image_path),
            'quality_status': 'GOOD' if best_frame.composite_score >= 0.6 else 'POOR',
            'quality_hints': self._generate_quality_hints(best_frame)
        }

        logger.info(f"Video processing complete: {result['quality_status']}")

        return result

    def _generate_quality_hints(self, frame_score: FrameScore) -> List[str]:
        """Generate human-readable quality hints based on frame scores"""
        hints = []

        if frame_score.sharpness < self.min_sharpness:
            hints.append("Image is blurry - try holding the camera steady")

        if frame_score.brightness < self.min_brightness:
            hints.append("Image is too dark - ensure good lighting")

        if frame_score.brightness > self.max_brightness:
            hints.append("Image is too bright - avoid direct light on shelf")

        if frame_score.contrast < 30:
            hints.append("Low contrast - adjust camera angle or lighting")

        if frame_score.histogram_coverage < 0.5:
            hints.append("Poor detail coverage - ensure entire shelf is visible")

        return hints


# Convenience function for API endpoint
def process_video_to_image(
    video_path: Path,
    output_image_path: Path,
    max_frames: int = 30
) -> Optional[Dict]:
    """
    Process a video file and extract the best frame as an image.

    This is the main entry point used by the API endpoint.

    Args:
        video_path: Path to uploaded video file
        output_image_path: Where to save the extracted frame
        max_frames: Maximum frames to analyze (default 30)

    Returns:
        Processing result dictionary with metadata, or None if failed
    """
    processor = VideoProcessor(max_frames=max_frames)
    return processor.process_video(video_path, output_image_path)
