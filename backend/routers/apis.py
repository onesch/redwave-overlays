from fastapi import APIRouter, WebSocket

from backend.routers.snapshot_stream import stream_snapshots
from backend.services.irsdk.service import IRSDKService
from backend.services.radar.service import RadarService
from backend.services.leaderboard.service import LeaderboardService
from backend.services.track_map.service import TrackMapService
from backend.services.telemetry.service import TelemetryService

# Time between two snapshots of an overlay, in seconds.
SNAPSHOT_INTERVAL_S = 0.1
# The pedal trace of the telemetry needs more points.
TELEMETRY_INTERVAL_S = 0.05

router = APIRouter(prefix="/ws")

irsdk_service = IRSDKService()
radar_service = RadarService(irsdk_service)
leaderboard_service = LeaderboardService(irsdk_service)
track_map_service = TrackMapService(irsdk_service)
telemetry_service = TelemetryService(irsdk_service)


@router.websocket("/radar")
async def stream_radar(websocket: WebSocket):
    await stream_snapshots(websocket, radar_service, SNAPSHOT_INTERVAL_S)


@router.websocket("/leaderboard")
async def stream_leaderboard(websocket: WebSocket):
    await stream_snapshots(websocket, leaderboard_service, SNAPSHOT_INTERVAL_S)


@router.websocket("/track-map")
async def stream_track_map(websocket: WebSocket):
    await stream_snapshots(websocket, track_map_service, SNAPSHOT_INTERVAL_S)


@router.websocket("/telemetry")
async def stream_telemetry(websocket: WebSocket):
    await stream_snapshots(websocket, telemetry_service, TELEMETRY_INTERVAL_S)
