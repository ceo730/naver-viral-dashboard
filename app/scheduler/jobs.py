"""
APScheduler 기반 스케줄 관리

매일 지정 시각에 모니터링을 자동 실행한다.
"""
import asyncio

from apscheduler.schedulers.background import BackgroundScheduler
from loguru import logger

from app.config import get_settings

scheduler = BackgroundScheduler()


def _run_monitoring_sync():
    """APScheduler는 동기 함수를 호출하므로, 비동기 모니터링을 래핑한다."""
    from app.services.monitoring import run_monitoring

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(run_monitoring())
    finally:
        loop.close()


def start_scheduler():
    settings = get_settings()
    scheduler.add_job(
        _run_monitoring_sync,
        trigger="cron",
        hour=settings.SCHEDULE_HOUR,
        minute=settings.SCHEDULE_MINUTE,
        id="daily_monitoring",
        replace_existing=True,
    )
    scheduler.start()
    logger.info(
        f"Scheduler started: daily monitoring at "
        f"{settings.SCHEDULE_HOUR:02d}:{settings.SCHEDULE_MINUTE:02d}"
    )


def shutdown_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler shut down.")
