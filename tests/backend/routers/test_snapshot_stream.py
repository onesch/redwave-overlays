import asyncio
import pytest
from types import SimpleNamespace

from backend.routers.snapshot_stream import stream_snapshots


# --- Positive tests ---


def test_stream_sends_snapshots_until_the_overlay_disconnects(
    make_websocket, fake_clock
):
    websocket = make_websocket(messages=2)
    snapshots = iter([{"gear": 1}, {"gear": 2}, {"gear": 3}])
    service = SimpleNamespace(get_snapshot=lambda: next(snapshots))

    asyncio.run(stream_snapshots(websocket, service, interval_s=0.1))

    assert websocket.is_accepted is True
    assert websocket.sent == [{"gear": 1}, {"gear": 2}]


def test_stream_counts_the_interval_from_the_previous_snapshot(
    make_websocket, fake_clock
):
    started_at = []

    def get_snapshot():
        started_at.append(fake_clock.now)
        # The second snapshot is slow.
        fake_clock.now += 0.5 if len(started_at) == 2 else 0.01
        return {}

    asyncio.run(
        stream_snapshots(
            make_websocket(messages=3),
            SimpleNamespace(get_snapshot=get_snapshot),
            interval_s=0.1,
        )
    )

    assert started_at[0] == pytest.approx(0.0)
    assert started_at[1] == pytest.approx(0.1)
    assert started_at[2] == pytest.approx(0.6)
    assert started_at[3] == pytest.approx(0.7)


# --- Negative tests ---


def test_stream_continues_after_a_failed_snapshot(make_websocket, fake_clock):
    websocket = make_websocket(messages=2)
    results = iter([KeyError(3), {"status": "ok"}, {"status": "ok"}])

    def get_snapshot():
        result = next(results)
        if isinstance(result, Exception):
            raise result
        return result

    service = SimpleNamespace(get_snapshot=get_snapshot)

    asyncio.run(stream_snapshots(websocket, service, interval_s=0.1))

    assert websocket.sent[0] == {"error": "KeyError: 3"}
    assert websocket.sent[1] == {"status": "ok"}
