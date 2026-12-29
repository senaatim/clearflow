"""
Tax Optimization Calculator for ClearFlow (NGX / Naira).

Provides tax-loss harvesting recommendations, disposal tax impact estimates,
and sale-timing guidance in Nigerian Naira (₦).
"""

from typing import Any
from app.schemas.common import TaxHarvestingOpportunity


# NGX sector peer alternatives (illustrative peers, not investment advice)
NGX_PEER_REPLACEMENTS: dict[str, str] = {
    "DANGCEM": "BUACEMENT",
    "BUACEMENT": "WAPCO",
    "WAPCO": "DANGCEM",
    "GTCO": "ZENITHBANK",
    "ZENITHBANK": "GTCO",
    "ACCESSCORP": "UBA",
    "UBA": "ACCESSCORP",
    "FBNH": "STANBIC",
    "STANBIC": "FIDELITYBK",
    "FIDELITYBK": "STANBIC",
    "MTNN": "AIRTELAFRI",
    "AIRTELAFRI": "MTNN",
    "SEPLAT": "CONOIL",
    "CONOIL": "SEPLAT",
    "NESTLE": "BUAFOODS",
    "BUAFOODS": "NESTLE",
    "OKOMUOIL": "PRESCO",
    "PRESCO": "OKOMUOIL",
}


class TaxOptimizer:
    """Tax optimization helper for NGX portfolios."""

    def __init__(self, effective_tax_rate: float = 0.15):
        # Configurable baseline rate (e.g., 0.15 = 15% illustrative rate)
        self.effective_tax_rate = effective_tax_rate

    def find_harvesting_opportunities(
        self,
        assets: list,
        min_loss: float = 10_000.0,
    ) -> list[TaxHarvestingOpportunity]:
        """
        Find unrealized loss positions (in ₦) that may be candidates for
        tax-loss harvesting / portfolio review.
        """
        opportunities: list[TaxHarvestingOpportunity] = []

        for asset in assets:
            gain_loss = getattr(asset, "gain_loss", None)

            if gain_loss is None:
                quantity = getattr(asset, "quantity", 0) or 0
                avg_cost = getattr(asset, "average_cost", 0) or 0
                current_price = getattr(asset, "current_price", avg_cost) or 0

                cost_basis = quantity * avg_cost
                current_value = quantity * current_price
                gain_loss = current_value - cost_basis

            if gain_loss < -min_loss:
                unrealized_loss = abs(gain_loss)
                symbol = str(getattr(asset, "symbol", "UNKNOWN")).upper()
                estimated_savings = unrealized_loss * self.effective_tax_rate

                opportunities.append(
                    TaxHarvestingOpportunity(
                        asset_id=getattr(asset, "id", "unknown"),
                        symbol=symbol,
                        unrealized_loss=round(unrealized_loss, 2),
                        potential_tax_savings=round(estimated_savings, 2),
                        suggested_replacement=NGX_PEER_REPLACEMENTS.get(symbol),
                        wash_sale_risk=False,
                    )
                )

        opportunities.sort(key=lambda x: x.potential_tax_savings, reverse=True)
        return opportunities

    def calculate_tax_impact(
        self,
        proceeds: float,
        cost_basis: float,
        holding_period: str = "short",
    ) -> dict:
        """
        Estimate tax impact (in ₦) of a disposal.
        """
        gain_loss = proceeds - cost_basis
        tax_liability = round(gain_loss * self.effective_tax_rate, 2) if gain_loss > 0 else 0.0

        return {
            "currency": "NGN",
            "proceeds": round(proceeds, 2),
            "cost_basis": round(cost_basis, 2),
            "gain_loss": round(gain_loss, 2),
            "holding_period": holding_period,
            "tax_rate": self.effective_tax_rate,
            "tax_liability": tax_liability,
            "net_proceeds": round(proceeds - tax_liability, 2),
        }

    def optimize_sale_timing(
        self,
        assets_to_sell: list[dict],
        target_amount: float,
    ) -> dict:
        """
        Order candidate positions to raise `target_amount` (in ₦) while
        prioritizing loss-making or lower-gain positions first.
        """
        sorted_assets = sorted(
            assets_to_sell,
            key=lambda x: (
                0 if x.get("gain_loss", 0) < 0 else (
                    1 if x.get("holding_period") == "long" else 2
                ),
                abs(x.get("gain_loss", 0)),
            ),
        )

        selected: list[dict[str, Any]] = []
        running_total = 0.0
        total_tax = 0.0

        for asset in sorted_assets:
            if running_total >= target_amount:
                break

            value = float(asset.get("value", 0) or 0)
            gain_loss = float(asset.get("gain_loss", 0) or 0)
            holding_period = asset.get("holding_period", "short")
            tax = round(gain_loss * self.effective_tax_rate, 2) if gain_loss > 0 else 0.0

            selected.append({
                **asset,
                "tax_impact": tax,
            })
            running_total += value
            total_tax += tax

        return {
            "currency": "NGN",
            "target_amount": round(target_amount, 2),
            "actual_amount": round(running_total, 2),
            "assets_to_sell": selected,
            "total_tax_impact": round(total_tax, 2),
            "net_proceeds": round(running_total - total_tax, 2),
            "recommendations": self._generate_timing_recommendations(selected),
        }

    def _generate_timing_recommendations(self, selected_assets: list[dict]) -> list[str]:
        recommendations: list[str] = []

        if any(a.get("gain_loss", 0) < 0 for a in selected_assets):
            recommendations.append(
                "Realizing positions at a loss can help offset capital gains on other disposals."
            )

        if any(a.get("gain_loss", 0) > 0 for a in selected_assets):
            recommendations.append(
                "Review disposal timing and annual exemption thresholds before locking in large gains."
            )

        if not recommendations:
            recommendations.append("No tax adjustments flagged for the selected positions.")

        return recommendations[:3]