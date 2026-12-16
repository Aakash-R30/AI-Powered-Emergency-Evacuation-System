from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.algorithms.pathfinding import find_route_with_alternative, run_astar, run_bfs, run_dijkstra
from app.models.domain import Exit, Floor, Person


def recommend_optimal_route(
    graph,
    person: Person,
    floors_by_id: Dict[int, Floor],
    exits_by_id: Dict[int, Exit],
    constraints: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """
    Multi-objective route scoring across BFS, Dijkstra, and A* considering:
    distance, hazard exposure, crowd density, walking time, accessibility, and exit capacity.
    """
    constraints = constraints or {}
    max_risk_budget = float(constraints.get("max_risk_score", 150.0))
    require_accessible = bool(
        constraints.get("require_accessible")
        or person.mobility_category in ("wheelchair", "disabled", "injured")
    )
    avoid_stairs = bool(person.mobility_category == "wheelchair")

    speed_map = {
        "wheelchair": 0.8,
        "disabled": 0.75,
        "injured": 0.65,
        "elderly": 0.85,
        "child": 0.95,
        "women": 1.15,
        "standard": 1.25,
    }
    speed = speed_map.get(person.mobility_category, 1.15)
    fl = floors_by_id.get(person.floor_id)
    start = (fl.floor_number if fl else 1, person.row, person.col)

    candidates = [
        run_bfs(graph, start, speed, require_accessible, avoid_stairs),
        run_dijkstra(graph, start, speed, require_accessible, avoid_stairs),
        run_astar(graph, start, speed, require_accessible, avoid_stairs),
    ]
    _, alt = find_route_with_alternative(
        graph, start, "astar", speed, require_accessible, avoid_stairs
    )

    scored: List[Dict[str, Any]] = []
    for res in candidates:
        if not res.found:
            continue
        ex = exits_by_id.get(res.exit_id) if res.exit_id else None
        cap_ratio = (ex.current_load / max(1, ex.capacity)) if ex else 0.0
        access_bonus = 10.0 if (ex and ex.is_accessible and require_accessible) else 0.0

        # Composite safety-first multi-objective score (higher = safer/better)
        safety_penalty = (
            (res.total_risk * 1.4)
            + (res.distance * 0.9)
            + (res.estimated_time * 0.6)
            + (cap_ratio * 25.0)
        )
        score = round(max(0.0, 100.0 - safety_penalty + access_bonus), 2)
        meets_constraint = res.total_risk <= max_risk_budget
        scored.append(
            {
                "algorithm": res.algorithm,
                "exit_id": res.exit_id,
                "exit_name": res.exit_name,
                "distance": res.distance,
                "estimated_time": res.estimated_time,
                "total_risk": res.total_risk,
                "nodes_explored": res.nodes_explored,
                "execution_time_ms": res.execution_time_ms,
                "composite_safety_score": score,
                "meets_safety_constraint": meets_constraint,
                "path": res.path,
            }
        )

    scored.sort(key=lambda c: (c["meets_safety_constraint"], c["composite_safety_score"]), reverse=True)
    best = scored[0] if scored else None
    return {
        "person_id": person.id,
        "person_name": person.name,
        "recommended": best,
        "alternatives": scored[1:],
        "backup_route": alt.path if alt and alt.found else None,
        "constraints_applied": {
            "max_risk_score": max_risk_budget,
            "require_accessible": require_accessible,
            "avoid_stairs": avoid_stairs,
        },
    }
