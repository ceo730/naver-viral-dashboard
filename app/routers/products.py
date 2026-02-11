import re

from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from loguru import logger
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.blog_account import BlogAccount
from app.models.cafe_account import CafeAccount
from app.models.exposure_mapping import ExposureMapping
from app.models.product import Product
from app.models.keyword import Keyword

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("")
async def list_products(request: Request, db: AsyncSession = Depends(get_db)):
    stmt = (
        select(
            Product,
            func.count(Keyword.id).label("keyword_count"),
        )
        .outerjoin(Keyword, Keyword.product_id == Product.id)
        .group_by(Product.id)
        .order_by(Product.created_at.desc())
    )
    rows = (await db.execute(stmt)).all()
    products = []
    for product, kw_count in rows:
        products.append({
            "id": product.id,
            "name": product.name,
            "is_active": product.is_active,
            "created_at": product.created_at,
            "updated_at": product.updated_at,
            "keyword_count": kw_count,
        })
    return templates.TemplateResponse("products.html", {
        "request": request,
        "products": products,
    })


@router.post("/create")
async def create_product(
    name: str = Form(...),
    is_active: bool = Form(False),
    db: AsyncSession = Depends(get_db),
):
    product = Product(name=name, is_active=is_active)
    db.add(product)
    await db.flush()
    return RedirectResponse(url="/products", status_code=303)


@router.post("/{product_id}/update")
async def update_product(
    product_id: int,
    name: str = Form(...),
    is_active: bool = Form(False),
    db: AsyncSession = Depends(get_db),
):
    product = await db.get(Product, product_id)
    if product:
        product.name = name
        product.is_active = is_active
    return RedirectResponse(url="/products", status_code=303)


@router.post("/{product_id}/delete")
async def delete_product(product_id: int, db: AsyncSession = Depends(get_db)):
    product = await db.get(Product, product_id)
    if product:
        await db.delete(product)
    return RedirectResponse(url="/products", status_code=303)


@router.post("/{product_id}/toggle")
async def toggle_product(product_id: int, db: AsyncSession = Depends(get_db)):
    product = await db.get(Product, product_id)
    if product:
        product.is_active = not product.is_active
    return RedirectResponse(url="/products", status_code=303)


@router.get("/{product_id}/detail")
async def product_detail(product_id: int, request: Request, db: AsyncSession = Depends(get_db)):
    product = await db.get(Product, product_id)
    if not product:
        return RedirectResponse(url="/products", status_code=303)

    # 키워드 목록
    keywords = (await db.execute(
        select(Keyword).where(Keyword.product_id == product_id).order_by(Keyword.keyword)
    )).scalars().all()

    # 이 상품에 매핑된 계정 조회
    mappings = (await db.execute(
        select(ExposureMapping).where(ExposureMapping.product_id == product_id)
    )).scalars().all()

    blog_ids = {m.account_id for m in mappings if m.account_type == "blog"}
    cafe_ids = {m.account_id for m in mappings if m.account_type == "cafe"}

    # 블로그 계정 + 매핑 키워드 수
    blog_accounts = []
    if blog_ids:
        blogs = (await db.execute(
            select(BlogAccount).where(BlogAccount.id.in_(blog_ids))
        )).scalars().all()
        for b in blogs:
            count = sum(1 for m in mappings if m.account_type == "blog" and m.account_id == b.id)
            blog_accounts.append({
                "id": b.id, "blog_id": b.blog_id, "blog_url": b.blog_url,
                "mapped_keyword_count": count,
            })

    # 카페 계정 + 매핑 키워드 수
    cafe_accounts = []
    if cafe_ids:
        cafes = (await db.execute(
            select(CafeAccount).where(CafeAccount.id.in_(cafe_ids))
        )).scalars().all()
        for c in cafes:
            count = sum(1 for m in mappings if m.account_type == "cafe" and m.account_id == c.id)
            cafe_accounts.append({
                "id": c.id, "cafe_id": c.cafe_id, "cafe_url": c.cafe_url,
                "writer_id": c.writer_id, "mapped_keyword_count": count,
            })

    return templates.TemplateResponse("product_detail.html", {
        "request": request,
        "product": product,
        "keywords": keywords,
        "blog_accounts": blog_accounts,
        "cafe_accounts": cafe_accounts,
    })


