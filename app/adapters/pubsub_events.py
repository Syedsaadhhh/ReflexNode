"""Google Cloud Pub/Sub event transport adapter."""
import json
import asyncio
from typing import Callable, Any, Optional
from app.config import GOOGLE_CLOUD_PROJECT
from app.domain.models import Event
from app.adapters.local_events import EventTransport

try:
    from google.cloud import pubsub_v1
    PUBSUB_AVAILABLE = True
except Exception:
    PUBSUB_AVAILABLE = False


class PubSubEventTransport(EventTransport):
    """Google Cloud Pub/Sub event transport."""

    def __init__(self, project_id: str = GOOGLE_CLOUD_PROJECT, topic_id: str = "fallback-assembly-events"):
        self.project_id = project_id
        self.topic_id = topic_id
        self._publisher = None
        self._topic_path = None
        if PUBSUB_AVAILABLE and self.project_id:
            try:
                self._publisher = pubsub_v1.PublisherClient()
                self._topic_path = self._publisher.topic_path(self.project_id, self.topic_id)
            except Exception:
                self._publisher = None

    async def publish(self, event: Event) -> None:
        if not self._publisher or not self._topic_path:
            return
        data = event.model_dump_json().encode("utf-8")
        future = self._publisher.publish(self._topic_path, data)
        # Non-blocking future
        await asyncio.to_thread(future.result, timeout=5.0)

    def subscribe(self, callback: Callable[[Event], Any]) -> None:
        # PubSub push subscriber handling
        pass
