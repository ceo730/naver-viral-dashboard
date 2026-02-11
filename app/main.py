from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from loguru import logger

from app.database import init_db
from app.scheduler.jobs import start_scheduler, shutdown_scheduler
from app.routers import (
    products,
    keywords,
    blog_accounts,
    cafe_accounts,
    exposure_mappings,
    dashboard,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting Naver Viral Dashboard...")
    await init_db()
    logger.info("Database initialized.")
    start_scheduler()
    logger.info("Scheduler started.")
    yield
    shutdown_scheduler()
    logger.info("Scheduler stopped. Shutting down.")


app = FastAPI(
    title="네이버 바이럴 노출 관리 대시보드",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

templates = Jinja2Templates(directory="app/templates")

app.include_router(dashboard.router)
app.include_router(products.router, prefix="/products", tags=["상품"])
app.include_router(keywords.router, prefix="/keywords", tags=["키워드"])
app.include_router(blog_accounts.router, prefix="/blog-accounts", tags=["블로그"])
app.include_router(cafe_accounts.router, prefix="/cafe-accounts", tags=["카페"])
app.include_router(exposure_mappings.router, prefix="/mappings", tags=["노출매핑"])
