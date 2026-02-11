"""
네이버 검색 API 클라이언트 (1차 필터)

블로그 검색 API, 카페 검색 API를 호출하여
등록된 계정의 URL/ID가 검색 결과에 포함되는지 확인한다.
"""
import asyncio

import httpx
from loguru import logger

from app.config import get_settings

NAVER_BLOG_SEARCH_URL = "https://openapi.naver.com/v1/search/blog.json"
NAVER_CAFE_SEARCH_URL = "https://openapi.naver.com/v1/search/cafearticle.json"


class NaverAPIClient:
    def __init__(self):
        self.settings = get_settings()
        self.headers = {
            "X-Naver-Client-Id": self.settings.NAVER_CLIENT_ID,
            "X-Naver-Client-Secret": self.settings.NAVER_CLIENT_SECRET,
        }

    @property
    def is_configured(self) -> bool:
        return bool(
            self.settings.NAVER_CLIENT_ID
            and self.settings.NAVER_CLIENT_SECRET
            and self.settings.NAVER_CLIENT_ID != "your_naver_client_id"
        )

    async def search_blog(self, keyword: str, display: int = 30) -> list[dict]:
        if not self.is_configured:
            logger.warning("Naver API not configured. Skipping blog search.")
            return []
        params = {
            "query": keyword,
            "display": display,
            "sort": "sim",
        }
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    NAVER_BLOG_SEARCH_URL,
                    headers=self.headers,
                    params=params,
                )
                resp.raise_for_status()
                data = resp.json()
                return data.get("items", [])
        except Exception as e:
            logger.error(f"Naver Blog API error for '{keyword}': {e}")
            return []

    async def search_cafe(self, keyword: str, display: int = 30) -> list[dict]:
        if not self.is_configured:
            logger.warning("Naver API not configured. Skipping cafe search.")
            return []
        params = {
            "query": keyword,
            "display": display,
            "sort": "sim",
        }
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    NAVER_CAFE_SEARCH_URL,
                    headers=self.headers,
                    params=params,
                )
                resp.raise_for_status()
                data = resp.json()
                return data.get("items", [])
        except Exception as e:
            logger.error(f"Naver Cafe API error for '{keyword}': {e}")
            return []

    async def check_blog_exposure(
        self, keyword: str, blog_id: str, blog_url: str
    ) -> tuple[bool, int | None]:
        if not self.is_configured:
            return False, None
        await asyncio.sleep(self.settings.API_REQUEST_DELAY)
        items = await self.search_blog(keyword, self.settings.SEARCH_DISPLAY_COUNT)

        for idx, item in enumerate(items, start=1):
            link = item.get("link", "")
            blogger_link = item.get("bloggerlink", "")
            if blog_id in link or blog_id in blogger_link or blog_url in link:
                logger.debug(f"[API] Blog '{blog_id}' found at rank {idx} for '{keyword}'")
                return True, idx

        return False, None

    async def check_cafe_exposure(
        self, keyword: str, cafe_id: str, cafe_url: str,
        writer_id: str | None = None,
    ) -> tuple[bool, int | None]:
        if not self.is_configured:
            return False, None
        await asyncio.sleep(self.settings.API_REQUEST_DELAY)
        items = await self.search_cafe(keyword, self.settings.SEARCH_DISPLAY_COUNT)

        # 닉네임 전용 모드: cafe_url이 없으면 모든 카페 결과에서 writer_id만 검색
        nickname_only = writer_id and not cafe_url

        for idx, item in enumerate(items, start=1):
            link = item.get("link", "")
            cafe_name = item.get("cafename", "")
            description = item.get("description", "")
            title = item.get("title", "")

            if nickname_only:
                # 닉네임 전용: 카페 결과 전체에서 writer_id 매칭
                if writer_id in link or writer_id in description or writer_id in title:
                    logger.debug(f"[API] Writer '{writer_id}' found at rank {idx} for '{keyword}'")
                    return True, idx
            else:
                # 특정 카페 매칭
                if cafe_id in link or cafe_id in cafe_name or cafe_url in link:
                    if writer_id:
                        if writer_id not in link and writer_id not in description and writer_id not in title:
                            continue
                    logger.debug(f"[API] Cafe '{cafe_id}' found at rank {idx} for '{keyword}'"
                                 f"{f' (writer: {writer_id})' if writer_id else ''}")
                    return True, idx

        return False, None
