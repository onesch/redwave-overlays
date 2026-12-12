import pytest

from backend.components.car_track import CarTrackContext
from backend.components.track_time_line import (
    SEGMENTS_PER_LAP,
    TrackTimeLineComponent,
)


# --- collect_candidates ---


def test_collect_candidates_orders_ahead_and_behind_by_distance_gap(
    mock_neighbors,
    mock_ctx,
):
    ctx = mock_ctx(
        drivers=[
            {"CarIdx": 0, "UserName": "me", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 1, "UserName": "ahead_far", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 2, "UserName": "ahead_close", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 3, "UserName": "behind_far", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 4, "UserName": "behind_close", "CarClassID": 1, "CarClassEstLapTime": 100.0},
        ],
        positions=[1, 2, 3, 4, 5],
        class_positions=[1, 2, 3, 4, 5],
        lap_dist_pct=[0.5, 0.8, 0.6, 0.2, 0.4],
        laps_started=[5, 5, 5, 5, 5],
        est_times=[50.0, 80.0, 60.0, 20.0, 40.0],
        last_lap_times=[80.0] * 5,
        best_lap_times=[80.0] * 5,
        is_pitroad=[False] * 5,
    )

    ahead, behind = mock_neighbors._collect_candidates(0, ctx)
    ahead, behind = mock_neighbors._sort_candidates(ahead, behind)

    # ahead_close (2), ahead_far (1); behind_close (4), behind_far (3).
    assert [candidate["idx"] for candidate in ahead] == [2, 1]
    assert [candidate["idx"] for candidate in behind] == [4, 3]


def test_collect_candidates_wraparound_neighbor_detection(mock_neighbors, mock_ctx):
    ctx = mock_ctx(
        drivers=[
            {"CarIdx": 0, "UserName": "me", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 1, "UserName": "ahead_across_line", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 2, "UserName": "behind_across_line", "CarClassID": 1, "CarClassEstLapTime": 100.0},
        ],
        lap_dist_pct=[0.98, 0.02, 0.95],
        laps_started=[5, 6, 5],
        est_times=[98.0, 2.0, 95.0],
        positions=[1, 2, 3],
        class_positions=[1, 2, 3],
        last_lap_times=[80.0] * 3,
        best_lap_times=[80.0] * 3,
        is_pitroad=[False] * 3,
    )

    ahead, behind = mock_neighbors._collect_candidates(0, ctx)

    assert ahead[0]["idx"] == 1
    assert ahead[0]["gap_pct"] == pytest.approx(0.04)
    assert ahead[0]["gap_sec"] == pytest.approx(4.0)
    assert behind[0]["idx"] == 2
    assert behind[0]["gap_pct"] == pytest.approx(-0.03)
    assert behind[0]["gap_sec"] == pytest.approx(-3.0)



def test_other_class_cars_are_kept_in_neighbors_by_lap_distance(
    mock_neighbors,
    mock_ctx,
):
    ctx = mock_ctx(
        drivers=[
            {
                "CarIdx": 0,
                "UserName": "me",
                "CarClassID": 1,
                "CarClassEstLapTime": 100.0,
                "CarClassColor": 0xFF0000,
            },
            {
                "CarIdx": 1,
                "UserName": "same_class",
                "CarClassID": 1,
                "CarClassEstLapTime": 100.0,
                "CarClassColor": 0xFF0000,
            },
            {
                "CarIdx": 2,
                "UserName": "traffic_ahead",
                "CarClassID": 2,
                "CarClassEstLapTime": 80.0,
                "CarClassColor": 0x0000FF,
            },
            {
                "CarIdx": 3,
                "UserName": "traffic_behind",
                "CarClassID": 2,
                "CarClassEstLapTime": 80.0,
                "CarClassColor": 0x0000FF,
            },
        ],
        lap_dist_pct=[0.5, 0.6, 0.7, 0.4],
        laps_started=[5, 5, 5, 5],
        est_times=[50.0, 60.0, 56.0, 32.0],
        positions=[1, 2, 3, 4],
        class_positions=[1, 2, 1, 2],
        last_lap_times=[80.0] * 4,
        best_lap_times=[80.0] * 4,
        is_pitroad=[False] * 4,
        multiclass=True,
    )

    neighbors = mock_neighbors.get_neighbors(0, ctx)

    assert [car["name"] for car in neighbors["ahead"]] == [
        "same_class",
        "traffic_ahead",
    ]
    assert [car["name"] for car in neighbors["behind"]] == ["traffic_behind"]
    assert neighbors["ahead"][1]["gap_sec"] == pytest.approx(20.0)


