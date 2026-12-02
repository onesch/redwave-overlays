from typing import Any

from backend.components.car_class import CarClassComponent
from backend.components.position import PositionComponent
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
            "pos": self._resolve_position(idx, ctx),
            "name": self._get_first_name(driver),
            "irating": driver.get("IRating"),
            # Keyed like get_irating_drivers(): UserID, else the car index.
            "irating_delta": ctx.irating_deltas.get(driver.get("UserID", idx)),
            "license": driver.get("LicString"),
            "is_radio_transmitting": self._is_radio_transmitting(driver, ctx),
            "class_color": CarClassComponent.class_color(
                driver.get("CarClassColor"), ctx.multiclass
            ),
            "pit_label": ctx.pit_labels.get(idx),
            "last_lap_seconds": last_lap_seconds,
            "best_lap_seconds": ctx.best_lap_times[idx],
            "session_fastest_lap_seconds": ctx.session_fastest_lap,
            "class_fastest_lap_seconds": ctx.class_fastest_laps.get(class_id),
        }

    def _get_first_name(self, driver: dict) -> str:
        names = driver.get("UserName", "").strip().split()
        return names[0] if names else ""

    def get_irating_drivers(
        self,
        ctx: LeaderboardContext,
    ) -> list[dict[str, Any]]:
        """
        Build driver data required for iRating calculation.
        """
        drivers = []

        for car_idx, driver in enumerate(ctx.drivers):
            if CarClassComponent.is_pace_car(driver):
                continue

            position = self._resolve_position(car_idx, ctx)
            started = position is not None and position > 0

            irating = driver.get("IRating")
            if not isinstance(irating, int) or irating <= 0:
                continue

            drivers.append(
                {
                    "id": driver.get("UserID", car_idx),
                    "irating": irating,
                    "position": position,
                    "class_id": driver.get("CarClassID"),
                    "started": started,
                }
            )

        return sorted(
            drivers,
            key=lambda d: (
                d["position"] is None,
                d["position"] or 9999,
            ),
        )

    @staticmethod
    def _resolve_position(idx: int, ctx: LeaderboardContext) -> int | None:
        """
        Return the place of a car shown on the leaderboard.

        In a multiclass session the leaderboard shows the class place,
        otherwise the overall place; `PositionComponent.resolve()` chooses
        between the current and the starting place.

        Examples:
            ```
            Single class, CarIdxPosition[idx] = 0, starting position 2 >>> 2
            Multiclass, CarIdxClassPosition[idx] = 4                   >>> 4
            ```
        Args:
            idx: Car index.
            ctx: Leaderboard context of the current snapshot.

        Returns:
            The place of the car, or None when it has none.
        """
        if ctx.multiclass:
            positions, starting = ctx.class_positions, ctx.starting_class_positions
        else:
            positions, starting = ctx.positions, ctx.starting_positions

        return PositionComponent.resolve(positions[idx], starting.get(idx))

    @staticmethod
    def _is_radio_transmitting(
        driver: dict[str, Any],
        ctx: LeaderboardContext,
    ) -> bool:
        """Return whether the driver is transmitting over the radio."""
        if ctx.radio_transmit_car_idx == -1:
            return False

        return driver.get("CarIdx") == ctx.radio_transmit_car_idx
