from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from app.models.user import User

from app.api.deps import get_current_user
from app.middleware.subscription import Features, require_subscription
from app.ml.tax_optimizer import TaxOptimizer
from app.models.asset import Asset
from app.models.portfolio import Portfolio
from app.models.transaction import Transaction, TransactionType
from app.schemas.common import TaxHarvestingOpportunity

_tax_access = require_subscription(Features.TAX_OPTIMIZATION)

router = APIRouter()


class TaxSummaryResponse(BaseModel):
    currency: str = "NGN"
    year: int
    total_realized_gains: float
    total_realized_losses: float
    net_gain_loss: float
    short_term_gains: float
    long_term_gains: float
    estimated_tax_liability: float


def _to_naive_utc(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.utcnow()
    if dt.tzinfo is not None:
        return dt.utctimetuple() and datetime(*dt.utctimetuple()[:6])
    return dt


async def _get_user_portfolio_ids(user_id: str, portfolio_id: Optional[str] = None) -> list[str]:
    if portfolio_id:
        portfolio = await Portfolio.find_one(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == user_id,
        )
        if not portfolio:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found")
        return [portfolio.id]

    portfolios = await Portfolio.find(Portfolio.user_id == user_id).to_list()
    return [p.id for p in portfolios]


async def _compute_realized_disposals(portfolio_ids: list[str], year: int) -> list[dict]:
    if not portfolio_ids:
        return []

    all_txs = await Transaction.find(
        {"portfolio_id": {"$in": portfolio_ids}}
    ).sort(Transaction.executed_at).to_list()

    # Track running average buy cost and weighted buy timestamp per (portfolio_id, symbol)
    buy_qty_map: dict[tuple[str, str], float] = {}
    buy_cost_map: dict[tuple[str, str], float] = {}
    buy_weighted_ts_map: dict[tuple[str, str], float] = {}
    disposals: list[dict] = []

    year_start = datetime(year, 1, 1)
    year_end = datetime(year + 1, 1, 1)

    for tx in all_txs:
        sym = (tx.symbol or "").strip().upper()
        key = (tx.portfolio_id, sym)
        qty = float(tx.quantity or 0)
        fees = float(tx.fees or 0)
        tx_dt = _to_naive_utc(tx.executed_at)
        tx_ts = tx_dt.timestamp()

        if tx.type == TransactionType.buy and sym and qty > 0:
            cost = abs(float(tx.total_amount or 0)) or (qty * float(tx.price or 0))
            total_buy_cost = cost + fees
            buy_qty_map[key] = buy_qty_map.get(key, 0.0) + qty
            buy_cost_map[key] = buy_cost_map.get(key, 0.0) + total_buy_cost
            buy_weighted_ts_map[key] = buy_weighted_ts_map.get(key, 0.0) + (qty * tx_ts)

        elif tx.type == TransactionType.sell:
            proceeds = abs(float(tx.total_amount or 0)) or (qty * float(tx.price or 0))
            available_qty = buy_qty_map.get(key, 0.0)
            available_cost = buy_cost_map.get(key, 0.0)
            available_weighted_ts = buy_weighted_ts_map.get(key, 0.0)

            if sym and qty > 0 and available_qty > 0:
                avg_unit_cost = available_cost / available_qty
                avg_buy_ts = available_weighted_ts / available_qty
                used_qty = min(qty, available_qty)
                cost_basis = round(avg_unit_cost * used_qty + fees, 2)

                buy_qty_map[key] = max(0.0, available_qty - used_qty)
                buy_cost_map[key] = max(0.0, available_cost - (avg_unit_cost * used_qty))
                buy_weighted_ts_map[key] = max(0.0, available_weighted_ts - (avg_buy_ts * used_qty))

                holding_days = max(0, int((tx_ts - avg_buy_ts) // 86400))
            else:
                cost_basis = round(proceeds + fees, 2)
                holding_days = 0

            gain_loss = round(proceeds - cost_basis, 2)
            term = "long" if holding_days >= 365 else "short"

            if year_start <= tx_dt < year_end:
                disposals.append({
                    "id": str(tx.id),
                    "date": tx_dt.strftime("%Y-%m-%d"),
                    "symbol": sym or "UNKNOWN",
                    "type": tx.type.value if hasattr(tx.type, "value") else str(tx.type),
                    "quantity": qty,
                    "proceeds": round(proceeds, 2),
                    "cost_basis": cost_basis,
                    "gain_loss": gain_loss,
                    "term": term,
                })

    return disposals


@router.get("/summary", response_model=TaxSummaryResponse)
async def get_tax_summary(
    year: Optional[int] = None,
    portfolio_id: Optional[str] = None,
    current_user: User = Depends(_tax_access),
):
    target_year = year or datetime.utcnow().year
    portfolio_ids = await _get_user_portfolio_ids(current_user.id, portfolio_id)
    disposals = await _compute_realized_disposals(portfolio_ids, target_year)

    total_gains = sum(d["gain_loss"] for d in disposals if d["gain_loss"] > 0)
    total_losses = sum(d["gain_loss"] for d in disposals if d["gain_loss"] < 0)
    net_gain_loss = total_gains + total_losses

    short_term_gains = sum(d["gain_loss"] for d in disposals if d["gain_loss"] > 0 and d["term"] == "short")
    long_term_gains = sum(d["gain_loss"] for d in disposals if d["gain_loss"] > 0 and d["term"] == "long")

    optimizer = TaxOptimizer()
    estimated_tax = round(net_gain_loss * optimizer.effective_tax_rate, 2) if net_gain_loss > 0 else 0.0

    return TaxSummaryResponse(
        currency="NGN",
        year=target_year,
        total_realized_gains=round(total_gains, 2),
        total_realized_losses=round(total_losses, 2),
        net_gain_loss=round(net_gain_loss, 2),
        short_term_gains=round(short_term_gains, 2),
        long_term_gains=round(long_term_gains, 2),
        estimated_tax_liability=estimated_tax,
    )


@router.get("/harvesting", response_model=list[TaxHarvestingOpportunity])
async def get_harvesting_opportunities(
    portfolio_id: Optional[str] = None,
    current_user: User = Depends(_tax_access),
):
    portfolio_ids = await _get_user_portfolio_ids(current_user.id, portfolio_id)
    assets: list[Asset] = []
    for pid in portfolio_ids:
        p_assets = await Asset.find(Asset.portfolio_id == pid).to_list()
        assets.extend(p_assets)

    optimizer = TaxOptimizer()
    return optimizer.find_harvesting_opportunities(assets)


@router.get("/gains-losses")
async def get_gains_losses(
    year: Optional[int] = None,
    portfolio_id: Optional[str] = None,
    current_user: User = Depends(_tax_access),
):
    target_year = year or datetime.utcnow().year
    portfolio_ids = await _get_user_portfolio_ids(current_user.id, portfolio_id)
    disposals = await _compute_realized_disposals(portfolio_ids, target_year)

    total_gains = sum(d["gain_loss"] for d in disposals if d["gain_loss"] > 0)
    total_losses = sum(d["gain_loss"] for d in disposals if d["gain_loss"] < 0)
    short_term = sum(d["gain_loss"] for d in disposals if d["term"] == "short")
    long_term = sum(d["gain_loss"] for d in disposals if d["term"] == "long")

    return {
        "currency": "NGN",
        "year": target_year,
        "transactions": disposals,
        "summary": {
            "total_gains": round(total_gains, 2),
            "total_losses": round(total_losses, 2),
            "net": round(total_gains + total_losses, 2),
            "short_term_net": round(short_term, 2),
            "long_term_net": round(long_term, 2),
        },
    }


@router.post("/calculate")
async def calculate_tax_impact(
    transactions: list[dict],
    current_user: User = Depends(_tax_access),
):
    optimizer = TaxOptimizer()
    total_gain_loss = 0.0
    short_term = 0.0
    long_term = 0.0

    for tx in transactions:
        if tx.get("gain_loss") is not None:
            gain_loss = float(tx["gain_loss"])
        else:
            gain_loss = float(tx.get("proceeds", 0) or 0) - float(tx.get("cost_basis", 0) or 0)

        total_gain_loss += gain_loss
        if str(tx.get("term", "short")).lower() == "short":
            short_term += gain_loss
        else:
            long_term += gain_loss

    estimated_tax = round(total_gain_loss * optimizer.effective_tax_rate, 2) if total_gain_loss > 0 else 0.0
    effective_rate_pct = round((estimated_tax / total_gain_loss) * 100, 2) if total_gain_loss > 0 else 0.0

    return {
        "currency": "NGN",
        "total_gain_loss": round(total_gain_loss, 2),
        "short_term_gain_loss": round(short_term, 2),
        "long_term_gain_loss": round(long_term, 2),
        "estimated_tax_impact": estimated_tax,
        "effective_tax_rate": effective_rate_pct,
        "recommendations": (
            [
                "Review realized gains against current annual disposal/exemption rules.",
                "Consider harvesting unrealized losses on underperforming positions where appropriate.",
            ]
            if total_gain_loss > 0
            else [
                "No estimated tax liability on net realized losses for this calculation.",
                "Keep accurate cost-basis and fee records for your portfolio ledger.",
            ]
        ),
    }