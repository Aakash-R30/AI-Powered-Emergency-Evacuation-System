import math
import random
from typing import Any, Dict, List, Tuple
from sqlalchemy.orm import Session

from app.models.domain import (
    Exit,
    Floor,
    GridCell,
    Hazard,
    HazardEvent,
    Notification,
    SystemConfig,
)

DEFAULT_HAZARD_WEIGHTS = {
    "fire": 5.0,
    "flood": 4.0,
    "earthquake": 3.0,
    "gas_leakage": 6.0,
    "blackout": 2.0,
    "chemical_spill": 5.0,
}

SEVERITY_MULTIPLIER = {
    "low": 0.45,
    "medium": 0.7,
    "high": 0.9,
    "critical": 1.15,
}


def get_configured_hazard_weights(db: Session) -> Dict[str, float]:
    cfg = db.query(SystemConfig).filter(SystemConfig.config_key == "hazard_weights").first()
    if cfg and isinstance(cfg.config_value_json, dict):
        return {k: float(v) for k, v in cfg.config_value_json.items()}
    return dict(DEFAULT_HAZARD_WEIGHTS)


def compute_hazard_affected_cells(
    floor: Floor,
    cells_map: Dict[Tuple[int, int], GridCell],
    hazard: Hazard,
    rng: random.Random,
) -> List[Dict[str, Any]]:
    """
    Computes simulated spatial footprint for a given hazard on a floor.
    Explicitly experimental/simulation-based propagation.
    """
    affected: List[Dict[str, Any]] = []
    radius = max(0.8, hazard.spread_radius)
    orow, ocol = hazard.origin_row, hazard.origin_col

    if hazard.hazard_type == "blackout":
        # Blackout raises movement risk moderately across the entire floor and disables elevators
        for (r, c), cell in cells_map.items():
            if cell.cell_type not in ("wall", "obstacle"):
                affected.append({"row": r, "col": c, "intensity": round(min(0.65, hazard.intensity * 0.6), 3)})
        return affected

    max_r = int(math.ceil(radius)) + 1
    for r in range(max(0, orow - max_r), min(floor.rows, orow + max_r + 1)):
        for c in range(max(0, ocol - max_r), min(floor.cols, ocol + max_r + 1)):
            cell = cells_map.get((r, c))
            if not cell or cell.cell_type in ("wall", "obstacle"):
                continue
            dist = math.hypot(r - orow, c - ocol)
            if dist <= radius:
                falloff = max(0.1, 1.0 - (dist / (radius + 0.6)))
                if hazard.hazard_type == "gas_leakage":
                    # Gas diffuses more uniformly and broadly
                    cell_int = min(1.0, hazard.intensity * (0.45 + 0.55 * falloff))
                elif hazard.hazard_type == "earthquake":
                    # Earthquake causes patchy structural risk
                    jitter = rng.uniform(0.75, 1.15)
                    cell_int = min(1.0, hazard.intensity * falloff * jitter)
                else:
                    cell_int = min(1.0, hazard.intensity * falloff)
                if cell_int >= 0.12:
                    affected.append({"row": r, "col": c, "intensity": round(cell_int, 3)})

    return affected


def sync_floor_hazard_grid(db: Session, building_id: int) -> Dict[str, Any]:
    """
    Rebuilds GridCell risk_score and hazard-induced blocks from all active hazards in a building,
    preserving static structural walls/obstacles.
    """
    floors = db.query(Floor).filter(Floor.building_id == building_id).all()
    hazards = (
        db.query(Hazard)
        .filter(Hazard.building_id == building_id, Hazard.is_active == True)
        .all()
    )
    exits = db.query(Exit).filter(Exit.building_id == building_id).all()

    cells_by_floor: Dict[int, Dict[Tuple[int, int], GridCell]] = {}
    for fl in floors:
        fl_cells = db.query(GridCell).filter(GridCell.floor_id == fl.id).all()
        cmap: Dict[Tuple[int, int], GridCell] = {}
        for cell in fl_cells:
            cell.risk_score = 0.0
            # Reset dynamic hazard blocks while keeping structural walls/obstacles blocked
            cell.is_blocked = cell.cell_type in ("wall", "obstacle")
            cmap[(cell.row, cell.col)] = cell
        cells_by_floor[fl.id] = cmap

    blocked_exits: List[str] = []
    for h in hazards:
        cmap = cells_by_floor.get(h.floor_id, {})
        for item in h.affected_cells_json or []:
            cell = cmap.get((item["row"], item["col"]))
            if not cell:
                continue
            added_risk = round(item["intensity"] * h.weight * 12.0, 2)
            cell.risk_score = round(min(100.0, cell.risk_score + added_risk), 2)
            # High-intensity fire/chemical/earthquake debris blocks traversal
            if h.hazard_type in ("fire", "chemical_spill", "earthquake") and item["intensity"] >= 0.80:
                if cell.cell_type != "exit":
                    cell.is_blocked = True
            if h.hazard_type == "flood" and item["intensity"] >= 0.88:
                if cell.cell_type != "exit":
                    cell.is_blocked = True

    # Check if any exit cell is severely engulfed
    for ex in exits:
        cmap = cells_by_floor.get(ex.floor_id, {})
        ex_cell = cmap.get((ex.row, ex.col))
        if ex_cell and ex_cell.risk_score >= 75.0:
            ex.is_blocked = True
            ex.status = "blocked"
            blocked_exits.append(ex.name)
        elif ex.is_blocked and ex_cell and ex_cell.risk_score < 60.0:
            # Keep manually blocked exits blocked unless reset, or keep status consistent
            pass

    db.commit()
    return {"active_hazards": len(hazards), "newly_blocked_exits": blocked_exits}


