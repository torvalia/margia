"""
/api/policy — active policy rules with citations.
Supports optional override of thresholds for simulation only.
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
import app.policy as pol

router = APIRouter(prefix="/api/policy", tags=["policy"])


@router.get("")
async def get_policy():
    return pol.as_dict()


class SimOverride(BaseModel):
    margin_floor_pct: Optional[float] = None
    cost_increase_threshold_pct: Optional[float] = None


@router.post("/simulate")
async def simulate_policy(override: SimOverride):
    """Return policy with overridden thresholds — clearly labelled as simulation."""
    result = pol.as_dict()
    result["simulation"] = True
    result["overrides"] = {}
    if override.margin_floor_pct is not None:
        result["overrides"]["margin_floor_pct"] = override.margin_floor_pct
    if override.cost_increase_threshold_pct is not None:
        result["overrides"]["cost_increase_threshold_pct"] = override.cost_increase_threshold_pct
    return result
