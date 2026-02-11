from fastapi import APIRouter, Depends, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.cafe_account import CafeAccount

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("")
async def list_cafe_accounts(request: Request, db: AsyncSession = Depends(get_db)):
    accounts = (
        await db.execute(select(CafeAccount).order_by(CafeAccount.created_at.desc()))
    ).scalars().all()
    return templates.TemplateResponse("cafe_accounts.html", {
        "request": request,
        "accounts": accounts,
    })


@router.post("/create")
async def create_cafe_account(
    cafe_id: str = Form(...),
    cafe_url: str = Form(...),
    writer_id: str | None = Form(None),
    is_active: bool = Form(False),
    db: AsyncSession = Depends(get_db),
):
    account = CafeAccount(
        cafe_id=cafe_id.strip(),
        cafe_url=cafe_url.strip(),
        writer_id=writer_id.strip() if writer_id and writer_id.strip() else None,
        is_active=is_active,
    )
    db.add(account)
    await db.flush()
    return RedirectResponse(url="/cafe-accounts", status_code=303)


@router.post("/{account_id}/update")
async def update_cafe_account(
    account_id: int,
    cafe_id: str = Form(...),
    cafe_url: str = Form(...),
    writer_id: str | None = Form(None),
    is_active: bool = Form(False),
    db: AsyncSession = Depends(get_db),
):
    account = await db.get(CafeAccount, account_id)
    if account:
        account.cafe_id = cafe_id.strip()
        account.cafe_url = cafe_url.strip()
        account.writer_id = writer_id.strip() if writer_id and writer_id.strip() else None
        account.is_active = is_active
    return RedirectResponse(url="/cafe-accounts", status_code=303)


@router.post("/{account_id}/delete")
async def delete_cafe_account(account_id: int, db: AsyncSession = Depends(get_db)):
    account = await db.get(CafeAccount, account_id)
    if account:
        await db.delete(account)
    return RedirectResponse(url="/cafe-accounts", status_code=303)


@router.post("/{account_id}/toggle")
async def toggle_cafe_account(account_id: int, db: AsyncSession = Depends(get_db)):
    account = await db.get(CafeAccount, account_id)
    if account:
        account.is_active = not account.is_active
    return RedirectResponse(url="/cafe-accounts", status_code=303)