def propagate_hazards_step(db: Session, building_id: int, tick: int = 1, speed_multiplier: float = 1.0) -> Dict[str, Any]:
    """
    Advances all active simulated hazards by one simulation step.
    """
    hazards = (
        db.query(Hazard)
        .filter(Hazard.building_id == building_id, Hazard.is_active == True)
        .all()
    )
    floors = {f.id: f for f in db.query(Floor).filter(Floor.building_id == building_id).all()}
    weights = get_configured_hazard_weights(db)
    rng = random.Random(tick * 97 + building_id)

    events_created = 0
    for h in hazards:
        fl = floors.get(h.floor_id)
        if not fl:
            continue
        h.weight = weights.get(h.hazard_type, h.weight)
        sev_mult = SEVERITY_MULTIPLIER.get(h.severity, 0.8)

        # Spread rate differs by disaster physics approximation (explicitly simulated)
        if h.hazard_type == "fire":
            h.spread_radius = min(max(fl.rows, fl.cols) * 0.65, h.spread_radius + h.propagation_rate * 0.55 * speed_multiplier)
            h.intensity = min(1.0, h.intensity + 0.04 * sev_mult * speed_multiplier)
        elif h.hazard_type == "flood":
            h.spread_radius = min(max(fl.rows, fl.cols) * 0.75, h.spread_radius + h.propagation_rate * 0.65 * speed_multiplier)
            h.intensity = min(1.0, h.intensity + 0.03 * sev_mult * speed_multiplier)
        elif h.hazard_type == "gas_leakage":
            h.spread_radius = min(max(fl.rows, fl.cols) * 0.85, h.spread_radius + h.propagation_rate * 0.9 * speed_multiplier)
            h.intensity = min(1.0, h.intensity + 0.025 * sev_mult * speed_multiplier)
        elif h.hazard_type == "chemical_spill":
            h.spread_radius = min(max(fl.rows, fl.cols) * 0.5, h.spread_radius + h.propagation_rate * 0.45 * speed_multiplier)
            h.intensity = min(1.0, h.intensity + 0.035 * sev_mult * speed_multiplier)
        elif h.hazard_type == "earthquake":
            # Aftershock pulses
            h.spread_radius = min(max(fl.rows, fl.cols) * 0.6, h.spread_radius + h.propagation_rate * 0.25 * speed_multiplier)
            h.intensity = min(1.0, max(0.35, h.intensity + rng.uniform(-0.04, 0.06)))
        elif h.hazard_type == "blackout":
            h.intensity = min(1.0, h.intensity + 0.02)

        fl_cells = db.query(GridCell).filter(GridCell.floor_id == fl.id).all()
        cmap = {(c.row, c.col): c for c in fl_cells}
        affected = compute_hazard_affected_cells(fl, cmap, h, rng)
        h.affected_cells_json = affected
        h.risk_score = round(min(100.0, h.intensity * h.weight * 16.0 + len(affected) * 0.35), 2)

        if h.intensity >= 0.9:
            h.severity = "critical"
        elif h.intensity >= 0.7:
            h.severity = "high"

        db.add(
            HazardEvent(
                hazard_id=h.id,
                building_id=building_id,
                event_type="propagated",
                tick=tick,
                intensity=round(h.intensity, 3),
                affected_count=len(affected),
                details_json={"spread_radius": round(h.spread_radius, 2), "is_simulated": h.is_simulated},
            )
        )
        events_created += 1

    sync_res = sync_floor_hazard_grid(db, building_id)
    if sync_res["newly_blocked_exits"]:
        db.add(
            Notification(
                building_id=building_id,
                severity="critical",
                title="Exit Blocked by Spreading Hazard",
                message=f"Simulated hazard compromised exit(s): {', '.join(sync_res['newly_blocked_exits'])}. Routes recalculated.",
                source="hazard-engine",
            )
        )
        db.commit()

    return {
        "tick": tick,
        "hazards_updated": events_created,
        "blocked_exits": sync_res["newly_blocked_exits"],
    }
