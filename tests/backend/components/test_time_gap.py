import pytest

from backend.components.car import CarContext
from backend.components.time_gap import TimeGapComponent
from car_factory import make_car


def make_pair(**overrides) -> tuple[CarContext, CarContext]:
    """The reference and the target car; by default of one class and model."""
    values = {
        "reference_dist_pct": 0.2,
        "target_dist_pct": 0.5,
        "reference_est_time": 16.0,
        "target_est_time": 40.0,
        "reference_est_lap_time": 80.0,
        "target_est_lap_time": 80.0,
        "reference_class": 1,
        "target_class": 1,
    }
    values.update(overrides)

    reference = make_car(
        idx=0,
        lap_dist_pct=values["reference_dist_pct"],
        est_time=values["reference_est_time"],
        est_lap_time=values["reference_est_lap_time"],
        class_id=values["reference_class"],
    )
    target = make_car(
        idx=1,
        lap_dist_pct=values["target_dist_pct"],
        est_time=values["target_est_time"],
        est_lap_time=values["target_est_lap_time"],
        class_id=values["target_class"],
    )
    return reference, target


class FixedTimeLine:
    """A time line that answers every gap with one value."""

    def __init__(self, gap):
        self.gap = gap
        self.calls = []

    def time_between(self, reference_dist_pct, target_dist_pct):
        self.calls.append((reference_dist_pct, target_dist_pct))
        return self.gap


# --- time_gap: time line ---


@pytest.mark.parametrize("target_class", [1, 2])
def test_time_gap_prefers_the_time_line_for_every_car(target_class):
    reference, target = make_pair(target_class=target_class)
    time_line = FixedTimeLine(0.25)

    time_gap = TimeGapComponent.time_gap(reference, target, time_line)

    assert time_gap == 0.25
    assert time_line.calls == [(0.2, 0.5)]


@pytest.mark.parametrize(
    "time_line,target_class,expected",
    [
        # No time line data at the points: same class -> CarIdxEstTime.
        (FixedTimeLine(None), 1, 24.0),
        # No time line data at the points: another class -> distance.
        (FixedTimeLine(None), 2, 24.0),
        # No time line at all.
        (None, 1, 24.0),
    ],
)
def test_time_gap_falls_back_without_time_line_data(
    time_line,
    target_class,
    expected,
):
    # Same class: 40.0 - 16.0 = 24.0; another class: 0.3 lap * 80.0 = 24.0.
    reference, target = make_pair(target_class=target_class)

    time_gap = TimeGapComponent.time_gap(reference, target, time_line)

    assert time_gap == pytest.approx(expected)


# --- time_gap: same class without the time line ---


def test_time_gap_same_class_uses_estimated_time():
    time_gap = TimeGapComponent.time_gap(*make_pair())

    assert time_gap == pytest.approx(24.0)


def test_time_gap_same_class_rescales_another_car_model():
    # GT3 at Le Mans: a car model with a 1% slower reference lap level with
    # the player. Its CarIdxEstTime is 1% larger; rescaled, the gap is 0.
    reference, target = make_pair(
        reference_est_time=115.0,
        target_est_time=116.15,
        reference_est_lap_time=230.0,
        target_est_lap_time=232.3,
    )

    time_gap = TimeGapComponent.time_gap(reference, target)

    assert time_gap == pytest.approx(0.0, abs=1e-9)


@pytest.mark.parametrize(
    "reference_dist_pct,target_dist_pct,expected",
    [
        (0.98, 0.02, 4.0),
        (0.02, 0.98, -4.0),
    ],
)
def test_time_gap_same_class_corrects_start_finish_wraparound(
    reference_dist_pct,
    target_dist_pct,
    expected,
):
    reference, target = make_pair(
        reference_dist_pct=reference_dist_pct,
        target_dist_pct=target_dist_pct,
        reference_est_time=reference_dist_pct * 100,
        target_est_time=target_dist_pct * 100,
        reference_est_lap_time=100.0,
        target_est_lap_time=100.0,
    )

    time_gap = TimeGapComponent.time_gap(reference, target)

    assert time_gap == pytest.approx(expected)


def test_time_gap_same_class_to_a_car_on_the_start_finish_line():
    # iRacing sends CarIdxEstTime 0 for a car exactly on the line.
    reference, target = make_pair(
        reference_dist_pct=0.95,
        target_dist_pct=0.0,
        reference_est_time=76.0,
        target_est_time=0.0,
    )

    time_gap = TimeGapComponent.time_gap(reference, target)

    assert time_gap == pytest.approx(4.0)


# --- time_gap: another class without the time line ---


@pytest.mark.parametrize(
    "target_dist_pct,expected",
    [
        (0.5016, 0.18),
        (0.4969, -0.36),
        (0.5, 0.0),
    ],
)
def test_time_gap_other_class_uses_distance_at_reference_pace(
    target_dist_pct,
    expected,
):
    reference, target = make_pair(
        reference_dist_pct=0.5,
        target_dist_pct=target_dist_pct,
        reference_est_lap_time=115.25,
        target_class=2,
    )

    time_gap = TimeGapComponent.time_gap(reference, target)

    assert time_gap == pytest.approx(expected, abs=0.01)


def test_time_gap_other_class_ignores_estimated_time():
    # A car of another class level with the player: their CarIdxEstTime
    # differ, the distance gap is 0.
    reference, target = make_pair(
        reference_dist_pct=0.06,
        target_dist_pct=0.06,
        reference_est_time=6.9,
        target_est_time=5.0,
        reference_est_lap_time=115.25,
        target_est_lap_time=141.2,
        target_class=2,
    )

    time_gap = TimeGapComponent.time_gap(reference, target)

    assert time_gap == pytest.approx(0.0)


# --- time_gap: off the track ---


@pytest.mark.parametrize("field", ["reference_dist_pct", "target_dist_pct"])
@pytest.mark.parametrize("target_class", [1, 2])
def test_time_gap_to_a_car_off_the_track_returns_none(field, target_class):
    reference, target = make_pair(**{field: -1}, target_class=target_class)

    time_gap = TimeGapComponent.time_gap(reference, target, FixedTimeLine(0.25))

    assert time_gap is None
