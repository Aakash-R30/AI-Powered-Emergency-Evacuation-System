from typing import Dict, List
from sqlalchemy.orm import Session

from app.models.domain import Exit, Floor, GridCell, Hazard, Person, SystemConfig

DEFAULT_CATEGORY_SCORES = {
    "disabled": 100.0,
    "wheelchair": 95.0,
    "injured": 92.0,
    "elderly": 85.0,
    "child": 80.0,
    "women": 70.0,
    "standard": 40.0,
}


def get_priority_config(db: Session) -> Dict:
    cfg = db.query(SystemConfig).filter(SystemConfig.config_key == "priority_config").first()
    if cfg and isinstance(cfg.config_value_json, dict):
        return cfg.config_value_json
    return {
        "category_scores": DEFAULT_CATEGORY_SCORES,
        "hazard_proximity_weight": 25.0,
        "exit_distance_weight": 10.0,
        "crowd_density_weight": 15.0,
        "allow_coordinator_override": True,
    }


def recalculate_building_priorities(db: Session, building_id: int) -> List[Person]:
    """
    Transparent, configurable, and overrideable priority scoring combining:
    - mobility category & assistance need
    - proximity to active hazards
    - distance from nearest open exit
    - local cell crowd density
    """
    cfg = get_priority_config(db)
    cat_scores = cfg.get("category_scores", DEFAULT_CATEGORY_SCORES)
    w_haz = float(cfg.get("hazard_proximity_weight", 25.0))
    w_exit = float(cfg.get("exit_distance_weight", 10.0))
    w_crowd = float(cfg.get("crowd_density_weight", 15.0))

    people = db.query(Person).filter(Person.building_id == building_id).all()
    hazards = db.query(Hazard).filter(Hazard.building_id == building_id, Hazard.is_active == True).all()
    exits = db.query(Exit).filter(Exit.building_id == building_id, Exit.is_blocked == False).all()
    floors = {f.id: f for f in db.query(Floor).filter(Floor.building_id == building_id).all()}

    cells_lookup: Dict[tuple[int, int, int], GridCell] = {}
    for f in floors.values():
        for c in db.query(GridCell).filter(GridCell.floor_id == f.id).all():
            cells_lookup[(f.id, c.row, c.col)] = c

    for p in people:
        if p.priority_override is not None:
            # Transparent coordinator override
            p.priority_tier = max(1, min(4, int(p.priority_override)))
            p.priority_score = round(110.0 - (p.priority_tier * 15.0), 2)
            continue

        base = float(cat_scores.get(p.mobility_category, 40.0))
        if p.assistance_required:
            base = min(100.0, base + 8.0)

        # Hazard proximity urgency (0..w_haz)
        haz_urgency = 0.0
        for h in hazards:
            if h.floor_id == p.floor_id:
                dist = max(0.5, abs(h.origin_row - p.row) + abs(h.origin_col - p.col))
                haz_urgency = max(haz_urgency, min(w_haz, (w_haz * 3.0 * h.intensity) / dist))

        # Exit distance factor (0..w_exit)
        exit_dist_factor = 0.0
        if exits:
            min_exit_dist = min(
                abs(e.row - p.row) + abs(e.col - p.col) + (12 if e.floor_id != p.floor_id else 0)
                for e in exits
            )
            exit_dist_factor = min(w_exit, (min_exit_dist / 35.0) * w_exit)

        # Crowd density factor (0..w_crowd)
        cell = cells_lookup.get((p.floor_id, p.row, p.col))
        crowd_factor = min(w_crowd, ((cell.crowd_count if cell else 0) / 5.0) * w_crowd)

        total_score = round(min(150.0, base + haz_urgency + exit_dist_factor + crowd_factor), 2)
        p.priority_score = total_score

        if p.mobility_category in ("disabled", "wheelchair", "injured") or total_score >= 95.0:
            p.priority_tier = 1
        elif p.mobility_category in ("elderly", "child") or total_score >= 80.0:
            p.priority_tier = 2
        elif p.mobility_category == "women" or total_score >= 65.0:
            p.priority_tier = 3
        else:
            p.priority_tier = 4

    db.commit()
    return sorted(people, key=lambda x: (x.priority_tier, -x.priority_score))
