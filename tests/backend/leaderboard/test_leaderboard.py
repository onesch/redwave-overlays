import pytest

from backend.components.irating import CarIRatingContext
from backend.components.neighbors import NeighborContext
from backend.services.leaderboard.service import LeaderboardService
from car_factory import make_car, make_cars, make_driver, make_pace_car
from state_factory import make_session, make_state


# --- get_snapshot ---


def test_get_snapshot_builds_the_leaderboard_from_the_state(mock_service):
    snapshot = mock_service.get_snapshot()

    assert set(snapshot) == {
        "status",
        "player",
        "neighbors",
        "session_progress",
        "sof",
        "location",
    }


# --- _build_context ---


@pytest.mark.parametrize(
    "field,expected",
    [
        ("player_car_idx", 0),
        # SessionTime 100 s, the green flag at 40 s.
        ("elapsed_time", 60.0),
        ("multiclass", False),
        ("last_lap_times", [80.0, 81.5, 82.2]),
        ("laps_started", [5, 5, 4]),
        ("radio_transmit_car_idx", -1),
        # The overall places: CarIdxPosition, all cars are classified.
        ("places", [1, 2, 3]),
        ("session_fastest_lap", 11.1),
        ("class_fastest_laps", {1: 11.1}),
        # Places 1, 2, 3 with 2000, 1800 and 1700, keyed by car index.
        ("irating_deltas", {0: 60, 1: 2, 2: -60}),
        ("sof", 1829),
        # CarIdxLap [5, 5, 4], CarIdxLapDistPct [0.6, 0.3, 0.9], player 0:
        # car 1 is on the same lap, car 2 is a lap behind.
        ("lap_deltas", {1: 0, 2: -1}),
    ],
)
def test_build_context_of_the_mocked_session(
    mock_service, mock_state, field, expected
):
    ctx = mock_service._build_context(mock_state())

    assert getattr(ctx, field) == expected


@pytest.mark.parametrize(
    "field,expected",
    [
        ("multiclass", True),
        ("class_fastest_laps", {1: 11.1, 2: 22.2}),
        # The player's class 1: cars 0 and 2.
        ("sof", 1845),
        # The class places: CarIdxClassPosition [0, 1, 2], car 0 is not
        # classified yet and takes its starting class place.
        ("places", [2, 1, 2]),
    ],
)
def test_build_context_of_a_multiclass_session(
    mock_service, mock_multiclass_state, field, expected
):
    ctx = mock_service._build_context(mock_multiclass_state)

    assert getattr(ctx, field) == expected


@pytest.fixture
def car_index_state():
    """
    Car index 1 has left and has no driver entry; the player has CarIdx 2,
    past the end of the two race cars. The pace car is left out.
    """
    return make_state(
        driver_info={
            "Drivers": [
                make_driver(0, IRating=2000, CarClassID=1),
                make_driver(2, IRating=1700, CarClassID=2),
                make_pace_car(3),
            ],
        },
        weekend_info={"SessionID": 1, "Official": 1, "TrackID": 123},
        player_car_idx=2,
        session_time=100.0,
        session_time_total=1800.0,
        car_idx_position=[1, 0, 2, -1],
        car_idx_class_position=[1, 0, 1, -1],
        car_idx_lap=[5, -1, 5, 5],
        car_idx_last_lap_time=[80.0, -1, 90.5, -1],
        car_idx_best_lap_time=[79.5, -1, 89.0, -1],
        car_idx_lap_dist_pct=[0.6, -1, 0.3, 0.1],
        car_idx_est_time=[48.0, 0, 27.0, 7.0],
        car_idx_on_pit_road=[False, False, False, False],
    )


def test_build_context_keys_the_cars_by_car_index(mock_service, car_index_state):
    ctx = mock_service._build_context(car_index_state)

    assert list(ctx.cars) == [0, 2]


