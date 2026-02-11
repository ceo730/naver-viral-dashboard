import csv
import io

from fastapi import APIRouter, Depends, Request, Form, UploadFile, File, Query
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from loguru import logger

from app.database import get_db
from app.models.keyword import Keyword
from app.models.product import Product

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("")
async def list_keywords(
    request: Request,
    product_id: int | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Keyword)
        .options(selectinload(Keyword.product))
        .order_by(Keyword.created_at.desc())
    )
    if product_id:
        stmt = stmt.where(Keyword.product_id == product_id)

    keywords = (await db.execute(stmt)).scalars().all()

    products = (await db.execute(select(Product).order_by(Product.name))).scalars().all()

    keyword_list = []
    for kw in keywords:
        keyword_list.append({
            "id": kw.id,
            "product_id": kw.product_id,
            "product_name": kw.product.name if kw.product else "",
            "keyword": kw.keyword,
            "is_active": kw.is_active,
            "created_at": kw.created_at,
        })

    return templates.TemplateResponse("keywords.html", {
        "request": request,
        "keywords": keyword_list,
        "products": products,
        "selected_product_id": product_id,
    })


@router.post("/create")
async def create_keyword(
    product_id: int = Form(...),
    keyword: str = Form(...),
    is_active: bool = Form(False),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(
        select(Keyword).where(
            Keyword.product_id == product_id,
            Keyword.keyword == keyword.strip(),
        )
    )
    if existing.scalar_one_or_none():
        return RedirectResponse(url="/keywords?error=duplicate", status_code=303)

    kw = Keyword(product_id=product_id, keyword=keyword.strip(), is_active=is_active)
    db.add(kw)
    await db.flush()
    return RedirectResponse(url="/keywords", status_code=303)


@router.post("/upload-csv")
async def upload_csv(
    product_id: int = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    content = await file.read()
    text = content.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(text))

    added = 0
    skipped = 0
    for row in reader:
        if not row:
            continue
        kw_text = row[0].strip()
        if not kw_text:
            continue

        existing = await db.execute(
            select(Keyword).where(
                Keyword.product_id == product_id,
                Keyword.keyword == kw_text,
            )
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        db.add(Keyword(product_id=product_id, keyword=kw_text, is_active=True))
        added += 1

    await db.flush()
    logger.info(f"CSV upload: added={added}, skipped(duplicates)={skipped}")
    return RedirectResponse(url="/keywords", status_code=303)


@router.post("/{keyword_id}/update")
async def update_keyword(
    keyword_id: int,
    keyword: str = Form(...),
    is_active: bool = Form(False),
    db: AsyncSession = Depends(get_db),
):
    kw = await db.get(Keyword, keyword_id)
    if kw:
        kw.keyword = keyword.strip()
        kw.is_active = is_active
    return RedirectResponse(url="/keywords", status_code=303)


@router.post("/{keyword_id}/delete")
async def delete_keyword(keyword_id: int, db: AsyncSession = Depends(get_db)):
    kw = await db.get(Keyword, keyword_id)
    if kw:
        await db.delete(kw)
    return RedirectResponse(url="/keywords", status_code=303)


@router.post("/{keyword_id}/toggle")
async def toggle_keyword(keyword_id: int, db: AsyncSession = Depends(get_db)):
    kw = await db.get(Keyword, keyword_id)
    if kw:
        kw.is_active = not kw.is_active
    return RedirectResponse(url="/keywords", status_code=303)
