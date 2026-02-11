from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.blog_account import BlogAccount

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("")
async def list_blog_accounts(request: Request, db: AsyncSession = Depends(get_db)):
    accounts = (
        await db.execute(select(BlogAccount).order_by(BlogAccount.created_at.desc()))
    ).scalars().all()
    return templates.TemplateResponse("blog_accounts.html", {
        "request": request,
        "accounts": accounts,
    })


@router.post("/create")
async def create_blog_account(
    blog_id: str = Form(...),
    blog_url: str = Form(...),
    is_active: bool = Form(False),
    db: AsyncSession = Depends(get_db),
):
    account = BlogAccount(
        blog_id=blog_id.strip(),
        blog_url=blog_url.strip(),
        is_active=is_active,
    )
    db.add(account)
    await db.flush()
    return RedirectResponse(url="/blog-accounts", status_code=303)


@router.post("/{account_id}/update")
async def update_blog_account(
    account_id: int,
    blog_id: str = Form(...),
    blog_url: str = Form(...),
    is_active: bool = Form(False),
    db: AsyncSession = Depends(get_db),
):
    account = await db.get(BlogAccount, account_id)
    if account:
        account.blog_id = blog_id.strip()
        account.blog_url = blog_url.strip()
        account.is_active = is_active
    return RedirectResponse(url="/blog-accounts", status_code=303)


@router.post("/{account_id}/delete")
async def delete_blog_account(account_id: int, db: AsyncSession = Depends(get_db)):
    account = await db.get(BlogAccount, account_id)
    if account:
        await db.delete(account)
    return RedirectResponse(url="/blog-accounts", status_code=303)


@router.post("/{account_id}/toggle")
async def toggle_blog_account(account_id: int, db: AsyncSession = Depends(get_db)):
    account = await db.get(BlogAccount, account_id)
    if account:
        account.is_active = not account.is_active
    return RedirectResponse(url="/blog-accounts", status_code=303)
