from datetime import date

from fastapi import APIRouter, Depends, Request, Query
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.product import Product
from app.models.keyword import Keyword
from app.models.blog_account import BlogAccount
from app.models.cafe_account import CafeAccount
from app.models.exposure_mapping import ExposureMapping
from app.models.monitoring_result import MonitoringResult

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
async def dashboard(
    request: Request,
    check_date: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    target_date = date.fromisoformat(check_date) if check_date else date.today()

    product_count = (await db.execute(select(func.count(Product.id)))).scalar() or 0
    keyword_count = (await db.execute(select(func.count(Keyword.id)))).scalar() or 0
    blog_count = (await db.execute(select(func.count(BlogAccount.id)))).scalar() or 0
    cafe_count = (await db.execute(select(func.count(CafeAccount.id)))).scalar() or 0
    mapping_count = (await db.execute(select(func.count(ExposureMapping.id)))).scalar() or 0

    results_stmt = (
        select(MonitoringResult)
        .where(MonitoringResult.check_date == target_date)
        .options(
            selectinload(MonitoringResult.exposure_mapping)
            .selectinload(ExposureMapping.product),
            selectinload(MonitoringResult.exposure_mapping)
            .selectinload(ExposureMapping.keyword),
        )
        .order_by(MonitoringResult.created_at.desc())
    )
    results = (await db.execute(results_stmt)).scalars().all()

    # 계정 정보를 배치로 조회
    blog_ids = set()
    cafe_ids = set()
    for r in results:
        if r.exposure_mapping:
            if r.exposure_mapping.account_type == "blog":
                blog_ids.add(r.exposure_mapping.account_id)
            else:
                cafe_ids.add(r.exposure_mapping.account_id)

    blog_accounts_map = {}
    if blog_ids:
        blogs = (await db.execute(
            select(BlogAccount).where(BlogAccount.id.in_(blog_ids))
        )).scalars().all()
        blog_accounts_map = {b.id: b for b in blogs}

    cafe_accounts_map = {}
    if cafe_ids:
        cafes = (await db.execute(
            select(CafeAccount).where(CafeAccount.id.in_(cafe_ids))
        )).scalars().all()
        cafe_accounts_map = {c.id: c for c in cafes}

    enriched_results = []
    for r in results:
        mapping = r.exposure_mapping
        if not mapping:
            continue

        if mapping.account_type == "blog":
            account = blog_accounts_map.get(mapping.account_id)
            account_identifier = account.blog_id if account else "?"
        else:
            account = cafe_accounts_map.get(mapping.account_id)
            if account:
                account_identifier = (
                    f"{account.cafe_id} ({account.writer_id})"
                    if account.writer_id
                    else account.cafe_id
                )
            else:
                account_identifier = "?"

        enriched_results.append({
            "id": r.id,
            "product_name": mapping.product.name if mapping.product else "?",
            "keyword_text": mapping.keyword.keyword if mapping.keyword else "?",
            "account_type": mapping.account_type,
            "account_identifier": account_identifier,
            "api_found": r.api_found,
            "api_rank": r.api_rank,
            "browser_found": r.browser_found,
            "browser_rank": r.browser_rank,
            "status": r.status,
            "previous_status": r.previous_status,
            "status_changed": r.status_changed,
            "rank_change": r.rank_change,
        })

    exposed_count = sum(1 for r in enriched_results if r["status"] == "exposed")
    not_exposed_count = sum(1 for r in enriched_results if r["status"] == "not_exposed")
    changed_count = sum(1 for r in enriched_results if r["status_changed"])

    # 모니터링 상태
    from app.services.monitoring import monitoring_status

    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "target_date": target_date.isoformat(),
        "product_count": product_count,
        "keyword_count": keyword_count,
        "blog_count": blog_count,
        "cafe_count": cafe_count,
        "mapping_count": mapping_count,
        "results": enriched_results,
        "exposed_count": exposed_count,
        "not_exposed_count": not_exposed_count,
        "changed_count": changed_count,
        "monitoring_status": monitoring_status,
    })


@router.post("/run-monitoring")
async def trigger_monitoring():
    from app.services.monitoring import run_monitoring, monitoring_status
    import asyncio

    if monitoring_status["running"]:
        return RedirectResponse(url="/?msg=already_running", status_code=303)

    asyncio.create_task(run_monitoring())
    return RedirectResponse(url="/?msg=started", status_code=303)


@router.get("/api/monitoring-status")
async def get_monitoring_status():
    from app.services.monitoring import monitoring_status
    return monitoring_status
