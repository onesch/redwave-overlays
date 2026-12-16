import pytest

from backend.components.irating import CarIRatingContext
from backend.components.neighbors import NeighborContext
from backend.services.leaderboard.context import LeaderboardContext
from backend.services.leaderboard.service import LeaderboardService
from car_factory import make_car, make_cars, make_driver, make_pace_car


def test_build_session_progress_formats_the_session_counters(mock_values, mock_ctx):
    lb = LeaderboardService(mock_values())

    # Race of 10 laps, the player on lap 5 with a lap of 11.1 s, 100 s
    # driven: the time is estimated from the laps (10 * 11.1 = 111 s).
    assert lb._build_session_progress(player_idx=0, ctx=mock_ctx()) == {
        "laps_started": 5,
        "laps_total": "10",
        "time_current": "01:40m",
        "time_total": "~00:01m",
    }


def test_build_session_progress_estimates_the_laps_of_a_time_limited_session(
    mock_values, mock_ctx
):
    irsdk = mock_values()
    session_info = irsdk.get_value("SessionInfo")
    session_info["Sessions"][1]["SessionLaps"] = "unlimited"

    data = LeaderboardService(irsdk)._build_session_progress(
        player_idx=0, ctx=mock_ctx()
    )

    # SessionTimeTotal 100 s / 11.1 s.
    assert data["time_total"] == "00:01m"
    assert data["laps_total"] == "~9.0"


def test_build_session_progress_uses_the_reference_lap_without_a_best_lap(
    mock_service, mock_ctx
):
    # Race of 10 laps, car 1 has no completed lap yet: the reference lap of
    # its car model is 80.0 s, 10 * 80.0 = 800 s.
    ctx = mock_ctx(best_lap_times=[79.5, 0, 0])

    data = mock_service._build_session_progress(player_idx=1, ctx=ctx)

    assert data["time_total"] == "~00:13m"


def test_leaderboard_snapshot_structure(mock_service):
    snapshot = mock_service.get_snapshot()
    keys = (
        "player",
        "neighbors",
        "session_progress",
        "sof",
    )

    assert all(k in snapshot for k in keys)


def test_leaderboard_snapshot_multiclass(mock_values):
    lb = LeaderboardService(mock_values(is_multiclass=True))
    snapshot = lb.get_snapshot()
    # Multiclass is decided by the backend: the class colors are sent.
    assert snapshot["player"]["class_color"] == "#ff0000"


def test_leaderboard_no_drivers_returns_error(irsdk_mock_factory):
    irsdk = irsdk_mock_factory({"DriverInfo": {"Drivers": []}})
    mock_service = LeaderboardService(irsdk)

    result = mock_service.get_snapshot()

    assert result == {"status": "waiting"}


def _leaderboard_with_a_pit_stop(mock_values, **changes):
    """
    A leaderboard that has seen the mocked session and a pit stop of car 0
    on lap 3, then reads the mocked values with the given changes.
    """
    irsdk = mock_values()
    lb = LeaderboardService(irsdk)
    lb._build_context()
    lb.pit_stops.update(laps_started=[3], is_pitroad=[True], now=0.0)

    read = irsdk.get_value.side_effect
    irsdk.get_value.side_effect = lambda key: changes.get(key, read(key))
    return lb


def test_update_pit_stops_keeps_the_pit_stops_of_the_same_session(mock_values):
    lb = _leaderboard_with_a_pit_stop(mock_values, SessionTime=101.0)

    assert lb._build_context().pit_labels != {}


@pytest.mark.parametrize(
    "changes",
    [
        {"SessionNum": 2},                                   # another session
        {"WeekendInfo": {"SessionID": 2, "TrackID": 123}},   # another event
        {"SessionTime": 0.5},                                # restart
    ],
)
def test_update_pit_stops_clears_the_pit_stops_of_the_previous_session(
    mock_values, changes
):
    lb = _leaderboard_with_a_pit_stop(mock_values, **changes)

    assert lb._build_context().pit_labels == {}


def test_build_context_collects_pit_labels_of_the_snapshot(mock_values, monkeypatch):
    irsdk = mock_values()
    read = irsdk.get_value.side_effect
    irsdk.get_value.side_effect = lambda key: (
        [False, True, False] if key == "CarIdxOnPitRoad" else read(key)
    )
    monkeypatch.setattr(
        "backend.services.leaderboard.service.time.time", lambda: 1000.0
    )
    lb = LeaderboardService(irsdk)

    ctx = lb._build_context()

    # Car 1 is on the pit road on lap 5 (CarIdxLap).
    assert ctx.pit_labels == {1: "IN L5"}


