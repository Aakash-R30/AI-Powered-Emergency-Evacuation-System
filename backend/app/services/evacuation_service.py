from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.algorithms.pathfinding import (
    BuildingGridGraph,
    CellNode,
    ExitTarget,
    find_route_with_alternative,
    run_astar,
    run_bfs,
    run_dijkstra,
)
from app.ai.crowd_predictor import analyze_crowd_density
from app.models.domain import (
    AnalyticsRecord,
    AssemblyPoint,
    Building,
    EvacuationRoute,
    EvacuationSession,
    Exit,
    Floor,
    GridCell,
    Hazard,
    Notification,
    Person,
    SimulationHistory,
)
from app.services.priority_service import recalculate_building_priorities
from app.simulations.hazard_engine import propagate_hazards_step

MOBILITY_SPEED = {
    "wheelchair": 0.8,
    "disabled": 0.75,
    "injured": 0.65,
    "elderly": 0.85,
    "child": 0.95,
    "women": 1.15,
    "standard": 1.25,
}


def build_building_graph(
    db: Session, building_id: int
) -> Tuple[BuildingGridGraph, Dict[int, Floor], Dict[int, Exit]]:
    floors = db.query(Floor).filter(Floor.building_id == building_id).all()
    floors_by_id = {f.id: f for f in floors}
    exits = db.query(Exit).filter(Exit.building_id == building_id).all()
    exits_by_id = {e.id: e for e in exits}
    hazards = (
        db.query(Hazard)
        .filter(Hazard.building_id == building_id, Hazard.is_active == True)
        .all()
    )
    blackout_active = any(h.hazard_type == "blackout" for h in hazards)

    cells_dict: Dict[Tuple[int, int, int], CellNode] = {}
    for f in floors:
        db_cells = db.query(GridCell).filter(GridCell.floor_id == f.id).all()
        for c in db_cells:
            cells_dict[(f.floor_number, c.row, c.col)] = CellNode(
                floor_number=f.floor_number,
                floor_id=f.id,
                row=c.row,
                col=c.col,
                cell_type=c.cell_type,
                risk_score=c.risk_score,
                crowd_count=c.crowd_count,
                is_blocked=c.is_blocked,
                connector_target_floor=c.connector_target_floor,
            )

    exit_targets: List[ExitTarget] = []
    for ex in exits:
        fl = floors_by_id.get(ex.floor_id)
        if not fl:
            continue
        exit_targets.append(
            ExitTarget(
                exit_id=ex.id,
                name=ex.name,
                floor_number=fl.floor_number,
                floor_id=ex.floor_id,
                row=ex.row,
                col=ex.col,
                capacity=ex.capacity,
                current_load=ex.current_load,
                is_accessible=ex.is_accessible,
                is_blocked=ex.is_blocked,
            )
        )

    graph = BuildingGridGraph(cells=cells_dict, exits=exit_targets, blackout_active=blackout_active)
    return graph, floors_by_id, exits_by_id


