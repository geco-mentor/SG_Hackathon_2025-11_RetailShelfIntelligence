"""
Business Rules Router
Consolidated from svc-rules service
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import datetime
from typing import List, Dict, Optional
from enum import Enum

router = APIRouter(
    prefix="/api/v1/rules",
    tags=["rules"]
)

class RuleSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"

class RuleViolation(BaseModel):
    rule_id: str
    rule_name: str
    severity: RuleSeverity
    message: str
    affected_products: List[str]

class ComplianceRequest(BaseModel):
    shelf_id: str
    detections: List[Dict]
    planogram_id: Optional[str] = None

class ComplianceResponse(BaseModel):
    shelf_id: str
    compliance_score: float
    violations: List[RuleViolation]
    recommendations: List[str]

# In-memory rules storage (replace with database in production)
RULES = {
    "rule_001": {
        "name": "Minimum Stock Level",
        "description": "Products should maintain minimum stock levels",
        "threshold": 3
    },
    "rule_002": {
        "name": "Planogram Compliance",
        "description": "Products should match planogram layout",
        "tolerance": 0.1
    },
    "rule_003": {
        "name": "Shelf Gap Detection",
        "description": "No gaps larger than 20cm allowed",
        "max_gap_cm": 20
    }
}

@router.get("")
def get_rules():
    """Get all available rules"""
    return {"rules": RULES, "total": len(RULES)}

@router.post("/check-compliance", response_model=ComplianceResponse)
async def check_compliance(request: ComplianceRequest):
    """
    Check shelf compliance against business rules and planogram.
    Note: This is a placeholder - actual planogram checking is handled by svc-cv
    """
    violations = []

    # Example rule checks (placeholder logic)
    if len(request.detections) < 5:
        violations.append(RuleViolation(
            rule_id="rule_001",
            rule_name="Minimum Stock Level",
            severity=RuleSeverity.WARNING,
            message="Stock levels below minimum threshold",
            affected_products=["PROD001", "PROD002"]
        ))

    # Calculate compliance score
    total_checks = len(RULES)
    passed_checks = total_checks - len(violations)
    compliance_score = (passed_checks / total_checks) * 100 if total_checks > 0 else 100

    recommendations = []
    if violations:
        recommendations.append("Restock identified products")
        recommendations.append("Review planogram alignment")

    return ComplianceResponse(
        shelf_id=request.shelf_id,
        compliance_score=round(compliance_score, 2),
        violations=violations,
        recommendations=recommendations
    )

@router.post("")
async def create_rule(rule: Dict):
    """Create a new business rule"""
    rule_id = f"rule_{len(RULES) + 1:03d}"
    RULES[rule_id] = rule
    return {"rule_id": rule_id, "message": "Rule created successfully"}

@router.get("/{rule_id}")
async def get_rule(rule_id: str):
    """Get specific rule details"""
    if rule_id not in RULES:
        raise HTTPException(status_code=404, detail="Rule not found")
    return {"rule_id": rule_id, "rule": RULES[rule_id]}
