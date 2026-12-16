from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import EvacuationSession, HazardEvent, Notification, Person, SimulationHistory, User
from app.schemas.schemas import (
    EvacuationCalculateRequest,
    EvacuationCompleteRequest,
    EvacuationStartRequest,
    EvacuationStepRequest,
)
from app.services.evacuation_service import (
    calculate_routes_for_building,
    reset_evacuation_simulation,
    step_evacuation_simulation,
)
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/evacuation", tags=["Evacuation Engine"])


@router.post("/start")
async def start_evacuation(
    payload: EvacuationStartRequest,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    people = db.query(Person).filter(Person.building_id == payload.building_id).all()
    evac_cnt = sum(1 for p in people if p.evacuation_status == "evacuated")

    session = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == payload.building_id, EvacuationSession.status.in_(["active", "paused"]))
        .order_by(EvacuationSession.id.desc())
        .first()
    )
    if not session:
        session = EvacuationSession(
            building_id=payload.building_id,
            started_by=current_user.id,
            algorithm=payload.algorithm,
            status="active",
            total_people=len(people),
            evacuated_count=evac_cnt,
            remaining_count=len(people) - evac_cnt,
        )
        db.add(session)
        db.flush()
    else:
        session.algorithm = payload.algorithm
        session.status = "active"

    db.add(
        Notification(
            building_id=payload.building_id,
            severity="warning",
            title="Evacuation Protocol Activated",
            message=f"Evacuation started using {payload.algorithm.upper()} safety-weighted routing for {len(people)} occupants.",
            source="evacuation-engine",
        )
    )
    db.commit()

    res = calculate_routes_for_building(db, payload.building_id, algorithm=payload.algorithm, session_id=session.id)
    await ws_manager.broadcast_building(
        payload.building_id,
        "evacuation_started",
        {"session_id": session.id, "algorithm": payload.algorithm, "routes_calculated": res["routes_calculated"]},
    )
    return {"session_id": session.id, "status": session.status, **res}


@router.post("/calculate-routes")
async def calculate_routes(
    payload: EvacuationCalculateRequest,
    db: Session = Depends(get_db),
):
    res = calculate_routes_for_building(db, payload.building_id, algorithm=payload.algorithm)
    await ws_manager.broadcast_building(
        payload.building_id,
        "routes_calculated",
        {"algorithm": payload.algorithm, "routes_calculated": res["routes_calculated"]},
    )
    return res


@router.post("/reroute")
async def reroute_evacuation(
    payload: EvacuationCalculateRequest,
    current_user: User = Depends(require_roles("admin", "coordinator", "responder")),
    db: Session = Depends(get_db),
):
    res = calculate_routes_for_building(db, payload.building_id, algorithm=payload.algorithm)
    await ws_manager.broadcast_building(
        payload.building_id,
        "routes_rerouted",
        {"algorithm": payload.algorithm, "routes_calculated": res["routes_calculated"]},
    )
    return res


@router.post("/step")
async def step_evacuation(
    payload: EvacuationStepRequest,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    res = step_evacuation_simulation(
        db,
        building_id=payload.building_id,
        steps=payload.steps,
        speed_multiplier=payload.speed_multiplier,
        advance_hazards=payload.advance_hazards,
    )
    await ws_manager.broadcast_building(payload.building_id, "simulation_step", res)
    return res


@router.post("/pause")
async def pause_evacuation(
    building_id: int = Query(...),
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    session = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == building_id, EvacuationSession.status == "active")
        .order_by(EvacuationSession.id.desc())
        .first()
    )
    if session:
        session.status = "paused"
        db.commit()
    await ws_manager.broadcast_building(building_id, "evacuation_paused", {"building_id": building_id})
    return {"status": "paused", "building_id": building_id}


@router.post("/reset")
async def reset_evacuation(
    building_id: int = Query(...),
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    res = reset_evacuation_simulation(db, building_id)
    await ws_manager.broadcast_building(building_id, "evacuation_reset", res)
    return res


@router.get("/status")
def get_evacuation_status(building_id: int = Query(...), db: Session = Depends(get_db)):
    people = db.query(Person).filter(Person.building_id == building_id).all()
    evacuated = sum(1 for p in people if p.evacuation_status == "evacuated")
    trapped = sum(1 for p in people if p.evacuation_status == "trapped")
    session = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == building_id)
        .order_by(EvacuationSession.id.desc())
        .first()
    )
    return {
        "building_id": building_id,
        "session_id": session.id if session else None,
        "status": session.status if session else "idle",
        "algorithm": session.algorithm if session else "astar",
        "tick": session.tick_count if session else 0,
        "total_people": len(people),
        "evacuated_count": evacuated,
        "remaining_count": len(people) - evacuated,
        "trapped_count": trapped,
        "performance_score": session.performance_score if session else 100.0,
    }


@router.post("/complete")
async def complete_evacuation(
    payload: EvacuationCompleteRequest,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    people = db.query(Person).filter(Person.building_id == payload.building_id).all()
    now = datetime.now(timezone.utc)
    for p in people:
        if p.evacuation_status != "evacuated":
            p.evacuation_status = "evacuated"
            p.checked_in_at = now
    session = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == payload.building_id)
        .order_by(EvacuationSession.id.desc())
        .first()
    )
    if session:
        session.status = "completed"
        session.evacuated_count = len(people)
        session.remaining_count = 0
        session.completed_at = now
    db.commit()
    await ws_manager.broadcast_building(payload.building_id, "evacuation_completed", {"total_evacuated": len(people)})
    return {"completed": True, "total_evacuated": len(people)}


@router.get("/replay/{building_id}")
def get_simulation_replay(building_id: int, db: Session = Depends(get_db)):
    snapshots = (
        db.query(SimulationHistory)
        .filter(SimulationHistory.building_id == building_id)
        .order_by(SimulationHistory.id.desc())
        .limit(40)
        .all()
    )
    events = (
        db.query(HazardEvent)
        .filter(HazardEvent.building_id == building_id)
        .order_by(HazardEvent.id.desc())
        .limit(40)
        .all()
    )
    return {
        "building_id": building_id,
        "snapshots": [
            {
                "id": s.id,
                "tick": s.tick,
                "sim_speed": s.sim_speed,
                "snapshot": s.snapshot_json,
                "created_at": s.created_at,
            }
            for s in reversed(snapshots)
        ],
        "timeline": [
            {
                "id": e.id,
                "hazard_id": e.hazard_id,
                "event_type": e.event_type,
                "tick": e.tick,
                "intensity": e.intensity,
                "affected_count": e.affected_count,
                "details": e.details_json,
                "created_at": e.created_at,
            }
            for e in events
        ],
    }
