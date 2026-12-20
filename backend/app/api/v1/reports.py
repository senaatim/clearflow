import csv
import io
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.api.deps import get_current_user
from app.middleware.subscription import Features, require_subscription
from app.models.asset import Asset
from app.models.portfolio import Portfolio
from app.models.transaction import Transaction
from app.models.user import User

router = APIRouter()

_reports: dict[str, dict] = {}

REPORT_TITLES = {
    "performance": "Performance Report",
    "tax": "Tax Report",
    "risk": "Risk Report",
    "comprehensive": "Comprehensive Report",
}


class GenerateReportRequest(BaseModel):
    type: str = "comprehensive"
    portfolio_id: Optional[str] = None


def _escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_minimal_pdf(lines: list[str]) -> bytes:
    """Build a valid single-page PDF document containing text lines."""
    stream_parts = ["BT", "/F1 11 Tf", "50 750 Td", "16 TL"]
    for idx, line in enumerate(lines):
        safe = _escape_pdf_text(line)
        if idx == 0:
            stream_parts.append(f"({safe}) Tj")
        else:
            stream_parts.append(f"T* ({safe}) Tj")
    stream_parts.append("ET")
    stream_bytes = "\n".join(stream_parts).encode("latin-1", errors="replace")

    obj1 = b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
    obj2 = b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
    obj3 = (
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
    )
    obj4 = b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n"
    obj5 = (
        f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
        + stream_bytes
        + b"\nendstream\nendobj\n"
    )

    header = b"%PDF-1.4\n"
    objects = [obj1, obj2, obj3, obj4, obj5]

    offsets: list[int] = []
    cursor = len(header)
    for obj in objects:
        offsets.append(cursor)
        cursor += len(obj)

    xref_start = cursor
    xref_lines = [f"xref\n0 {len(objects) + 1}\n", "0000000000 65535 f \n"]
    for off in offsets:
        xref_lines.append(f"{off:010d} 00000 n \n")
    xref_bytes = "".join(xref_lines).encode("ascii")

    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_start}\n%%EOF\n"
    ).encode("ascii")

    return header + b"".join(objects) + xref_bytes + trailer


async def _collect_portfolio_snapshot(user_id: str, portfolio_id: Optional[str] = None) -> dict:
    if portfolio_id:
        portfolios = await Portfolio.find(
            Portfolio.id == portfolio_id,
            Portfolio.user_id == user_id,
        ).to_list()
    else:
        portfolios = await Portfolio.find(Portfolio.user_id == user_id).to_list()

    portfolio_ids = [p.id for p in portfolios]
    assets: list[Asset] = []
    transactions: list[Transaction] = []

    if portfolio_ids:
        assets = await Asset.find({"portfolio_id": {"$in": portfolio_ids}}).to_list()
        transactions = (
            await Transaction.find({"portfolio_id": {"$in": portfolio_ids}})
            .sort(-Transaction.executed_at)
            .to_list()
        )

    total_holdings_value = sum(
        float(getattr(a, "current_value", 0) or 0)
        or (float(getattr(a, "quantity", 0) or 0) * float(getattr(a, "current_price", 0) or getattr(a, "average_cost", 0) or 0))
        for a in assets
    )

    return {
        "portfolio_count": len(portfolios),
        "asset_count": len(assets),
        "transaction_count": len(transactions),
        "total_holdings_value_ngn": round(total_holdings_value, 2),
        "assets": assets,
        "transactions": transactions[:25],
    }


def _serialize(r: dict) -> dict:
    return {
        "id": r["id"],
        "user_id": r["user_id"],
        "type": r["type"],
        "title": r["title"],
        "status": r["status"],
        "created_at": r["created_at"],
        "completed_at": r.get("completed_at"),
    }


@router.get("")
async def list_reports(current_user: User = Depends(get_current_user)):
    user_reports = [r for r in _reports.values() if r["user_id"] == current_user.id]
    user_reports.sort(key=lambda r: r["created_at"], reverse=True)
    return [_serialize(r) for r in user_reports]


@router.post("/generate", status_code=status.HTTP_201_CREATED)
async def generate_report(
    payload: GenerateReportRequest,
    current_user: User = Depends(require_subscription(Features.DOWNLOADABLE_REPORTS)),
):
    report_type = payload.type
    if report_type not in REPORT_TITLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid report type '{report_type}'. Expected one of: {', '.join(REPORT_TITLES)}",
        )

    snapshot = await _collect_portfolio_snapshot(current_user.id, payload.portfolio_id)
    report_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    report = {
        "id": report_id,
        "user_id": current_user.id,
        "type": report_type,
        "title": REPORT_TITLES[report_type],
        "status": "completed",
        "created_at": now,
        "completed_at": now,
        "summary": {
            "currency": "NGN",
            "portfolios": snapshot["portfolio_count"],
            "assets": snapshot["asset_count"],
            "transactions": snapshot["transaction_count"],
            "total_holdings_value": snapshot["total_holdings_value_ngn"],
        },
        "transactions": [
            {
                "date": tx.executed_at.strftime("%Y-%m-%d") if getattr(tx, "executed_at", None) else "",
                "type": tx.type.value if hasattr(tx.type, "value") else str(tx.type),
                "symbol": (tx.symbol or "").upper(),
                "quantity": float(tx.quantity or 0),
                "amount_ngn": float(tx.total_amount or 0),
            }
            for tx in snapshot["transactions"]
        ],
    }
    _reports[report_id] = report
    return _serialize(report)


@router.get("/{report_id}")
async def get_report(report_id: str, current_user: User = Depends(get_current_user)):
    report = _reports.get(report_id)
    if not report or report["user_id"] != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return _serialize(report)


@router.get("/{report_id}/download")
async def download_report(
    report_id: str,
    format: str = Query(default="pdf", pattern="^(pdf|csv)$"),
    current_user: User = Depends(get_current_user),
):
    report = _reports.get(report_id)
    if not report or report["user_id"] != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    title = report["title"]
    created = report["created_at"]
    summary = report.get("summary", {})
    total_val = summary.get("total_holdings_value", 0)
    safe_slug = title.lower().replace(" ", "_")

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Report", title])
        writer.writerow(["Generated (UTC)", created])
        writer.writerow(["User", current_user.email])
        writer.writerow(["Currency", "NGN"])
        writer.writerow(["Total Holdings Value (NGN)", total_val])
        writer.writerow([])
        writer.writerow(["Date", "Type", "Symbol", "Quantity", "Amount (NGN)"])
        for tx in report.get("transactions", []):
            writer.writerow([
                tx.get("date", ""),
                tx.get("type", ""),
                tx.get("symbol", ""),
                tx.get("quantity", 0),
                tx.get("amount_ngn", 0),
            ])

        return StreamingResponse(
            io.BytesIO(buf.getvalue().encode("utf-8")),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}.csv"'},
        )

    pdf_lines = [
        f"ClearFlow - {title}",
        f"Generated (UTC): {created}",
        f"Account: {current_user.email}",
        f"Portfolios: {summary.get('portfolios', 0)} | Assets: {summary.get('assets', 0)} | Transactions: {summary.get('transactions', 0)}",
        f"Total Holdings Value: NGN {total_val:,.2f}",
    ]
    for tx in report.get("transactions", [])[:15]:
        pdf_lines.append(
            f"{tx.get('date', '')} | {str(tx.get('type', '')).upper()} | {tx.get('symbol', '-')} | NGN {float(tx.get('amount_ngn', 0)):,.2f}"
        )

    pdf_bytes = _build_minimal_pdf(pdf_lines)
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_slug}.pdf"'},
    )