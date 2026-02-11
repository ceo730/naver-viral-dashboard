"""
텔레그램 알림 서비스

미노출 -> 1페이지 진입, 1페이지 -> 이탈, 순위 급변 시 알림 전송.
"""
import httpx
from loguru import logger

from app.config import get_settings

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"


class TelegramNotifier:
    def __init__(self):
        self.settings = get_settings()
        self._warned = False
        if not self._enabled:
            logger.warning("Telegram not configured. Notifications will be disabled.")

    @property
    def _enabled(self) -> bool:
        return bool(self.settings.TELEGRAM_BOT_TOKEN and self.settings.TELEGRAM_CHAT_ID)

    async def send_message(self, text: str):
        if not self._enabled:
            if not self._warned:
                logger.debug("Telegram not configured. Skipping notification.")
                self._warned = True
            return

        url = TELEGRAM_API_URL.format(token=self.settings.TELEGRAM_BOT_TOKEN)
        payload = {
            "chat_id": self.settings.TELEGRAM_CHAT_ID,
            "text": text,
            "parse_mode": "HTML",
        }
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                logger.info("Telegram notification sent.")
        except Exception as e:
            logger.error(f"Telegram send error: {e}")

    async def notify_exposure_change(
        self,
        product_name: str,
        keyword: str,
        account_type: str,
        account_id: str,
        change_type: str,
        rank: int | None = None,
        rank_change: int | None = None,
    ):
        if change_type == "entered":
            emoji = "\u2705"
            msg = (
                f"{emoji} <b>1페이지 진입</b>\n"
                f"상품: {product_name}\n"
                f"키워드: {keyword}\n"
                f"계정: [{account_type}] {account_id}\n"
                f"순위: {rank or '확인불가'}"
            )
        elif change_type == "exited":
            emoji = "\u274c"
            msg = (
                f"{emoji} <b>1페이지 이탈</b>\n"
                f"상품: {product_name}\n"
                f"키워드: {keyword}\n"
                f"계정: [{account_type}] {account_id}"
            )
        elif change_type == "rank_change":
            emoji = "\u26a0\ufe0f"
            direction = "상승" if (rank_change and rank_change < 0) else "하락"
            msg = (
                f"{emoji} <b>순위 급변 ({direction})</b>\n"
                f"상품: {product_name}\n"
                f"키워드: {keyword}\n"
                f"계정: [{account_type}] {account_id}\n"
                f"현재 순위: {rank or '?'} (변동: {rank_change:+d})"
            )
        else:
            return

        await self.send_message(msg)
