from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.domain import (
    Building,
    EvacuationRoute,
    EvacuationSession,
    Exit,
    Floor,
    Hazard,
    Person,
    Sensor,
)


def gather_live_context(db: Session, building_id: int) -> Dict[str, Any]:
    building = db.query(Building).filter(Building.id == building_id).first()
    if not building:
        return {}

    floors = {f.id: f for f in db.query(Floor).filter(Floor.building_id == building_id).all()}
    exits = db.query(Exit).filter(Exit.building_id == building_id).all()
    people = db.query(Person).filter(Person.building_id == building_id).all()
    hazards = db.query(Hazard).filter(Hazard.building_id == building_id, Hazard.is_active == True).all()
    sensors = db.query(Sensor).filter(Sensor.building_id == building_id).all()
    latest_session = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == building_id)
        .order_by(EvacuationSession.id.desc())
        .first()
    )
    active_routes = (
        db.query(EvacuationRoute)
        .join(Person, EvacuationRoute.person_id == Person.id)
        .filter(Person.building_id == building_id, EvacuationRoute.is_active == True)
        .all()
    )

    evacuated = [p for p in people if p.evacuation_status == "evacuated"]
    trapped = [p for p in people if p.evacuation_status == "trapped"]
    need_assist = [
        p for p in people if p.assistance_required and p.evacuation_status != "evacuated"
    ]

    # Floor hazard summary
    floor_risk: Dict[str, float] = {}
    for f in floors.values():
        floor_risk[f.name] = 0.0
    for h in hazards:
        fl = floors.get(h.floor_id)
        fname = fl.name if fl else f"Floor {h.floor_id}"
        floor_risk[fname] = round(floor_risk.get(fname, 0.0) + h.risk_score, 2)

    most_dangerous_floor = (
        max(floor_risk.items(), key=lambda kv: kv[1]) if floor_risk else ("None", 0.0)
    )

    # Exit safety ranking (unblocked, lowest load ratio, lowest nearby hazard)
    open_exits = [e for e in exits if not e.is_blocked]
    blocked_exits = [e for e in exits if e.is_blocked]

    def exit_score(ex: Exit) -> float:
        load_pen = (ex.current_load / max(1, ex.capacity)) * 40.0
        prox_pen = 0.0
        for h in hazards:
            if h.floor_id == ex.floor_id:
                dist = abs(h.origin_row - ex.row) + abs(h.origin_col - ex.col)
                prox_pen += (h.risk_score / max(1.0, dist))
        return round(100.0 - load_pen - prox_pen, 2)

    ranked_exits = sorted(
        [{"id": e.id, "name": e.name, "load": e.current_load, "capacity": e.capacity, "safety_score": exit_score(e), "accessible": e.is_accessible} for e in open_exits],
        key=lambda x: x["safety_score"],
        reverse=True,
    )

    return {
        "building_name": building.name,
        "total_people": len(people),
        "evacuated_count": len(evacuated),
        "remaining_count": len(people) - len(evacuated),
        "trapped_count": len(trapped),
        "need_assistance": [
            {
                "id": p.id,
                "name": p.name,
                "category": p.mobility_category,
                "floor": floors[p.floor_id].name if p.floor_id in floors else str(p.floor_id),
                "location": f"({p.row}, {p.col})",
                "status": p.evacuation_status,
                "priority_score": p.priority_score,
            }
            for p in sorted(need_assist, key=lambda x: x.priority_score, reverse=True)
        ],
        "active_hazards": [
            {
                "id": h.id,
                "type": h.hazard_type,
                "severity": h.severity,
                "floor": floors[h.floor_id].name if h.floor_id in floors else str(h.floor_id),
                "origin": f"({h.origin_row}, {h.origin_col})",
                "risk_score": h.risk_score,
                "affected_cells": len(h.affected_cells_json or []),
                "is_simulated": h.is_simulated,
            }
            for h in hazards
        ],
        "floor_risk": floor_risk,
        "most_dangerous_floor": {"floor": most_dangerous_floor[0], "risk_score": most_dangerous_floor[1]},
        "ranked_safe_exits": ranked_exits,
        "blocked_exits": [e.name for e in blocked_exits],
        "alert_sensors": [
            {"code": s.sensor_code, "type": s.sensor_type, "value": s.last_reading, "unit": s.unit}
            for s in sensors
            if s.status == "alert"
        ],
        "active_routes_count": len(active_routes),
        "session_status": latest_session.status if latest_session else "idle",
        "session_algorithm": latest_session.algorithm if latest_session else "astar",
    }


