"""The simulated 'phone line'. A Customer object plays the person on the other end.

ScriptedCustomer feeds fixed keypresses/replies (used for the test cases);
InteractiveCustomer lets you type in a terminal; WebCustomer is driven by the browser UI.
All are looked up by call_id, so a call can be paused for a human and resumed later.

Live events: agents call notify(...) as things happen; the web UI polls them. When no one
subscribed (plain terminal runs) notify() does nothing.
"""
import queue
import threading
import time
from typing import Optional

_REGISTRY: dict[str, object] = {}
_EVENTS: dict[str, list[dict]] = {}
_PACE: dict[str, float] = {}
_LOCK = threading.Lock()


def register(call_id: str, customer) -> None:
    _REGISTRY[call_id] = customer


def get(call_id: str):
    return _REGISTRY[call_id]


# ---------------------------------------------------------------- live events
def enable_events(call_id: str, pace: float = 0.0) -> None:
    """Start recording events for this call. pace = seconds to pause after each spoken line."""
    with _LOCK:
        _EVENTS[call_id] = []
        _PACE[call_id] = pace


def notify(call_id: Optional[str], kind: str, text: Optional[str] = None, **data) -> None:
    if not call_id or call_id not in _EVENTS:
        return
    with _LOCK:
        _EVENTS[call_id].append({"i": len(_EVENTS[call_id]), "kind": kind, "text": text, "data": data or None,
                                 "t": time.time()})
    if kind in ("agent", "customer") and _PACE.get(call_id):
        time.sleep(_PACE[call_id])


def events_since(call_id: str, n: int) -> list[dict]:
    with _LOCK:
        return list(_EVENTS.get(call_id, [])[n:])


# ---------------------------------------------------------------- customers
class ScriptedCustomer:
    """keys: what the customer presses/says at the menu, one item per attempt (None = no answer).
    replies: what the customer says afterwards, one item per question (None/exhausted = silence)."""

    def __init__(self, keys=(), replies=()):
        self.keys = list(keys)
        self.replies = list(replies)
        self.waiting: Optional[str] = None

    def press(self) -> Optional[str]:
        return self.keys.pop(0) if self.keys else None

    def speak(self) -> Optional[str]:
        return self.replies.pop(0) if self.replies else None


class InteractiveCustomer:
    """Type as the customer. Leave a line blank to simulate silence / no answer."""
    waiting = None

    def press(self) -> Optional[str]:
        return input("  [you] press a key or speak (blank = no answer): ").strip() or None

    def speak(self) -> Optional[str]:
        return input("  [you] say something (blank = silence): ").strip() or None


class CallAbandoned(Exception):
    """Raised inside a call whose browser user walked away."""


class WebCustomer:
    """A real person at the browser. The graph thread blocks here until the UI sends input.
    `waiting` tells the UI what the agent is waiting for: 'key' (menu) or 'speech' (a reply)."""

    TIMEOUT = 180   # seconds of no input = treated as silence

    def __init__(self):
        self._q: "queue.Queue[dict]" = queue.Queue()
        self.waiting: Optional[str] = None

    def feed(self, value: Optional[str]) -> None:
        self._q.put({"v": value})

    def abandon(self) -> None:
        """The person left (page reloaded, new call started). Unblocks the graph thread so it stops."""
        self._q.put({"abandon": True})

    def _ask(self, kind: str) -> Optional[str]:
        self.waiting = kind
        try:
            item = self._q.get(timeout=self.TIMEOUT)
            if item.get("abandon"):
                raise CallAbandoned()
            return item["v"]
        except queue.Empty:
            return None
        finally:
            self.waiting = None

    def press(self) -> Optional[str]:
        return self._ask("key")

    def speak(self) -> Optional[str]:
        return self._ask("speech")