def test_build_context_matches_the_telemetry_by_car_index(
    mock_service, car_index_state
):
    ctx = mock_service._build_context(car_index_state)

    assert ctx.cars[2].lap_dist_pct == 0.3


def test_build_context_matches_the_best_laps_by_car_index(
    mock_service, car_index_state
):
    ctx = mock_service._build_context(car_index_state)

    assert ctx.class_fastest_laps == {1: 79.5, 2: 89.0}


def test_build_context_takes_the_sof_of_the_player_class(
    mock_service, car_index_state
):
    ctx = mock_service._build_context(car_index_state)

    # The player's class 2 has only the player.
    assert ctx.sof == 1700


def test_build_context_has_no_irating_deltas_in_an_unofficial_race(
    mock_service, mock_state
):
    state = mock_state(
        weekend_info={"SessionID": 1, "Official": 0, "TrackID": 123}
    )

    ctx = mock_service._build_context(state)

    assert ctx.irating_deltas == {}


def test_build_context_keeps_the_sof_in_an_unofficial_race(
    mock_service, mock_state
):
    state = mock_state(
        weekend_info={"SessionID": 1, "Official": 0, "TrackID": 123}
    )

    ctx = mock_service._build_context(state)

    assert ctx.sof == 1829


def test_build_context_has_no_sof_with_ai_drivers(mock_service, mock_state):
    state = mock_state(
        driver_info={
            "Drivers": [
                make_driver(0, IRating=2000),
                make_driver(1, IRating=0, CarIsAI=1),
            ],
        },
    )

    ctx = mock_service._build_context(state)

    assert ctx.sof is None


def test_build_context_binds_the_time_line_to_the_player_class(
    mock_service, car_index_state
):
    mock_service._build_context(car_index_state)

    assert mock_service.track_time_line._class_id == 2


# --- pit stops ---


def test_build_context_keeps_the_pit_stops_of_the_same_session(
    mock_service, mock_state
):
    # The mocked session with a pit stop of car 0 on lap 3.
    mock_service._build_context(mock_state())
    mock_service.pit_stops.update(laps_started=[3], on_pit_road=[True], now=0.0)

    ctx = mock_service._build_context(mock_state(session_time=101.0))

    # Car 0 has just left the pit road.
    assert ctx.pit_labels == {0: "OUT L3"}


def test_build_context_ends_the_out_label_by_the_session_time(
    mock_service, mock_state
):
    # Car 0 was on the pit road on lap 3 and left it at 101.0 s.
    mock_service._build_context(mock_state())
    mock_service.pit_stops.update(laps_started=[3], on_pit_road=[True], now=0.0)
    mock_service._build_context(mock_state(session_time=101.0))

    ctx = mock_service._build_context(mock_state(session_time=106.5))

    # 5.5 s after the exit, longer than PIT_EXIT_HOLD_SEC.
    assert ctx.pit_labels == {0: "L3"}


@pytest.mark.parametrize(
    "changes",
    [
        {"session_num": 2},                                   # another session
        # another event
        {"weekend_info": {"SessionID": 2, "Official": 1, "TrackID": 123}},
        {"session_time": 0.5},                                # restart
    ],
)
def test_build_context_clears_the_pit_stops_of_the_previous_session(
    mock_service, mock_state, changes
):
    # The mocked session with a pit stop of car 0 on lap 3.
    mock_service._build_context(mock_state())
    mock_service.pit_stops.update(laps_started=[3], on_pit_road=[True], now=0.0)

    ctx = mock_service._build_context(mock_state(**changes))

    assert ctx.pit_labels == {}


def test_build_context_collects_pit_labels_of_the_snapshot(
    mock_service, mock_state
):
    ctx = mock_service._build_context(
        mock_state(car_idx_on_pit_road=[False, True, False])
    )

    # Car 1 is on the pit road on lap 5 (CarIdxLap).
    assert ctx.pit_labels == {1: "IN L5"}


# --- best laps ---


