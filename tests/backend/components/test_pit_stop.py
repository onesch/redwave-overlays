import pytest

from backend.components.pit_stop import PIT_EXIT_HOLD_SEC, PitStopComponent


def make_pit_stops(laps_started, on_pit_road) -> PitStopComponent:
    """Pit stops of the cars after one snapshot at 1000.0 s."""
    pit_stops = PitStopComponent()
    pit_stops.update(laps_started, on_pit_road, now=1000.0)
    return pit_stops


def test_car_never_in_the_pits_has_no_label():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[False])

    labels = pit_stops.labels(now=1000.0)

    assert labels == {}


def test_car_on_the_pit_road_shows_the_lap_it_is_on():
    pit_stops = make_pit_stops(laps_started=[5, 3], on_pit_road=[True, False])

    labels = pit_stops.labels(now=1000.0)

    assert labels == {0: "IN L5"}


def test_car_out_of_the_pits_keeps_the_lap_of_the_stop():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[True])
    # Back on the track on lap 6.
    pit_stops.update(laps_started=[6], on_pit_road=[False], now=1010.0)

    labels = pit_stops.labels(now=1010.0)

    assert labels == {0: "OUT L5"}


def test_out_label_is_shown_for_the_hold_time():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[True])
    pit_stops.update(laps_started=[5], on_pit_road=[False], now=1010.0)

    labels = pit_stops.labels(now=1010.0 + PIT_EXIT_HOLD_SEC)

    assert labels == {0: "OUT L5"}


def test_out_label_ends_after_the_hold_time():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[True])
    pit_stops.update(laps_started=[5], on_pit_road=[False], now=1010.0)

    labels = pit_stops.labels(now=1010.1 + PIT_EXIT_HOLD_SEC)

    assert labels == {0: "L5"}


def test_out_label_counts_from_the_first_moment_on_the_track():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[True])
    pit_stops.update(laps_started=[5], on_pit_road=[False], now=1010.0)
    pit_stops.update(laps_started=[5], on_pit_road=[False], now=1013.0)

    labels = pit_stops.labels(now=1010.1 + PIT_EXIT_HOLD_SEC)

    assert labels == {0: "L5"}


def test_new_pit_stop_replaces_the_previous_one():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[True])
    pit_stops.update(laps_started=[6], on_pit_road=[False], now=1010.0)
    pit_stops.update(laps_started=[12], on_pit_road=[True], now=1500.0)

    labels = pit_stops.labels(now=1500.0)

    assert labels == {0: "IN L12"}


def test_out_label_is_shown_again_after_a_new_pit_stop():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[True])
    pit_stops.update(laps_started=[6], on_pit_road=[False], now=1010.0)
    pit_stops.update(laps_started=[12], on_pit_road=[True], now=1500.0)
    pit_stops.update(laps_started=[12], on_pit_road=[False], now=1520.0)

    labels = pit_stops.labels(now=1520.0)

    assert labels == {0: "OUT L12"}


def test_pit_stop_on_the_first_lap_shows_the_lap():
    pit_stops = make_pit_stops(laps_started=[1], on_pit_road=[True])

    labels = pit_stops.labels(now=1000.0)

    assert labels == {0: "IN L1"}


def test_pit_stop_on_the_first_lap_keeps_the_lap_after_the_out_label():
    pit_stops = make_pit_stops(laps_started=[1], on_pit_road=[True])
    pit_stops.update(laps_started=[1], on_pit_road=[False], now=1010.0)

    labels = pit_stops.labels(now=1010.1 + PIT_EXIT_HOLD_SEC)

    assert labels == {0: "L1"}


@pytest.mark.parametrize(
    "on_pit_road,now,expected",
    [
        # Lap 0 has no lap to show.
        (True, 1000.0, {0: "IN PIT"}),
        (False, 1000.0, {0: "OUT PIT"}),
        (False, 1000.0 + PIT_EXIT_HOLD_SEC + 1, {}),
    ],
)
def test_pit_stop_before_the_start_shows_pit(on_pit_road, now, expected):
    pit_stops = make_pit_stops(laps_started=[0], on_pit_road=[True])
    pit_stops.update(laps_started=[0], on_pit_road=[on_pit_road], now=1000.0)

    labels = pit_stops.labels(now=now)

    assert labels == expected


def test_cars_missing_from_either_array_are_skipped():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[True, True])

    labels = pit_stops.labels(now=1000.0)

    assert labels == {0: "IN L5"}


def test_clear_forgets_all_pit_stops():
    pit_stops = make_pit_stops(laps_started=[5, 7], on_pit_road=[True, True])
    pit_stops.clear()

    labels = pit_stops.labels(now=1000.0)

    assert labels == {}


def test_car_out_of_the_pits_after_the_clear_has_no_label():
    pit_stops = make_pit_stops(laps_started=[5], on_pit_road=[True])
    pit_stops.clear()
    pit_stops.update(laps_started=[5], on_pit_road=[False], now=1001.0)

    labels = pit_stops.labels(now=1001.0)

    assert labels == {}
