import pytest


# --- Positive tests ---


def test_build_returns_car_data(mock_builder, mock_ctx):
    ctx = mock_ctx()

    car = mock_builder.build(0, ctx)

    assert car["car_idx"] == 0
    assert car["car_number"] == "12"
    assert car["lap_dist_pct"] == pytest.approx(0.3)
    assert car["is_in_pitroad"] is False


def test_build_reads_the_telemetry_by_car_index(mock_builder, mock_ctx):
    # Car index 1 has no driver: the driver after it keeps its own CarIdx 2.
    ctx = mock_ctx(
        drivers=[
            {"CarIdx": 0, "CarIsPaceCar": 0, "UserName": "Driver1", "CarNumber": "12"},
            {"CarIdx": 2, "CarIsPaceCar": 0, "UserName": "Driver3", "CarNumber": "99"},
        ],
        lap_dist_pct=[0.3, -1, 0.6],
        is_pitroad=[False, False, True],
    )

    car = mock_builder.build(2, ctx)

    assert car["car_idx"] == 2
    assert car["car_number"] == "99"
    assert car["lap_dist_pct"] == pytest.approx(0.6)
    assert car["is_in_pitroad"] is True

