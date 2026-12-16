from typing import Any

from backend.components.car_class import CarClassComponent
from backend.components.driver import DriverComponent
from backend.services.base import BaseCarBuilder
from backend.services.leaderboard.context import LeaderboardContext


class CarDataBuilder(BaseCarBuilder):
    """Responsible for constructing leaderboard car data entries."""

    def build(
        self, idx: int, ctx: LeaderboardContext
    ) -> dict[str, Any]:
        """
        Return the data of one car for a leaderboard row.

        Extends the base car data (see BaseCarBuilder.build) with the driver,
        the place and the lap times. Everything calculated for the whole
        field (places, fastest laps, iRating changes, pit labels) is taken
        from the context.

        Examples:
            ```
            build(3, ctx) >>> {
                "car_idx": 3, "car_number": "12",
                "lap_dist_pct": 0.6, "is_in_pitroad": False,
                "pos": 1, "name": "Name",
                "irating": 2000, "irating_delta": 60, "license": "A 4.99",
                "is_radio_transmitting": False,
                "class_color": "#ff0000",        # None in a single-class session
                "pit_label": "OUT L6",           # None without a pit stop
                "last_lap_seconds": 80.5, "best_lap_seconds": 79.5,
                "session_fastest_lap_seconds": 78.9,
                "class_fastest_lap_seconds": 79.5,
            }
            ```
        Args:
            idx: Car index of the car (CarIdx).
            ctx: Leaderboard context of the current snapshot.

        Returns:
            The car data sent to the frontend. The place, the iRating change,
                the class color, the pit label and the fastest laps are None
                when the car or the session has none.
        """
        base_car = super().build(idx, ctx)

        driver: dict[str, Any] = ctx.drivers[idx]
        class_id: int = driver["CarClassID"]
        last_lap_seconds: float = ctx.last_lap_times[idx]

        return {
            **base_car,
            "pos": ctx.places[idx],
            "name": DriverComponent.first_name(driver["UserName"]),
            "irating": driver["IRating"],
            "irating_delta": ctx.irating_deltas.get(idx),
            "license": driver["LicString"],
            "is_radio_transmitting": DriverComponent.is_radio_transmitting(
                idx, ctx.radio_transmit_car_idx
            ),
            "class_color": CarClassComponent.class_color(
                driver["CarClassColor"], ctx.multiclass
            ),
            "pit_label": ctx.pit_labels.get(idx),
            "last_lap_seconds": last_lap_seconds,
            "best_lap_seconds": ctx.best_lap_times[idx],
            "session_fastest_lap_seconds": ctx.session_fastest_lap,
            "class_fastest_lap_seconds": ctx.class_fastest_laps[class_id],
        }
