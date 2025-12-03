"""
Rule engine for generating staff actions from violations
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import uuid
from timezone_utils import now_sgt, now_sgt_iso

logger = logging.getLogger(__name__)


class RuleEngine:
    """
    Converts violations into actionable tasks for staff
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize rule engine with configuration

        Args:
            config: Configuration dictionary with rules settings
        """
        self.config = config
        self.rules = config.get('rules', {})
        self.high_priority_for_top_sku = self.rules.get('high_priority_for_top_sku', True)
        self.default_due_hours = self.rules.get('default_due_hours', 24)
        self.priorities = self.rules.get('priorities', {
            'missing': 'High',
            'misplaced': 'Medium',
            'unexpected': 'Medium',
            'facings_short': 'Medium',
            'price_mismatch': 'Low'
        })

        logger.info(f"RuleEngine initialized: high_priority_for_top_sku={self.high_priority_for_top_sku}, "
                   f"default_due_hours={self.default_due_hours}")

    def generate_actions(
        self,
        scan_id: str,
        violations: List[Dict[str, Any]],
        planogram_slots: Optional[Dict[str, Dict]] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate actions from violations

        Args:
            scan_id: Scan identifier
            violations: List of violation dictionaries
            planogram_slots: Optional dict of slot_id -> slot_info for context

        Returns:
            List of action dictionaries
        """
        actions = []
        planogram_slots = planogram_slots or {}

        for violation in violations:
            violation_type = violation['type']

            if violation_type == 'missing':
                action = self._create_restock_action(scan_id, violation)
            elif violation_type == 'misplaced':
                action = self._create_move_action(scan_id, violation, planogram_slots)
            elif violation_type == 'unexpected':
                action = self._create_remove_action(scan_id, violation)
            elif violation_type == 'facings_short':
                action = self._create_add_facings_action(scan_id, violation)
            elif violation_type == 'price_mismatch':
                action = self._create_reprint_label_action(scan_id, violation)
            else:
                logger.warning(f"Unknown violation type: {violation_type}")
                continue

            if action:
                actions.append(action)

        logger.info(f"Generated {len(actions)} actions from {len(violations)} violations")

        return actions

    def _create_restock_action(self, scan_id: str, violation: Dict) -> Dict[str, Any]:
        """
        Create RESTOCK action for missing products

        Args:
            scan_id: Scan ID
            violation: Violation dict with 'expected_sku', 'slot_id', etc.

        Returns:
            Action dict
        """
        is_top_sku = violation.get('details', {}).get('is_top_sku', False)
        priority = 'High' if (is_top_sku and self.high_priority_for_top_sku) else self.priorities.get('missing', 'High')

        # Estimate quantity based on expected facings
        qty_estimate = violation.get('details', {}).get('expected_facings', 1)

        due_by = now_sgt() + timedelta(hours=self.default_due_hours)

        return {
            'action_id': f"ACT-{uuid.uuid4().hex[:8].upper()}",
            'type': 'RESTOCK',
            'priority': priority,
            'sku': violation['expected_sku'],
            'slot_id': violation['slot_id'],
            'qty_estimate': qty_estimate,
            'due_by': due_by.isoformat() + 'Z',
            'status': 'OPEN',
            'details': {
                'scan_id': scan_id,
                'violation_type': 'missing',
                'is_top_sku': is_top_sku
            }
        }

    def _create_move_action(
        self,
        scan_id: str,
        violation: Dict,
        planogram_slots: Dict[str, Dict]
    ) -> Dict[str, Any]:
        """
        Create MOVE action for misplaced products

        Args:
            scan_id: Scan ID
            violation: Violation dict
            planogram_slots: Planogram slot info

        Returns:
            Action dict
        """
        is_top_sku = violation.get('details', {}).get('is_top_sku', False)
        priority = 'High' if (is_top_sku and self.high_priority_for_top_sku) else self.priorities.get('misplaced', 'Medium')

        from_slot = violation['slot_id']

        # Try to find the correct slot for the found SKU
        found_sku = violation['found_sku']
        to_slot = None
        for slot_id, slot_info in planogram_slots.items():
            if slot_info.get('sku') == found_sku:
                to_slot = slot_id
                break

        due_by = now_sgt() + timedelta(hours=self.default_due_hours)

        return {
            'action_id': f"ACT-{uuid.uuid4().hex[:8].upper()}",
            'type': 'MOVE',
            'priority': priority,
            'sku': violation['found_sku'],
            'slot_id': violation['slot_id'],
            'from_slot': from_slot,
            'to_slot': to_slot or 'unknown',
            'due_by': due_by.isoformat() + 'Z',
            'status': 'OPEN',
            'details': {
                'scan_id': scan_id,
                'violation_type': 'misplaced',
                'expected_sku': violation['expected_sku'],
                'found_sku': violation['found_sku'],
                'confidence': violation.get('details', {}).get('confidence'),
                'is_top_sku': is_top_sku
            }
        }

    def _create_remove_action(self, scan_id: str, violation: Dict) -> Dict[str, Any]:
        """
        Create REMOVE_OR_RELOCATE action for unexpected products

        Args:
            scan_id: Scan ID
            violation: Violation dict

        Returns:
            Action dict
        """
        priority = self.priorities.get('unexpected', 'Medium')
        due_by = now_sgt() + timedelta(hours=self.default_due_hours)

        return {
            'action_id': f"ACT-{uuid.uuid4().hex[:8].upper()}",
            'type': 'REMOVE_OR_RELOCATE',
            'priority': priority,
            'sku': violation['found_sku'],
            'slot_id': None,
            'due_by': due_by.isoformat() + 'Z',
            'status': 'OPEN',
            'details': {
                'scan_id': scan_id,
                'violation_type': 'unexpected',
                'confidence': violation.get('details', {}).get('confidence'),
                'bbox': violation.get('details', {}).get('bbox')
            }
        }

    def _create_add_facings_action(self, scan_id: str, violation: Dict) -> Dict[str, Any]:
        """
        Create ADD_FACINGS action for insufficient facings

        Args:
            scan_id: Scan ID
            violation: Violation dict

        Returns:
            Action dict
        """
        is_top_sku = violation.get('details', {}).get('is_top_sku', False)
        priority = 'High' if (is_top_sku and self.high_priority_for_top_sku) else self.priorities.get('facings_short', 'Medium')

        shortage = violation.get('details', {}).get('shortage', 1)
        due_by = now_sgt() + timedelta(hours=self.default_due_hours)

        return {
            'action_id': f"ACT-{uuid.uuid4().hex[:8].upper()}",
            'type': 'ADD_FACINGS',
            'priority': priority,
            'sku': violation['expected_sku'],
            'slot_id': None,  # Multiple slots may be involved
            'needed': shortage,
            'due_by': due_by.isoformat() + 'Z',
            'status': 'OPEN',
            'details': {
                'scan_id': scan_id,
                'violation_type': 'facings_short',
                'expected_facings': violation.get('details', {}).get('expected_facings'),
                'found_facings': violation.get('details', {}).get('found_facings'),
                'is_top_sku': is_top_sku
            }
        }

    def _create_reprint_label_action(self, scan_id: str, violation: Dict) -> Dict[str, Any]:
        """
        Create REPRINT_LABEL action for price mismatches

        Args:
            scan_id: Scan ID
            violation: Violation dict

        Returns:
            Action dict
        """
        priority = self.priorities.get('price_mismatch', 'Low')
        due_by = now_sgt() + timedelta(hours=self.default_due_hours * 2)  # Longer due time for low priority

        return {
            'action_id': f"ACT-{uuid.uuid4().hex[:8].upper()}",
            'type': 'REPRINT_LABEL',
            'priority': priority,
            'sku': violation.get('expected_sku'),
            'slot_id': violation.get('slot_id'),
            'due_by': due_by.isoformat() + 'Z',
            'status': 'OPEN',
            'details': {
                'scan_id': scan_id,
                'violation_type': 'price_mismatch',
                'expected_price': violation.get('details', {}).get('expected_price'),
                'found_price': violation.get('details', {}).get('found_price')
            }
        }