def _build_deterministic_reply(question: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    q = question.lower().strip()
    actions: List[str] = []

    if not ctx:
        return {
            "answer": "No building is currently selected or found in the database.",
            "verified_context": {},
            "suggested_actions": [],
            "mode": "verified_backend_engine",
        }

    safest = ctx["ranked_safe_exits"][0] if ctx["ranked_safe_exits"] else None

    if "safest" in q or "which exit" in q or "best exit" in q:
        if safest:
            ans = (
                f"Based on live verified exit capacity, hazard proximity, and status in {ctx['building_name']}, "
                f"the safest exit is **{safest['name']}** (Safety Score: {safest['safety_score']}/100, "
                f"Load: {safest['load']}/{safest['capacity']}, Accessible: {'Yes' if safest['accessible'] else 'No'})."
            )
            if len(ctx["ranked_safe_exits"]) > 1:
                alt = ctx["ranked_safe_exits"][1]
                ans += f" Secondary option: **{alt['name']}** (Safety Score: {alt['safety_score']}/100)."
        else:
            ans = "CRITICAL: All exits are currently marked as blocked! Immediate responder intervention is required."
        actions = ["Recalculate routes using A*", "Check exit congestion"]

    elif "dangerous" in q or "worst floor" in q or "which floor" in q:
        df = ctx["most_dangerous_floor"]
        if df["risk_score"] > 0:
            ans = (
                f"The highest-risk floor is **{df['floor']}** with a cumulative active hazard risk score of **{df['risk_score']}**. "
                f"There are currently {len(ctx['active_hazards'])} active hazard(s) in {ctx['building_name']}."
            )
        else:
            ans = f"No active hazards are currently recorded in {ctx['building_name']}. All floors show 0 active hazard risk."
        actions = ["Prioritize Floor Evacuation", "Inspect Hazard Map"]

    elif "how many" in q or "evacuated" in q or "progress" in q:
        ans = (
            f"In **{ctx['building_name']}**: **{ctx['evacuated_count']}** of **{ctx['total_people']}** people have evacuated "
            f"({ctx['remaining_count']} remaining, {ctx['trapped_count']} trapped). "
            f"Current session status: `{ctx['session_status']}` using `{ctx['session_algorithm'].upper()}`."
        )
        actions = ["Step Evacuation Simulation", "View Evacuation Management"]

    elif "assist" in q or "vulnerable" in q or "priority" in q or "disabled" in q or "elderly" in q:
        assist = ctx["need_assistance"]
        if assist:
            top_names = ", ".join(
                f"{p['name']} ({p['category']}, {p['floor']} at {p['location']})" for p in assist[:5]
            )
            ans = (
                f"**{len(assist)}** remaining occupant(s) require priority or assisted evacuation: {top_names}."
            )
        else:
            ans = "No remaining occupants currently flagged for assisted evacuation."
        actions = ["Dispatch Responder Assistance", "Open Priority Queue"]

    elif "blocked" in q or "route" in q:
        blocked = ctx["blocked_exits"]
        ans = (
            f"Blocked exits: {', '.join(blocked) if blocked else 'None'}. "
            f"Active verified evacuation routes computed: **{ctx['active_routes_count']}**. "
            f"Alerting sensors: {len(ctx['alert_sensors'])}."
        )
        actions = ["Trigger Dynamic Reroute", "Inspect Blocked Cells"]

    else:
        # Full situation briefing
        hazard_summary = (
            "; ".join(
                f"{h['type'].replace('_', ' ').title()} ({h['severity']}, {h['floor']} {h['origin']}, {'Simulated' if h['is_simulated'] else 'Sensor'})"
                for h in ctx["active_hazards"]
            )
            or "None"
        )
        safest_str = f"{safest['name']} (Score {safest['safety_score']})" if safest else "None available"
        ans = (
            f"**Emergency Situation Summary — {ctx['building_name']}**\n"
            f"- **Evacuation:** {ctx['evacuated_count']}/{ctx['total_people']} evacuated ({ctx['remaining_count']} remaining, {len(ctx['need_assistance'])} needing assistance)\n"
            f"- **Active Hazards:** {hazard_summary}\n"
            f"- **Most Dangerous Floor:** {ctx['most_dangerous_floor']['floor']} (Risk {ctx['most_dangerous_floor']['risk_score']})\n"
            f"- **Safest Exit:** {safest_str} | Blocked Exits: {', '.join(ctx['blocked_exits']) or 'None'}\n"
            f"- **Sensors in Alert:** {len(ctx['alert_sensors'])}"
        )
        actions = ["Calculate Safe Routes (A*)", "View Live Evacuation Map", "Open Analytics"]

    return {
        "answer": ans,
        "verified_context": ctx,
        "suggested_actions": actions,
        "mode": "verified_backend_engine",
    }


async def answer_emergency_query(db: Session, building_id: int, question: str) -> Dict[str, Any]:
    ctx = gather_live_context(db, building_id)
    base_response = _build_deterministic_reply(question, ctx)

    # Optional external LLM synthesis ONLY grounded strictly in verified context
    if settings.OPENAI_API_KEY:
        try:
            prompt = (
                "You are the AI-Powered Emergency Evacuation System Assistant. Answer ONLY using the verified live JSON context below. "
                "Never invent evacuation instructions, exits, or counts not present in the JSON.\n\n"
                f"Context: {ctx}\n\nQuestion: {question}"
            )
            async with httpx.AsyncClient(timeout=8.0) as client:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.1,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    base_response["answer"] = data["choices"][0]["message"]["content"]
                    base_response["mode"] = f"openai_{settings.OPENAI_MODEL}_grounded"
        except Exception:
            pass

    return base_response
