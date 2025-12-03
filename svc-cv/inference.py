"""
CV Inference Engine with YOLO, VLM, and optional OCR
"""
import time
import logging
import requests
from typing import List, Dict, Tuple, Optional
import cv2
import numpy as np
from pathlib import Path

logger = logging.getLogger(__name__)


class InferenceEngine:
    """Production-ready inference engine for shelf detection"""

    def __init__(self, config: Dict):
        self.config = config
        self.model = None
        self.ocr_reader = None
        self.vlm_engine = None
        self.product_matcher = None
        self.product_catalog = []

        # Fetch product catalog from svc-meta
        self.product_catalog = self._fetch_product_catalog()

        # Load YOLO model (always needed for bbox detection)
        self._load_model()

        # Load VLM if detection method uses VLM
        detection_method = config['cv'].get('detection_method', 'yolo')
        if 'vlm' in detection_method.lower():
            self._load_vlm()
            # Initialize product matcher as fallback
            if self.product_catalog:
                from product_matcher import ProductMatcher
                self.product_matcher = ProductMatcher(self.product_catalog)
                logger.info("✅ ProductMatcher initialized")

        # Load OCR if enabled (used as fallback)
        if config.get('ocr', {}).get('enabled', False):
            self._load_ocr()
    
    def _fetch_product_catalog(self) -> List[Dict]:
        """Fetch product catalog from svc-meta service"""
        try:
            meta_url = self.config.get('product_catalog', {}).get('meta_service_url', 'http://localhost:8001')
            url = f"{meta_url}/meta/products"

            logger.info(f"Fetching product catalog from {url}")
            response = requests.get(url, timeout=5)
            response.raise_for_status()

            products = response.json()
            logger.info(f"✅ Fetched {len(products)} products from catalog")
            return products

        except Exception as e:
            logger.error(f"Failed to fetch product catalog: {e}")
            logger.warning("Continuing without product catalog")
            return []

    def _load_vlm(self):
        """Load Vision-Language Model"""
        try:
            from vlm_inference import VLMInference

            vlm_config = self.config['cv'].get('vlm', {})
            self.vlm_engine = VLMInference(vlm_config)
            logger.info("✅ VLM engine loaded successfully")

        except Exception as e:
            logger.error(f"Failed to load VLM: {e}")
            logger.warning("VLM unavailable, will rely on OCR fallback")
            self.vlm_engine = None

    def _load_model(self):
        """Load YOLO model from config"""
        try:
            from ultralytics import YOLO

            # Use yolo config nested under cv
            yolo_config = self.config['cv'].get('yolo', {})
            model_uri = yolo_config.get('model_uri', self.config['cv'].get('model_uri', 'yolov8n.pt'))
            device = yolo_config.get('device', self.config['cv'].get('device', 'cpu'))

            logger.info(f"Loading YOLO model from {model_uri} on {device}")

            # Check if model exists, otherwise download YOLOv8n
            model_path = Path(model_uri)
            if not model_path.exists():
                logger.warning(f"Model not found at {model_uri}, using yolov8n.pt")
                model_uri = 'yolov8n.pt'  # Will auto-download

            self.model = YOLO(model_uri)
            self.model.to(device)

            logger.info(f"✅ Model loaded successfully on {device}")

        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise
    
    def _load_ocr(self):
        """Load EasyOCR reader"""
        try:
            import easyocr
            
            ocr_config = self.config.get('ocr', {})
            languages = ocr_config.get('languages', ['en'])
            gpu = ocr_config.get('gpu', False)
            
            logger.info(f"Loading EasyOCR for languages: {languages}")
            self.ocr_reader = easyocr.Reader(languages, gpu=gpu)
            logger.info("✅ OCR loaded successfully")
            
        except ImportError:
            logger.warning("EasyOCR not installed, OCR disabled")
            self.ocr_reader = None
        except Exception as e:
            logger.error(f"Failed to load OCR: {e}")
            self.ocr_reader = None
    
    def predict(self, image: np.ndarray) -> Tuple[List[Dict], List[Dict], Dict]:
        """
        Run inference on image using configured detection method

        Args:
            image: BGR image array

        Returns:
            (detections, price_tags, metrics)
        """
        start_time = time.time()

        # Read detection method from config
        detection_method = self.config['cv'].get('detection_method', 'yolo')

        # VLM-ONLY MODE: VLM analyzes full shelf and returns all complete products
        if detection_method == 'vlm' and self.vlm_engine and self.product_catalog:
            logger.info("Using VLM to detect and identify products in full shelf image...")
            vlm_result = self.vlm_engine.detect_and_identify_shelf(image, self.product_catalog)

            if vlm_result and len(vlm_result) > 0:
                logger.info(f"VLM detected {len(vlm_result)} products")

                # Optional: Refine bounding boxes for pixel-perfect accuracy
                vlm_config = self.config['cv'].get('vlm', {})
                if vlm_config.get('enable_bbox_refinement', False):
                    refinement_max = vlm_config.get('refinement_max_products', 5)
                    sorted_detections = sorted(vlm_result, key=lambda d: d['sku_confidence'], reverse=True)
                    products_to_refine = sorted_detections[:min(refinement_max, len(sorted_detections))]

                    logger.info(f"🔧 Refining bboxes for top {len(products_to_refine)} products...")
                    refinement_start = time.time()

                    for i, det in enumerate(products_to_refine):
                        try:
                            refined_bbox = self.vlm_engine.refine_bbox(
                                image=image,
                                initial_bbox=det['bbox'],
                                sku_id=det['sku'],
                                product_name=det['class_name']
                            )
                            det['bbox'] = refined_bbox
                            det['bbox_refined'] = True
                        except Exception as e:
                            logger.warning(f"Bbox refinement failed for {det['sku']}: {e}")
                            det['bbox_refined'] = False

                    refinement_time = (time.time() - refinement_start) * 1000
                    logger.info(f"✅ Bbox refinement completed in {refinement_time:.1f}ms")

                latency_ms = (time.time() - start_time) * 1000
                avg_conf = sum(d['sku_confidence'] for d in vlm_result) / len(vlm_result)

                return vlm_result, [], {
                    'latency_ms': latency_ms,
                    'num_detections': len(vlm_result),
                    'confidence_avg': avg_conf,
                    'confidence_min': min(d['sku_confidence'] for d in vlm_result),
                    'confidence_max': max(d['sku_confidence'] for d in vlm_result),
                    'detection_method': 'vlm'
                }
            else:
                logger.warning("VLM returned no detections, image may be poor quality or no products visible")
                return [], [], {
                    'latency_ms': (time.time() - start_time) * 1000,
                    'num_detections': 0,
                    'confidence_avg': 0.0,
                    'confidence_min': 0.0,
                    'confidence_max': 0.0,
                    'detection_method': 'vlm'
                }

        # YOLO+VLM MODE: YOLO detects bboxes, VLM identifies each one
        # Step 1: YOLO detects ALL bounding boxes (this is what YOLO is good at)
        logger.info("Running YOLO for bounding box detection...")
        yolo_start = time.time()
        yolo_boxes = self._get_yolo_bboxes(image)
        yolo_time = (time.time() - yolo_start) * 1000

        logger.info(f"YOLO detected {len(yolo_boxes)} bounding boxes in {yolo_time:.1f}ms")

        # Merge overlapping/split boxes (fixes split detection issue)
        yolo_boxes = self._merge_overlapping_boxes(yolo_boxes)
        logger.info(f"After merging overlaps: {len(yolo_boxes)} bounding boxes remain")

        if not yolo_boxes:
            logger.warning("No products detected by YOLO")
            return [], [], {
                'latency_ms': (time.time() - start_time) * 1000,
                'num_detections': 0,
                'confidence_avg': 0.0,
                'confidence_min': 0.0,
                'confidence_max': 0.0,
                'detection_method': 'yolo+vlm'
            }

        # Step 2: Use VLM to identify products in each bbox (this is what VLM is good at)
        detections = []

        if self.vlm_engine and self.product_catalog:
            # Limit VLM calls to avoid timeout (each call ~3-5s)
            vlm_config = self.config['cv'].get('vlm', {})
            max_vlm_calls = vlm_config.get('max_identifications_per_image', 10)

            # Sort boxes by confidence, identify top N
            # Filter out edge boxes (clipped/partial products)
            edge_filter_config = self.config['cv'].get('edge_filter', {})
            edge_filter_enabled = edge_filter_config.get('enabled', True)
            edge_threshold = edge_filter_config.get('threshold', 0.05)

            filtered_boxes = []
            edge_boxes = []

            if edge_filter_enabled:
                for bbox_data in yolo_boxes:
                    bbox = bbox_data['bbox']  # [x, y, w, h] normalized
                    x, y, w, h = bbox

                    # Check if bbox is at image edge (clipped)
                    is_at_left_edge = x < edge_threshold
                    is_at_right_edge = (x + w) > (1.0 - edge_threshold)
                    is_at_top_edge = y < edge_threshold
                    is_at_bottom_edge = (y + h) > (1.0 - edge_threshold)

                    # Count how many edges are clipped
                    edges_clipped = sum([is_at_left_edge, is_at_right_edge, is_at_top_edge, is_at_bottom_edge])

                    # Filter products touching 2+ edges (corner products, likely incomplete/clipped)
                    # Accept products touching 0-1 edges (mostly complete, just near shelf edge)
                    if edges_clipped >= 2:
                        edge_boxes.append(bbox_data)
                        logger.debug(f"Filtering corner box ({edges_clipped} edges): x={x:.3f}, y={y:.3f}, w={w:.3f}, h={h:.3f}")
                    else:
                        filtered_boxes.append(bbox_data)
                        logger.debug(f"Accepting box ({edges_clipped} edge(s)): x={x:.3f}, y={y:.3f}, w={w:.3f}, h={h:.3f}")

                logger.info(f"Filtered out {len(edge_boxes)} edge boxes, {len(filtered_boxes)} boxes remain for VLM")
            else:
                # Edge filtering disabled, use all boxes
                filtered_boxes = yolo_boxes
                logger.info(f"Edge filtering disabled, using all {len(filtered_boxes)} boxes")

            sorted_boxes = sorted(filtered_boxes, key=lambda x: x['conf'], reverse=True)
            boxes_to_identify = sorted_boxes[:max_vlm_calls]

            logger.info(f"Using VLM to identify top {len(boxes_to_identify)} products (out of {len(filtered_boxes)} non-edge boxes)")
            vlm_start = time.time()

            # Create lookup for identified products
            identified_skus = {}

            for idx, bbox_data in enumerate(boxes_to_identify):
                bbox = bbox_data['bbox']

                # Use VLM to identify product in this specific region
                sku, sku_conf = self._identify_product(image, bbox)

                # Store in lookup
                identified_skus[tuple(bbox)] = (sku, sku_conf)

                if (idx + 1) % 3 == 0:
                    logger.info(f"Processed {idx + 1}/{len(boxes_to_identify)} products via VLM")

            vlm_time = (time.time() - vlm_start) * 1000
            logger.info(f"VLM identification completed in {vlm_time:.1f}ms")

            # Build final detections list (ONLY successfully identified products)
            # Skip products that VLM rejected (incomplete/unclear/not in catalog)
            skipped_count = 0
            for bbox_data in filtered_boxes:
                bbox = bbox_data['bbox']
                bbox_conf = bbox_data['conf']

                # Check if we identified this one
                bbox_tuple = tuple(bbox)
                if bbox_tuple in identified_skus:
                    sku, sku_conf = identified_skus[bbox_tuple]

                    # Only add if VLM successfully identified it (skip rejected products)
                    if sku is not None and sku != "UNKNOWN":
                        detections.append({
                            'sku': sku,
                            'conf': bbox_conf,
                            'sku_confidence': sku_conf,
                            'bbox': bbox,
                            'class_id': bbox_data.get('class_id'),
                            'class_name': bbox_data.get('class_name', 'product')
                        })
                    else:
                        skipped_count += 1
                        logger.debug(f"Skipping product with bbox {bbox[:2]} - VLM rejected (incomplete/unclear)")
                else:
                    # Not processed by VLM (shouldn't happen, but log it)
                    skipped_count += 1
                    logger.debug(f"Skipping product with bbox {bbox[:2]} - not processed by VLM")

            logger.info(f"Final detections: {len(detections)} identified products (skipped {skipped_count} rejected + {len(edge_boxes)} edge boxes = {len(filtered_boxes) - len(detections)} total excluded)")

            # Step 2.5: Refine bounding boxes for pixel-perfect accuracy (optional)
            if detections and vlm_config.get('enable_bbox_refinement', False):
                refinement_max = vlm_config.get('refinement_max_products', 5)
                sorted_detections = sorted(detections, key=lambda d: d['sku_confidence'], reverse=True)
                products_to_refine = sorted_detections[:min(refinement_max, len(sorted_detections))]

                logger.info(f"🔧 Refining bboxes for top {len(products_to_refine)} products...")
                refinement_start = time.time()

                for i, det in enumerate(products_to_refine):
                    try:
                        refined_bbox = self.vlm_engine.refine_bbox(
                            image=image,
                            initial_bbox=det['bbox'],
                            sku_id=det['sku'],
                            product_name=det['class_name']
                        )
                        det['bbox'] = refined_bbox
                        det['bbox_refined'] = True
                    except Exception as e:
                        logger.warning(f"Bbox refinement failed for {det['sku']}: {e}")
                        det['bbox_refined'] = False

                refinement_time = (time.time() - refinement_start) * 1000
                logger.info(f"✅ Bbox refinement completed in {refinement_time:.1f}ms")

        else:
            # No VLM available, use YOLO classes + OCR fallback
            logger.info("VLM not available, using YOLO classes + OCR...")
            for bbox_data in yolo_boxes:
                bbox = bbox_data['bbox']
                sku, sku_conf = self._identify_product(image, bbox)

                detections.append({
                    'sku': sku,
                    'conf': bbox_data['conf'],
                    'sku_confidence': sku_conf,
                    'bbox': bbox,
                    'class_id': bbox_data.get('class_id'),
                    'class_name': bbox_data.get('class_name', 'product')
                })
            detection_method = 'yolo+ocr'

        # Step 3: Skip price OCR (not critical, saves time)
        price_tags = []
        ocr_for_prices = self.config.get('ocr', {}).get('enable_price_detection', False)

        if ocr_for_prices and self.ocr_reader is not None:
            logger.info("Running OCR for price tag detection...")
            price_tags = self._run_ocr(image, detections)
        else:
            logger.info("Skipping price OCR for faster response")

        # Calculate metrics
        latency_ms = (time.time() - start_time) * 1000

        metrics = {
            'latency_ms': latency_ms,
            'num_detections': len(detections),
            'confidence_avg': np.mean([d.get('sku_confidence', d['conf']) for d in detections]) if detections else 0.0,
            'confidence_min': min([d.get('sku_confidence', d['conf']) for d in detections]) if detections else 0.0,
            'confidence_max': max([d.get('sku_confidence', d['conf']) for d in detections]) if detections else 0.0,
            'detection_method': detection_method,
            'yolo_detections': len(yolo_boxes)
        }

        identified_skus = len([d for d in detections if d['sku'] != 'UNKNOWN'])
        logger.info(
            f"✅ Inference completed via {detection_method}: "
            f"{len(detections)} detections ({identified_skus} identified) in {latency_ms:.1f}ms"
        )

        return detections, price_tags, metrics

    def _get_yolo_bboxes(self, image: np.ndarray) -> List[Dict]:
        """
        Get bounding boxes from YOLO (without product identification)

        Returns:
            List of bbox dicts with format:
            [{
                'bbox': [x, y, w, h] (normalized),
                'conf': float (bbox confidence),
                'class_id': int,
                'class_name': str
            }]
        """
        try:
            # Get YOLO config
            yolo_config = self.config['cv'].get('yolo', {})
            imgsz = yolo_config.get('imgsz', 640)
            conf_min = yolo_config.get('conf_min', 0.40)
            iou_nms = yolo_config.get('iou_nms', 0.60)

            # Run YOLO inference (bounding boxes only)
            results = self.model.predict(
                image,
                imgsz=imgsz,
                conf=conf_min,
                iou=iou_nms,
                verbose=False
            )

            boxes_list = []

            if len(results) > 0:
                result = results[0]
                img_h, img_w = image.shape[:2]

                if result.boxes is not None and len(result.boxes) > 0:
                    boxes = result.boxes.xyxy.cpu().numpy()  # [x1, y1, x2, y2]
                    confidences = result.boxes.conf.cpu().numpy()
                    class_ids = result.boxes.cls.cpu().numpy().astype(int)

                    for box, conf, cls_id in zip(boxes, confidences, class_ids):
                        x1, y1, x2, y2 = box

                        # Convert to normalized [x, y, w, h]
                        x_norm = x1 / img_w
                        y_norm = y1 / img_h
                        w_norm = (x2 - x1) / img_w
                        h_norm = (y2 - y1) / img_h

                        bbox_norm = [float(x_norm), float(y_norm), float(w_norm), float(h_norm)]

                        class_name = result.names.get(cls_id, f"class_{cls_id}")

                        boxes_list.append({
                            'bbox': bbox_norm,
                            'conf': float(conf),
                            'class_id': int(cls_id),
                            'class_name': class_name
                        })

            return boxes_list

        except Exception as e:
            logger.error(f"YOLO bbox detection failed: {e}")
            return []

    def _run_yolo(self, image: np.ndarray) -> List[Dict]:
        """
        Run YOLO detection with VLM/OCR-based product identification

        Returns:
            List of detection dicts with normalized bboxes and identified SKUs
        """
        try:
            # Get YOLO config from nested yolo section
            yolo_config = self.config['cv'].get('yolo', {})
            imgsz = yolo_config.get('imgsz', self.config['cv'].get('imgsz', 640))
            conf_min = yolo_config.get('conf_min', self.config['cv'].get('conf_min', 0.40))
            iou_nms = yolo_config.get('iou_nms', self.config['cv'].get('iou_nms', 0.60))

            # Run YOLO inference (for bounding boxes only)
            results = self.model.predict(
                image,
                imgsz=imgsz,
                conf=conf_min,
                iou=iou_nms,
                verbose=False
            )

            detections = []

            if len(results) > 0:
                result = results[0]

                # Get image dimensions
                img_h, img_w = image.shape[:2]

                # Extract boxes
                if result.boxes is not None and len(result.boxes) > 0:
                    boxes = result.boxes.xyxy.cpu().numpy()  # [x1, y1, x2, y2]
                    confidences = result.boxes.conf.cpu().numpy()
                    class_ids = result.boxes.cls.cpu().numpy().astype(int)

                    for idx, (box, conf, cls_id) in enumerate(zip(boxes, confidences, class_ids)):
                        x1, y1, x2, y2 = box

                        # Convert to normalized [x, y, w, h]
                        x_norm = x1 / img_w
                        y_norm = y1 / img_h
                        w_norm = (x2 - x1) / img_w
                        h_norm = (y2 - y1) / img_h

                        bbox_norm = [
                            float(x_norm),
                            float(y_norm),
                            float(w_norm),
                            float(h_norm)
                        ]

                        # Identify product using VLM + OCR pipeline
                        sku, sku_conf = self._identify_product(image, bbox_norm)

                        class_name = result.names.get(cls_id, f"class_{cls_id}")

                        detections.append({
                            'sku': sku,
                            'conf': float(conf),
                            'sku_confidence': sku_conf,
                            'bbox': bbox_norm,
                            'class_id': int(cls_id),
                            'class_name': class_name
                        })

                        logger.debug(f"Detection {idx+1}: SKU={sku} (conf={sku_conf:.2f}), bbox_conf={conf:.2f}")

            return detections

        except Exception as e:
            logger.error(f"YOLO inference failed: {e}")
            return []

    def _identify_product(self, image: np.ndarray, bbox: List[float]) -> Tuple[str, float]:
        """
        Identify product in bounding box using VLM + OCR fallback

        Args:
            image: Full shelf image (BGR)
            bbox: Normalized bounding box [x, y, w, h]

        Returns:
            (sku_id, confidence)
        """
        # Try VLM first if available
        if self.vlm_engine and self.product_catalog:
            try:
                result = self.vlm_engine.identify_products_in_region(
                    image, bbox, self.product_catalog
                )
                if result:
                    sku, conf = result
                    logger.debug(f"VLM identified: {sku} (confidence: {conf:.2f})")
                    return (sku, conf)
            except Exception as e:
                logger.warning(f"VLM identification failed: {e}")

        # Fallback to OCR + ProductMatcher
        if self.ocr_reader and self.product_matcher:
            try:
                # Crop region from image
                h, w = image.shape[:2]
                x1 = int(bbox[0] * w)
                y1 = int(bbox[1] * h)
                x2 = int((bbox[0] + bbox[2]) * w)
                y2 = int((bbox[1] + bbox[3]) * h)

                # Add padding
                pad = 10
                x1 = max(0, x1 - pad)
                y1 = max(0, y1 - pad)
                x2 = min(w, x2 + pad)
                y2 = min(h, y2 + pad)

                region = image[y1:y2, x1:x2]

                if region.size > 0:
                    # Convert BGR to RGB for EasyOCR
                    region_rgb = cv2.cvtColor(region, cv2.COLOR_BGR2RGB)

                    # Run OCR
                    ocr_results = self.ocr_reader.readtext(region_rgb)

                    # Combine all text
                    ocr_text = " ".join([text for _, text, _ in ocr_results])

                    if ocr_text:
                        result = self.product_matcher.match_text(ocr_text)
                        if result:
                            sku, conf = result
                            logger.debug(f"OCR matched: {sku} (confidence: {conf:.2f})")
                            return (sku, conf)
            except Exception as e:
                logger.warning(f"OCR fallback failed: {e}")

        # If all methods fail, return UNKNOWN
        return ("UNKNOWN", 0.0)
    
    def _run_ocr(self, image: np.ndarray, detections: List[Dict]) -> List[Dict]:
        """
        Run OCR to detect price tags
        
        Args:
            image: BGR image
            detections: List of product detections
            
        Returns:
            List of price tag dicts
        """
        if self.ocr_reader is None:
            return []
        
        try:
            # Convert BGR to RGB for EasyOCR
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Run OCR
            ocr_results = self.ocr_reader.readtext(image_rgb)
            
            price_tags = []
            img_h, img_w = image.shape[:2]
            
            for bbox, text, conf in ocr_results:
                # Check if text looks like a price
                if self._is_price_text(text):
                    # bbox is [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
                    pts = np.array(bbox)
                    x_min = pts[:, 0].min()
                    y_min = pts[:, 1].min()
                    x_max = pts[:, 0].max()
                    y_max = pts[:, 1].max()
                    
                    # Normalize
                    x_norm = x_min / img_w
                    y_norm = y_min / img_h
                    w_norm = (x_max - x_min) / img_w
                    h_norm = (y_max - y_min) / img_h
                    
                    # Try to associate with nearest detection
                    sku_hint = self._find_nearest_sku(
                        [x_norm, y_norm, w_norm, h_norm],
                        detections
                    )
                    
                    price_tags.append({
                        'sku_hint': sku_hint,
                        'price_detected': text,
                        'bbox': [x_norm, y_norm, w_norm, h_norm],
                        'confidence': float(conf)
                    })
            
            return price_tags
            
        except Exception as e:
            logger.error(f"OCR failed: {e}")
            return []
    
    def _is_price_text(self, text: str) -> bool:
        """Check if text looks like a price"""
        import re
        # Match patterns like $1.50, 1.50, $1, etc.
        price_pattern = r'[\$]?\d+\.?\d*'
        return bool(re.search(price_pattern, text))
    
    def _merge_overlapping_boxes(self, boxes: List[Dict]) -> List[Dict]:
        """Merge overlapping/adjacent boxes (fixes split box detections)"""
        if len(boxes) <= 1:
            return boxes

        # Sort by confidence to keep highest confidence boxes
        sorted_boxes = sorted(boxes, key=lambda x: x['conf'], reverse=True)
        merged = []
        used = set()

        for i, box1 in enumerate(sorted_boxes):
            if i in used:
                continue

            # Start with current box
            x1, y1, w1, h1 = box1['bbox']
            max_conf = box1['conf']
            boxes_to_merge = [box1]

            # Check for overlapping boxes
            for j, box2 in enumerate(sorted_boxes[i+1:], start=i+1):
                if j in used:
                    continue

                x2, y2, w2, h2 = box2['bbox']

                # Calculate IoU (Intersection over Union)
                x_left = max(x1, x2)
                y_top = max(y1, y2)
                x_right = min(x1 + w1, x2 + w2)
                y_bottom = min(y1 + h1, y2 + h2)

                if x_right < x_left or y_bottom < y_top:
                    intersection = 0.0
                else:
                    intersection = (x_right - x_left) * (y_bottom - y_top)

                area1 = w1 * h1
                area2 = w2 * h2
                union = area1 + area2 - intersection
                iou = intersection / union if union > 0 else 0

                # Merge if IoU > 0.5 (only merge significantly overlapping boxes from same product)
                # Lower threshold merges too many neighboring products
                if iou > 0.5:
                    boxes_to_merge.append(box2)
                    used.add(j)

            # Merge all overlapping boxes into one bounding box
            if len(boxes_to_merge) > 1:
                logger.debug(f"Merging {len(boxes_to_merge)} overlapping boxes")
                # Get union of all boxes
                all_x = [b['bbox'][0] for b in boxes_to_merge]
                all_y = [b['bbox'][1] for b in boxes_to_merge]
                all_x2 = [b['bbox'][0] + b['bbox'][2] for b in boxes_to_merge]
                all_y2 = [b['bbox'][1] + b['bbox'][3] for b in boxes_to_merge]

                merged_x = min(all_x)
                merged_y = min(all_y)
                merged_x2 = max(all_x2)
                merged_y2 = max(all_y2)

                merged.append({
                    'bbox': [merged_x, merged_y, merged_x2 - merged_x, merged_y2 - merged_y],
                    'conf': max_conf  # Use highest confidence
                })
            else:
                merged.append(box1)

            used.add(i)

        return merged

    def _find_nearest_sku(self, price_bbox: List[float], detections: List[Dict]) -> Optional[str]:
        """Find SKU of nearest detection to price tag"""
        if not detections:
            return None
        
        # Calculate center of price bbox
        px = price_bbox[0] + price_bbox[2] / 2
        py = price_bbox[1] + price_bbox[3] / 2
        
        min_dist = float('inf')
        nearest_sku = None
        
        for det in detections:
            bbox = det['bbox']
            # Calculate center
            dx = bbox[0] + bbox[2] / 2
            dy = bbox[1] + bbox[3] / 2
            
            # Euclidean distance
            dist = np.sqrt((px - dx)**2 + (py - dy)**2)
            
            if dist < min_dist:
                min_dist = dist
                nearest_sku = det['sku']
        
        return nearest_sku
    
    def get_device(self) -> str:
        """Get current device"""
        if self.model is None:
            return "unknown"
        return str(self.model.device)
