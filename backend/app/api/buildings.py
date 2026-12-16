import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.database.session import get_db
from app.models.domain import (
    AssemblyPoint,
    Building,
    EvacuationRoute,
    Exit,
    Floor,
    GridCell,
    Hazard,
    Obstacle,
    Person,
    Sensor,
    User,
)
from app.schemas.schemas import (
    AssemblyPointCreate,
    BuildingCreate,
    BuildingUpdate,
    ExitCreate,
    ExitUpdate,
    FloorCreate,
    FloorGridUpdate,
)
from app.services.evacuation_service import calculate_routes_for_building
from app.utils.audit import record_audit
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/buildings", tags=["Buildings"])


def _init_floor_cells(db: Session, floor: Floor):
    cells = []
    for r in range(floor.rows):
        for c in range(floor.cols):
            is_border = r == 0 or r == floor.rows - 1 or c == 0 or c == floor.cols - 1
            cells.append(
                GridCell(
                    floor_id=floor.id,
                    row=r,
                    col=c,
                    cell_type="wall" if is_border else "walkable",
                    is_blocked=is_border,
                )
            )
    db.bulk_save_objects(cells)


@router.get("")
def list_buildings(db: Session = Depends(get_db)):
    buildings = db.query(Building).order_by(Building.id.asc()).all()
    result = []
    for b in buildings:
        people_count = db.query(Person).filter(Person.building_id == b.id).count()
        evacuated_count = (
            db.query(Person)
            .filter(Person.building_id == b.id, Person.evacuation_status == "evacuated")
            .count()
        )
        hazards_count = (
            db.query(Hazard).filter(Hazard.building_id == b.id, Hazard.is_active == True).count()
        )
        exits_count = db.query(Exit).filter(Exit.building_id == b.id, Exit.is_blocked == False).count()
        result.append(
            {
                "id": b.id,
                "name": b.name,
                "code": b.code,
                "building_type": b.building_type,
                "address": b.address,
                "description": b.description,
                "grid_rows": b.grid_rows,
                "grid_cols": b.grid_cols,
                "num_floors": b.num_floors,
                "people_count": people_count,
                "evacuated_count": evacuated_count,
                "active_hazards": hazards_count,
                "open_exits": exits_count,
                "created_at": b.created_at,
            }
        )
    return result