def test_build_context_keeps_the_fastest_lap_of_a_car_that_left(
    mock_service, mock_state
):
    # The mocked session with the fastest lap of car 0 (11.1).
    mock_service._build_context(mock_state())

    # Car 0 is not in the session world: iRacing sends -1.
    ctx = mock_service._build_context(
        mock_state(car_idx_best_lap_time=[-1, 22.2, -1], session_time=101.0)
    )

    assert ctx.session_fastest_lap == 11.1


@pytest.mark.parametrize(
    "changes",
    [
        {"session_num": 2},                                   # another session
        # another event
        {"weekend_info": {"SessionID": 2, "Official": 1, "TrackID": 123}},
        {"session_time": 0.5},                                # restart
    ],
)
def test_build_context_forgets_the_fastest_lap_of_the_previous_session(
    mock_service, mock_state, changes
):
    # The mocked session with the fastest lap of car 0 (11.1).
    mock_service._build_context(mock_state())

    ctx = mock_service._build_context(
        mock_state(car_idx_best_lap_time=[-1, 22.2, -1], **changes)
    )

    assert ctx.session_fastest_lap == 22.2


# --- neighbors ---


# The player (car 0) is at 0.6: car 2 (Driver3) is ahead at 0.9, car 1
# (Driver2) behind at 0.3.


@pytest.mark.parametrize(
    "side,expected",
    [("neighbors_ahead", 2), ("neighbors_behind", 1)],
)
def test_build_context_chooses_the_neighbors_of_the_player(
    mock_service, mock_state, side, expected
):
    ctx = mock_service._build_context(mock_state())

    assert [neighbor.idx for neighbor in getattr(ctx, side)] == [expected]


@pytest.mark.parametrize(
    "side,expected",
    [("ahead", "Driver3"), ("behind", "Driver2")],
)
def test_build_neighbors_builds_the_rows_of_each_side(
    mock_service, mock_ctx, side, expected
):
    neighbors = mock_service._build_neighbors(mock_ctx())

    assert [car["name"] for car in neighbors[side]] == [expected]


@pytest.mark.parametrize(
    "gap_seconds,expected",
    [(12.3456, 12.3456), (-98.765, 98.765)],
)
def test_build_neighbor_row_adds_absolute_time_gap(
    mock_service, mock_ctx, gap_seconds, expected
):
    neighbor = NeighborContext(idx=1, gap_pct=0.1, gap_seconds=gap_seconds)

    row = mock_service._build_neighbor_row(neighbor, mock_ctx())

    assert row["gap_seconds"] == expected


@pytest.mark.parametrize(
    "lap_deltas,expected",
    [({1: 1}, "ahead"), ({1: 0}, None), ({1: -1}, "behind"), ({}, None)],
)
def test_build_neighbor_row_takes_lap_relation_from_context(
    mock_service, mock_ctx, lap_deltas, expected
):
    neighbor = NeighborContext(idx=1, gap_pct=0.1, gap_seconds=8.0)

    row = mock_service._build_neighbor_row(neighbor, mock_ctx(lap_deltas=lap_deltas))

    assert row["lap_relation"] == expected


# --- _build_snapshot ---


def test_build_snapshot_sends_the_irating_delta_with_every_car(mock_service, mock_ctx):
    ctx = mock_ctx(irating_deltas={0: 60, 1: 2, 2: -60})

    snapshot = mock_service._build_snapshot(ctx)

    # The player (car 0), car 2 ahead and car 1 behind.
    assert [
        snapshot["player"]["irating_delta"],
        snapshot["neighbors"]["ahead"][0]["irating_delta"],
        snapshot["neighbors"]["behind"][0]["irating_delta"],
    ] == [60, -60, 2]


def test_build_snapshot_uses_player_car_idx_from_context(mock_service, mock_ctx):
    ctx = mock_ctx(player_car_idx=1)

    snapshot = mock_service._build_snapshot(ctx)

    # Car 1 has the number 8.
    assert snapshot["player"]["car_number"] == "8"


# --- _build_session_progress ---


