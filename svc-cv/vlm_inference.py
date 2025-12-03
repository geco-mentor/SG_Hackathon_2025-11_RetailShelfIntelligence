"""
Vision-Language Model (VLM) Inference
GPT-4 Vision integration for product identification
"""
import os
import base64
import logging
from typing import List, Dict, Tuple, Optional
import cv2
import numpy as np
from openai import OpenAI

logger = logging.getLogger(__name__)


class VLMInference:
    """GPT-4 Vision inference for product identification"""

    def __init__(self, config: Dict):
        """
        Initialize VLM inference

        Args:
            config: VLM configuration dict
        """
        self.config = config

        # Check environment first (from .env file), then config
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            config_key = config.get('api_key')
            if config_key and config_key != '${OPENAI_API_KEY}':
                api_key = config_key

        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment or config")

        self.client = OpenAI(api_key=api_key)
        self.model = config.get('model', 'gpt-4o')
        self.max_tokens = config.get('max_tokens', 4096)
        self.temperature = config.get('temperature', 0.0)

        logger.info(f"Initialized VLM with model: {self.model}")

    def detect_and_identify_shelf(
        self,
        image: np.ndarray,
        product_catalog: List[Dict]
    ) -> Optional[List[Dict]]:
        """
        Detect and identify ALL products in a full shelf image using GPT-4 Vision

        Args:
            image: Full shelf image (BGR)
            product_catalog: List of possible products

        Returns:
            List of detections with format:
            [{
                'sku': str,
                'conf': float (bbox detection confidence, default 0.95 for VLM),
                'sku_confidence': float (product identification confidence),
                'bbox': [x, y, w, h] (normalized),
                'class_name': str
            }]
            Returns None if VLM fails or low confidence
        """
        try:
            # Encode full image to base64
            _, buffer = cv2.imencode('.jpg', image)
            base64_image = base64.b64encode(buffer).decode('utf-8')

            # Build product list for prompt (limit to top 30 products)
            product_names = [f"- {p['name']} (SKU: {p['sku_id']})" for p in product_catalog[:30]]
            product_list_str = "\n".join(product_names)

            # Create prompt for structured retail shelf analysis
            prompt = f"""You are a vision model specialized in structured retail shelf analysis.

You receive an image of a supermarket shelf.
Your task is to extract every distinct product instance that is clearly visible.

EXPECTED PRODUCTS IN CATALOG:
{product_list_str}

⚠️ VISIBILITY REQUIREMENT - READ CAREFULLY:
INCLUDE ALL products on the shelf, even if partially cut off at image edges!
🚨 CRITICAL: Products at the FAR RIGHT edge of the image are VERY IMPORTANT - do NOT skip them!

For products at image edges (left, right, top, bottom):
- If at least 30% of the product is visible → MUST INCLUDE IT (draw bbox around visible portion only)
- Look ESPECIALLY carefully at the far right edge - there may be a large product there!
- Example: A blue Weet-Bix box partially visible at x=0.9 → INCLUDE IT even if right edge is cut off

ONLY exclude products that are:
- Completely obscured by other products
- Less than 20% visible
- Just a tiny sliver or corner

INSTRUCTIONS:
1. Zoom in on visible price tags and packaging text before extracting (handle glare, small fonts, low lighting)
2. Scan systematically left-to-right, top-to-bottom across ALL shelf rows
3. 🚨 CRITICAL - CHECK FAR RIGHT EDGE: After counting all products, scan the FAR RIGHT edge of the image one more time!
   - There is often a LARGE BLUE WEET-BIX BOX at the far right that gets missed
   - Even if partially cut off at the right edge, INCLUDE IT if you can see at least 30% of the box
4. CRITICAL DUPLICATE COUNTING: If you see identical products side-by-side or in the same row, COUNT EACH BOX CAREFULLY
   - Example: Two "Crunchy Pecan" boxes next to each other = 2 separate entries with different bboxes
   - Even if products look identical, treat each physical box as a unique detection
   - Pay EXTRA attention to products at shelf edges (especially right side) - don't accidentally skip the last box
   - When you see what looks like duplicates, count slowly: "first box at x=0.2, second box at x=0.35, third box at x=0.5..."
5. If text is partially visible or unreadable on an otherwise visible product, mark sku_id as "UNKNOWN" but still include it
6. Read exact brand + variant text on each package to distinguish between similar products
7. Sort detections left-to-right, top-to-bottom before returning JSON

EACH PRODUCT MUST HAVE:
- `sku_id`: exact SKU from catalog OR "UNKNOWN" if text unreadable
- `product_name`: exact name from catalog OR describe what you see if unknown
- `brand`: manufacturer or main brand (e.g., "Post", "Sanitarium", "UNKNOWN")
- `category`: high-level category (e.g., "Cereal", "Snacks", "Dairy")
- `visible_price`: numeric value from printed price tag if readable, else null
- `currency`: "SGD" if price visible, else null
- `bbox`: normalized [x, y, width, height] (values 0.0-1.0) with PRECISE product boundaries (see bbox rules below)
- `confidence`: detection confidence 0.0-1.0 (use 0.9+ for clear text, 0.7-0.9 for partial, 0.5-0.7 for unclear)
- `depth_count`: estimated number of items stacked behind the visible front product (see DEPTH COUNTING section below)

🔍 DEPTH COUNTING (NEW FEATURE):
For each detected product, estimate how many units are stacked BEHIND the visible front item:
- `depth_count`: integer (1 = only front row visible, 2 = one row behind front, 3 = two rows behind, etc.)
- VISUAL CLUES FOR DEPTH:
  * Look for edges/corners of boxes peeking behind the front product
  * Check for slightly different angles or shadows suggesting depth
  * Notice if the product looks "thick" or has visible layers
  * Observe shelf depth - deeper shelves typically hold 2-3 rows of products
  * Standard cereal boxes are ~7cm deep, typical shelf depth is ~30cm = can fit 3-4 boxes deep
- DEFAULT: If no visual evidence of depth, set depth_count = 1
- CONFIDENCE: Only increase depth_count if you see clear visual evidence
- EXAMPLE: If you see one box clearly visible with a glimpse of another box edge behind it, depth_count = 2

VARIANT IDENTIFICATION (CRITICAL):
- "Honey Bunches of Oats" variants: Almond (13220512), Honey Roasted (13220513), Strawberries (13220514)
- "Great Grains" variants: Banana Nut (13020957), Blueberry (13018680), Crunchy Pecan (13021288), Red Berry/Strawberry (13224255)
- "Weet-Bix" variants: Breakfast Cereal (12620098), Aussie Kids (12620717)
Look for text like "Strawberries", "Banana", "Almond", "Pecan" to distinguish variants.

🚨 VERTICALLY STACKED PRODUCTS (CRITICAL):
When you see the SAME PRODUCT stacked vertically in the SAME COLUMN (same horizontal position, different vertical positions):
- ONLY COUNT AS ONE DETECTION - do NOT create separate entries for each stacked box
- This commonly happens with Weet-Bix Aussie Kids (small colorful boxes) which may be stacked 2-3 boxes high
- Create ONE bounding box that encompasses the ENTIRE vertical stack
- Example: Two "Weet-Bix Aussie Kids" boxes at x=0.65, one at y=0.27 and one at y=0.41 → Create ONE detection with bbox covering both
- The bbox should start at the top of the highest box and end at the bottom of the lowest box
- Set depth_count to reflect the vertical stack (e.g., 2 boxes stacked vertically = depth_count: 2)
- ONLY applies to IDENTICAL products in SAME COLUMN - different products side-by-side should still be counted separately

BOUNDING BOX REQUIREMENTS (CRITICAL):
- bbox format: [x, y, width, height] in normalized coordinates (0.0 to 1.0)
- x = left edge position (0.0=left, 1.0=right) - measure from LEFT side of product package
- y = top edge position (0.0=top, 1.0=bottom) - measure from TOP of product package (NOT shelf above)
- width = product width as fraction of total image width (be ACCURATE - measure the actual product width)
- height = product height as fraction of image height (measure product only, EXCLUDE price tags below)

CRITICAL BBOX RULES:
✅ Bbox should be TIGHT around the product package
✅ EXCLUDE empty shelf space above/below the product
✅ EXCLUDE price tag labels mounted on shelf below
✅ Include ONLY the visible product box/package
✅ Measure actual pixel boundaries, don't estimate

Example: Product at x=40%, width=15% of image = [0.4, y, 0.15, height]
NOT [0.4, y, 0.2, height] - that would be too wide!

Return **ONLY JSON** following this structure exactly (no explanations or text outside JSON):

[
  {{
    "sku_id": "exact SKU or UNKNOWN",
    "product_name": "exact name from catalog",
    "brand": "manufacturer name",
    "category": "product category",
    "visible_price": 6.65,
    "currency": "SGD",
    "bbox": [0.0, 0.0, 0.2, 0.33],
    "confidence": 0.92,
    "depth_count": 1
  }}
]

CRITICAL REMINDERS:
⚠️ Scan ALL rows (top, middle, bottom) - don't stop after finding a few products
⚠️ Count duplicates - same product appearing twice = 2 separate entries with different bboxes
⚠️ DOUBLE-CHECK DUPLICATES: After scanning, verify you counted ALL instances of each product
   - Pay EXTRA attention to products at shelf edges (right side especially)
   - If you see 2 identical boxes touching side-by-side, that's 2 separate entries, not 1
   - Count again if unsure - it's better to over-detect than miss duplicates
   - "Great Grains Crunchy Pecan" often appears 2x on the shelf - count EACH box separately!
   - After initial scan, review the image again asking: "Did I miss any duplicate boxes?"
⚠️ READ PACKAGE TEXT CAREFULLY to distinguish variants:
   - Weet-Bix: Look for "Kids" (smaller colorful box) vs "Original" (larger blue box with red stripes)
   - Great Grains: Look for "Banana", "Blueberry", "Pecan", "Red Berry" variant names
   - Honey Bunches: Look for "Almond", "Honey Roasted", "Strawberries" variant names
⚠️ ONLY DETECT FULLY VISIBLE PRODUCTS:
   - DO NOT include products that are partially cut off at the image edges (left, right, top, or bottom)
   - DO NOT include products where more than 10% of the package is outside the frame
   - If a product is clipped or cut off by the image boundary, SKIP IT entirely
   - Only detect products where you can see the complete package within the image
⚠️ Handle glare/blur robustly - if you can partially read text, include it with lower confidence
⚠️ Include price tags from shelf labels if visible and readable
⚠️ Return [] only if absolutely no products are identifiable"""

            # Call GPT-4 Vision
            # GPT-5+ uses max_completion_tokens, GPT-4 uses max_tokens
            api_params = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}",
                                    "detail": "high"  # Use high detail for full shelf
                                }
                            }
                        ]
                    }
                ],
                "temperature": self.temperature
            }

            # Use max_completion_tokens for GPT-5+, max_tokens for GPT-4
            if 'gpt-5' in self.model.lower():
                api_params['max_completion_tokens'] = self.max_tokens
            else:
                api_params['max_tokens'] = self.max_tokens

            response = self.client.chat.completions.create(**api_params)

            # Parse response
            content = response.choices[0].message.content

            # Extract JSON array from response
            import json
            import re

            # Try to find JSON array in response
            json_match = re.search(r'\[.*\]', content, re.DOTALL)
            if not json_match:
                logger.warning("VLM response did not contain valid JSON array")
                return None

            results = json.loads(json_match.group())

            if not isinstance(results, list):
                logger.warning("VLM response is not a list")
                return None

            # Log detailed VLM response
            logger.info(f"📋 VLM Raw Response: {json.dumps(results, indent=2)}")

            # Convert to detection format
            detections = []
            for item in results:
                if not all(k in item for k in ['sku_id', 'bbox', 'confidence']):
                    logger.warning(f"Skipping invalid detection: {item}")
                    continue

                bbox = item['bbox']
                if not (isinstance(bbox, list) and len(bbox) == 4):
                    logger.warning(f"Invalid bbox format: {bbox}")
                    continue

                # Validate bbox values are normalized
                if not all(0 <= val <= 1 for val in bbox):
                    logger.warning(f"Bbox values not normalized: {bbox}")
                    continue

                confidence = float(item['confidence'])

                # Build detection with enhanced metadata
                detection = {
                    'sku': item['sku_id'],
                    'conf': 0.95,  # High confidence for VLM bbox detection
                    'sku_confidence': confidence,
                    'bbox': bbox,
                    'class_name': item.get('product_name', 'product'),
                    'brand': item.get('brand', 'UNKNOWN'),
                    'category': item.get('category', 'Unknown'),
                }

                # Add depth count if available (default to 1 if not provided)
                detection['depth_count'] = item.get('depth_count', 1)

                # Add price information if available
                if item.get('visible_price') is not None:
                    detection['visible_price'] = item['visible_price']
                    detection['currency'] = item.get('currency', 'SGD')

                detections.append(detection)

            if detections:
                avg_conf = sum(d['sku_confidence'] for d in detections) / len(detections)
                logger.info(f"VLM detected {len(detections)} products (avg confidence: {avg_conf:.2f})")
                return detections
            else:
                logger.warning("VLM returned no valid detections")
                return None

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse VLM JSON response: {e}")
            logger.debug(f"Response content: {content}")
            return None
        except Exception as e:
            logger.error(f"VLM full shelf inference failed: {e}")
            return None

    def identify_products_in_region(
        self,
        image: np.ndarray,
        bbox: List[float],
        product_catalog: List[Dict]
    ) -> Optional[Tuple[str, float]]:
        """
        Identify product in a specific region using GPT-4 Vision

        Args:
            image: Full shelf image (BGR)
            bbox: Normalized bounding box [x, y, w, h]
            product_catalog: List of possible products

        Returns:
            (sku_id, confidence) or None
        """
        try:
            # Extract region from image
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

            if region.size == 0:
                return None

            # Encode image to base64
            _, buffer = cv2.imencode('.jpg', region)
            base64_image = base64.b64encode(buffer).decode('utf-8')

            # Build product list for prompt
            product_names = [f"- {p['name']} (SKU: {p['sku_id']})" for p in product_catalog[:20]]
            product_list_str = "\n".join(product_names)

            # Create prompt
            prompt = f"""You are a product identification AI for retail shelf analysis.

Look at the PRIMARY product in this cropped shelf image and identify it from the catalog.

Available products:
{product_list_str}

INSTRUCTIONS:
1. Look at the MAIN product PACKAGE in this crop (ignore neighboring products at edges)
2. CRITICAL: Read text from the PRODUCT PACKAGE ONLY - IGNORE shelf labels/price tags below products
3. Try to read ANY visible text on the PACKAGE:
   - BRAND NAME (e.g., "Post", "Sanitarium", "Great Grains", "Honey Bunches", "Weet-Bix")
   - VARIANT/FLAVOR (e.g., "Banana", "Pecan", "Almond", "Strawberries", "Blueberry", "Red Berry")
4. Match using FUZZY/PARTIAL matching - if 70%+ of text matches catalog variant, return that SKU
5. IMPORTANT: If product is readable but NOT in catalog, return "UNKNOWN" (not null)

PRIORITIZE PACKAGE TEXT OVER SHELF LABELS:
- ✅ Read text ON the cereal box/package itself (brand, variant, flavor)
- ❌ IGNORE small text on shelf labels/price tags BELOW the package
- ❌ Shelf labels may have DIFFERENT names than the actual product

FUZZY MATCHING RULES (70%+ similarity):
- "Red Berry" on package + catalog has "Red Berry Almond" → MATCH (SKU 13224255)
- "Blueberry" on package + catalog has "Blueberry Nut Crunch" → MATCH (SKU 13018680)
- "Strawberries" on package + catalog has "Strawberries" → MATCH (SKU 13220513)
- "Morning" on shelf label but package shows "Red Berry" → Use package text, not shelf label

BE LENIENT with PARTIAL text:
- ✅ Even if text is slightly blurry but you can make it out → Identify it
- ✅ Even if you only see part of the variant name → Match to closest catalog item
- ✅ If 70%+ confident it matches a catalog item → Return that SKU
- ✅ If product is readable but NOT in catalog → Return "UNKNOWN" with what you see

ONLY return null in these extreme cases:
- ❌ Completely unreadable text (total blur/occlusion)
- ❌ Only shelf label visible, NO product package visible

EXAMPLES:
- Package shows "Great Grains" + "Bana..." → SKU 13020957 (Banana Nut Crunch)
- Package shows "Great Grains" + "Red Berry" → SKU 13224255 (Red Berry Almond Crunch) - IGNORE shelf label "Morning"
- Package shows "Great Grains" + "Blueberry" → SKU 13018680 (Blueberry Nut Crunch)
- Package shows "Honey Bunches" + "Alm..." → SKU 13220512 (Almonds)
- Package shows "Whole Grain Rolled Oats" (NOT in catalog) → "UNKNOWN"

VALIDATION:
After identifying:
- Found in catalog with 70%+ match → Return exact SKU with confidence 0.75-0.95
- NOT in catalog but readable → Return "UNKNOWN" with confidence 0.75-0.95
- Unreadable → null

JSON response:
{{
  "sku_id": "exact SKU or UNKNOWN or null",
  "confidence": 0.0-1.0,
  "product_name": "exact name from list OR what you see ON THE PACKAGE",
  "reasoning": "brand + variant text read FROM PACKAGE (not shelf label)"
}}"""

            # Call GPT Vision (GPT-4 or GPT-5)
            api_params = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}",
                                    "detail": "high"  # Use high detail for accuracy
                                }
                            }
                        ]
                    }
                ],
                "temperature": self.temperature
            }

            # Use max_completion_tokens for GPT-5+, max_tokens for GPT-4
            if 'gpt-5' in self.model.lower():
                api_params['max_completion_tokens'] = self.max_tokens
            else:
                api_params['max_tokens'] = self.max_tokens

            response = self.client.chat.completions.create(**api_params)

            # Parse response
            content = response.choices[0].message.content

            # Extract JSON from response
            import json
            import re

            # Try to find JSON in response
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())

                # Always log the full response for debugging
                logger.info(f"VLM raw response: {result}")

                sku_id = result.get('sku_id')
                confidence = result.get('confidence', 0)

                # Accept both catalog SKUs and UNKNOWN products (if confidence > 0.5)
                if sku_id and confidence > 0.5:
                    sku = str(sku_id)
                    conf = float(confidence)
                    if sku == "UNKNOWN":
                        product_name = result.get('product_name', 'Unknown Product')
                        logger.info(f"✅ VLM detected UNKNOWN product: {product_name} (confidence: {conf:.2f})")
                    else:
                        logger.info(f"✅ VLM identified SKU: {sku} (confidence: {conf:.2f})")
                    return (sku, conf)
                else:
                    # Log why it failed with full details
                    logger.warning(f"❌ VLM rejection: sku={sku_id}, conf={confidence:.2f}, product={result.get('product_name', 'N/A')}, reason={result.get('reasoning', 'N/A')}")
            else:
                logger.warning(f"VLM returned non-JSON response: {content[:200]}")

            return None

        except Exception as e:
            logger.error(f"VLM inference failed: {e}")
            return None

    def refine_bbox(
        self,
        image: np.ndarray,
        initial_bbox: List[float],
        sku_id: str,
        product_name: str
    ) -> List[float]:
        """
        Refine bounding box for pixel-perfect accuracy using VLM

        Args:
            image: Full shelf image (BGR)
            initial_bbox: Initial bbox from first pass [x, y, w, h] (normalized)
            sku_id: Product SKU
            product_name: Product name

        Returns:
            Refined bbox [x, y, w, h] (normalized)
        """
        try:
            # Extract region with padding for context
            h, w = image.shape[:2]
            x1 = int(initial_bbox[0] * w)
            y1 = int(initial_bbox[1] * h)
            x2 = int((initial_bbox[0] + initial_bbox[2]) * w)
            y2 = int((initial_bbox[1] + initial_bbox[3]) * h)

            # Add 30% padding to capture full product
            pad_w = int(initial_bbox[2] * w * 0.3)
            pad_h = int(initial_bbox[3] * h * 0.3)
            x1_padded = max(0, x1 - pad_w)
            y1_padded = max(0, y1 - pad_h)
            x2_padded = min(w, x2 + pad_w)
            y2_padded = min(h, y2 + pad_h)

            crop = image[y1_padded:y2_padded, x1_padded:x2_padded]

            if crop.size == 0:
                logger.warning(f"Empty crop for bbox refinement: {initial_bbox}")
                return initial_bbox

            # Encode crop to base64
            _, buffer = cv2.imencode('.jpg', crop)
            base64_crop = base64.b64encode(buffer).decode('utf-8')

            # Create bbox refinement prompt
            prompt = f"""You are a computer vision system specializing in PRECISE bounding box detection for retail products.

TASK: Locate the EXACT pixel-perfect bounding box for: "{product_name}" (SKU: {sku_id})

This is a CROPPED region from a shelf. The target product is visible somewhere in this crop.

CRITICAL INSTRUCTIONS:
1. Identify the MAIN product (the one matching the name/SKU)
2. Find the TIGHTEST possible box around ONLY that product's visible package:
   - LEFT edge: First pixel where the product package starts (not shelf/background)
   - RIGHT edge: Last pixel where the product package ends
   - TOP edge: Top of the product box/package (not empty space above)
   - BOTTOM edge: Bottom of the product box/package (EXCLUDE price tags below)

3. EXCLUDE from bbox:
   - Empty shelf space above/below/around the product
   - Price tags mounted on shelf below the product
   - Neighboring products (even if partially visible in crop)
   - Shelf background or dividers

4. Return bbox in normalized coordinates (0.0-1.0) relative to THIS CROPPED IMAGE
   - x = horizontal position of LEFT edge (0.0 = left of crop, 1.0 = right of crop)
   - y = vertical position of TOP edge (0.0 = top of crop, 1.0 = bottom of crop)
   - width = horizontal span of product (fraction of crop width)
   - height = vertical span of product (fraction of crop height)

QUALITY CHECK:
- The bbox should be TIGHT - no wasted space
- If you see the product occupies 40% of the crop width, width should be ~0.4 (not 0.6)
- If the product top starts 10% down from crop top, y should be ~0.1 (not 0.0)

Return ONLY valid JSON (no explanations):
{{
  "bbox": [x, y, width, height],
  "confidence": 0.9
}}"""

            # Call GPT Vision (GPT-4 or GPT-5)
            api_params = {
                "model": self.model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_crop}",
                                    "detail": "high"
                                }
                            }
                        ]
                    }
                ],
                "temperature": 0.0
            }

            # Use max_completion_tokens for GPT-5+, max_tokens for GPT-4
            if 'gpt-5' in self.model.lower():
                api_params['max_completion_tokens'] = 500
            else:
                api_params['max_tokens'] = 500

            response = self.client.chat.completions.create(**api_params)

            content = response.choices[0].message.content

            # Parse JSON
            import json
            import re
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            if not json_match:
                logger.warning(f"No JSON in bbox refinement response for {sku_id}")
                logger.warning(f"VLM response content: {content[:500]}")  # Changed to WARNING to see the response
                return initial_bbox

            try:
                result = json.loads(json_match.group())
                logger.debug(f"Parsed refinement result for {sku_id}: {result}")
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse JSON for {sku_id}: {e}")
                logger.warning(f"JSON string: {json_match.group()[:300]}")
                return initial_bbox

            refined_bbox_crop = result.get('bbox')
            confidence = result.get('confidence', 0.0)

            if not refined_bbox_crop or len(refined_bbox_crop) != 4:
                logger.warning(f"Invalid bbox from refinement for {sku_id}: {result}")
                return initial_bbox

            # Convert crop-relative bbox back to full-image normalized coords
            crop_w = x2_padded - x1_padded
            crop_h = y2_padded - y1_padded

            # Refined bbox in full image pixel coordinates
            refined_x1 = x1_padded + (refined_bbox_crop[0] * crop_w)
            refined_y1 = y1_padded + (refined_bbox_crop[1] * crop_h)
            refined_x2 = refined_x1 + (refined_bbox_crop[2] * crop_w)
            refined_y2 = refined_y1 + (refined_bbox_crop[3] * crop_h)

            # Normalize to full image
            refined_bbox = [
                refined_x1 / w,
                refined_y1 / h,
                (refined_x2 - refined_x1) / w,
                (refined_y2 - refined_y1) / h
            ]

            # Validate refined bbox
            if not all(0 <= val <= 1 for val in refined_bbox):
                logger.warning(f"Refined bbox out of bounds for {sku_id}: {refined_bbox}")
                return initial_bbox

            logger.info(f"✨ Refined bbox for {sku_id}: {initial_bbox} → {refined_bbox} (conf: {confidence:.2f})")
            return refined_bbox

        except Exception as e:
            logger.error(f"Bbox refinement failed for {sku_id}: {e}")
            return initial_bbox
