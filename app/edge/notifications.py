"""Notification adapter with Windows toast support, console fallback, and in-memory tracking."""
import sys
import time
import base64
import subprocess
from typing import List, Dict, Any, Optional
from app.edge.models import NotificationPayload


class NotificationAdapter:
    """Dispatches notifications across Windows toast, in-memory log, and console fallback."""

    def __init__(self, cooldown_seconds: float = 5.0):
        self.sent_notifications: List[NotificationPayload] = []
        self._last_sent_timestamps: Dict[str, float] = {}
        self.cooldown_seconds = cooldown_seconds

    def send_notification(
        self,
        state: str,
        title: str = "REFLEX NODE",
        subtitle: str = "",
        message: str = "",
        details: Optional[Dict[str, Any]] = None,
        action_url: Optional[str] = None,
    ) -> NotificationPayload:
        """
        Formats and emits notification for detected, reauctioning, recovered, or failed states.
        """
        now = time.time()
        dedupe_key = f"{state}:{subtitle}"
        
        # Deduplication check
        if dedupe_key in self._last_sent_timestamps:
            if now - self._last_sent_timestamps[dedupe_key] < self.cooldown_seconds:
                # Return existing without spamming
                return self.sent_notifications[-1]

        notif_details = dict(details or {})
        notif_details["console_recorded"] = True
        notif_details["delivery_status"] = "console_recorded"

        payload = NotificationPayload(
            state=state,
            title=title,
            subtitle=subtitle,
            message=message,
            details=notif_details,
            action_url=action_url,
            timestamp=now,
        )
        self.sent_notifications.append(payload)
        self._last_sent_timestamps[dedupe_key] = now

        # Console logging with safe ASCII formatting
        safe_sub = payload.subtitle.encode("ascii", errors="replace").decode("ascii")
        print(f"\n[NOTIFICATION] [{payload.state.upper()}] {payload.title} - {safe_sub}")
        for line in payload.message.splitlines():
            safe_line = line.encode("ascii", errors="replace").decode("ascii")
            print(f"  {safe_line}")
        print()

        # Windows toast dispatch if on Windows
        if sys.platform == "win32":
            dispatch_ok = self._try_windows_toast(payload)
            if dispatch_ok:
                payload.details["windows_dispatch_started"] = True
                payload.details["delivery_disclaimer"] = "Windows toast process launched; visible toast not independently acknowledged"

        return payload

    def _try_windows_toast(self, payload: NotificationPayload) -> bool:
        """Attempts native Windows toast via safely encoded PowerShell script."""
        try:
            # Escape strings safely
            header_text = f"{payload.title} - {payload.subtitle}"
            body_text = payload.message.replace("\n", " - ")

            # Build PowerShell script using Windows 10/11 Toast API
            ps_script = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
$template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
$textNodes = $template.GetElementsByTagName("text")
$textNodes.Item(0).AppendChild($template.CreateTextNode(@'
{header_text}
'@)) > $null
$textNodes.Item(1).AppendChild($template.CreateTextNode(@'
{body_text}
'@)) > $null
$toast = [Windows.UI.Notifications.ToastNotification]::new($template)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("ReflexNode").Show($toast)
"""
            # Encode script as UTF-16LE base64 for PowerShell -EncodedCommand (prevents string interpolation/injection)
            encoded_cmd = base64.b64encode(ps_script.encode("utf-16le")).decode("ascii")

            subprocess.Popen(
                ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded_cmd],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return True
        except Exception:
            return False  # Console logging fallback is active


def notify_release_detected(
    adapter: NotificationAdapter,
    service_name: str,
    revision: str,
    status_code: int,
    reason_code: str,
    panel_url: str = "http://127.0.0.1:8000",
) -> NotificationPayload:
    return adapter.send_notification(
        state="detected",
        title="REFLEX NODE",
        subtitle="Release health check failed",
        message=f"{service_name} - {revision}\nHTTP {status_code} - {reason_code}\n\nRecovery crew is assembling...\nOpen Assembly Bay",
        details={"service": service_name, "revision": revision, "status_code": status_code, "reason_code": reason_code},
        action_url=panel_url,
    )


def notify_reauctioning(
    adapter: NotificationAdapter,
    reason: str = "Repair became unavailable.\nA new crew is being assembled.",
) -> NotificationPayload:
    return adapter.send_notification(
        state="reauctioning",
        title="REFLEX NODE",
        subtitle="Recovery plan changed",
        message=reason,
        details={"reason": reason},
    )


def notify_release_recovered(
    adapter: NotificationAdapter,
    initial_status: int,
    final_status: int,
    recovered_revision: str,
) -> NotificationPayload:
    return adapter.send_notification(
        state="recovered",
        title="REFLEX NODE",
        subtitle="Release recovered",
        message=f"Health: {initial_status} -> {final_status}\nRevision: {recovered_revision}\nReceipt saved",
        details={"initial_status": initial_status, "final_status": final_status, "revision": recovered_revision},
    )


def notify_recovery_failed(
    adapter: NotificationAdapter,
    reason: str,
) -> NotificationPayload:
    return adapter.send_notification(
        state="failed",
        title="REFLEX NODE",
        subtitle="Recovery failed",
        message=f"Release recovery could not be completed: {reason}",
        details={"reason": reason},
    )
