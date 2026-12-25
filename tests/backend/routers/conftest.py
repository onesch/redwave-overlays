import pytest
from types import SimpleNamespace

from fastapi import WebSocketDisconnect

from backend.routers import snapshot_stream


class FakeWebSocket:
    """
    An overlay that disconnects after `messages` snapshots.
    The snapshots it received are in `sent`.
    """

    def __init__(self, messages: int):
        self.messages = messages
        self.is_accepted = False
        self.sent = []

    async def accept(self):
        self.is_accepted = True

    async def send_json(self, data):
        if len(self.sent) == self.messages:
            raise WebSocketDisconnect()
        self.sent.append(data)


@pytest.fixture
def make_websocket():
    """
    Returns the FakeWebSocket class: make_websocket(messages=3).
    """
    return FakeWebSocket


@pytest.fixture
def fake_clock(monkeypatch) -> SimpleNamespace:
    """
    Replaces the clock and the pauses of the snapshot stream: a pause moves
    `now` at once. A service can move `now` too, to simulate a slow snapshot.
    """
    clock = SimpleNamespace(now=0.0)

    async def _sleep(delay):
        clock.now += delay

    monkeypatch.setattr(
        snapshot_stream,
        "asyncio",
        SimpleNamespace(
            get_running_loop=lambda: SimpleNamespace(time=lambda: clock.now),
            sleep=_sleep,
        ),
    )
    return clock
