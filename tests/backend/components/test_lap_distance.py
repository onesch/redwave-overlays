import pytest

from backend.components.lap_distance import LapDistanceComponent


# --- is_valid_lap_dist ---


@pytest.mark.parametrize(
    "value,expected",
    [
        (0, True),
        (0.5, True),
        (-1, False),
    ],
)
def test_is_valid_lap_dist(value, expected):
    is_valid = LapDistanceComponent.is_valid_lap_dist(value)

    assert is_valid is expected


# --- distance_gap ---


@pytest.mark.parametrize(
    "reference_dist_pct,target_dist_pct,expected",
    [
        (0.2, 0.5, 0.3),
        (0.45, 0.47, 0.02),
        (0.47, 0.45, -0.02),
        # Close cars across the start/finish line.
        (0.98, 0.02, 0.04),
        (0.02, 0.98, -0.04),
        # More than half a lap up the road is closer from behind.
        (0.1, 0.7, -0.4),
        (0.7, 0.1, 0.4),
        # The same position.
        (0.5, 0.5, 0.0),
    ],
)
def test_distance_gap_returns_shortest_signed_gap(
    reference_dist_pct,
    target_dist_pct,
    expected,
):
    distance_gap = LapDistanceComponent.distance_gap(
        reference_dist_pct, target_dist_pct
    )

    assert distance_gap == pytest.approx(expected)


def test_distance_gap_is_none_with_the_target_off_the_track():
    distance_gap = LapDistanceComponent.distance_gap(0.5, -1)

    assert distance_gap is None


def test_distance_gap_is_none_with_the_reference_off_the_track():
    distance_gap = LapDistanceComponent.distance_gap(-1, 0.5)

    assert distance_gap is None


# --- closest_gap ---


@pytest.mark.parametrize(
    "reference_dist_pct,target_dist_pcts,expected",
    [
        (0.50, [0.51, 0.60], 0.01),
        (0.50, [0.40, 0.55], 0.05),
        (0.50, [0.40, 0.45], -0.05),
        (0.99, [0.01, 0.90], 0.02),     # ahead across the S/F line
    ],
)
def test_closest_gap(reference_dist_pct, target_dist_pcts, expected):
    closest_gap = LapDistanceComponent.closest_gap(reference_dist_pct, target_dist_pcts)

    assert closest_gap == pytest.approx(expected)


def test_closest_gap_skips_targets_off_the_track():
    closest_gap = LapDistanceComponent.closest_gap(0.0, [-1, 0.1])

    # Near the S/F line a car in the garage (-1) would look level with the
    # reference: -1 - 0.0 wraps to a zero gap.
    assert closest_gap == pytest.approx(0.1)


@pytest.mark.parametrize(
    "reference_dist_pct,target_dist_pcts",
    [
        (-1, [0.5, 0.6]),   # reference off the track
        (0.5, [-1]),        # every target off the track
        (0.5, []),          # no targets
    ],
)
def test_closest_gap_is_none_without_a_target_on_the_track(
    reference_dist_pct,
    target_dist_pcts,
):
    closest_gap = LapDistanceComponent.closest_gap(reference_dist_pct, target_dist_pcts)

    assert closest_gap is None


# --- wrap_to_nearest_lap ---


@pytest.mark.parametrize(
    "value,lap,expected",
    [
        # Lap distance.
        (0.3, 1.0, 0.3),
        (-0.96, 1.0, 0.04),
        (0.96, 1.0, -0.04),
        (0.6, 1.0, -0.4),
        # Seconds.
        (-96.0, 100.0, 4.0),
        (96.0, 100.0, -4.0),
        (30.0, 100.0, 30.0),
        # Whole laps are removed.
        (2.25, 1.0, 0.25),
    ],
)
def test_wrap_to_nearest_lap(value, lap, expected):
    difference = LapDistanceComponent.wrap_to_nearest_lap(value, lap)

    assert difference == pytest.approx(expected)


# --- track_length_m ---


@pytest.mark.parametrize(
    "track_length,expected",
    [
        ("3.9927 km", 3992.7),
        ("4.02 km", 4020.0),
        ("5 km", 5000.0),
    ],
)
def test_track_length_m(track_length, expected):
    length = LapDistanceComponent.track_length_m(track_length)

    assert length == pytest.approx(expected)
