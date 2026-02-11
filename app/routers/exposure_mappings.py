from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.product import Product
from app.models.keyword import Keyword
from app.models.blog_account import BlogAccount
from app.models.cafe_account import CafeAccount
from app.models.exposure_mapping import ExposureMapping

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


async def _enrich_mappings(db: AsyncSession, mappings: list[ExposureMapping]) -> list[dict]:
    # 계정 정보를 배치로 조회
    blog_ids = {m.account_id for m in mappings if m.account_type == "blog"}
    cafe_ids = {m.account_id for m in mappings if m.account_type == "cafe"}

    blog_map = {}
    if blog_ids:
        blogs = (await db.execute(
            select(BlogAccount).where(BlogAccount.id.in_(blog_ids))
        )).scalars().all()
        blog_map = {b.id: b for b in blogs}

    cafe_map = {}
    if cafe_ids:
        cafes = (await db.execute(
            select(CafeAccount).where(CafeAccount.id.in_(cafe_ids))
        )).scalars().all()
        cafe_map = {c.id: c for c in cafes}

    result = []
    for m in mappings:
        if m.account_type == "blog":
            account = blog_map.get(m.account_id)
            account_identifier = account.blog_id if account else "삭제됨"
        else:
            account = cafe_map.get(m.account_id)
            if account:
                account_identifier = (
                    f"{account.cafe_id} ({account.writer_id})"
                    if account.writer_id
                    else account.cafe_id
                )
            else:
                account_identifier = "삭제됨"

        result.append({
            "id": m.id,
            "product_id": m.product_id,
            "keyword_id": m.keyword_id,
            "account_type": m.account_type,
            "account_id": m.account_id,
            "created_at": m.created_at,
            "product_name": m.product.name if m.product else "삭제됨",
            "keyword_text": m.keyword.keyword if m.keyword else "삭제됨",
            "account_identifier": account_identifier,
        })
    return result


@router.get("")
async def list_mappings(request: Request, db: AsyncSession = Depends(get_db)):
    mappings = (
        await db.execute(
            select(ExposureMapping)
            .options(
                selectinload(ExposureMapping.product),
                selectinload(ExposureMapping.keyword),
            )
            .order_by(ExposureMapping.created_at.desc())
        )
    ).scalars().all()

    enriched = await _enrich_mappings(db, mappings)

    products = (await db.execute(select(Product).where(Product.is_active == True).order_by(Product.name))).scalars().all()
    keywords = (await db.execute(select(Keyword).where(Keyword.is_active == True).order_by(Keyword.keyword))).scalars().all()
    blog_accounts = (await db.execute(select(BlogAccount).where(BlogAccount.is_active == True))).scalars().all()
    cafe_accounts = (await db.execute(select(CafeAccount).where(CafeAccount.is_active == True))).scalars().all()

    return templates.TemplateResponse("exposure_mappings.html", {
        "request": request,
        "mappings": enriched,
        "products": products,
        "keywords": keywords,
        "blog_accounts": blog_accounts,
        "cafe_accounts": cafe_accounts,
    })


@router.post("/create")
async def create_mapping(
    product_id: int = Form(...),
    keyword_id: int = Form(...),
    account_type: str = Form(...),
    account_id: int = Form(...),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(ExposureMapping).where(
            ExposureMapping.product_id == product_id,
            ExposureMapping.keyword_id == keyword_id,
            ExposureMapping.account_type == account_type,
            ExposureMapping.account_id == account_id,
        )
    )
    if not existing.scalar_one_or_none():
        mapping = ExposureMapping(
            product_id=product_id,
            keyword_id=keyword_id,
            account_type=account_type,
            account_id=account_id,
        )
        db.add(mapping)
        await db.flush()
    return RedirectResponse(url="/mappings", status_code=303)


@router.post("/{mapping_id}/delete")
async def delete_mapping(mapping_id: int, db: AsyncSession = Depends(get_db)):
    mapping = await db.get(ExposureMapping, mapping_id)
    if mapping:
        await db.delete(mapping)
    return RedirectResponse(url="/mappings", status_code=303)
