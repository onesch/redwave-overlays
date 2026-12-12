import pytest


# --- Positive tests ---


def test_track_map_builder_adds_class_data(mock_builder, mock_ctx):
    ctx = mock_ctx()
    car = mock_builder.build(0, ctx)

    assert car["car_idx"] == 0
    assert car["car_number"] == "12"
    assert car["lap_dist_pct"] == pytest.approx(0.3)
    assert car["is_in_pitroad"] is False
    assert car["class_id"] == 1
    # A single-class session: no class color is shown.
    assert car["class_color"] is None


def test_track_map_builder_sends_the_class_color_in_multiclass_sessions(
    mock_builder, mock_ctx
):
    car = mock_builder.build(0, mock_ctx(multiclass=True))

    assert car["class_color"] == "#ff0000"


@pytest.mark.parametrize(
    "delta,expected",
    [
        (1, "ahead"),
        (-2, "behind"),
        (0, None),
        (None, None),
    ],
)
def test_track_map_builder_adds_lap_relation_from_context(
    mock_builder,
    mock_ctx,
    delta,
    expected,
):
    deltas = {} if delta is None else {1: delta}
    ctx = mock_ctx(lap_deltas=deltas)

    car = mock_builder.build(1, ctx)

    assert car["lap_relation"] == expected
