import pytest


# --- CarDataBuilder tests ---


def test_builder_returns_none_for_pace_car(mock_ctx, mock_builder):
    ctx = mock_ctx(
        drivers=[
            {"UserName": "PACE CAR", "CarClassID": 11, "CarClassEstLapTime": 90.0}
        ]
    )

    result = mock_builder.build(0, ctx)
    assert result is None


def test_build_takes_the_place_from_context(mock_builder, mock_ctx):
    ctx = mock_ctx(places=[7, None, 1])

    assert mock_builder.build(0, ctx)["pos"] == 7
    assert mock_builder.build(1, ctx)["pos"] is None


def test_starting_position_falls_back_to_race(mock_builder, mock_ctx):
    ctx = mock_ctx(positions=[0])
    result = mock_builder.build(0, ctx)
    # fallback value from mock_ctx.starting_positions
    assert result["pos"] == 2


def test_builder_converts_negative_position_to_none(mock_builder, mock_ctx):
    NEGATIVE_TO_NONE = -1
    ctx = mock_ctx(positions=[NEGATIVE_TO_NONE])
    result = mock_builder.build(0, ctx)
    assert result["pos"] is None


def test_builder_returns_valid_data(mock_builder, mock_ctx):
    ctx = mock_ctx()
    result = mock_builder.build(0, ctx)

    assert result["pos"] == 1
    assert result["car_idx"] == 0
    assert result["car_number"] == "12"
    assert result["name"] == "Driver1"
    assert result["irating"] == 2000
    assert result["license"] == "A 4.99"
    # A single-class session: no class color is shown.
    assert result["class_color"] is None
    assert result["lap_dist_pct"] == pytest.approx(0.6)


def test_builder_sends_the_irating_delta_of_the_car(mock_builder, mock_ctx):
    # Keyed by car index: car 2 has no delta.
    ctx = mock_ctx(irating_deltas={0: 60, 1: 2})

    assert mock_builder.build(0, ctx)["irating_delta"] == 60
    assert mock_builder.build(2, ctx)["irating_delta"] is None


def test_builder_sends_the_class_color_in_multiclass_sessions(mock_builder, mock_ctx):
    ctx = mock_ctx(multiclass=True)

    assert mock_builder.build(0, ctx)["class_color"] == "#ff0000"


def test_builder_uses_cached_fastest_laps(mock_builder, mock_ctx):
    ctx = mock_ctx(session_fastest_lap=10.5, class_fastest_laps={1: 10.5})

    result = mock_builder.build(0, ctx)

    assert result["session_fastest_lap_seconds"] == pytest.approx(10.5)
    assert result["class_fastest_lap_seconds"] == pytest.approx(10.5)


def test_build_takes_pit_label_from_context(mock_builder, mock_ctx):
    ctx = mock_ctx(pit_labels={0: "OUT L6"})

    assert mock_builder.build(0, ctx)["pit_label"] == "OUT L6"
    assert mock_builder.build(1, ctx)["pit_label"] is None


def test_build_matches_radio_by_driver_car_idx(mock_builder, mock_ctx):
    ctx = mock_ctx(radio_transmit_car_idx=42)
    ctx.drivers[1]["CarIdx"] = 42

    result = mock_builder.build(1, ctx)

    assert result["is_radio_transmitting"] is True
