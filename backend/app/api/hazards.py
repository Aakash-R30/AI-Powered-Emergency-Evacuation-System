import random
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import Floor, GridCell, Hazard, HazardEvent, Notification, User
from app.schemas.schemas import HazardCreate, HazardSimulateRequest, HazardUpdate
from app.services.evacuation_service import calculate_routes_for_building
from app.simulations.hazard_engine import (
    compute_hazard_affected_cells,
    get_configured_hazard_weights,
    propagate_hazards_step,
    sync_floor_hazard_grid,
)
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/hazards", tags=["Hazards & Simulation"])


@router.get("")
def list_hazards(building_id: int = Query(...), db: Session = Depends(get_db)):
    hazards = (
        db.query(Hazard)
        .filter(Hazard.building_id == building_id)
        .order_by(Hazard.id.desc())
        .all()
    )
    return [
        {
            "id": h.id,
            "building_id": h.building_id,
            "floor_id": h.floor_id,
            "hazard_type": h.hazard_type,
            "severity": h.severity,
            "weight": h.weight,
            "intensity": h.intensity,
            "spread_radius": h.spread_radius,
            "propagation_rate": h.propagation_rate,
            "origin_row": h.origin_row,
            "origin_col": h.origin_col,
            "affected_cells": h.affected_cells_json,
            "risk_score": h.risk_score,
            "is_simulated": h.is_simulated,
            "is_active": h.is_active,
            "started_at": h.started_at,
        }
        for h in hazards
    ]


@router.post("")
async def create_hazard(
    payload: HazardCreate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    fl = db.query(Floor).filter(Floor.id == payload.floor_id, Floor.building_id == payload.building_id).first()
    if not fl:
        raise HTTPException(status_code=404, detail="Floor not found for building")

    weights = get_configured_hazard_weights(db)
    w = weights.get(payload.hazard_type, 5.0)
    h = Hazard(
        building_id=payload.building_id,
        floor_id=payload.floor_id,
        hazard_type=payload.hazard_type,
        severity=payload.severity,
        weight=w,
        intensity=payload.intensity,
        spread_radius=payload.spread_radius,
        propagation_rate=payload.propagation_rate,
        origin_row=payload.origin_row,
        origin_col=payload.origin_col,
        affected_cells_json=[],
        risk_score=round(payload.intensity * w * 15.0, 2),
        is_simulated=payload.is_simulated,
        is_active=True,
    )
    db.add(h)
    db.flush()

    cells = db.query(GridCell).filter(GridCell.floor_id == fl.id).all()
    cmap = {(c.row, c.col): c for c in cells}
    affected = compute_hazard_affected_cells(fl, cmap, h, random.Random(h.id))
    h.affected_cells_json = affected
    h.risk_score = round(min(100.0, h.intensity * h.weight * 15.0 + len(affected) * 0.4), 2)

    db.add(
        HazardEvent(
            hazard_id=h.id,
            building_id=payload.building_id,
            event_type="detected",
            tick=0,
            intensity=h.intensity,
            affected_count=len(affected),
            details_json={"origin": [h.origin_row, h.origin_col], "is_simulated": h.is_simulated},
        )
    )
    db.add(
        Notification(
            building_id=payload.building_id,
            severity="critical" if payload.severity in ("high", "critical") else "warning",
            title=f"{'Simulated ' if h.is_simulated else 'Sensor '}{h.hazard_type.replace('_', ' ').title()} Alert",
            message=f"{h.hazard_type.replace('_', ' ').title()} active on {fl.name} at ({h.origin_row}, {h.origin_col}) with severity {h.severity.upper()}.",
            source="hazard-engine",
        )
    )
    db.commit()

    sync_floor_hazard_grid(db, payload.building_id)
    reroute_info = calculate_routes_for_building(db, payload.building_id, algorithm="astar")
    await ws_manager.broadcast_building(
        payload.building_id,
        "hazard_detected",
        {"hazard_id": h.id, "hazard_type": h.hazard_type, "rerouted": reroute_info["routes_calculated"]},
    )
    return {"id": h.id, "affected_count": len(affected), "risk_score": h.risk_score, "rerouted": reroute_info["routes_calculated"]}


@router.put("/{hazard_id}")
async def update_hazard(
    hazard_id: int,
    payload: HazardUpdate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    h = db.query(Hazard).filter(Hazard.id == hazard_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Hazard not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(h, k, v)
    fl = db.query(Floor).filter(Floor.id == h.floor_id).first()
    if fl and h.is_active:
        cmap = {(c.row, c.col): c for c in db.query(GridCell).filter(GridCell.floor_id == fl.id).all()}
        h.affected_cells_json = compute_hazard_affected_cells(fl, cmap, h, random.Random(h.id))
    db.commit()
    sync_floor_hazard_grid(db, h.building_id)
    calculate_routes_for_building(db, h.building_id, algorithm="astar")
    await ws_manager.broadcast_building(h.building_id, "hazard_updated", {"hazard_id": h.id, "is_active": h.is_active})
    return {"id": h.id, "is_active": h.is_active, "intensity": h.intensity}


@router.delete("/{hazard_id}")
async def delete_hazard(
    hazard_id: int,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    h = db.query(Hazard).filter(Hazard.id == hazard_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Hazard not found")
    bid = h.building_id
    db.delete(h)
    db.commit()
    sync_floor_hazard_grid(db, bid)
    calculate_routes_for_building(db, bid, algorithm="astar")
    await ws_manager.broadcast_building(bid, "hazard_cleared", {"hazard_id": hazard_id})
    return {"deleted": True}


@router.post("/simulate")
async def simulate_hazards(
    payload: HazardSimulateRequest,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    res = {}
    for s in range(1, payload.steps + 1):
        res = propagate_hazards_step(db, payload.building_id, tick=s, speed_multiplier=payload.speed_multiplier)
    reroute = calculate_routes_for_building(db, payload.building_id, algorithm="astar")
    await ws_manager.broadcast_building(
        payload.building_id,
        "hazard_simulated",
        {"step": res, "routes_recalculated": reroute["routes_calculated"]},
    )
    return {"simulation": res, "routes_recalculated": reroute["routes_calculated"], "experimental_simulation": True}
