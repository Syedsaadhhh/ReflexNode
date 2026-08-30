"""In-process asynchronous event transport for reactive event dispatch."""
import asyncio
from abc import ABC, abstractmethod
from typing import List, Callable, Dict, Any, Set
from app.domain.models import Event


class EventTransport(ABC):
    @abstractmethod
    async def publish(self, event: Event) -> None:
        pass

    @abstractmethod
    def subscribe(self, callback: Callable[[Event], Any]) -> None:
        pass


class LocalEventTransport(EventTransport):
    """In-memory event bus with async delivery to multiple subscribers."""

    def __init__(self):
        self._subscribers: List[Callable[[Event], Any]] = []
        self._queue: asyncio.Queue[Event] = asyncio.Queue()
        self._history: List[Event] = []

    def subscribe(self, callback: Callable[[Event], Any]) -> None:
        if callback not in self._subscribers:
            self._subscribers.append(callback)

    def unsubscribe(self, callback: Callable[[Event], Any]) -> None:
        if callback in self._subscribers:
            self._subscribers.remove(callback)

    async def publish(self, event: Event) -> None:
        self._history.append(event)
        await self._queue.put(event)
        
        # Dispatch to all registered subscriber callbacks
        for subscriber in list(self._subscribers):
            try:
                res = subscriber(event)
                if asyncio.iscoroutine(res):
                    asyncio.create_task(res)
            except Exception as e:
                # Keep bus resilient against single subscriber failure
                print(f"[LocalEventTransport] Subscriber error: {e}")

    async def get_next_event(self, timeout: float = 5.0) -> Event:
        return await asyncio.wait_for(self._queue.get(), timeout=timeout)

    def get_history(self) -> List[Event]:
        return list(self._history)