def calculate_routes_for_building(
    db: Session,
    building_id: int,
    algorithm: str = "astar",
    session_id: Optional[int] = None,
) -> Dict[str, Any]:
    ordered_people = recalculate_building_priorities(db, building_id)
    graph, floors_by_id, exits_by_id = build_building_graph(db, building_id)

    # Reset exit loads before congestion-aware assignment
    for ex in exits_by_id.values():
        ex.current_load = 0
    for et in graph.exits:
        et.current_load = 0

    active_people = [p for p in ordered_people if p.evacuation_status != "evacuated"]
    routes_output: List[Dict[str, Any]] = []
    trapped_people: List[str] = []

    total_dist = 0.0
    total_risk = 0.0
    total_time = 0.0
    total_nodes = 0
    total_exec_ms = 0.0
    found_count = 0
    exit_util: Dict[str, int] = {ex.name: 0 for ex in exits_by_id.values()}

    for person in active_people:
        fl = floors_by_id.get(person.floor_id)
        if not fl:
            continue
        start_key = (fl.floor_number, person.row, person.col)
        # Ensure starting cell itself isn't accidentally flagged blocked if person is standing there
        if start_key in graph.cells and graph.cells[start_key].cell_type not in ("wall", "obstacle"):
            graph.cells[start_key].is_blocked = False

        speed = MOBILITY_SPEED.get(person.mobility_category, 1.15)
        req_acc = person.mobility_category in ("wheelchair", "disabled", "injured")
        avoid_stairs = person.mobility_category == "wheelchair"

        primary, alt = find_route_with_alternative(
            graph=graph,
            start=start_key,
            algorithm=algorithm,
            mobility_speed=speed,
            require_accessible=req_acc,
            avoid_stairs=avoid_stairs,
        )

        # Deactivate older routes for this person
        db.query(EvacuationRoute).filter(
            EvacuationRoute.person_id == person.id, EvacuationRoute.is_active == True
        ).update({"is_active": False})

        if primary.found:
            found_count += 1
            person.assigned_exit_id = primary.exit_id
            person.estimated_evac_time = primary.estimated_time
            if person.evacuation_status in ("waiting", "trapped"):
                person.evacuation_status = "assisted" if person.assistance_required else "evacuating"

            # Congestion-aware exit load update
            if primary.exit_id and primary.exit_id in exits_by_id:
                ex_obj = exits_by_id[primary.exit_id]
                ex_obj.current_load += 1
                exit_util[ex_obj.name] = exit_util.get(ex_obj.name, 0) + 1
                for et in graph.exits:
                    if et.exit_id == primary.exit_id:
                        et.current_load += 1

            total_dist += primary.distance
            total_risk += primary.total_risk
            total_time += primary.estimated_time
            total_nodes += primary.nodes_explored
            total_exec_ms += primary.execution_time_ms

            route_rec = EvacuationRoute(
                session_id=session_id,
                person_id=person.id,
                exit_id=primary.exit_id,
                algorithm=primary.algorithm,
                path_json=primary.path,
                alternative_path_json=alt.path if alt else None,
                distance=primary.distance,
                estimated_time=primary.estimated_time,
                total_risk=primary.total_risk,
                nodes_explored=primary.nodes_explored,
                execution_time_ms=primary.execution_time_ms,
                is_active=True,
            )
            db.add(route_rec)
            routes_output.append(
                {
                    "person_id": person.id,
                    "person_name": person.name,
                    "priority_tier": person.priority_tier,
                    "exit_id": primary.exit_id,
                    "exit_name": primary.exit_name,
                    "algorithm": primary.algorithm,
                    "distance": primary.distance,
                    "estimated_time": primary.estimated_time,
                    "total_risk": primary.total_risk,
                    "nodes_explored": primary.nodes_explored,
                    "execution_time_ms": primary.execution_time_ms,
                    "path": primary.path,
                    "alternative_path": alt.path if alt else None,
                }
            )
        else:
            person.evacuation_status = "trapped"
            person.assigned_exit_id = None
            trapped_people.append(person.name)

    if trapped_people:
        db.add(
            Notification(
                building_id=building_id,
                severity="critical",
                title="Occupants Without Safe Route",
                message=f"No unblocked route found for: {', '.join(trapped_people)}. Dispatch rescue assistance immediately.",
                source="evacuation-engine",
            )
        )

    avg_time = round(total_time / max(1, found_count), 2)
    avg_risk = round(total_risk / max(1, found_count), 2)

    if found_count > 0:
        db.add(
            AnalyticsRecord(
                building_id=building_id,
                session_id=session_id,
                algorithm=algorithm,
                total_evacuated=len([p for p in ordered_people if p.evacuation_status == "evacuated"]),
                avg_evac_time=avg_time,
                avg_risk_score=avg_risk,
                total_distance=round(total_dist, 2),
                nodes_explored=total_nodes,
                execution_time_ms=round(total_exec_ms, 3),
                exit_utilization_json=exit_util,
            )
        )

    db.commit()
    analyze_crowd_density(db, building_id)

    return {
        "building_id": building_id,
        "algorithm": algorithm,
        "routes_calculated": found_count,
        "trapped_count": len(trapped_people),
        "avg_estimated_time": avg_time,
        "avg_risk_score": avg_risk,
        "total_nodes_explored": total_nodes,
        "total_execution_time_ms": round(total_exec_ms, 3),
        "exit_utilization": exit_util,
        "routes": routes_output,
    }