def test_build_context_success(mock_service):
    ctx = mock_service._build_context()

    assert isinstance(ctx, LeaderboardContext)

    assert list(ctx.cars) == [0, 1, 2]
    assert ctx.positions == [1, 2, 3]
    assert ctx.class_positions == [0, 1, 2]
    assert ctx.last_lap_times == [80.0, 81.5, 82.2]
    assert ctx.lap_dist_pct == [0.6, 0.3, 0.9]
    assert ctx.is_pitroad == [False, False, False]
    assert ctx.laps_started == [5, 5, 4]
    assert ctx.session_fastest_lap == pytest.approx(11.1)
    assert ctx.class_fastest_laps == {1: pytest.approx(11.1)}
    assert ctx.multiclass is False
    assert ctx.sof == 1829
    # Places 1, 2, 3 with 2000, 1800 and 1700, keyed by car index.
    assert ctx.irating_deltas == {0: 60, 1: 2, 2: -60}
    # The overall places: CarIdxPosition, all cars are classified.
    assert ctx.places == [1, 2, 3]
    assert ctx.radio_transmit_car_idx == -1
    assert ctx.player_idx == 0


def test_build_context_multiclass(mock_values):
    mock_service = LeaderboardService(mock_values(is_multiclass=True))
    ctx = mock_service._build_context()

    assert isinstance(ctx, LeaderboardContext)
    assert ctx.class_fastest_laps == {
        1: pytest.approx(11.1),
        2: pytest.approx(22.2),
    }
    assert ctx.multiclass is True
    assert ctx.sof == 1845  # the player's class 1: cars 0 and 2.
    # The class places: CarIdxClassPosition [0, 1, 2], car 0 is not
    # classified yet and takes its starting class place.
    assert ctx.places == [2, 1, 2]


def test_build_context_returns_none_when_no_drivers(irsdk_mock_factory):
    irsdk = irsdk_mock_factory(
        {
            "DriverInfo": {"Drivers": []},
        }
    )

    mock_service = LeaderboardService(irsdk)
    ctx = mock_service._build_context()

    assert ctx is None


def test_build_context_calculates_lap_deltas_from_player(mock_service):
    # CarIdxLap [5, 5, 4], CarIdxLapDistPct [0.6, 0.3, 0.9], player 0:
    # car 1 is on the same lap, car 2 is a lap behind.
    ctx = mock_service._build_context()

    assert ctx.lap_deltas == {1: 0, 2: -1}


def test_build_context_matches_cars_and_telemetry_by_car_index(
    irsdk_mock_factory,
):
    # Car index 1 has left and has no driver entry; the player has CarIdx 2,
    # past the end of the two race cars. The pace car is left out.
    irsdk = irsdk_mock_factory(
        {
            "DriverInfo": {
                "Drivers": [
                    make_driver(0, IRating=2000, CarClassID=1),
                    make_driver(2, IRating=1700, CarClassID=2),
                    make_pace_car(3),
                ],
            },
            "PlayerCarIdx": 2,
            "CarIdxPosition": [1, 0, 2, -1],
            "CarIdxClassPosition": [1, 0, 1, -1],
            "CarIdxLap": [5, -1, 5, 5],
            "CarIdxLastLapTime": [80.0, 0, 90.5, 0],
            "CarIdxBestLapTime": [79.5, 0, 89.0, 0],
            "CarIdxLapDistPct": [0.6, -1, 0.3, 0.1],
            "CarIdxEstTime": [48.0, 0, 27.0, 7.0],
            "CarIdxOnPitRoad": [False, False, False, False],
            "RadioTransmitCarIdx": -1,
            "SessionNum": 0,
            "SessionTime": 100.0,
            "WeekendInfo": {"SessionID": 1, "TrackID": 123},
        }
    )

    ctx = LeaderboardService(irsdk)._build_context()

    assert list(ctx.cars) == [0, 2]
    assert ctx.multiclass is True
    assert ctx.cars[2].lap_dist_pct == 0.3
    assert ctx.class_fastest_laps == {1: 79.5, 2: 89.0}
    # The player's class 2 has only the player.
    assert ctx.sof == 1700
    assert ctx.track_time_line._class_id == 2