async def _auto_create_mappings(db: AsyncSession, product_id: int, account_type: str, account_id: int):
    """해당 상품의 모든 활성 키워드에 대해 매핑 자동 생성"""
    keywords = (await db.execute(
        select(Keyword).where(Keyword.product_id == product_id, Keyword.is_active == True)
    )).scalars().all()

    created = 0
    for kw in keywords:
        existing = await db.execute(
            select(ExposureMapping).where(
                ExposureMapping.product_id == product_id,
                ExposureMapping.keyword_id == kw.id,
                ExposureMapping.account_type == account_type,
                ExposureMapping.account_id == account_id,
            )
        )
        if not existing.scalar_one_or_none():
            db.add(ExposureMapping(
                product_id=product_id,
                keyword_id=kw.id,
                account_type=account_type,
                account_id=account_id,
            ))
            created += 1

    await db.flush()
    return created


@router.post("/{product_id}/add-keyword")
async def add_keyword_to_product(
    product_id: int,
    keyword: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    keyword = keyword.strip()
    existing = await db.execute(
        select(Keyword).where(Keyword.product_id == product_id, Keyword.keyword == keyword)
    )
    if not existing.scalar_one_or_none():
        kw = Keyword(product_id=product_id, keyword=keyword, is_active=True)
        db.add(kw)
        await db.flush()

        # 이 상품에 이미 연결된 계정들에 대해 새 키워드 매핑 자동 생성
        mappings = (await db.execute(
            select(ExposureMapping).where(ExposureMapping.product_id == product_id)
        )).scalars().all()

        existing_accounts = set()
        for m in mappings:
            existing_accounts.add((m.account_type, m.account_id))

        for account_type, account_id in existing_accounts:
            exists = await db.execute(
                select(ExposureMapping).where(
                    ExposureMapping.product_id == product_id,
                    ExposureMapping.keyword_id == kw.id,
                    ExposureMapping.account_type == account_type,
                    ExposureMapping.account_id == account_id,
                )
            )
            if not exists.scalar_one_or_none():
                db.add(ExposureMapping(
                    product_id=product_id,
                    keyword_id=kw.id,
                    account_type=account_type,
                    account_id=account_id,
                ))
        await db.flush()

    return RedirectResponse(url=f"/products/{product_id}/detail", status_code=303)


@router.post("/{product_id}/remove-keyword/{keyword_id}")
async def remove_keyword_from_product(
    product_id: int,
    keyword_id: int,
    db: AsyncSession = Depends(get_db),
):
    kw = await db.get(Keyword, keyword_id)
    if kw and kw.product_id == product_id:
        await db.delete(kw)
    return RedirectResponse(url=f"/products/{product_id}/detail", status_code=303)


@router.post("/{product_id}/add-blog")
async def add_blog_to_product(
    product_id: int,
    blog_id: str = Form(...),
    blog_url: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    blog_id = blog_id.strip()
    blog_url = blog_url.strip()

    # 계정이 이미 있으면 재사용, 없으면 생성
    existing = await db.execute(
        select(BlogAccount).where(BlogAccount.blog_id == blog_id)
    )
    account = existing.scalar_one_or_none()
    if not account:
        account = BlogAccount(blog_id=blog_id, blog_url=blog_url, is_active=True)
        db.add(account)
        await db.flush()

    # 자동 매핑
    created = await _auto_create_mappings(db, product_id, "blog", account.id)
    logger.info(f"Product #{product_id}: blog '{blog_id}' added, {created} mappings created")

    return RedirectResponse(url=f"/products/{product_id}/detail", status_code=303)


@router.post("/{product_id}/add-cafe")
async def add_cafe_to_product(
    product_id: int,
    cafe_id: str = Form(...),
    cafe_url: str = Form(...),
    writer_id: str | None = Form(None),
    db: AsyncSession = Depends(get_db),
):
    cafe_id = cafe_id.strip()
    cafe_url = cafe_url.strip()
    writer_id = writer_id.strip() if writer_id and writer_id.strip() else None

    # 계정이 이미 있으면 재사용, 없으면 생성
    existing = await db.execute(
        select(CafeAccount).where(CafeAccount.cafe_id == cafe_id)
    )
    account = existing.scalar_one_or_none()
    if not account:
        account = CafeAccount(cafe_id=cafe_id, cafe_url=cafe_url, writer_id=writer_id, is_active=True)
        db.add(account)
        await db.flush()
    elif writer_id and account.writer_id != writer_id:
        account.writer_id = writer_id

    # 자동 매핑
    created = await _auto_create_mappings(db, product_id, "cafe", account.id)
    logger.info(f"Product #{product_id}: cafe '{cafe_id}' added, {created} mappings created")

    return RedirectResponse(url=f"/products/{product_id}/detail", status_code=303)


@router.post("/{product_id}/remove-account")
async def remove_account_from_product(
    product_id: int,
    account_type: str = Form(...),
    account_id: int = Form(...),
    db: AsyncSession = Depends(get_db),
):
    mappings = (await db.execute(
        select(ExposureMapping).where(
            ExposureMapping.product_id == product_id,
            ExposureMapping.account_type == account_type,
            ExposureMapping.account_id == account_id,
        )
    )).scalars().all()
    for m in mappings:
        await db.delete(m)
    return RedirectResponse(url=f"/products/{product_id}/detail", status_code=303)


def _parse_account_line(line: str) -> dict | None:
    """
    한 줄을 파싱하여 계정 정보를 반환.
    - https://blog.naver.com/아이디 → blog
    - https://cafe.naver.com/카페명 → cafe (특정 카페)
    - https://cafe.naver.com/카페명:닉네임 → cafe + writer_id
    - 일반 텍스트 → cafe 닉네임 (카페 무관, 닉네임으로 검색)
    """
    line = line.strip()
    if not line:
        return None

    # 블로그 URL
    blog_match = re.match(r'https?://(?:m\.)?blog\.naver\.com/([^/?\s]+)', line)
    if blog_match:
        blog_id = blog_match.group(1)
        return {"type": "blog", "id": blog_id, "url": f"https://blog.naver.com/{blog_id}"}

    # 카페 URL (선택적으로 :닉네임 포함)
    cafe_match = re.match(r'https?://(?:m\.)?cafe\.naver\.com/([^/:?\s]+)(?::(\S+))?', line)
    if cafe_match:
        cafe_id = cafe_match.group(1)
        writer_id = cafe_match.group(2) or None
        return {"type": "cafe", "id": cafe_id, "url": f"https://cafe.naver.com/{cafe_id}", "writer_id": writer_id}

    # 일반 텍스트 → 카페 닉네임 (카페 무관)
    nickname = line.strip()
    if nickname:
        return {"type": "cafe", "id": f"writer:{nickname}", "url": "", "writer_id": nickname}

    return None


@router.post("/{product_id}/add-accounts-bulk")
async def add_accounts_bulk(
    product_id: int,
    accounts_text: str = Form(""),
    db: AsyncSession = Depends(get_db),
):
    lines = accounts_text.strip().splitlines()
    total_mappings = 0

    for line in lines:
        parsed = _parse_account_line(line)
        if not parsed:
            continue

        if parsed["type"] == "blog":
            existing = await db.execute(
                select(BlogAccount).where(BlogAccount.blog_id == parsed["id"])
            )
            account = existing.scalar_one_or_none()
            if not account:
                account = BlogAccount(blog_id=parsed["id"], blog_url=parsed["url"], is_active=True)
                db.add(account)
                await db.flush()
            created = await _auto_create_mappings(db, product_id, "blog", account.id)
            total_mappings += created

        elif parsed["type"] == "cafe":
            existing = await db.execute(
                select(CafeAccount).where(CafeAccount.cafe_id == parsed["id"])
            )
            account = existing.scalar_one_or_none()
            if not account:
                account = CafeAccount(
                    cafe_id=parsed["id"], cafe_url=parsed["url"],
                    writer_id=parsed.get("writer_id"), is_active=True,
                )
                db.add(account)
                await db.flush()
            elif parsed.get("writer_id") and account.writer_id != parsed["writer_id"]:
                account.writer_id = parsed["writer_id"]
            created = await _auto_create_mappings(db, product_id, "cafe", account.id)
            total_mappings += created

    logger.info(f"Product #{product_id}: bulk add {len(lines)} lines, {total_mappings} mappings created")
    return RedirectResponse(url=f"/products/{product_id}/detail", status_code=303)
