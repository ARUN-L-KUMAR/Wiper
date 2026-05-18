"""Event bus for decoupled communication between components."""

from typing import Callable, Dict, List, Any
from collections import defaultdict


class EventBus:
    """Simple publish-subscribe event system."""

    def __init__(self):
        self._subscribers: Dict[str, List[Callable]] = defaultdict(list)

    def subscribe(self, event: str, callback: Callable) -> None:
        if callback not in self._subscribers[event]:
            self._subscribers[event].append(callback)

    def unsubscribe(self, event: str, callback: Callable) -> None:
        if callback in self._subscribers[event]:
            self._subscribers[event].remove(callback)

    def publish(self, event: str, data: Any = None) -> None:
        for callback in self._subscribers[event]:
            try:
                callback(data)
            except Exception:
                pass

    def clear(self, event: str = None) -> None:
        if event:
            self._subscribers[event].clear()
        else:
            self._subscribers.clear()