def make_traffic_ctx(mock_ctx, **overrides):
    """The player, a GT3 car of another model and a car of another class."""
    values = dict(
        drivers=[
            {
                "CarIdx": 0,
                "UserName": "me",
                "CarClassID": 1,
                "CarClassEstLapTime": 100.0,
                "CarClassColor": 0xFF0000,
            },
            # Same class, another car model: a 2% slower reference lap.
            {
                "CarIdx": 1,
                "UserName": "same_class",
                "CarClassID": 1,
                "CarClassEstLapTime": 102.0,
                "CarClassColor": 0xFF0000,
            },
            {
                "CarIdx": 2,
                "UserName": "traffic_ahead",
                "CarClassID": 2,
                "CarClassEstLapTime": 80.0,
                "CarClassColor": 0x0000FF,
            },
        ],
        lap_dist_pct=[0.5, 0.6, 0.7],
        laps_started=[5, 5, 5],
        est_times=[50.0, 61.2, 56.0],
        positions=[1, 2, 3],
        class_positions=[1, 2, 1],
        last_lap_times=[80.0] * 3,
        best_lap_times=[80.0] * 3,
        is_pitroad=[False] * 3,
        multiclass=True,
    )
    values.update(overrides)
    return mock_ctx(**values)


def test_time_gaps_to_every_car_come_from_the_time_line(mock_neighbors, mock_ctx):
    # The player's car is slow between 0.5 and 0.7: 0.2 lap takes 30 s,
    # not the 20 s of the average pace (100 s lap).
    time_line = TrackTimeLineComponent()
    time_line.bind("track", 1, 100.0)
    for segment in range(SEGMENTS_PER_LAP):
        pct = (segment + 0.5) / SEGMENTS_PER_LAP
        time_line.record(
            CarTrackContext(
                lap_dist_pct=pct,
                est_time=pct * 100 + min(max(pct - 0.5, 0), 0.2) * 50,
                est_lap_time=100.0,
                class_id=1,
            )
        )

    neighbors = mock_neighbors.get_neighbors(
        0, make_traffic_ctx(mock_ctx, track_time_line=time_line)
    )
    gaps = {car["name"]: car["gap_sec"] for car in neighbors["ahead"]}

    # 0.1 lap into the slow part takes 15 s, 0.2 lap takes 30 s.
    assert gaps["same_class"] == pytest.approx(15.0, abs=0.05)
    assert gaps["traffic_ahead"] == pytest.approx(30.0, abs=0.05)


def test_time_gaps_fall_back_until_the_time_line_has_data(mock_neighbors, mock_ctx):
    neighbors = mock_neighbors.get_neighbors(0, make_traffic_ctx(mock_ctx))
    gaps = {car["name"]: car["gap_sec"] for car in neighbors["ahead"]}

    # Same class: CarIdxEstTime rescaled from the 102 s car model,
    # 61.2 * 100 / 102 - 50 = 10 s. Another class: 0.2 lap * 100 s.
    assert gaps["same_class"] == pytest.approx(10.0)
    assert gaps["traffic_ahead"] == pytest.approx(20.0)


def test_collect_candidates_skips_cars_off_the_track(mock_neighbors, mock_ctx):
    ctx = mock_ctx(
        drivers=[
            {"CarIdx": 0, "UserName": "me", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 1, "UserName": "valid", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 2, "UserName": "off_track", "CarClassID": 1, "CarClassEstLapTime": 100.0},
        ],
        lap_dist_pct=[0.5, 0.6, -1],
        laps_started=[5, 5, 5],
        est_times=[50.0, 60.0, -1],
        positions=[1, 2, 3],
        class_positions=[1, 2, 3],
        last_lap_times=[80.0] * 3,
        best_lap_times=[80.0] * 3,
        is_pitroad=[False] * 3,
    )

    ahead, behind = mock_neighbors._collect_candidates(0, ctx)

    assert [candidate["idx"] for candidate in ahead] == [1]
    assert behind == []


def test_collect_candidates_returns_empty_for_invalid_player_telemetry(
    mock_neighbors,
    mock_ctx,
):
    ctx = mock_ctx(lap_dist_pct=[-1, 0.6, 0.9])

    assert mock_neighbors._collect_candidates(0, ctx) == ([], [])


# --- sort_candidates ---


def test_sort_candidates(mock_neighbors):
    ahead = [{"gap_pct": 0.3}, {"gap_pct": 0.1}, {"gap_pct": 0.2}]
    behind = [{"gap_pct": -0.3}, {"gap_pct": -0.1}, {"gap_pct": -0.2}]
    sorted_ahead, sorted_behind = mock_neighbors._sort_candidates(
        ahead, behind
    )
    assert [c["gap_pct"] for c in sorted_ahead] == [0.1, 0.2, 0.3]
    assert [c["gap_pct"] for c in sorted_behind] == [-0.1, -0.2, -0.3]


# --- build_neighbors ---