def test_build_snapshot_sends_the_irating_delta_with_every_car(mock_service, mock_ctx):
    ctx = mock_ctx(irating_deltas={0: 60, 1: 2, 2: -60})

    snapshot = mock_service._build_snapshot(ctx)
    neighbors = snapshot["neighbors"]["ahead"] + snapshot["neighbors"]["behind"]

    assert snapshot["player"]["irating_delta"] == 60
    assert sorted(car["irating_delta"] for car in neighbors) == [-60, 2]


def test_build_snapshot_uses_player_idx_from_context(mock_service, mock_ctx):
    # The SDK reports PlayerCarIdx 0: the snapshot must follow the context.
    ctx = mock_ctx(player_idx=1)

    snapshot = mock_service._build_snapshot(ctx)

    # Car 1 has the number 8.
    assert snapshot["player"]["car_number"] == "8"
    neighbors = snapshot["neighbors"]["ahead"] + snapshot["neighbors"]["behind"]
    assert sorted(car["car_number"] for car in neighbors) == ["12", "99"]


def test_get_snapshot_reads_player_car_idx_once(mock_values):
    irsdk = mock_values()

    LeaderboardService(irsdk).get_snapshot()

    reads = [
        call
        for call in irsdk.get_value.call_args_list
        if call.args == ("PlayerCarIdx",)
    ]
    assert len(reads) == 1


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


IRATING_CARS = [
    CarIRatingContext(0, 2000, class_id=1, place=1),
    CarIRatingContext(1, 1800, class_id=2, place=1),
    CarIRatingContext(2, 1700, class_id=1, place=None),
]


def test_calculate_sof_counts_every_car_in_a_single_class_session(mock_ctx):
    # The cars without a place are counted too.
    assert LeaderboardService._calculate_sof(IRATING_CARS, mock_ctx()) == 1829


def test_calculate_sof_counts_the_player_class_in_multiclass(mock_ctx):
    # The player (car 0) is in class 1: cars 0 and 2.
    ctx = mock_ctx(multiclass=True)

    assert LeaderboardService._calculate_sof(IRATING_CARS, ctx) == 1845


def test_calculate_sof_is_zero_without_cars(mock_ctx):
    assert LeaderboardService._calculate_sof([], mock_ctx()) == 0


# --- _build_car_data ---


