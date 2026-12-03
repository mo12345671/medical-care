"""FCM push via the Firebase Admin SDK. Without credentials it logs instead of sending."""
from __future__ import annotations

import logging
from typing import Sequence

from .message import Notification

log = logging.getLogger(__name__)


class FCMSender:
    def __init__(self, credentials_path: str):
        self._app = None
        if not credentials_path:
            log.warning("FIREBASE_CREDENTIALS_PATH not set: push notifications are logged, not sent.")
            return
        try:
            import firebase_admin
            from firebase_admin import credentials
            self._app = firebase_admin.initialize_app(credentials.Certificate(credentials_path), name="neonatal")
        except Exception as exc:
            log.error("Firebase init failed (%s); push disabled.", exc)

    @property
    def enabled(self) -> bool:
        return self._app is not None

    def send(self, tokens: Sequence[str], n: Notification) -> list[str]:
        """Returns tokens that FCM reports as invalid so the caller can delete them."""
        if not tokens:
            return []
        if not self.enabled:
            log.info("[push disabled] %s -> %d device(s): %s", n.title, len(tokens), n.body.replace("\n", " | "))
            return []
        from firebase_admin import messaging
        critical = n.severity == "critical"
        msg = messaging.MulticastMessage(
            tokens=list(tokens),
            notification=messaging.Notification(title=n.title, body=n.body),
            data=n.data,
            android=messaging.AndroidConfig(
                priority="high" if critical or n.category != "health" else "normal",
                ttl=0 if critical else 3600,
                notification=messaging.AndroidNotification(
                    channel_id="critical" if critical else "alerts",
                    priority="max" if critical else "high",
                    default_sound=True, default_vibrate_timings=True,
                ),
            ),
        )
        resp = messaging.send_each_for_multicast(msg, app=self._app)
        bad: list[str] = []
        for tok, r in zip(tokens, resp.responses):
            if not r.success:
                code = getattr(r.exception, "code", "")
                log.warning("FCM send failed for a token: %s", r.exception)
                if code in ("NOT_FOUND", "UNREGISTERED", "INVALID_ARGUMENT"):
                    bad.append(tok)
        return bad
