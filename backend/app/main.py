import time
from collections import defaultdict
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import (
    ai_routes,
    analytics,
    auth,
    buildings,
    evacuation,
    hazards,
    people,
    sensors,
    settings_routes,
)
from app.ai.risk_predictor import risk_predictor
from app.core.config import settings
from app.core.logging import logger
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.models.domain import Building, EvacuationRoute
from app.services.evacuation_service import calculate_routes_for_building
from app.websocket.manager import ws_manager

# Simple in-memory sliding-window rate limiter per client IP
_rate_buckets: dict[str, list[float]] = defaultdict(list)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing AI-Powered Emergency Evacuation System database and ML artifacts...")
    init_db()
    risk_predictor.ensure_models_ready()

    # Precompute initial routes for seeded demo buildings if none exist yet
    db = SessionLocal()
    try:
        for b in db.query(Building).all():
            has_routes = (
                db.query(EvacuationRoute)
                .filter(EvacuationRoute.is_active == True)
                .count()
            )
            if has_routes == 0:
                calculate_routes_for_building(db, b.id, algorithm="astar")
    finally:
        db.close()

    logger.info("AI-Powered Emergency Evacuation System backend ready.")
    yield
    logger.info("Shutting down AI-Powered Emergency Evacuation System backend.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description=(
        "AI-Powered Smart Emergency Evacuation & Disaster Response Platform with "
        "multi-floor BFS/Dijkstra/A* safety pathfinding, dynamic hazard simulation, "
        "priority-based scheduling, ML risk prediction, IoT sensor ingestion, and WebSocket telemetry."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_and_log_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    window = [t for t in _rate_buckets[client_ip] if now - t < 60.0]
    _rate_buckets[client_ip] = window
    if len(window) >= settings.RATE_LIMIT_REQUESTS_PER_MINUTE:
        return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Try again shortly."})
    _rate_buckets[client_ip].append(now)

    start = time.perf_counter()
    try:
        response = await call_next(request)
        return response
    except Exception as exc:
        logger.exception(f"Unhandled server error on {request.url.path}: {exc}")
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})
    finally:
        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
        if request.url.path.startswith("/api/"):
            logger.debug(f"{request.method} {request.url.path} ({elapsed_ms} ms)")


app.include_router(auth.router)
app.include_router(buildings.router)
app.include_router(people.router)
app.include_router(hazards.router)
app.include_router(evacuation.router)
app.include_router(sensors.router)
app.include_router(analytics.router)
app.include_router(ai_routes.router)
app.include_router(settings_routes.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "healthy", "service": "ai-powered-emergency-evacuation-system", "version": "1.0.0"}


@app.websocket("/ws/{building_id}")
async def building_websocket(websocket: WebSocket, building_id: int):
    await ws_manager.connect(websocket, building_id)
    try:
        await websocket.send_json({"event": "connected", "building_id": building_id})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event": "pong", "building_id": building_id})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, building_id)


@app.websocket("/ws")
async def global_websocket(websocket: WebSocket):
    await ws_manager.connect(websocket, None)
    try:
        await websocket.send_json({"event": "connected", "building_id": None})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"event": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, None)
