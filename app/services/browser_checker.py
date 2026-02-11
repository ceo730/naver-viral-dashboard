"""
브라우저 자동화 (2차 검증)

Playwright headless 브라우저로 네이버 통합검색 페이지에 접속하여
실제 1페이지에 해당 블로그/카페 글이 노출되는지 확인한다.
"""
import asyncio
import urllib.parse

from loguru import logger
from playwright.async_api import async_playwright, Page

from app.config import get_settings

NAVER_SEARCH_URL = "https://search.naver.com/search.naver"


class BrowserChecker:
    def __init__(self):
        self.settings = get_settings()
        self._playwright = None
        self._browser = None
        self._available = False

    async def start(self):
        try:
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(headless=True)
            self._available = True
            logger.info("Browser checker started (headless Chromium)")
        except Exception as e:
            logger.error(f"Failed to start browser: {e}")
            logger.warning("Browser checker unavailable. Only API check will run.")
            self._available = False

    async def stop(self):
        try:
            if self._browser:
                await self._browser.close()
            if self._playwright:
                await self._playwright.stop()
        except Exception as e:
            logger.error(f"Error stopping browser: {e}")
        logger.info("Browser checker stopped")

    @property
    def is_available(self) -> bool:
        return self._available and self._browser is not None

    async def check_exposure(
        self,
        keyword: str,
        account_type: str,
        account_id_str: str,
        account_url: str,
        writer_id: str | None = None,
    ) -> tuple[bool, int | None]:
        """
        네이버 통합검색 1페이지에서 해당 계정의 글이 노출되는지 확인.
        Returns: (found, rank)
        """
        if not self.is_available:
            logger.warning(f"Browser not available. Skipping browser check for '{keyword}'")
            return False, None

        await asyncio.sleep(self.settings.BROWSER_REQUEST_DELAY)

        page: Page = await self._browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            )
        )

        try:
            params = urllib.parse.urlencode({"query": keyword, "where": "nexearch"})
            url = f"{NAVER_SEARCH_URL}?{params}"
            logger.debug(f"[Browser] Navigating to: {url}")
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(3000)

            # 네이버 통합검색에서 블로그/카페 섹션 내의 링크를 수집
            all_links = await page.evaluate("""() => {
                const results = [];
                const anchors = document.querySelectorAll('a[href]');
                for (const a of anchors) {
                    const href = a.href || '';
                    const text = a.textContent || '';
                    // 부모 컨테이너 텍스트도 수집 (작성자 정보 확인용)
                    const container = a.closest('.total_wrap, .api_txt_lines, .view_wrap, li, article, [class*="item"]');
                    const containerText = container ? container.textContent || '' : '';
                    if (href) results.push({href, text, containerText});
                }
                return results;
            }""")

            # 닉네임 전용 모드: account_url이 없으면 모든 카페 링크에서 writer_id만 검색
            nickname_only = writer_id and account_type == "cafe" and not account_url

            rank = 0
            for item in all_links:
                href = item.get("href", "")
                if not href:
                    continue

                is_content_link = False
                if account_type == "blog" and (
                    "blog.naver.com" in href
                    or "m.blog.naver.com" in href
                ):
                    is_content_link = True
                elif account_type == "cafe" and (
                    "cafe.naver.com" in href
                    or "m.cafe.naver.com" in href
                ):
                    is_content_link = True

                if not is_content_link:
                    continue

                rank += 1

                if nickname_only:
                    # 닉네임 전용: 모든 카페 결과에서 writer_id 매칭
                    container_text = item.get("containerText", "")
                    text = item.get("text", "")
                    if writer_id in container_text or writer_id in text or writer_id in href:
                        logger.info(
                            f"[Browser] Writer '{writer_id}' "
                            f"found at rank {rank} for '{keyword}'"
                        )
                        return True, rank
                elif account_id_str in href or account_url in href:
                    # 특정 카페 매칭
                    if writer_id and account_type == "cafe":
                        container_text = item.get("containerText", "")
                        text = item.get("text", "")
                        if writer_id not in container_text and writer_id not in text and writer_id not in href:
                            continue
                    logger.info(
                        f"[Browser] {account_type} '{account_id_str}' "
                        f"found at rank {rank} for '{keyword}'"
                        f"{f' (writer: {writer_id})' if writer_id else ''}"
                    )
                    return True, rank

            logger.debug(
                f"[Browser] {account_type} '{account_id_str}' "
                f"NOT found for '{keyword}' (checked {rank} links)"
            )
            return False, None

        except Exception as e:
            logger.error(f"[Browser] Error checking '{keyword}' / '{account_id_str}': {e}")
            return False, None
        finally:
            await page.close()