def test_build_session_progress_formats_the_session_counters(mock_ctx):
    # Race of 10 laps, the player on lap 5 with a lap of 11.1 s, 100 s
    # driven: the time is estimated from the laps (10 * 11.1 = 111 s).
    assert LeaderboardService._build_session_progress(mock_ctx()) == {
        "laps_started": 5,
        "laps_total": "10",
        "time_current": "01:40m",
        "time_total": "~00:01m",
    }


def test_build_session_progress_estimates_the_laps_of_a_time_limited_session(
    mock_ctx,
):
    ctx = mock_ctx(
        session=make_session(
            current_session={"SessionType": "Race", "SessionLaps": "unlimited"},
            session_time_total=100.0,
        )
    )

    data = LeaderboardService._build_session_progress(ctx)

    # SessionTimeTotal 100 s / 11.1 s.
    assert data == {
        "laps_started": 5,
        "laps_total": "~9.0",
        "time_current": "01:40m",
        "time_total": "00:01m",
    }


def test_build_session_progress_without_a_known_time(mock_ctx):
    data = LeaderboardService._build_session_progress(mock_ctx(elapsed_time=None))

    assert data["time_current"] is None


def test_build_session_progress_uses_the_reference_lap_without_a_best_lap(
    mock_ctx,
):
    # Race of 10 laps, the player (car 1) has no best lap yet: the reference
    # lap of its car model is 80.0 s, 10 * 80.0 = 800 s.
    ctx = mock_ctx(player_car_idx=1, best_lap_times=[79.5, -1, -1])

    data = LeaderboardService._build_session_progress(ctx)

    assert data["time_total"] == "~00:13m"


# --- _build_irating_cars ---


def test_build_irating_cars_skip_drivers_without_irating():
    cars = LeaderboardService._build_irating_cars(
        cars=make_cars(
            # An AI driver: iRacing sends 0 for a driver without an iRating.
            make_car(1, irating=0),
            make_car(2, irating=1800),
        ),
        places=[None, 1, 2],
    )

    assert cars == [CarIRatingContext(2, 1800, class_id=1, place=2)]


def test_build_irating_cars_keep_cars_without_a_place():
    cars = LeaderboardService._build_irating_cars(
        cars=make_cars(make_car(0, irating=2000)),
        places=[None],
    )

    assert cars == [CarIRatingContext(0, 2000, class_id=1, place=None)]


# --- _build_car_data ---


def test_build_car_data_returns_the_leaderboard_row(mock_service, mock_ctx):
    # A single-class session: no class color is shown.
    assert mock_service._build_car_data(0, mock_ctx()) == {
        "car_number": "12",
        "is_on_pit_road": False,
        "place": 1,
        "name": "Driver1",
        "irating": 2000,
        "irating_delta": None,
        "license": "A 4.99",
        "is_radio_transmitting": False,
        "class_color": None,
        "pit_label": None,
        "last_lap_seconds": 80.0,
        "best_lap_seconds": 11.1,
        "session_fastest_lap_seconds": 11.1,
        "class_fastest_lap_seconds": 11.1,
    }


@pytest.mark.parametrize("idx,expected", [(0, 7), (1, None)])
def test_build_car_data_takes_the_place_from_context(
    mock_service, mock_ctx, idx, expected
):
    ctx = mock_ctx(places=[7, None, 1])

    assert mock_service._build_car_data(idx, ctx)["place"] == expected


@pytest.mark.parametrize("idx,expected", [(0, 60), (2, None)])
def test_build_car_data_sends_the_irating_delta_of_the_car(
    mock_service, mock_ctx, idx, expected
):
    # Keyed by car index: car 2 has no delta.
    ctx = mock_ctx(irating_deltas={0: 60, 1: 2})

    assert mock_service._build_car_data(idx, ctx)["irating_delta"] == expected


