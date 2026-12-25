import httpx
import pytest
import threading
from types import SimpleNamespace

from backend.services.track_map import track_api
from backend.services.track_map.track_api import (
    RETRY_DELAY_S,
    TrackGeometryLoader,
)
from backend.services.track_map.track_cache import TrackGeometryCache


def _payload(**overrides) -> dict:
    payload = {
        "viewBox": "0 0 1920 1080",
        "points": [[1740.7, 469.7], [1740.656, 467.338], [1740.7, 469.7]],
        "start_finish": {"pct": 0.74533658, "direction": 1},
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def fake_get(monkeypatch):
    """
    Replaces httpx.get; `respond(status, json=..., content=...)` sets
    the response and `requests` records the requested URLs.
    """
    state = {"response": None, "requests": []}

    def _get(url, timeout):
        state["requests"].append(url)
        response = state["response"]
        if isinstance(response, Exception):
            raise response
        return response

    def respond(status_code=200, **kwargs):
        state["response"] = httpx.Response(
            status_code,
            request=httpx.Request("GET", "https://test"),
            **kwargs,
        )

    monkeypatch.setattr(track_api.httpx, "get", _get)
    state["respond"] = respond
    return state


@pytest.fixture
def cache_path(tmp_path):
    return tmp_path / "cache.json.gz"


@pytest.fixture
def loader(cache_path) -> TrackGeometryLoader:
    """Returns a loader with an empty cache."""
    return TrackGeometryLoader(TrackGeometryCache(cache_path))


@pytest.fixture
def fake_clock(monkeypatch) -> SimpleNamespace:
    """
    Replaces the clock of the track geometry loader; set `now` to move the time.
    """
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr(
        track_api, "time", SimpleNamespace(monotonic=lambda: clock.now)
    )
    return clock


# --- _request ---


def test_request_requests_track_by_id(fake_get):
    fake_get["respond"](json=_payload())

    TrackGeometryLoader._request(145)

    assert fake_get["requests"] == [
        "https://redwave-overlays-trackmap-api.redwave-overlays.workers.dev"
        "/tracks/145"
    ]


def test_request_returns_normalized_geometry(fake_get):
    fake_get["respond"](json=_payload())

    geometry = TrackGeometryLoader._request(145)

    assert geometry == {
        "points": [
            (1740.7, 469.7),
            (1740.656, 467.338),
            (1740.7, 469.7),
        ],
        "start_finish": {"pct": 0.74533658, "direction": 1},
    }


def test_request_accepts_reverse_direction(fake_get):
    fake_get["respond"](
        json=_payload(start_finish={"pct": 0, "direction": -1})
    )

    geometry = TrackGeometryLoader._request(214)

    assert geometry["start_finish"] == {"pct": 0.0, "direction": -1}


@pytest.mark.parametrize("status_code", [400, 404, 429, 500])
def test_request_returns_none_on_http_error(
    fake_get, status_code
):
    fake_get["respond"](status_code, json={"error": "Track not found"})

    assert TrackGeometryLoader._request(1) is None


def test_request_returns_none_on_network_error(fake_get):
    fake_get["response"] = httpx.ConnectTimeout("timeout")

    assert TrackGeometryLoader._request(145) is None


def test_request_returns_none_on_non_json_body(fake_get):
    fake_get["respond"](content=b"<html>oops</html>")

    assert TrackGeometryLoader._request(145) is None


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"error": "Track not found"},
        _payload(points=[[1, 2]]),
        _payload(points=[[1, 2], [3]]),
        _payload(points=[[1, 2], [3, None]]),
        _payload(start_finish={"pct": 1.5, "direction": 1}),
        _payload(start_finish={"pct": 0.5, "direction": 0}),
        _payload(start_finish={"pct": 0.5}),
        {"viewBox": "0 0 1920 1080", "points": [[0, 0], [1, 1]]},
    ],
)
def test_request_returns_none_on_malformed_payload(
    fake_get, payload
):
    fake_get["respond"](json=payload)

    assert TrackGeometryLoader._request(145) is None


