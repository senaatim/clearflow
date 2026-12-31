from fastapi import APIRouter, Depends, Query
from typing import Optional

from app.models.user import User
from app.models.subscription import tier_has_feature
from app.middleware.subscription import get_user_subscription
from app.api.deps import get_current_user
from app.services.news_service import get_live_news

router = APIRouter()

_CATEGORIES = ["market", "economy", "company", "earnings", "policy"]
_FREE_LIMIT = 5


@router.get("")
@router.get("/")
async def get_news(
    category: Optional[str] = None,
    symbol: Optional[str] = None,
    refresh: bool = Query(False),
    limit: int = Query(20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
):
    subscription = await get_user_subscription(current_user.id)
    is_free = not subscription or not tier_has_feature(subscription.tier, "full_screener")

    articles = await get_live_news(force_refresh=refresh)

    if category and category in _CATEGORIES:
        articles = [a for a in articles if a["category"] == category]

    if symbol:
        target = symbol.upper()
        articles = [a for a in articles if target in a.get("related_symbols", [])]

    if is_free:
        articles = articles[:_FREE_LIMIT]
    else:
        articles = articles[:limit]

    return {
        "articles": articles,
        "total_count": len(articles),
        "is_limited": is_free,
        "categories": _CATEGORIES,
    }