def test_build_car_data_returns_the_leaderboard_row(mock_service, mock_ctx):
    # A single-class session: no class color is shown.
    assert mock_service._build_car_data(0, mock_ctx()) == {
        "car_number": "12",
        "is_in_pitroad": False,
        "pos": 1,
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


def test_build_car_data_takes_the_place_from_context(mock_service, mock_ctx):
    ctx = mock_ctx(places=[7, None, 1])

    assert mock_service._build_car_data(0, ctx)["pos"] == 7
    assert mock_service._build_car_data(1, ctx)["pos"] is None


def test_build_car_data_sends_the_irating_delta_of_the_car(mock_service, mock_ctx):
    # Keyed by car index: car 2 has no delta.
    ctx = mock_ctx(irating_deltas={0: 60, 1: 2})

    assert mock_service._build_car_data(0, ctx)["irating_delta"] == 60
    assert mock_service._build_car_data(2, ctx)["irating_delta"] is None


def test_build_car_data_sends_the_class_color_in_multiclass_sessions(
    mock_service, mock_ctx
):
    ctx = mock_ctx(multiclass=True)

    assert mock_service._build_car_data(0, ctx)["class_color"] == "#ff0000"


def test_build_car_data_uses_the_fastest_laps_of_the_context(mock_service, mock_ctx):
    ctx = mock_ctx(
        cars=make_cars(make_car(0, class_id=2)),
        session_fastest_lap=10.5,
        class_fastest_laps={1: 10.5, 2: 12.5},
    )

    car = mock_service._build_car_data(0, ctx)

    assert car["session_fastest_lap_seconds"] == 10.5
    assert car["class_fastest_lap_seconds"] == 12.5


def test_build_car_data_takes_pit_label_from_context(mock_service, mock_ctx):
    ctx = mock_ctx(pit_labels={0: "OUT L6"})

    assert mock_service._build_car_data(0, ctx)["pit_label"] == "OUT L6"
    assert mock_service._build_car_data(1, ctx)["pit_label"] is None


def test_build_car_data_matches_radio_by_car_idx(mock_service, mock_ctx):
    ctx = mock_ctx(radio_transmit_car_idx=1)

    assert mock_service._build_car_data(1, ctx)["is_radio_transmitting"] is True
    assert mock_service._build_car_data(0, ctx)["is_radio_transmitting"] is False


# --- _build_neighbors ---


def test_build_neighbors_adds_absolute_rounded_time_gaps(mock_service, mock_ctx):
    neighbors = [
        NeighborContext(idx=1, gap_pct=0.12345, gap_sec=12.3456),
        NeighborContext(idx=2, gap_pct=-0.98765, gap_sec=-98.765),
        NeighborContext(idx=1, gap_pct=0.1, gap_sec=None),
    ]

    rows = mock_service._build_neighbors(neighbors, mock_ctx())

    assert [car["name"] for car in rows] == ["Driver2", "Driver3", "Driver2"]
    assert [car["gap_sec"] for car in rows] == [12.35, 98.77, None]


@pytest.mark.parametrize(
    "lap_deltas,expected",
    [({1: 1}, "ahead"), ({1: 0}, None), ({1: -1}, "behind"), ({}, None)],
)
def test_build_neighbors_takes_lap_relation_from_context(
    mock_service, mock_ctx, lap_deltas, expected
):
    neighbors = [NeighborContext(idx=1, gap_pct=0.1, gap_sec=8.0)]

    rows = mock_service._build_neighbors(neighbors, mock_ctx(lap_deltas=lap_deltas))

    assert rows[0]["lap_relation"] == expected


def test_build_snapshot_builds_only_the_shown_cars(mock_service, mock_ctx):
    # 16 cars spread around the player.
    count = 17
    ctx = mock_ctx(
        cars=make_cars(
            *(make_car(idx, lap_dist_pct=0.1 + 0.05 * idx) for idx in range(count))
        ),
        player_idx=8,
        places=[None] * count,
        last_lap_times=[80.0] * count,
        best_lap_times=[80.0] * count,
        laps_started=[5] * count,
    )
    built = []
    build = mock_service._build_car_data
    mock_service._build_car_data = lambda idx, ctx: built.append(idx) or build(idx, ctx)

    mock_service._build_snapshot(ctx)

    # The player and three cars on each side.
    assert sorted(built) == [5, 6, 7, 8, 9, 10, 11]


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


def test_track_time_line_records_player_class_cars_off_pit_road(
    mock_service,
    mock_ctx,
):
    mock_service.track_time_line = RecordingTimeLine()
    ctx = mock_ctx(
        cars=make_cars(
            make_car(0, lap_dist_pct=0.1, est_time=10.0),
            make_car(1, lap_dist_pct=0.2, est_time=20.0, class_id=2),
            # Another car model of the player's class.
            make_car(2, lap_dist_pct=0.3, est_time=30.0, est_lap_time=102.0),
            make_car(3, lap_dist_pct=0.4, est_time=40.0, is_in_pitroad=True),
        ),
        player_idx=0,
    )

    mock_service._record_track_time_line(ctx)

    # Another class and pit road are left out; every sample comes with its
    # car's reference lap for rescaling.
    assert mock_service.track_time_line.samples == [
        (0.1, 10.0, 100.0),
        (0.3, 30.0, 102.0),
    ]


def test_track_time_line_is_bound_to_track_class_and_player_lap_time(
    mock_service,
    mock_ctx,
):
    mock_service.track_time_line = RecordingTimeLine()
    mock_service.irsdk.get_value = lambda key: (
        {"TrackID": 123} if key == "WeekendInfo" else None
    )
    ctx = mock_ctx(
        cars=make_cars(make_car(0, class_id=1, est_lap_time=100.0)),
        player_idx=0,
    )

    mock_service._record_track_time_line(ctx)

    assert mock_service.track_time_line.bindings == [(123, 1, 100.0)]


def test_build_context_keeps_one_track_time_line_across_snapshots(mock_service):
    first = mock_service._build_context()
    second = mock_service._build_context()

    assert first.track_time_line is mock_service.track_time_line
    assert second.track_time_line is mock_service.track_time_line
