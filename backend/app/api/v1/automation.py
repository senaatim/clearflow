import uuid
from datetime import datetime
from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.models.user import User

router = APIRouter()

# In-memory store (resets on restart)
_rules: dict[str, dict] = {}
_user_settings: dict[str, dict] = {}


class CreateRuleRequest(BaseModel):
    name: str = "Unnamed Rule"
    type: str = "alert"
    conditions: dict[str, Any] = {}
    actions: dict[str, Any] = {}


class UpdateRuleRequest(BaseModel):
    name: Optional[str] = None
    conditions: Optional[dict[str, Any]] = None
    actions: Optional[dict[str, Any]] = None


class ToggleRuleRequest(BaseModel):
    isActive: Optional[bool] = None
    is_active: Optional[bool] = None


class AutomationSettingsRequest(BaseModel):
    autoRebalance: Optional[bool] = None
    dividendReinvestment: Optional[bool] = None
    taxLossAlerts: Optional[bool] = None


def _serialize(r: dict) -> dict:
    return {
        "id": r["id"],
        "user_id": r["user_id"],
        "name": r["name"],
        "type": r["type"],
        "conditions": r["conditions"],
        "actions": r["actions"],
        "is_active": r["is_active"],
        "last_triggered": r.get("last_triggered"),
        "created_at": r["created_at"],
        "updated_at": r["updated_at"],
    }


def _get_settings(user_id: str) -> dict:
    if user_id not in _user_settings:
        _user_settings[user_id] = {
            "auto_rebalance": True,
            "dividend_reinvestment": False,
            "tax_loss_alerts": True,
        }
    return _user_settings[user_id]


@router.get("/rules")
async def list_rules(current_user: User = Depends(get_current_user)):
    user_rules = [r for r in _rules.values() if r["user_id"] == current_user.id]
    user_rules.sort(key=lambda r: r["created_at"], reverse=True)
    return [_serialize(r) for r in user_rules]


@router.post("/rules", status_code=status.HTTP_201_CREATED)
async def create_rule(payload: CreateRuleRequest, current_user: User = Depends(get_current_user)):
    rule_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    name = (payload.name or "").strip() or "Unnamed Rule"
    rule_type = payload.type if payload.type in {"rebalance", "contribution", "alert"} else "alert"

    rule = {
        "id": rule_id,
        "user_id": current_user.id,
        "name": name,
        "type": rule_type,
        "conditions": payload.conditions or {},
        "actions": payload.actions or {},
        "is_active": True,
        "last_triggered": None,
        "created_at": now,
        "updated_at": now,
    }
    _rules[rule_id] = rule
    return _serialize(rule)


@router.patch("/rules/{rule_id}")
async def update_rule(
    rule_id: str,
    payload: UpdateRuleRequest,
    current_user: User = Depends(get_current_user),
):
    rule = _rules.get(rule_id)
    if not rule or rule["user_id"] != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found.")

    if payload.name is not None:
        rule["name"] = payload.name.strip() or rule["name"]
    if payload.conditions is not None:
        rule["conditions"] = payload.conditions
    if payload.actions is not None:
        rule["actions"] = payload.actions

    rule["updated_at"] = datetime.utcnow().isoformat()
    return _serialize(rule)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rule(rule_id: str, current_user: User = Depends(get_current_user)):
    rule = _rules.get(rule_id)
    if not rule or rule["user_id"] != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found.")
    del _rules[rule_id]


@router.post("/rules/{rule_id}/toggle")
async def toggle_rule(
    rule_id: str,
    payload: ToggleRuleRequest,
    current_user: User = Depends(get_current_user),
):
    rule = _rules.get(rule_id)
    if not rule or rule["user_id"] != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rule not found.")

    desired = payload.isActive if payload.isActive is not None else payload.is_active
    rule["is_active"] = desired if desired is not None else (not rule["is_active"])
    rule["updated_at"] = datetime.utcnow().isoformat()
    return _serialize(rule)


@router.get("/settings")
async def get_automation_settings(current_user: User = Depends(get_current_user)):
    s = _get_settings(current_user.id)
    return {
        "auto_rebalance": s["auto_rebalance"],
        "dividend_reinvestment": s["dividend_reinvestment"],
        "tax_loss_alerts": s["tax_loss_alerts"],
    }


@router.patch("/settings")
async def update_automation_settings(
    payload: AutomationSettingsRequest,
    current_user: User = Depends(get_current_user),
):
    s = _get_settings(current_user.id)
    if payload.autoRebalance is not None:
        s["auto_rebalance"] = payload.autoRebalance
    if payload.dividendReinvestment is not None:
        s["dividend_reinvestment"] = payload.dividendReinvestment
    if payload.taxLossAlerts is not None:
        s["tax_loss_alerts"] = payload.taxLossAlerts

    return {
        "auto_rebalance": s["auto_rebalance"],
        "dividend_reinvestment": s["dividend_reinvestment"],
        "tax_loss_alerts": s["tax_loss_alerts"],
    }