@router.post("", status_code=status.HTTP_201_CREATED)
def create_building(
    payload: BuildingCreate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    code = payload.code or f"BLD-{uuid.uuid4().hex[:6].upper()}"
    b = Building(
        name=payload.name.strip(),
        code=code,
        building_type=payload.building_type,
        address=payload.address,
        description=payload.description,
        grid_rows=payload.grid_rows,
        grid_cols=payload.grid_cols,
        num_floors=payload.num_floors,
        created_by=current_user.id,
    )
    db.add(b)
    db.flush()

    ap = AssemblyPoint(
        building_id=b.id,
        name=f"{b.name} Primary Assembly Zone",
        capacity=150,
        zone_label="Exterior Safe Perimeter",
    )
    db.add(ap)
    db.flush()

    created_floors = []
    for fnum in range(1, payload.num_floors + 1):
        fl = Floor(
            building_id=b.id,
            floor_number=fnum,
            name=f"Floor {fnum}",
            rows=payload.grid_rows,
            cols=payload.grid_cols,
        )
        db.add(fl)
        db.flush()
        _init_floor_cells(db, fl)
        created_floors.append(fl)

    # Create a default accessible exit on Floor 1
    f1 = created_floors[0]
    exit_col = max(1, payload.grid_cols // 2)
    f1_exit_cell = (
        db.query(GridCell)
        .filter(GridCell.floor_id == f1.id, GridCell.row == 0, GridCell.col == exit_col)
        .first()
    )
    if f1_exit_cell:
        f1_exit_cell.cell_type = "exit"
        f1_exit_cell.is_blocked = False
    db.add(
        Exit(
            building_id=b.id,
            floor_id=f1.id,
            assembly_point_id=ap.id,
            name="Main North Exit",
            row=0,
            col=exit_col,
            capacity=30,
            is_accessible=True,
            status="open",
        )
    )

    # Link floors with a default stairwell if multi-floor
    if len(created_floors) > 1:
        sr, sc = min(2, payload.grid_rows - 2), max(1, payload.grid_cols - 3)
        for idx, fl in enumerate(created_floors):
            target = created_floors[idx + 1].floor_number if idx + 1 < len(created_floors) else created_floors[idx - 1].floor_number
            scell = db.query(GridCell).filter(GridCell.floor_id == fl.id, GridCell.row == sr, GridCell.col == sc).first()
            if scell:
                scell.cell_type = "stairs"
                scell.is_blocked = False
                scell.connector_target_floor = target

    db.commit()
    record_audit(db, current_user.id, "BUILDING_CREATE", "building", str(b.id), {"name": b.name})
    return {"id": b.id, "name": b.name, "code": b.code, "num_floors": b.num_floors}


@router.get("/{building_id}")
def get_building_detail(building_id: int, db: Session = Depends(get_db)):
    b = db.query(Building).filter(Building.id == building_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Building not found")

    floors_data = []
    for fl in b.floors:
        cells = (
            db.query(GridCell)
            .filter(GridCell.floor_id == fl.id)
            .order_by(GridCell.row.asc(), GridCell.col.asc())
            .all()
        )
        floors_data.append(
            {
                "id": fl.id,
                "floor_number": fl.floor_number,
                "name": fl.name,
                "rows": fl.rows,
                "cols": fl.cols,
                "cells": [
                    {
                        "row": c.row,
                        "col": c.col,
                        "cell_type": c.cell_type,
                        "risk_score": c.risk_score,
                        "crowd_count": c.crowd_count,
                        "is_blocked": c.is_blocked,
                        "connector_target_floor": c.connector_target_floor,
                    }
                    for c in cells
                ],
            }
        )

    exits = db.query(Exit).filter(Exit.building_id == b.id).all()
    aps = db.query(AssemblyPoint).filter(AssemblyPoint.building_id == b.id).all()
    people = (
        db.query(Person)
        .filter(Person.building_id == b.id)
        .order_by(Person.priority_tier.asc(), Person.priority_score.desc())
        .all()
    )
    hazards = db.query(Hazard).filter(Hazard.building_id == b.id, Hazard.is_active == True).all()
    sensors = db.query(Sensor).filter(Sensor.building_id == b.id).all()

    routes_by_person = {}
    active_routes = (
        db.query(EvacuationRoute)
        .join(Person, EvacuationRoute.person_id == Person.id)
        .filter(Person.building_id == b.id, EvacuationRoute.is_active == True)
        .all()
    )
    for rt in active_routes:
        routes_by_person[rt.person_id] = {
            "id": rt.id,
            "algorithm": rt.algorithm,
            "exit_id": rt.exit_id,
            "distance": rt.distance,
            "estimated_time": rt.estimated_time,
            "total_risk": rt.total_risk,
            "nodes_explored": rt.nodes_explored,
            "execution_time_ms": rt.execution_time_ms,
            "path": rt.path_json,
            "alternative_path": rt.alternative_path_json,
        }

    return {
        "id": b.id,
        "name": b.name,
        "code": b.code,
        "building_type": b.building_type,
        "address": b.address,
        "description": b.description,
        "grid_rows": b.grid_rows,
        "grid_cols": b.grid_cols,
        "num_floors": b.num_floors,
        "floors": floors_data,
        "exits": [
            {
                "id": e.id,
                "floor_id": e.floor_id,
                "name": e.name,
                "row": e.row,
                "col": e.col,
                "capacity": e.capacity,
                "current_load": e.current_load,
                "is_accessible": e.is_accessible,
                "is_blocked": e.is_blocked,
                "status": e.status,
                "assembly_point_id": e.assembly_point_id,
            }
            for e in exits
        ],
        "assembly_points": [
            {
                "id": a.id,
                "name": a.name,
                "capacity": a.capacity,
                "current_count": a.current_count,
                "zone_label": a.zone_label,
                "notes": a.notes,
            }
            for a in aps
        ],
        "people": [
            {
                "id": p.id,
                "floor_id": p.floor_id,
                "person_code": p.person_code,
                "name": p.name,
                "mobility_category": p.mobility_category,
                "assistance_required": p.assistance_required,
                "medical_notes": p.medical_notes,
                "priority_tier": p.priority_tier,
                "priority_score": p.priority_score,
                "priority_override": p.priority_override,
                "row": p.row,
                "col": p.col,
                "evacuation_status": p.evacuation_status,
                "assigned_exit_id": p.assigned_exit_id,
                "estimated_evac_time": p.estimated_evac_time,
                "qr_token": p.qr_token,
                "checked_in_at": p.checked_in_at,
                "route": routes_by_person.get(p.id),
            }
            for p in people
        ],
        "hazards": [
            {
                "id": h.id,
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
            }
            for h in hazards
        ],
        "sensors": [
            {
                "id": s.id,
                "floor_id": s.floor_id,
                "sensor_code": s.sensor_code,
                "sensor_type": s.sensor_type,
                "row": s.row,
                "col": s.col,
                "unit": s.unit,
                "threshold": s.threshold,
                "status": s.status,
                "last_reading": s.last_reading,
            }
            for s in sensors
        ],
    }


@router.put("/{building_id}")
def update_building(
    building_id: int,
    payload: BuildingUpdate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    b = db.query(Building).filter(Building.id == building_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Building not found")
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(b, field, val)
    db.commit()
    return {"id": b.id, "name": b.name, "building_type": b.building_type}


@router.delete("/{building_id}")
def delete_building(
    building_id: int,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    b = db.query(Building).filter(Building.id == building_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Building not found")
    db.delete(b)
    db.commit()
    record_audit(db, current_user.id, "BUILDING_DELETE", "building", str(building_id))
    return {"deleted": True, "id": building_id}


@router.post("/{building_id}/floors")
def add_floor(
    building_id: int,
    payload: FloorCreate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    b = db.query(Building).filter(Building.id == building_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Building not found")
    fl = Floor(
        building_id=building_id,
        floor_number=payload.floor_number,
        name=payload.name,
        rows=payload.rows,
        cols=payload.cols,
    )
    db.add(fl)
    db.flush()
    _init_floor_cells(db, fl)
    b.num_floors = db.query(Floor).filter(Floor.building_id == building_id).count()
    db.commit()
    return {"id": fl.id, "floor_number": fl.floor_number, "name": fl.name}


@router.put("/floors/{floor_id}/grid")
async def update_floor_grid(
    floor_id: int,
    payload: FloorGridUpdate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    fl = db.query(Floor).filter(Floor.id == floor_id).first()
    if not fl:
        raise HTTPException(status_code=404, detail="Floor not found")

    for edit in payload.edits:
        cell = (
            db.query(GridCell)
            .filter(GridCell.floor_id == floor_id, GridCell.row == edit.row, GridCell.col == edit.col)
            .first()
        )
        if not cell:
            continue
        cell.cell_type = edit.cell_type
        cell.is_blocked = edit.cell_type in ("wall", "obstacle")
        cell.connector_target_floor = edit.connector_target_floor

        if edit.cell_type in ("wall", "obstacle"):
            db.add(
                Obstacle(
                    floor_id=floor_id,
                    row=edit.row,
                    col=edit.col,
                    obstacle_type=edit.cell_type,
                    is_dynamic=(edit.cell_type == "obstacle"),
                    description="Editor placement",
                )
            )
            # Remove exit if overwritten
            db.query(Exit).filter(
                Exit.floor_id == floor_id, Exit.row == edit.row, Exit.col == edit.col
            ).delete()
        elif edit.cell_type == "exit":
            existing_exit = (
                db.query(Exit)
                .filter(Exit.floor_id == floor_id, Exit.row == edit.row, Exit.col == edit.col)
                .first()
            )
            if not existing_exit:
                db.add(
                    Exit(
                        building_id=fl.building_id,
                        floor_id=floor_id,
                        name=edit.exit_name or f"Exit F{fl.floor_number} ({edit.row},{edit.col})",
                        row=edit.row,
                        col=edit.col,
                        capacity=edit.exit_capacity or 25,
                        is_accessible=bool(edit.exit_accessible),
                        status="open",
                    )
                )
        else:
            db.query(Exit).filter(
                Exit.floor_id == floor_id, Exit.row == edit.row, Exit.col == edit.col
            ).delete()

    db.commit()
    calculate_routes_for_building(db, fl.building_id, algorithm="astar")
    await ws_manager.broadcast_building(
        fl.building_id,
        "grid_updated",
        {"floor_id": floor_id, "edits": len(payload.edits)},
    )
    return {"updated": len(payload.edits), "floor_id": floor_id}


@router.post("/{building_id}/exits")
async def create_exit(
    building_id: int,
    payload: ExitCreate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    cell = (
        db.query(GridCell)
        .filter(GridCell.floor_id == payload.floor_id, GridCell.row == payload.row, GridCell.col == payload.col)
        .first()
    )
    if cell:
        cell.cell_type = "exit"
        cell.is_blocked = False
    ex = Exit(
        building_id=building_id,
        floor_id=payload.floor_id,
        assembly_point_id=payload.assembly_point_id,
        name=payload.name,
        row=payload.row,
        col=payload.col,
        capacity=payload.capacity,
        is_accessible=payload.is_accessible,
        status="open",
    )
    db.add(ex)
    db.commit()
    calculate_routes_for_building(db, building_id, algorithm="astar")
    await ws_manager.broadcast_building(building_id, "exit_updated", {"exit_id": ex.id})
    return {"id": ex.id, "name": ex.name}


@router.patch("/exits/{exit_id}")
async def update_exit(
    exit_id: int,
    payload: ExitUpdate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    ex = db.query(Exit).filter(Exit.id == exit_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Exit not found")
    if payload.is_blocked is not None:
        ex.is_blocked = payload.is_blocked
        ex.status = "blocked" if payload.is_blocked else "open"
        cell = (
            db.query(GridCell)
            .filter(GridCell.floor_id == ex.floor_id, GridCell.row == ex.row, GridCell.col == ex.col)
            .first()
        )
        if cell:
            cell.is_blocked = payload.is_blocked
    if payload.capacity is not None:
        ex.capacity = payload.capacity
    if payload.is_accessible is not None:
        ex.is_accessible = payload.is_accessible
    db.commit()
    calculate_routes_for_building(db, ex.building_id, algorithm="astar")
    await ws_manager.broadcast_building(ex.building_id, "exit_updated", {"exit_id": ex.id, "is_blocked": ex.is_blocked})
    return {"id": ex.id, "is_blocked": ex.is_blocked, "status": ex.status}


@router.post("/assembly-points")
def create_assembly_point(
    payload: AssemblyPointCreate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    ap = AssemblyPoint(
        building_id=payload.building_id,
        name=payload.name,
        capacity=payload.capacity,
        zone_label=payload.zone_label,
        notes=payload.notes,
    )
    db.add(ap)
    db.commit()
    return {"id": ap.id, "name": ap.name}
