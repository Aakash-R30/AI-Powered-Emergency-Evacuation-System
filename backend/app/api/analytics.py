from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.domain import (
    AnalyticsRecord,
    AuditLog,
    Building,
    EvacuationSession,
    Exit,
    Hazard,
    Notification,
    Person,
)
from app.services.evacuation_service import compare_algorithms
from app.services.report_service import generate_csv_report, generate_pdf_report

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Reports"])


@router.get("/overview")
def analytics_overview(building_id: int = Query(...), db: Session = Depends(get_db)):
    building = db.query(Building).filter(Building.id == building_id).first()
    people = db.query(Person).filter(Person.building_id == building_id).all()
    exits = db.query(Exit).filter(Exit.building_id == building_id).all()
    hazards = db.query(Hazard).filter(Hazard.building_id == building_id, Hazard.is_active == True).all()
    session = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == building_id)
        .order_by(EvacuationSession.id.desc())
        .first()
    )

    total = len(people)
    evacuated = sum(1 for p in people if p.evacuation_status == "evacuated")
    remaining = total - evacuated
    completion_pct = round((evacuated / max(1, total)) * 100.0, 1) if total else 0.0
    avg_est_time = round(sum(p.estimated_evac_time for p in people) / max(1, total), 2)

    priority_breakdown = {}
    for tier in (1, 2, 3, 4):
        priority_breakdown[f"Tier {tier}"] = sum(1 for p in people if p.priority_tier == tier)

    exit_utilization = [
        {
            "name": ex.name,
            "current_load": ex.current_load,
            "capacity": ex.capacity,
            "status": ex.status,
            "utilization_pct": round((ex.current_load / max(1, ex.capacity)) * 100.0, 1),
        }
        for ex in exits
    ]

    hazard_impact = [
        {
            "id": h.id,
            "type": h.hazard_type,
            "severity": h.severity,
            "risk_score": h.risk_score,
            "affected_cells": len(h.affected_cells_json or []),
            "is_simulated": h.is_simulated,
        }
        for h in hazards
    ]

    return {
        "building_id": building_id,
        "building_name": building.name if building else "",
        "total_people": total,
        "evacuated_people": evacuated,
        "remaining_people": remaining,
        "completion_percentage": completion_pct,
        "average_estimated_time": avg_est_time,
        "active_hazards_count": len(hazards),
        "safe_exits_count": sum(1 for e in exits if not e.is_blocked),
        "blocked_exits_count": sum(1 for e in exits if e.is_blocked),
        "performance_score": session.performance_score if session else 100.0,
        "session_status": session.status if session else "idle",
        "priority_breakdown": priority_breakdown,
        "exit_utilization": exit_utilization,
        "hazard_impact": hazard_impact,
    }


@router.get("/algorithms")
def analytics_algorithms(building_id: int = Query(...), db: Session = Depends(get_db)):
    return compare_algorithms(db, building_id)


@router.get("/reports")
def analytics_reports(building_id: int = Query(...), db: Session = Depends(get_db)):
    records = (
        db.query(AnalyticsRecord)
        .filter(AnalyticsRecord.building_id == building_id)
        .order_by(AnalyticsRecord.id.desc())
        .limit(20)
        .all()
    )
    sessions = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == building_id)
        .order_by(EvacuationSession.id.desc())
        .limit(10)
        .all()
    )
    return {
        "building_id": building_id,
        "records": [
            {
                "id": r.id,
                "algorithm": r.algorithm,
                "total_evacuated": r.total_evacuated,
                "avg_evac_time": r.avg_evac_time,
                "avg_risk_score": r.avg_risk_score,
                "total_distance": r.total_distance,
                "nodes_explored": r.nodes_explored,
                "execution_time_ms": r.execution_time_ms,
                "exit_utilization": r.exit_utilization_json,
                "created_at": r.created_at,
            }
            for r in records
        ],
        "sessions": [
            {
                "id": s.id,
                "algorithm": s.algorithm,
                "status": s.status,
                "total_people": s.total_people,
                "evacuated_count": s.evacuated_count,
                "performance_score": s.performance_score,
                "tick_count": s.tick_count,
                "started_at": s.started_at,
                "completed_at": s.completed_at,
            }
            for s in sessions
        ],
    }


@router.get("/reports/{building_id}/csv")
def download_csv_report(building_id: int, db: Session = Depends(get_db)):
    csv_text = generate_csv_report(db, building_id)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=evacuation_report_b{building_id}.csv"},
    )


@router.get("/reports/{building_id}/pdf")
def download_pdf_report(building_id: int, db: Session = Depends(get_db)):
    pdf_bytes = generate_pdf_report(db, building_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=evacuation_report_b{building_id}.pdf"},
    )


@router.get("/notifications")
def list_notifications(building_id: int | None = None, db: Session = Depends(get_db)):
    q = db.query(Notification)
    if building_id is not None:
        q = q.filter((Notification.building_id == building_id) | (Notification.building_id.is_(None)))
    items = q.order_by(Notification.id.desc()).limit(35).all()
    return [
        {
            "id": n.id,
            "building_id": n.building_id,
            "severity": n.severity,
            "title": n.title,
            "message": n.message,
            "source": n.source,
            "is_read": n.is_read,
            "created_at": n.created_at,
        }
        for n in items
    ]


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notif_id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"read": True}


@router.get("/audit-logs")
def list_audit_logs(db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(50).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": l.details_json,
            "created_at": l.created_at,
        }
        for l in logs
    ]