def compare_algorithms(db: Session, building_id: int) -> Dict[str, Any]:
    graph, floors_by_id, _ = build_building_graph(db, building_id)
    people = (
        db.query(Person)
        .filter(Person.building_id == building_id, Person.evacuation_status != "evacuated")
        .all()
    )

    comparison: Dict[str, Any] = {}
    for algo_name, runner in (("bfs", run_bfs), ("dijkstra", run_dijkstra), ("astar", run_astar)):
        found = 0
        tot_dist = 0.0
        tot_time = 0.0
        tot_risk = 0.0
        tot_nodes = 0
        tot_ms = 0.0

        for p in people:
            fl = floors_by_id.get(p.floor_id)
            if not fl:
                continue
            start = (fl.floor_number, p.row, p.col)
            if start in graph.cells and graph.cells[start].cell_type not in ("wall", "obstacle"):
                graph.cells[start].is_blocked = False
            speed = MOBILITY_SPEED.get(p.mobility_category, 1.15)
            req_acc = p.mobility_category in ("wheelchair", "disabled", "injured")
            avoid_stairs = p.mobility_category == "wheelchair"
            res = runner(graph, start, speed, req_acc, avoid_stairs)
            if not res.found and avoid_stairs:
                res = runner(graph, start, speed * 0.7, False, False)
            tot_nodes += res.nodes_explored
            tot_ms += res.execution_time_ms
            if res.found:
                found += 1
                tot_dist += res.distance
                tot_time += res.estimated_time
                tot_risk += res.total_risk

        comparison[algo_name] = {
            "algorithm": algo_name,
            "routes_found": found,
            "total_occupants": len(people),
            "avg_distance": round(tot_dist / max(1, found), 2),
            "avg_estimated_time": round(tot_time / max(1, found), 2),
            "avg_risk_score": round(tot_risk / max(1, found), 2),
            "total_risk_score": round(tot_risk, 2),
            "total_nodes_explored": tot_nodes,
            "total_execution_time_ms": round(tot_ms, 3),
        }

    return {"building_id": building_id, "algorithms": comparison}


def step_evacuation_simulation(
    db: Session,
    building_id: int,
    steps: int = 1,
    speed_multiplier: float = 1.0,
    advance_hazards: bool = True,
) -> Dict[str, Any]:
    session = (
        db.query(EvacuationSession)
        .filter(EvacuationSession.building_id == building_id, EvacuationSession.status.in_(["active", "paused"]))
        .order_by(EvacuationSession.id.desc())
        .first()
    )
    if not session:
        people_count = db.query(Person).filter(Person.building_id == building_id).count()
        session = EvacuationSession(
            building_id=building_id,
            algorithm="astar",
            status="active",
            total_people=people_count,
            evacuated_count=0,
            remaining_count=people_count,
        )
        db.add(session)
        db.flush()

    session.status = "active"
    algorithm = session.algorithm

    newly_evacuated: List[str] = []
    hazard_step_info = {}

    for _ in range(max(1, steps)):
        session.tick_count += 1
        if advance_hazards:
            hazard_step_info = propagate_hazards_step(
                db, building_id, tick=session.tick_count, speed_multiplier=speed_multiplier
            )

        # Recalculate safe routes dynamically whenever hazards advance
        calculate_routes_for_building(db, building_id, algorithm=algorithm, session_id=session.id)

        people = (
            db.query(Person)
            .filter(Person.building_id == building_id, Person.evacuation_status != "evacuated")
            .order_by(Person.priority_tier.asc(), Person.priority_score.desc())
            .all()
        )
        exits_by_id = {e.id: e for e in db.query(Exit).filter(Exit.building_id == building_id).all()}
        assembly_by_id = {
            a.id: a for a in db.query(AssemblyPoint).filter(AssemblyPoint.building_id == building_id).all()
        }

        for p in people:
            if p.evacuation_status == "trapped":
                continue
            route = (
                db.query(EvacuationRoute)
                .filter(EvacuationRoute.person_id == p.id, EvacuationRoute.is_active == True)
                .order_by(EvacuationRoute.id.desc())
                .first()
            )
            if not route or not route.path_json or len(route.path_json) <= 1:
                # Already at exit
                p.evacuation_status = "evacuated"
                p.checked_in_at = datetime.now(timezone.utc)
                newly_evacuated.append(p.name)
                if p.assigned_exit_id and p.assigned_exit_id in exits_by_id:
                    ex = exits_by_id[p.assigned_exit_id]
                    if ex.assembly_point_id and ex.assembly_point_id in assembly_by_id:
                        assembly_by_id[ex.assembly_point_id].current_count += 1
                continue

            # Advance 1 or 2 steps depending on speed_multiplier and mobility
            move_cells = 2 if (speed_multiplier >= 1.8 and p.mobility_category == "standard") else 1
            next_idx = min(len(route.path_json) - 1, move_cells)
            nxt = route.path_json[next_idx]
            p.floor_id = nxt["floor_id"]
            p.row = nxt["row"]
            p.col = nxt["col"]

            if next_idx == len(route.path_json) - 1:
                p.evacuation_status = "evacuated"
                p.checked_in_at = datetime.now(timezone.utc)
                newly_evacuated.append(p.name)
                if p.assigned_exit_id and p.assigned_exit_id in exits_by_id:
                    ex = exits_by_id[p.assigned_exit_id]
                    if ex.assembly_point_id and ex.assembly_point_id in assembly_by_id:
                        assembly_by_id[ex.assembly_point_id].current_count += 1

        all_people = db.query(Person).filter(Person.building_id == building_id).all()
        evac_cnt = sum(1 for p in all_people if p.evacuation_status == "evacuated")
        rem_cnt = len(all_people) - evac_cnt
        session.total_people = len(all_people)
        session.evacuated_count = evac_cnt
        session.remaining_count = rem_cnt

        # Record snapshot for replay
        hazards_now = db.query(Hazard).filter(Hazard.building_id == building_id, Hazard.is_active == True).all()
        snapshot = {
            "tick": session.tick_count,
            "evacuated": evac_cnt,
            "remaining": rem_cnt,
            "people": [
                {
                    "id": p.id,
                    "name": p.name,
                    "floor_id": p.floor_id,
                    "row": p.row,
                    "col": p.col,
                    "status": p.evacuation_status,
                    "priority_tier": p.priority_tier,
                }
                for p in all_people
            ],
            "hazards": [
                {
                    "id": h.id,
                    "type": h.hazard_type,
                    "floor_id": h.floor_id,
                    "severity": h.severity,
                    "intensity": round(h.intensity, 3),
                    "affected_count": len(h.affected_cells_json or []),
                    "affected_cells": h.affected_cells_json or [],
                }
                for h in hazards_now
            ],
        }
        db.add(
            SimulationHistory(
                building_id=building_id,
                session_id=session.id,
                tick=session.tick_count,
                sim_speed=speed_multiplier,
                snapshot_json=snapshot,
            )
        )

        if rem_cnt == 0:
            session.status = "completed"
            session.completed_at = datetime.now(timezone.utc)
            # Compute response performance score (0-100)
            avg_t = session.tick_count * 2.5
            session.avg_evac_time = round(avg_t, 2)
            session.performance_score = round(max(45.0, min(100.0, 100.0 - (session.tick_count * 1.1))), 1)
            db.add(
                Notification(
                    building_id=building_id,
                    severity="safe",
                    title="Building Evacuation Complete",
                    message=f"All {session.total_people} occupants evacuated safely in {session.tick_count} simulation ticks (Performance Score: {session.performance_score}/100).",
                    source="evacuation-engine",
                )
            )
            db.commit()
            break

    if newly_evacuated and session.status != "completed":
        db.add(
            Notification(
                building_id=building_id,
                severity="safe",
                title="Occupants Reached Safe Exit",
                message=f"Evacuated safely: {', '.join(newly_evacuated[:5])}{'...' if len(newly_evacuated) > 5 else ''}",
                source="evacuation-engine",
            )
        )

    db.commit()
    return {
        "session_id": session.id,
        "status": session.status,
        "tick": session.tick_count,
        "total_people": session.total_people,
        "evacuated_count": session.evacuated_count,
        "remaining_count": session.remaining_count,
        "newly_evacuated": newly_evacuated,
        "hazard_step": hazard_step_info,
    }