def test_build_neighbors_adds_absolute_rounded_time_gaps(mock_neighbors, mock_ctx):
    ctx = mock_ctx()
    candidates = [
        {"idx": 1, "gap_pct": 0.12345, "gap_sec": 12.3456},
        {"idx": 2, "gap_pct": -0.98765, "gap_sec": -98.765},
        {"idx": 1, "gap_pct": 0.1, "gap_sec": None},
    ]

    neighbors = mock_neighbors._build_neighbors(candidates, ctx)

    assert [car["name"] for car in neighbors] == ["Driver2", "Driver3", "Driver2"]
    assert neighbors[0]["gap_sec"] == pytest.approx(12.35)
    assert neighbors[1]["gap_sec"] == pytest.approx(98.77)
    assert neighbors[2]["gap_sec"] is None


# --- get_neighbors ---


def test_get_neighbors_returns_expected_keys(mock_neighbors, mock_ctx):
    neighbors = mock_neighbors.get_neighbors(player_idx=0, ctx=mock_ctx())
    assert set(neighbors) == {"ahead", "behind"}
    assert all("name" in c for c in neighbors["ahead"] + neighbors["behind"])


def make_field_ctx(mock_ctx, cars_ahead, cars_behind, **overrides):
    """The player at 0.5 with cars spread 0.01 lap apart on both sides."""
    dists = (
        [0.5]
        + [0.5 + 0.01 * (i + 1) for i in range(cars_ahead)]
        + [0.5 - 0.01 * (i + 1) for i in range(cars_behind)]
    )
    names = (
        ["me"]
        + [f"ahead_{i + 1}" for i in range(cars_ahead)]
        + [f"behind_{i + 1}" for i in range(cars_behind)]
    )
    count = len(dists)
    values = dict(
        drivers=[
            {
                "CarIdx": idx,
                "UserName": name,
                "CarClassID": 1,
                "CarClassEstLapTime": 100.0,
            }
            for idx, name in enumerate(names)
        ],
        lap_dist_pct=dists,
        laps_started=[5] * count,
        est_times=[dist * 100 for dist in dists],
        positions=list(range(1, count + 1)),
        class_positions=list(range(1, count + 1)),
        last_lap_times=[80.0] * count,
        best_lap_times=[80.0] * count,
        is_pitroad=[False] * count,
    )
    values.update(overrides)
    return mock_ctx(**values)


def test_get_neighbors_builds_only_the_shown_cars(mock_neighbors, mock_ctx):
    ctx = make_field_ctx(mock_ctx, cars_ahead=8, cars_behind=8)
    built = []
    build = mock_neighbors.builder.build
    mock_neighbors.builder.build = lambda idx, ctx: built.append(idx) or build(idx, ctx)

    neighbors = mock_neighbors.get_neighbors(0, ctx)

    assert [car["name"] for car in neighbors["ahead"]] == ["ahead_1", "ahead_2", "ahead_3"]
    assert [car["name"] for car in neighbors["behind"]] == ["behind_1", "behind_2", "behind_3"]
    # 16 cars around the player, the car data is built for the 6 shown.
    assert len(built) == 6


def test_car_index_without_a_driver_does_not_take_a_neighbor_row(
    mock_neighbors, mock_ctx
):
    ctx = make_field_ctx(mock_ctx, cars_ahead=4, cars_behind=0)
    # The closest car ahead has left: car index 1 has no driver anymore.
    del ctx.drivers[1]

    neighbors = mock_neighbors.get_neighbors(0, ctx)

    assert [car["name"] for car in neighbors["ahead"]] == ["ahead_2", "ahead_3", "ahead_4"]


# --- lap relation ---


def test_neighbors_take_lap_relation_from_context_lap_deltas(
    mock_neighbors,
    mock_ctx,
):
    ctx = mock_ctx(
        drivers=[
            {"CarIdx": 0, "UserName": "me", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 1, "UserName": "lap_ahead", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 2, "UserName": "same_lap", "CarClassID": 1, "CarClassEstLapTime": 100.0},
            {"CarIdx": 3, "UserName": "lap_behind", "CarClassID": 1, "CarClassEstLapTime": 100.0},
        ],
        lap_dist_pct=[0.5, 0.6, 0.7, 0.4],
        laps_started=[5, 6, 5, 4],
        est_times=[50.0, 60.0, 70.0, 40.0],
        positions=[1, 2, 3, 4],
        class_positions=[1, 2, 3, 4],
        last_lap_times=[80.0] * 4,
        best_lap_times=[80.0] * 4,
        is_pitroad=[False] * 4,
        lap_deltas={1: 1, 2: 0, 3: -1},
    )

    neighbors = mock_neighbors.get_neighbors(0, ctx)
    lap_relations = {
        car["name"]: car["lap_relation"]
        for car in neighbors["ahead"] + neighbors["behind"]
    }

    assert lap_relations == {
        "lap_ahead": "ahead",
        "same_lap": None,
        "lap_behind": "behind",
    }