def test_request_rejects_non_finite_numbers(fake_get):
    # Python's JSON parser accepts NaN/Infinity literals.
    fake_get["respond"](
        content=(
            b'{"viewBox": "0 0 1920 1080", "points": [[0, NaN], [1, 1]],'
            b' "start_finish": {"pct": 0.5, "direction": 1}}'
        )
    )

    assert TrackGeometryLoader._request(145) is None


# --- get ---


def test_get_requests_the_track_once(loader, fake_fetch):
    first = loader.get(123)

    assert first == {"id": 123, **fake_fetch.geometry}
    assert loader.get(123) == first
    assert fake_fetch.calls == [123]


def test_get_requests_another_track(loader, fake_fetch):
    loader.get(123)

    assert loader.get(456)["id"] == 456
    assert fake_fetch.calls == [123, 456]


def test_get_takes_a_cached_track_without_a_request(
    loader, cache_path, fake_fetch
):
    loader.get(123)

    # A new loader simulates an app restart.
    restarted = TrackGeometryLoader(TrackGeometryCache(cache_path))

    assert restarted.get(123)["id"] == 123
    assert fake_fetch.calls == [123]


def test_get_does_not_cache_a_failed_request(loader, cache_path, fake_fetch):
    fake_fetch.geometry = None

    assert loader.get(123) is None
    assert not cache_path.exists()


def test_get_repeats_a_failed_request_once_after_the_delay(
    loader, fake_fetch, fake_clock
):
    fake_fetch.geometry = None

    loader.get(123)
    fake_clock.now += RETRY_DELAY_S - 1
    loader.get(123)
    assert fake_fetch.calls == [123]

    fake_clock.now += 1
    assert loader.get(123) is None
    assert fake_fetch.calls == [123, 123]

    # The second failure is final for this track.
    fake_clock.now += RETRY_DELAY_S * 10
    loader.get(123)
    assert fake_fetch.calls == [123, 123]


def test_get_returns_the_track_of_a_repeated_request(
    loader, fake_fetch, fake_clock
):
    geometry = fake_fetch.geometry
    fake_fetch.geometry = None
    assert loader.get(123) is None

    fake_fetch.geometry = geometry
    fake_clock.now += RETRY_DELAY_S
    assert loader.get(123)["id"] == 123

    # The loaded track is kept without new requests.
    fake_clock.now += RETRY_DELAY_S
    assert loader.get(123)["id"] == 123
    assert fake_fetch.calls == [123, 123]


def test_get_gives_another_track_its_own_repeat(loader, fake_fetch, fake_clock):
    fake_fetch.geometry = None
    loader.get(123)

    # The repeat planned for the previous track is dropped.
    fake_clock.now += RETRY_DELAY_S - 1
    loader.get(456)
    fake_clock.now += 1
    loader.get(456)
    assert fake_fetch.calls == [123, 456]

    fake_clock.now += RETRY_DELAY_S
    loader.get(456)
    assert fake_fetch.calls == [123, 456, 456]


def test_get_does_not_return_the_previous_track_while_loading(
    loader, monkeypatch
):
    assert loader.get(123)["id"] == 123
    during_request = []

    def slow_request(track_id):
        # Another snapshot is requested before the API answers.
        during_request.append(loader.get(track_id))
        return None

    monkeypatch.setattr(loader, "_request", slow_request)
    loader.get(456)

    assert during_request == [None]


def test_get_does_not_wait_for_the_api(loader, fake_fetch, monkeypatch):
    threads = []
    is_answered = threading.Event()

    def start_thread(**kwargs):
        threads.append(threading.Thread(**kwargs))
        return threads[0]

    def slow_request(track_id):
        is_answered.wait(timeout=5)
        return fake_fetch.geometry

    monkeypatch.setattr(track_api, "Thread", start_thread)
    monkeypatch.setattr(loader, "_request", slow_request)

    assert loader.get(123) is None

    is_answered.set()
    threads[0].join()
    assert loader.get(123)["id"] == 123


def test_get_ignores_the_answer_for_the_previous_track(
    loader, fake_fetch, monkeypatch
):
    geometry = fake_fetch.geometry

    def request(track_id):
        if track_id == 123:
            # The track changes before the API answers.
            loader.get(456)
            return geometry
        return None

    monkeypatch.setattr(loader, "_request", request)
    loader.get(123)

    assert loader.get(456) is None
