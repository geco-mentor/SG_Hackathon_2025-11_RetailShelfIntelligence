"""
Planogram Matching Service Module
Handles detection-to-slot matching and violation detection
"""
from .matcher import PlanogramMatcher, compute_iou, compute_coverage
from .rule_engine import RuleEngine

__all__ = [
    'PlanogramMatcher',
    'RuleEngine',
    'compute_iou',
    'compute_coverage'
]
