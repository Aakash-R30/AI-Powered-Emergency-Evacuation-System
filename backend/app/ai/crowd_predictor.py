from collections import Counter
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.domain import Exit, Floor, GridCell, Person


def analyze_crowd_density(db: Session, building_id: int) -> Dict[str, Any]:
    """
    Estimate people per grid cell, exit congestion, bottleneck areas,
    potential overcrowding, and expected waiting time using live/simulation occupant state.
    """
    people = (
        db.query(Person)
        .filter(Person.building_id == building_id, Person.evacuation_status != "evacuated")
        .all()
    )
    exits = db.query(Exit).filter(Exit.building_id == building_id).all()
    floors = {f.id: f for f in db.query(Floor).filter(Floor.building_id == building_id).all()}

    cell_counts: Counter = Counter()
    floor_counts: Counter = Counter()
    for p in people:
        fl = floors.get(p.floor_id)
        fnum = fl.floor_number if fl else 1
        cell_counts[(p.floor_id, fnum, p.row, p.col)] += 1
        floor_counts[fnum] += 1

    # Update grid_cells crowd_count for live visualization
    all_cells = (
        db.query(GridCell)
        .join(Floor, GridCell.floor_id == Floor.id)
        .filter(Floor.building_id == building_id)
        .all()
    )
    count_by_floor_rc = {(fid, r, c): cnt for (fid, _, r, c), cnt in cell_counts.items()}
    for cell in all_cells:
        cell.crowd_count = count_by_floor_rc.get((cell.floor_id, cell.row, cell.col), 0)

    # Neighboring 3x3 congestion hotspots
    bottlenecks: List[Dict[str, Any]] = []
    for (fid, fnum, r, c), cnt in cell_counts.items():
        local_cluster = sum(
            count_by_floor_rc.get((fid, r + dr, c + dc), 0)
            for dr in (-1, 0, 1)
            for dc in (-1, 0, 1)
        )
        if local_cluster >= 2 or cnt >= 2:
            bottlenecks.append(
                {
                    "floor_id": fid,
                    "floor_number": fnum,
                    "row": r,
                    "col": c,
                    "cell_occupants": cnt,
                    "cluster_density": local_cluster,
                    "severity": "high" if local_cluster >= 4 else "moderate",
                }
            )
    bottlenecks.sort(key=lambda b: b["cluster_density"], reverse=True)

    exit_congestion: List[Dict[str, Any]] = []
    for ex in exits:
        utilization = round((ex.current_load / max(1, ex.capacity)) * 100.0, 1)
        # Throughput approx 1.5 persons/sec per standard exit
        expected_wait_sec = round((ex.current_load / 1.5) if not ex.is_blocked else 999.0, 1)
        overcrowded = ex.current_load > ex.capacity * 0.85
        if not ex.is_blocked:
            ex.status = "congested" if overcrowded else "open"
        exit_congestion.append(
            {
                "exit_id": ex.id,
                "exit_name": ex.name,
                "floor_id": ex.floor_id,
                "current_load": ex.current_load,
                "capacity": ex.capacity,
                "utilization_pct": utilization,
                "expected_wait_sec": expected_wait_sec,
                "is_overcrowded": overcrowded,
                "status": ex.status,
            }
        )

    db.commit()

    return {
        "building_id": building_id,
        "active_occupants": len(people),
        "occupants_by_floor": dict(floor_counts),
        "cell_density_map": [
            {"floor_id": fid, "floor_number": fnum, "row": r, "col": c, "count": cnt}
            for (fid, fnum, r, c), cnt in cell_counts.items()
        ],
        "bottlenecks": bottlenecks[:10],
        "exit_congestion": exit_congestion,
        "overcrowding_detected": any(e["is_overcrowded"] for e in exit_congestion) or len(bottlenecks) > 0,
        "data_source": "simulation_and_sensor_state",
    }
