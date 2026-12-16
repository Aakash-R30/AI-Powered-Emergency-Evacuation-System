import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user, require_roles
from app.database.seed import compute_initial_priority
from app.database.session import get_db
from app.models.domain import GridCell, Notification, Person, User
from app.schemas.schemas import PersonCreate, PersonUpdate
from app.services.evacuation_service import calculate_routes_for_building
from app.services.priority_service import recalculate_building_priorities
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/people", tags=["People & Priority"])


@router.get("")
def list_people(building_id: int = Query(...), db: Session = Depends(get_db)):
    people = recalculate_building_priorities(db, building_id)
    return [
        {
            "id": p.id,
            "building_id": p.building_id,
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
        }
        for p in people
    ]


@router.post("")
async def create_person(
    payload: PersonCreate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    cell = (
        db.query(GridCell)
        .filter(GridCell.floor_id == payload.floor_id, GridCell.row == payload.row, GridCell.col == payload.col)
        .first()
    )
    if not cell or cell.cell_type in ("wall", "obstacle"):
        raise HTTPException(status_code=400, detail="Selected grid cell is blocked or out of bounds")

    tier, score = compute_initial_priority(payload.mobility_category, payload.assistance_required)
    code = f"OCC-{uuid.uuid4().hex[:5].upper()}"
    p = Person(
        building_id=payload.building_id,
        floor_id=payload.floor_id,
        person_code=code,
        name=payload.name.strip(),
        mobility_category=payload.mobility_category,
        assistance_required=payload.assistance_required,
        medical_notes=payload.medical_notes,
        priority_tier=tier,
        priority_score=score,
        row=payload.row,
        col=payload.col,
        start_row=payload.row,
        start_col=payload.col,
        start_floor_id=payload.floor_id,
        evacuation_status="waiting",
        qr_token=f"EVAC-{code}-{uuid.uuid4().hex[:8].upper()}",
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    calculate_routes_for_building(db, payload.building_id, algorithm="astar")
    await ws_manager.broadcast_building(payload.building_id, "person_added", {"person_id": p.id, "name": p.name})
    return {"id": p.id, "person_code": p.person_code, "name": p.name, "qr_token": p.qr_token}


@router.put("/{person_id}")
async def update_person(
    person_id: int,
    payload: PersonUpdate,
    current_user: User = Depends(require_roles("admin", "coordinator", "responder")),
    db: Session = Depends(get_db),
):
    p = db.query(Person).filter(Person.id == person_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Person not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    db.commit()
    recalculate_building_priorities(db, p.building_id)
    calculate_routes_for_building(db, p.building_id, algorithm="astar")
    await ws_manager.broadcast_building(p.building_id, "person_updated", {"person_id": p.id})
    return {"id": p.id, "priority_tier": p.priority_tier, "priority_score": p.priority_score, "evacuation_status": p.evacuation_status}


@router.delete("/{person_id}")
async def delete_person(
    person_id: int,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    p = db.query(Person).filter(Person.id == person_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Person not found")
    bid = p.building_id
    db.delete(p)
    db.commit()
    await ws_manager.broadcast_building(bid, "person_removed", {"person_id": person_id})
    return {"deleted": True}


@router.post("/checkin/{qr_token}")
async def qr_checkin(qr_token: str, db: Session = Depends(get_db)):
    p = db.query(Person).filter(Person.qr_token == qr_token.strip()).first()
    if not p:
        raise HTTPException(status_code=404, detail="Invalid QR check-in token")
    p.evacuation_status = "evacuated"
    p.checked_in_at = datetime.now(timezone.utc)
    db.add(
        Notification(
            building_id=p.building_id,
            severity="safe",
            title="QR Assembly Check-In",
            message=f"{p.name} ({p.person_code}) checked in safely via QR pass.",
            source="qr-checkin",
        )
    )
    db.commit()
    await ws_manager.broadcast_building(
        p.building_id,
        "person_evacuated",
        {"person_id": p.id, "name": p.name, "method": "qr_checkin"},
    )
    return {"checked_in": True, "person_id": p.id, "name": p.name, "checked_in_at": p.checked_in_at}
