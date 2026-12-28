import pytest

from backend.services.track_map.service import TrackMapService
from car_factory import make_driver, make_pace_car
from state_factory import make_irsdk


# --- get_snapshot ---


def test_get_snapshot_builds_the_track_map_from_the_state(mock_service):
    snapshot = mock_service.get_snapshot()

    assert set(snapshot) == {
        "status",
        "player_car_idx",
        "is_session_changed",
        "multiclass",
        "cars",
        "track",
        "location",
    }


# --- _build_context ---


def test_build_context_reads_the_player_car_idx(mock_service, mock_state):
    ctx = mock_service._build_context(mock_state(player_car_idx=1))

    assert ctx.player_car_idx == 1


def test_build_context_first_session_is_new(mock_service, mock_state):
    ctx = mock_service._build_context(mock_state())

    assert ctx.is_session_changed is True


def test_build_context_same_session_is_not_new(mock_service, mock_state):
    mock_service._build_context(mock_state())

    ctx = mock_service._build_context(mock_state(session_time=100.1))

    assert ctx.is_session_changed is False


def test_build_context_new_session_id_is_new(mock_service, mock_state):
    mock_service._build_context(mock_state())

    ctx = mock_service._build_context(
        mock_state(
            weekend_info={"SessionID": 999999999, "Official": 1, "TrackID": 123}
        )
    )

    assert ctx.is_session_changed is True


def test_build_context_multiclass_flag(mock_service, mock_state):
    drivers = [make_driver(0, CarClassID=1), make_driver(1, CarClassID=2)]

    ctx = mock_service._build_context(
        mock_state(driver_info={"Drivers": drivers})
    )

    assert ctx.multiclass is True


def test_build_context_ignores_pace_car_class(mock_service, mock_state):
    state = mock_state(
        driver_info={
            "Drivers": [make_driver(0), make_driver(1), make_pace_car(2)]
        },
        car_idx_lap_dist_pct=[0.3, 0.2, -1],
        car_idx_est_time=[30.0, 20.0, 0.0],
        car_idx_on_pit_road=[False, False, False],
        car_idx_lap=[5, 5, -1],
    )

    ctx = mock_service._build_context(state)

    assert ctx.multiclass is False
    assert list(ctx.cars) == [0, 1]


def test_build_context_has_only_the_player_in_a_lone_qualify(
    mock_service, mock_state
):
    state = mock_state(
        session_info={
            "CurrentSessionNum": 0,
            "Sessions": [{"SessionType": "Lone Qualify"}],
        },
    )

    ctx = mock_service._build_context(state)

    assert list(ctx.cars) == [0]


# --- _build_car_data ---


def test_build_car_data_returns_the_marker_data(mock_service, mock_ctx):
    # A single-class session: no class color is shown.
    assert mock_service._build_car_data(0, mock_ctx()) == {
        "car_idx": 0,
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


def test_snapshot_cars_contain_class_colors_in_multiclass_sessions(mock_state):
    drivers = [
        make_driver(0, CarClassColor=0xFF0000, CarClassID=1),
        make_driver(1, CarClassColor=0x0000FF, CarClassID=2),
    ]
    state = mock_state(driver_info={"Drivers": drivers})

    cars = TrackMapService(make_irsdk(state)).get_snapshot()["cars"]

    assert cars[0]["class_color"] == "#ff0000"
    assert cars[1]["class_color"] == "#0000ff"


def test_snapshot_cars_contain_lap_relation_to_player(mock_state):
    # Player 0 at 5 + 0.3; car 1 at 6 + 0.2 is almost a lap up the road.
    state = mock_state(car_idx_lap=[5, 6])

    cars = TrackMapService(make_irsdk(state)).get_snapshot()["cars"]

    assert cars[0]["lap_relation"] is None
    assert cars[1]["lap_relation"] == "ahead"


def test_snapshot_cars_have_no_lap_relation_when_player_is_off_track(
    mock_state,
):
    state = mock_state(car_idx_lap=[5, 6], car_idx_lap_dist_pct=[-1, 0.2])

    cars = TrackMapService(make_irsdk(state)).get_snapshot()["cars"]

    assert cars[0]["lap_relation"] is None
    assert cars[1]["lap_relation"] is None


def test_snapshot_cars_are_identified_by_car_index(mock_state):
    # Car index 1 has no driver; the player has CarIdx 2, past the end of
    # the two drivers.
    drivers = [make_driver(0, CarNumber="12"), make_driver(2, CarNumber="99")]
    state = mock_state(
        driver_info={"Drivers": drivers},
        player_car_idx=2,
        car_idx_lap_dist_pct=[0.3, -1, 0.7],
        car_idx_est_time=[30.0, 0.0, 70.0],
        car_idx_on_pit_road=[False, False, False],
        car_idx_lap=[5, -1, 5],
    )

    cars = TrackMapService(make_irsdk(state)).get_snapshot()["cars"]

    assert len(cars) == 2
    assert cars[0]["car_number"] == "12"
    assert cars[1]["car_idx"] == 2
    assert cars[1]["car_number"] == "99"
    assert cars[1]["lap_dist_pct"] == pytest.approx(0.7)


def test_snapshot_contains_multiclass_and_track(mock_service):
    snapshot = mock_service.get_snapshot()

    assert snapshot["multiclass"] is False
    assert snapshot["track"]["id"] == 123
    assert snapshot["track"]["start_finish"] == {"pct": 0.5, "direction": 1}
    assert len(snapshot["track"]["points"]) == 3


def test_track_is_loaded_from_disk_cache_after_restart(
    mock_state, fake_fetch, user_data_dir
):
    TrackMapService(make_irsdk(mock_state())).get_snapshot()

    # A new service instance simulates an app restart: the geometry comes
    # from the cache file, without a new API request.
    snapshot = TrackMapService(make_irsdk(mock_state())).get_snapshot()

    assert fake_fetch.calls == [123]
    assert snapshot["track"]["id"] == 123
    assert (user_data_dir / "track_geometry_cache.json.gz").exists()
