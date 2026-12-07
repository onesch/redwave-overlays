from typing import Any

from backend.components.car_class import CarClassComponent
from backend.components.driver import DriverComponent
from backend.services.base import BaseCarBuilder
from backend.services.leaderboard.context import LeaderboardContext


class CarDataBuilder(BaseCarBuilder):
    """Responsible for constructing leaderboard car data entries."""

    def build(
        self, idx: int, ctx: LeaderboardContext
    ) -> dict[str, Any] | None:
        """Generates driver data for the leaderboard."""
        base_car = super().build(idx, ctx)
        if not base_car:
            return None

        driver: dict[str, Any] = ctx.drivers[idx]
        class_id: int = driver.get("CarClassID")
        last_lap_seconds: float = ctx.last_lap_times[idx]

        return {
            **base_car,
            "pos": ctx.places[idx],
            "name": DriverComponent.first_name(driver.get("UserName")),
            "irating": driver.get("IRating"),
            "irating_delta": ctx.irating_deltas.get(idx),
            "license": driver.get("LicString"),
            "is_radio_transmitting": DriverComponent.is_radio_transmitting(
                driver.get("CarIdx"), ctx.radio_transmit_car_idx
            ),
            "class_color": CarClassComponent.class_color(
                driver.get("CarClassColor"), ctx.multiclass
            ),
            "pit_label": ctx.pit_labels.get(idx),
            "last_lap_seconds": last_lap_seconds,
            "best_lap_seconds": ctx.best_lap_times[idx],
            "session_fastest_lap_seconds": ctx.session_fastest_lap,
            "class_fastest_lap_seconds": ctx.class_fastest_laps.get(class_id),
        }
