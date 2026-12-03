"""Optional Telegram channel, behind TELEGRAM_ENABLED."""
from __future__ import annotations

import logging

import httpx

from .message import Notification

log = logging.getLogger(__name__)


class TelegramSender:
    def __init__(self, enabled: bool, token: str, chat_id: str):
        self.enabled = enabled and bool(token) and bool(chat_id)
        self._url = f"https://api.telegram.org/bot{token}/sendMessage"
        self._chat = chat_id

    async def send(self, n: Notification) -> None:
        if not self.enabled:
            return
        try:
            async with httpx.AsyncClient(timeout=10) as c:
                r = await c.post(self._url, json={"chat_id": self._chat, "text": f"{n.title}\n\n{n.body}"})
                r.raise_for_status()
        except Exception as exc:
            log.warning("Telegram send failed: %s", type(exc).__name__)  # never log the URL: it holds the token
