import asyncio
import logging
from typing import Any
from fastapi import WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool

from backend.services.base import BaseService

logger = logging.getLogger(__name__)


async def stream_snapshots(
    websocket: WebSocket,
    service: BaseService,
    interval_s: float,
) -> None:
    """
    Send the snapshots of a service to one overlay until it disconnects.

    Args:
        websocket: Connection opened by the overlay, not accepted yet.
        service: Service of the overlay.
        interval_s: Time between two snapshots in seconds.

    Returns:
        None. Ends when the overlay closes the connection.
    """
    clock = asyncio.get_running_loop().time
    await websocket.accept()

    next_at = clock()
    try:
        while True:
            # The services block, a thread keeps the other overlays running.
            snapshot = await run_in_threadpool(_read_snapshot, service)
            await websocket.send_json(snapshot)

            next_at = max(next_at + interval_s, clock())
            await asyncio.sleep(next_at - clock())
    except WebSocketDisconnect:
        # The overlay window was closed or reloaded.
        pass


def _read_snapshot(service: BaseService) -> dict[str, Any]:
    """
    Return the snapshot of a service, or its error when it cannot be built.

    Args:
        service: Service of the overlay.

    Returns:
        The snapshot of the service, or a dict with the error only.
    """
    try:
        return service.get_snapshot()
    except Exception as e:
        logger.exception("%s failed to build a snapshot", type(service).__name__)
        return {"error": f"{type(e).__name__}: {e}"}