def test_build_car_data_sends_the_class_color_in_multiclass_sessions(
    mock_service, mock_ctx
):
    ctx = mock_ctx(multiclass=True)

    assert mock_service._build_car_data(0, ctx)["class_color"] == "#ff0000"


@pytest.mark.parametrize(
    "key,expected",
    [("session_fastest_lap_seconds", 10.5), ("class_fastest_lap_seconds", 12.5)],
)
def test_build_car_data_uses_the_fastest_laps_of_the_context(
    mock_service, mock_ctx, key, expected
):
    ctx = mock_ctx(
        cars=make_cars(make_car(0, class_id=2)),
        session_fastest_lap=10.5,
        class_fastest_laps={1: 10.5, 2: 12.5},
    )

    assert mock_service._build_car_data(0, ctx)[key] == expected


@pytest.mark.parametrize("idx,expected", [(0, "OUT L6"), (1, None)])
def test_build_car_data_takes_pit_label_from_context(
    mock_service, mock_ctx, idx, expected
):
    ctx = mock_ctx(pit_labels={0: "OUT L6"})

    assert mock_service._build_car_data(idx, ctx)["pit_label"] == expected


@pytest.mark.parametrize("idx,expected", [(1, True), (0, False)])
def test_build_car_data_matches_radio_by_car_idx(
    mock_service, mock_ctx, idx, expected
):
    ctx = mock_ctx(radio_transmit_car_idx=1)

    assert mock_service._build_car_data(idx, ctx)["is_radio_transmitting"] is expected


# --- track time line ---


class RecordingTimeLine:
    """Records what LeaderboardService records into the player's time line."""

    def __init__(self):
        self.bindings = []
        self.samples = []

    def bind(self, track_id, class_id, est_lap_time):
        self.bindings.append((track_id, class_id, est_lap_time))

    def record(self, car):
        self.samples.append((car.lap_dist_pct, car.est_time, car.est_lap_time))


def test_track_time_line_records_player_class_cars_off_pit_road(mock_service):
    mock_service.track_time_line = RecordingTimeLine()
    cars = make_cars(
        make_car(0, lap_dist_pct=0.1, est_time=10.0),
        make_car(1, lap_dist_pct=0.2, est_time=20.0, class_id=2),
        # Another car model of the player's class.
        make_car(2, lap_dist_pct=0.3, est_time=30.0, est_lap_time=102.0),
        make_car(3, lap_dist_pct=0.4, est_time=40.0, is_on_pit_road=True),
    )

    mock_service._record_track_time_line(cars, player_car_idx=0, track_id=123)

    # Another class and pit road are left out; every sample comes with its
    # car's reference lap for rescaling.
    assert mock_service.track_time_line.samples == [
        (0.1, 10.0, 100.0),
        (0.3, 30.0, 102.0),
    ]


def test_track_time_line_is_bound_to_track_class_and_player_lap_time(
    mock_service,
):
    mock_service.track_time_line = RecordingTimeLine()
    cars = make_cars(make_car(0, class_id=1, est_lap_time=100.0))

    mock_service._record_track_time_line(cars, player_car_idx=0, track_id=123)

    assert mock_service.track_time_line.bindings == [(123, 1, 100.0)]


# --- the player is not in the driver list yet ---


def test_build_context_returns_none_while_the_player_is_not_a_driver(
    mock_service, mock_state
):
    state = mock_state(driver_info={"Drivers": [make_driver(1), make_driver(2)]})

    assert mock_service._build_context(state) is None


def test_build_context_keeps_the_session_change_until_the_player_is_a_driver(
    mock_service, mock_state
):
    """The best laps of the previous session do not stay in the new one."""
    mock_service._build_context(mock_state())
    no_laps = {"session_num": 0, "car_idx_best_lap_time": [-1, -1, -1]}
    mock_service._build_context(
        mock_state(driver_info={"Drivers": [make_driver(1)]}, **no_laps)
    )

    ctx = mock_service._build_context(mock_state(**no_laps))

    assert ctx.best_lap_times == [-1, -1, -1]
