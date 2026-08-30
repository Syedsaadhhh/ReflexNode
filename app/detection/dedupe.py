"""Signal and Detection deduplication engine with cooldown windows."""
import time
from typing import Dict, Any
from app.detection.models import Detection


class SignalDeduplicator:
    """Prevents duplicate detection storms and multiple concurrent recovery triggers."""

    def __init__(self, cooldown_seconds: float = 30.0):
        self.cooldown_seconds = cooldown_seconds
        self._history: Dict[str, float] = {}

    def is_duplicate(self, detection: Detection) -> bool:
        """
        Returns True if the detection fingerprint has been seen within the cooldown window.
        Otherwise records the timestamp and returns False.
        """
        now = time.time()
        fp = detection.fingerprint
        last_seen = self._history.get(fp)

        if last_seen is not None and (now - last_seen) < self.cooldown_seconds:
            return True

        self._history[fp] = now
        return False

    def clear(self):
        self._history.clear()
