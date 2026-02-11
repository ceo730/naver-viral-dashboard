"""
모니터링 오케스트레이터

1. 모든 활성 매핑을 조회
2. 각 매핑에 대해:
   a) 1차 필터: 네이버 Search API
   b) 2차 검증: 브라우저 자동화
3. 전일 대비 상태 변화 감지
4. 알림 조건 충족 시 텔레그램 알림
5. 결과 저장
"""
from datetime import date, timedelta

from loguru import logger
from sqlalchemy import select

from app.config import get_settings
from app.database import async_session
from app.models.blog_account import BlogAccount
from app.models.cafe_account import CafeAccount
from app.models.exposure_mapping import ExposureMapping
from app.models.keyword import Keyword
from app.models.monitoring_result import MonitoringResult
from app.models.product import Product
from app.services.browser_checker import BrowserChecker
from app.services.naver_api import NaverAPIClient
from app.services.telegram import TelegramNotifier

# 모니터링 실행 상태 추적
monitoring_status = {
    "running": False,
    "total": 0,
    "completed": 0,
    "last_error": None,
}


async def run_monitoring():
    """전체 모니터링 실행 (스케줄러 또는 수동 트리거)"""
    if monitoring_status["running"]:
        logger.warning("Monitoring already running. Skipping.")
        return

    monitoring_status["running"] = True
    monitoring_status["completed"] = 0
    monitoring_status["last_error"] = None

    settings = get_settings()
    today = date.today()
    yesterday = today - timedelta(days=1)

    logger.info(f"=== Monitoring started for {today} ===")

    naver_api = NaverAPIClient()
    browser = BrowserChecker()
    notifier = TelegramNotifier()

    if not naver_api.is_configured:
        logger.warning("Naver API keys not configured. API check will be skipped.")

    await browser.start()
    if not browser.is_available:
        logger.warning("Browser not available. Browser check will be skipped.")

    if not naver_api.is_configured and not browser.is_available:
        logger.error("Neither Naver API nor Browser is available. Cannot run monitoring.")
        monitoring_status["running"] = False
        monitoring_status["last_error"] = "No checker available"
        return

    try:
        async with async_session() as db:
            stmt = select(ExposureMapping)
            mappings = (await db.execute(stmt)).scalars().all()

            monitoring_status["total"] = len(mappings)
            logger.info(f"Total mappings to check: {len(mappings)}")

            if not mappings:
                logger.warning("No exposure mappings found. Register mappings first.")

            for mapping in mappings:
                try:
                    await _check_single_mapping(
                        db, mapping, today, yesterday,
                        naver_api, browser, notifier, settings,
                    )
                except Exception as e:
                    logger.error(f"Error processing mapping #{mapping.id}: {e}")
                    monitoring_status["last_error"] = str(e)
                finally:
                    monitoring_status["completed"] += 1

            await db.commit()

    except Exception as e:
        logger.error(f"Monitoring error: {e}")
        monitoring_status["last_error"] = str(e)
    finally:
        await browser.stop()
        monitoring_status["running"] = False

    logger.info(f"=== Monitoring completed for {today} ===")


async def _check_single_mapping(
    db, mapping, today, yesterday,
    naver_api, browser, notifier, settings,
):
    """개별 매핑에 대한 모니터링 실행"""
    product = await db.get(Product, mapping.product_id)
    keyword_obj = await db.get(Keyword, mapping.keyword_id)

    if not product or not keyword_obj:
        logger.warning(f"Mapping #{mapping.id}: product or keyword deleted. Skipping.")
        return
    if not product.is_active or not keyword_obj.is_active:
        logger.debug(f"Mapping #{mapping.id}: product or keyword inactive. Skipping.")
        return

    keyword = keyword_obj.keyword

    writer_id = None
    if mapping.account_type == "blog":
        account = await db.get(BlogAccount, mapping.account_id)
        if not account or not account.is_active:
            return
        account_id_str = account.blog_id
        account_url = account.blog_url
    else:
        account = await db.get(CafeAccount, mapping.account_id)
        if not account or not account.is_active:
            return
        account_id_str = account.cafe_id
        account_url = account.cafe_url
        writer_id = account.writer_id

    logger.info(
        f"Checking [{mapping.id}] {product.name} / '{keyword}' / "
        f"{mapping.account_type}:{account_id_str}"
    )

    # 1차 필터: Naver API
    api_found, api_rank = False, None
    if naver_api.is_configured:
        if mapping.account_type == "blog":
            api_found, api_rank = await naver_api.check_blog_exposure(
                keyword, account_id_str, account_url
            )
        else:
            api_found, api_rank = await naver_api.check_cafe_exposure(
                keyword, account_id_str, account_url, writer_id=writer_id
            )

    # 2차 검증: 브라우저
    browser_found, browser_rank = False, None
    cafe_writer_id = writer_id if mapping.account_type == "cafe" else None
    if browser.is_available:
        browser_found, browser_rank = await browser.check_exposure(
            keyword, mapping.account_type, account_id_str, account_url,
            writer_id=cafe_writer_id,
        )

    # 최종 상태 결정
    # 브라우저 사용 가능하면 브라우저 결과 우선, 아니면 API 결과 사용
    if browser.is_available:
        status = "exposed" if browser_found else "not_exposed"
    else:
        status = "exposed" if api_found else "not_exposed"

    # 전일 결과 조회
    prev_result = (
        await db.execute(
            select(MonitoringResult)
            .where(
                MonitoringResult.exposure_mapping_id == mapping.id,
                MonitoringResult.check_date == yesterday,
            )
            .order_by(MonitoringResult.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    previous_status = prev_result.status if prev_result else None
    status_changed = previous_status is not None and previous_status != status

    # 순위 변동 계산
    rank_change = None
    effective_rank = browser_rank if browser_rank else api_rank
    prev_rank = None
    if prev_result:
        prev_rank = prev_result.browser_rank if prev_result.browser_rank else prev_result.api_rank
    if effective_rank and prev_rank:
        rank_change = effective_rank - prev_rank

    # 결과 저장
    result = MonitoringResult(
        exposure_mapping_id=mapping.id,
        check_date=today,
        api_found=api_found,
        api_rank=api_rank,
        browser_found=browser_found,
        browser_rank=browser_rank,
        status=status,
        previous_status=previous_status,
        status_changed=status_changed,
        rank_change=rank_change,
    )
    db.add(result)
    await db.flush()

    # 알림
    if status_changed:
        if status == "exposed":
            await notifier.notify_exposure_change(
                product.name, keyword, mapping.account_type,
                account_id_str, "entered", effective_rank,
            )
        else:
            await notifier.notify_exposure_change(
                product.name, keyword, mapping.account_type,
                account_id_str, "exited",
            )

    if rank_change and abs(rank_change) >= settings.RANK_CHANGE_THRESHOLD:
        await notifier.notify_exposure_change(
            product.name, keyword, mapping.account_type,
            account_id_str, "rank_change", effective_rank, rank_change,
        )

    logger.info(
        f"[{mapping.id}] Result: "
        f"API={api_found}(rank={api_rank}) "
        f"Browser={browser_found}(rank={browser_rank}) "
        f"Status={status} Changed={status_changed}"
    )
