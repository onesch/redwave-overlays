import pytest

from backend.services.track_map.service import TrackMapService
from car_factory import make_driver, make_pace_car


# --- Positive tests ---


def test_get_snapshot_returns_expected_structure(mock_service):
    snapshot = mock_service.get_snapshot()

    assert snapshot["status"] == "ok"
    assert snapshot["player_id"] == 0
    # The first session seen is new, the next snapshot is the same session.
    assert snapshot["is_session_changed"] is True
    assert mock_service.get_snapshot()["is_session_changed"] is False
    assert len(snapshot["cars"]) == 2


def test_is_session_changed_returns_true_on_session_update(
    irsdk_mock_factory, mock_values_dict
):
    service = TrackMapService(irsdk_mock_factory(mock_values_dict))
    service.get_snapshot()
    assert service.get_snapshot()["is_session_changed"] is False

    mock_values_dict["WeekendInfo"]["SessionID"] = 999999999

    assert service.get_snapshot()["is_session_changed"] is True


def test_build_context_multiclass_flag(irsdk_mock_factory, mock_values_dict):
    drivers = [make_driver(0, CarClassID=1), make_driver(1, CarClassID=2)]
    values = {**mock_values_dict, "DriverInfo": {"Drivers": drivers}}

    ctx = TrackMapService(irsdk_mock_factory(values))._build_context()

    assert ctx.multiclass is True


def test_build_context_ignores_pace_car_class(irsdk_mock_factory, mock_values_dict):
    values = {
        **mock_values_dict,
        "DriverInfo": {
            "Drivers": [make_driver(0), make_driver(1), make_pace_car(2)]
        },
        "CarIdxLapDistPct": [0.3, 0.2, -1],
        "CarIdxEstTime": [30.0, 20.0, 0.0],
        "CarIdxOnPitRoad": [False, False, False],
    }

    ctx = TrackMapService(irsdk_mock_factory(values))._build_context()

    assert ctx.multiclass is False
    assert list(ctx.cars) == [0, 1]


# --- _build_car_data ---


def test_build_car_data_returns_the_marker_data(mock_service, mock_ctx):
    # A single-class session: no class color is shown.
    assert mock_service._build_car_data(0, mock_ctx()) == {
        "player_id": 0,
        "car_number": "12",
        "lap_dist_pct": 0.3,
        "class_id": 1,
        "class_color": None,
        "lap_relation": None,
    }


@pytest.mark.parametrize(
    "lap_deltas,expected",
    [({1: 1}, "ahead"), ({1: -2}, "behind"), ({1: 0}, None), ({}, None)],
)
def test_build_car_data_adds_lap_relation_from_context(
    mock_service, mock_ctx, lap_deltas, expected
):
    car = mock_service._build_car_data(1, mock_ctx(lap_deltas=lap_deltas))

    assert car["lap_relation"] == expected


# --- snapshot cars ---


def test_snapshot_cars_contain_class_colors_in_multiclass_sessions(
    irsdk_mock_factory, mock_values_dict
):
    drivers = [
        make_driver(0, CarClassColor=0xFF0000, CarClassID=1),
        make_driver(1, CarClassColor=0x0000FF, CarClassID=2),
    ]
    values = {**mock_values_dict, "DriverInfo": {"Drivers": drivers}}

    cars = TrackMapService(irsdk_mock_factory(values)).get_snapshot()["cars"]

    assert [car["class_color"] for car in cars] == ["#ff0000", "#0000ff"]


def test_snapshot_cars_contain_lap_relation_to_player(
    irsdk_mock_factory, mock_values_dict
):
    # Player 0 at 5 + 0.3; car 1 at 6 + 0.2 is almost a lap up the road.
    values = {**mock_values_dict, "CarIdxLap": [5, 6]}

    cars = TrackMapService(irsdk_mock_factory(values)).get_snapshot()["cars"]

    assert [car["lap_relation"] for car in cars] == [None, "ahead"]


def test_snapshot_cars_have_no_lap_relation_without_lap_data(mock_service):
    # mock_values_dict has no CarIdxLap.
    cars = mock_service.get_snapshot()["cars"]

    assert [car["lap_relation"] for car in cars] == [None, None]


def test_snapshot_cars_have_no_lap_relation_when_player_is_off_track(
    irsdk_mock_factory, mock_values_dict
):
    values = {
        **mock_values_dict,
        "CarIdxLap": [5, 6],
        "CarIdxLapDistPct": [-1, 0.2],
    }

    cars = TrackMapService(irsdk_mock_factory(values)).get_snapshot()["cars"]

    assert [car["lap_relation"] for car in cars] == [None, None]


def test_snapshot_cars_are_identified_by_car_index(
    irsdk_mock_factory, mock_values_dict
):
    # Car index 1 has no driver; the player has CarIdx 2, past the end of
    # the two drivers.
    drivers = [make_driver(0, CarNumber="12"), make_driver(2, CarNumber="99")]
    values = {
        **mock_values_dict,
        "DriverInfo": {"Drivers": drivers},
        "PlayerCarIdx": 2,
        "CarIdxLapDistPct": [0.3, -1, 0.7],
        "CarIdxEstTime": [30.0, 0.0, 70.0],
        "CarIdxOnPitRoad": [False, False, False],
    }

    snapshot = TrackMapService(irsdk_mock_factory(values)).get_snapshot()

    assert snapshot["player_id"] == 2
    assert [
        (car["player_id"], car["car_number"], car["lap_dist_pct"])
        for car in snapshot["cars"]
    ] == [(0, "12", 0.3), (2, "99", 0.7)]


def test_snapshot_contains_multiclass_and_track(mock_service):
    snapshot = mock_service.get_snapshot()

    assert snapshot["multiclass"] is False
    assert snapshot["track"]["id"] == 123
    assert snapshot["track"]["start_finish"] == {"pct": 0.5, "direction": 1}
    assert len(snapshot["track"]["points"]) == 3


def test_track_is_loaded_from_disk_cache_after_restart(
    mock_values, fake_fetch, user_data_dir
):
    TrackMapService(mock_values).get_snapshot()

    # A new service instance simulates an app restart: the geometry comes
    # from the cache file, without a new API request.
    snapshot = TrackMapService(mock_values).get_snapshot()

    assert fake_fetch.calls == [123]
    assert snapshot["track"]["id"] == 123
    assert (user_data_dir / "track_geometry_cache.json.gz").exists()


# --- Negative tests ---


def test_build_context_returns_none_when_no_drivers(irsdk_mock_factory):
    values = {
        "DriverInfo": {"Drivers": []},
        "CarIdxLapDistPct": [],
        "CarIdxEstTime": [],
        "CarIdxOnPitRoad": [],
    }
    service = TrackMapService(irsdk_mock_factory(values))
    ctx = service._build_context()
    assert ctx is None