def reset_evacuation_simulation(db: Session, building_id: int) -> Dict[str, Any]:
    people = db.query(Person).filter(Person.building_id == building_id).all()
    for p in people:
        p.row = p.start_row
        p.col = p.start_col
        p.floor_id = p.start_floor_id
        p.evacuation_status = "waiting"
        p.assigned_exit_id = None
        p.checked_in_at = None

    exits = db.query(Exit).filter(Exit.building_id == building_id).all()
    for ex in exits:
        ex.current_load = 0
        ex.is_blocked = False
        ex.status = "open"

    aps = db.query(AssemblyPoint).filter(AssemblyPoint.building_id == building_id).all()
    for ap in aps:
        ap.current_count = 0

    # Reset hazards to initial mild radius if active
    hazards = db.query(Hazard).filter(Hazard.building_id == building_id, Hazard.is_active == True).all()
    for h in hazards:
        h.spread_radius = 1.8
        h.intensity = min(0.75, h.intensity)
        h.affected_cells_json = [{"row": h.origin_row, "col": h.origin_col, "intensity": h.intensity}]

    from app.simulations.hazard_engine import sync_floor_hazard_grid
    sync_floor_hazard_grid(db, building_id)

    db.query(EvacuationSession).filter(
        EvacuationSession.building_id == building_id,
        EvacuationSession.status.in_(["active", "paused"]),
    ).update({"status": "idle"})

    db.commit()
    calculate_routes_for_building(db, building_id, algorithm="astar")
    return {"building_id": building_id, "reset": True, "people_count": len(people)}
