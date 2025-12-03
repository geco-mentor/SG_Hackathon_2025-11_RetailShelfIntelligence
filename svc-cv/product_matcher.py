"""
Product Matcher - Match OCR text to product catalog
Uses fuzzy string matching to identify products from text
"""
import re
from typing import List, Dict, Optional, Tuple
from difflib import SequenceMatcher
import logging

logger = logging.getLogger(__name__)


class ProductMatcher:
    """Match OCR-extracted text against product catalog"""

    def __init__(self, product_catalog: List[Dict]):
        """
        Initialize with product catalog

        Args:
            product_catalog: List of product dicts with sku_id, name, brand, barcode
        """
        self.catalog = product_catalog
        self._build_search_index()

    def _build_search_index(self):
        """Build searchable index from catalog"""
        self.search_terms = {}

        for product in self.catalog:
            sku = product['sku_id']

            # Extract searchable terms
            terms = set()

            # Brand name
            if 'brand' in product:
                terms.add(product['brand'].lower())
                # Add individual brand words
                terms.update(product['brand'].lower().split())

            # Product name
            if 'name' in product:
                name_lower = product['name'].lower()
                terms.add(name_lower)
                # Add significant words from name
                name_words = re.findall(r'\b\w{3,}\b', name_lower)
                terms.update(name_words)

            # Barcode
            if 'barcode' in product:
                terms.add(product['barcode'])

            # SKU ID itself
            terms.add(sku.lower())

            self.search_terms[sku] = {
                'terms': terms,
                'product': product
            }

        logger.info(f"Built search index for {len(self.catalog)} products")

    def match_text(self, ocr_text: str, min_confidence: float = 0.6) -> Optional[Tuple[str, float]]:
        """
        Match OCR text against product catalog

        Args:
            ocr_text: Text extracted from OCR
            min_confidence: Minimum confidence score (0-1)

        Returns:
            (sku_id, confidence) or None if no match
        """
        if not ocr_text or not ocr_text.strip():
            return None

        text_lower = ocr_text.lower()
        text_words = set(re.findall(r'\b\w{3,}\b', text_lower))

        best_match = None
        best_score = 0.0

        for sku, data in self.search_terms.items():
            score = self._calculate_match_score(text_lower, text_words, data['terms'])

            if score > best_score and score >= min_confidence:
                best_score = score
                best_match = sku

        if best_match:
            logger.debug(f"Matched '{ocr_text[:50]}' to SKU {best_match} (confidence: {best_score:.2f})")
            return (best_match, best_score)

        return None

    def _calculate_match_score(self, text: str, text_words: set, product_terms: set) -> float:
        """
        Calculate match score between text and product terms

        Args:
            text: Full OCR text (lowercase)
            text_words: Set of words from text
            product_terms: Set of searchable terms for product

        Returns:
            Score between 0 and 1
        """
        scores = []

        # Check for exact substring matches (highest weight)
        for term in product_terms:
            if len(term) >= 4 and term in text:
                scores.append(1.0)

        # Check for word-level matches
        matching_words = text_words.intersection(product_terms)
        if matching_words:
            word_score = len(matching_words) / max(len(text_words), len(product_terms))
            scores.append(word_score * 0.8)

        # Fuzzy string matching for brand/product names
        for term in product_terms:
            if len(term) >= 5:  # Only for longer terms
                ratio = SequenceMatcher(None, text, term).ratio()
                if ratio > 0.7:
                    scores.append(ratio * 0.6)

        return max(scores) if scores else 0.0

    def match_barcode(self, barcode: str) -> Optional[str]:
        """
        Match barcode to product SKU

        Args:
            barcode: Barcode string

        Returns:
            SKU ID or None
        """
        for product in self.catalog:
            if product.get('barcode') == barcode:
                return product['sku_id']
        return None

    def get_product_info(self, sku_id: str) -> Optional[Dict]:
        """Get full product information by SKU"""
        if sku_id in self.search_terms:
            return self.search_terms[sku_id]['product']
        return None
