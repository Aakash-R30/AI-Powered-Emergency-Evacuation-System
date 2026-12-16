import uuid
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.domain import (
    AssemblyPoint,
    Building,
    Exit,
    Floor,
    GridCell,
    Hazard,
    HazardEvent,
    Notification,
    Obstacle,
    Person,
    Role,
    Sensor,
    SensorReading,
    SystemConfig,
    User,
)

DEFAULT_HAZARD_WEIGHTS = {
    "fire": 5.0,
    "flood": 4.0,
    "earthquake": 3.0,
    "gas_leakage": 6.0,
    "blackout": 2.0,
    "chemical_spill": 5.0,
}

DEFAULT_PRIORITY_CONFIG = {
    "tier_order": ["disabled", "wheelchair", "injured", "elderly", "child", "women", "standard"],
    "category_scores": {
        "disabled": 100.0,
        "wheelchair": 95.0,
        "injured": 92.0,
        "elderly": 85.0,
        "child": 80.0,
        "women": 70.0,
        "standard": 40.0,
    },
    "hazard_proximity_weight": 25.0,
    "exit_distance_weight": 10.0,
    "crowd_density_weight": 15.0,
    "allow_coordinator_override": True,
}

DEFAULT_NOTIFICATION_PREFS = {
    "critical_banner": True,
    "voice_alerts": True,
    "auto_reroute_on_hazard": True,
    "email_digest": False,
}

DEFAULT_SENSOR_SETTINGS = {
    "auto_simulation": True,
    "sampling_interval_sec": 3,
    "anomaly_auto_alert": True,
}


def compute_initial_priority(mobility_category: str, assistance_required: bool) -> tuple[int, float]:
    tier_map = {
        "disabled": (1, 100.0),
        "wheelchair": (1, 95.0),
        "injured": (1, 92.0),
        "elderly": (2, 85.0),
        "child": (2, 80.0),
        "women": (3, 70.0),
        "standard": (4, 40.0),
    }
    tier, score = tier_map.get(mobility_category, (4, 40.0))
    if assistance_required:
        score = min(100.0, score + 8.0)
        tier = min(tier, 2)
    return tier, score


def _populate_floor_cells(
    db: Session,
    floor: Floor,
    wall_coords: set[tuple[int, int]],
    stairs_coords: list[tuple[int, int, int | None]],
    elevator_coords: list[tuple[int, int, int | None]],
    exit_coords: set[tuple[int, int]],
):
    cells = []
    for r in range(floor.rows):
        for c in range(floor.cols):
            ctype = "walkable"
            blocked = False
            target_fl = None
            if (r, c) in exit_coords:
                ctype = "exit"
            elif (r, c) in wall_coords:
                ctype = "wall"
                blocked = True
            else:
                for sr, sc, tgt in stairs_coords:
                    if r == sr and c == sc:
                        ctype = "stairs"
                        target_fl = tgt
                        break
                for er, ec, tgt in elevator_coords:
                    if r == er and c == ec:
                        ctype = "elevator"
                        target_fl = tgt
                        break
            cells.append(
                GridCell(
                    floor_id=floor.id,
                    row=r,
                    col=c,
                    cell_type=ctype,
                    risk_score=0.0,
                    crowd_count=0,
                    is_blocked=blocked,
                    connector_target_floor=target_fl,
                )
            )
    db.bulk_save_objects(cells)

    obstacles = [
        Obstacle(
            floor_id=floor.id,
            row=r,
            col=c,
            obstacle_type="wall",
            is_dynamic=False,
            description="Structural partition wall",
        )
        for (r, c) in wall_coords
    ]
    if obstacles:
        db.bulk_save_objects(obstacles)


def _create_hospital_building(db: Session, admin_id: int) -> Building:
    b = Building(
        name="Metro General Hospital",
        code="BLD-MGH-01",
        building_type="hospital",
        address="420 Medical Center Blvd, Sector 4",
        description="2-floor acute care wing with ICU, surgical corridors, stairwells, accessible elevator, and 3 emergency exits.",
        grid_rows=18,
        grid_cols=24,
        num_floors=2,
        created_by=admin_id,
    )
    db.add(b)
    db.flush()

    ap1 = AssemblyPoint(
        building_id=b.id,
        name="North Triage Courtyard",
        capacity=80,
        current_count=0,
        zone_label="North Courtyard",
        notes="Primary medical triage and wheelchair staging area",
    )
    ap2 = AssemblyPoint(
        building_id=b.id,
        name="East Helipad Perimeter",
        capacity=100,
        current_count=0,
        zone_label="East Plaza",
        notes="Secondary clear zone away from oxygen storage",
    )
    db.add_all([ap1, ap2])
    db.flush()

    f1 = Floor(building_id=b.id, floor_number=1, name="Floor 1 - Emergency & Diagnostics", rows=18, cols=24)
    f2 = Floor(building_id=b.id, floor_number=2, name="Floor 2 - ICU & Surgical Wards", rows=18, cols=24)
    db.add_all([f1, f2])
    db.flush()

    # Create structured room walls with doorways
    def build_walls(rows: int, cols: int) -> set[tuple[int, int]]:
        walls: set[tuple[int, int]] = set()
        # Perimeter walls
        for r in range(rows):
            walls.add((r, 0))
            walls.add((r, cols - 1))
        for c in range(cols):
            walls.add((0, c))
            walls.add((rows - 1, c))
        # Upper ward partitions (rows 1..6) with doors at r=6
        for r in range(1, 7):
            for c in (7, 15):
                if r not in (3,):
                    walls.add((r, c))
        for c in range(1, cols - 1):
            if c not in (4, 11, 19):
                walls.add((6, c))
        # Lower ward partitions (rows 11..16) with doors at r=11
        for r in range(11, 17):
            for c in (8, 16):
                walls.add((r, c))
        for c in range(1, cols - 1):
            if c not in (4, 12, 20):
                walls.add((11, c))
        # Central pillar/equipment blocks
        for rc in [(8, 10), (9, 10), (8, 13), (9, 13)]:
            walls.add(rc)
        return walls

    f1_walls = build_walls(18, 24)
    f2_walls = build_walls(18, 24)

    # Exits on Floor 1 (remove perimeter walls at exit positions)
    exits_data = [
        ("Main ER Exit", f1.id, 0, 11, 30, True, ap1.id),
        ("West Ambulance Bay", f1.id, 9, 0, 25, True, ap1.id),
        ("East Garden Exit", f1.id, 9, 23, 35, True, ap2.id),
    ]
    f1_exit_coords = {(r, c) for (_, _, r, c, _, _, _) in exits_data}
    f1_walls -= f1_exit_coords

    # Stairs and Elevator connecting Floor 1 <-> Floor 2
    # Stairs at (2, 21) and (15, 2); Elevator at (8, 2)
    f1_stairs = [(2, 21, 2), (15, 2, 2)]
    f2_stairs = [(2, 21, 1), (15, 2, 1)]
    f1_elev = [(8, 2, 2)]
    f2_elev = [(8, 2, 1)]

    _populate_floor_cells(db, f1, f1_walls, f1_stairs, f1_elev, f1_exit_coords)
    _populate_floor_cells(db, f2, f2_walls, f2_stairs, f2_elev, set())

    for name, fl_id, r, c, cap, acc, ap_id in exits_data:
        db.add(
            Exit(
                building_id=b.id,
                floor_id=fl_id,
                assembly_point_id=ap_id,
                name=name,
                row=r,
                col=c,
                capacity=cap,
                current_load=0,
                is_accessible=acc,
                is_blocked=False,
                status="open",
            )
        )

    # People across both floors
    people_specs = [
        ("MGH-P01", "Eleanor Vance", f2.id, 3, 3, "wheelchair", True, "Post-op mobility support"),
        ("MGH-P02", "Marcus Thorne", f2.id, 4, 11, "injured", True, "Leg fracture - stretcher/assist"),
        ("MGH-P03", "Clara Chen", f2.id, 13, 4, "disabled", True, "Visual impairment - guide needed"),
        ("MGH-P04", "Arthur Pendelton", f2.id, 14, 12, "elderly", False, "Cardiac monitoring"),
        ("MGH-P05", "Maya Lin", f2.id, 9, 17, "women", False, "Maternity ward nurse"),
        ("MGH-P06", "Leo Alvarez", f2.id, 14, 20, "child", True, "Pediatric patient"),
        ("MGH-P07", "Dr. Samira Patel", f2.id, 8, 7, "standard", False, "On-duty surgeon"),
        ("MGH-P08", "Grace Kim", f1.id, 3, 4, "elderly", True, "Dialysis outpatient"),
        ("MGH-P09", "Noah Brooks", f1.id, 14, 5, "disabled", True, "Uses motorized scooter"),
        ("MGH-P10", "Sofia Rossi", f1.id, 13, 19, "women", False, "Triage nurse"),
        ("MGH-P11", "Liam O'Connor", f1.id, 4, 18, "standard", False, "Lab technician"),
        ("MGH-P12", "Ava Morales", f1.id, 8, 15, "standard", False, "Reception coordinator"),
    ]

    for code, name, fl_id, r, c, cat, assist, notes in people_specs:
        tier, score = compute_initial_priority(cat, assist)
        db.add(
            Person(
                building_id=b.id,
                floor_id=fl_id,
                person_code=code,
                name=name,
                mobility_category=cat,
                assistance_required=assist,
                medical_notes=notes,
                priority_tier=tier,
                priority_score=score,
                row=r,
                col=c,
                start_row=r,
                start_col=c,
                start_floor_id=fl_id,
                evacuation_status="waiting",
                qr_token=f"EVAC-{code}-{uuid.uuid4().hex[:8].upper()}",
            )
        )

    # Sensors
    sensors_specs = [
        ("MGH-SMK-F2-01", "smoke", f2.id, 3, 18, "obscuration%/m", 12.0, 18.4, "alert"),
        ("MGH-TMP-F2-02", "temperature", f2.id, 4, 19, "°C", 55.0, 68.5, "alert"),
        ("MGH-GAS-F2-03", "gas", f2.id, 9, 12, "ppm", 35.0, 14.2, "online"),
        ("MGH-SMK-F1-01", "smoke", f1.id, 8, 11, "obscuration%/m", 12.0, 2.1, "online"),
        ("MGH-WTR-F1-02", "water_level", f1.id, 14, 10, "cm", 15.0, 0.5, "online"),
        ("MGH-MOT-F1-03", "motion", f1.id, 2, 11, "ppl/min", 40.0, 9.0, "online"),
    ]
    for code, stype, fl_id, r, c, unit, thresh, val, status in sensors_specs:
        s = Sensor(
            building_id=b.id,
            floor_id=fl_id,
            sensor_code=code,
            sensor_type=stype,
            row=r,
            col=c,
            unit=unit,
            threshold=thresh,
            status=status,
            last_reading=val,
        )
        db.add(s)
        db.flush()
        db.add(SensorReading(sensor_id=s.id, value=val, is_anomaly=(val >= thresh), is_simulated=True))

    # Active simulated fire hazard on Floor 2 near (3, 19)
    affected = [
        {"row": 3, "col": 19, "intensity": 0.85},
        {"row": 3, "col": 18, "intensity": 0.65},
        {"row": 4, "col": 19, "intensity": 0.65},
        {"row": 2, "col": 19, "intensity": 0.55},
        {"row": 3, "col": 20, "intensity": 0.55},
    ]
    h = Hazard(
        building_id=b.id,
        floor_id=f2.id,
        hazard_type="fire",
        severity="high",
        weight=5.0,
        intensity=0.85,
        spread_radius=1.8,
        propagation_rate=0.35,
        origin_row=3,
        origin_col=19,
        affected_cells_json=affected,
        risk_score=74.5,
        is_simulated=True,
        is_active=True,
    )
    db.add(h)
    db.flush()

    # Apply initial risk to Floor 2 cells
    for item in affected:
        cell = (
            db.query(GridCell)
            .filter(GridCell.floor_id == f2.id, GridCell.row == item["row"], GridCell.col == item["col"])
            .first()
        )
        if cell:
            cell.risk_score = round(item["intensity"] * 50.0, 2)
            if item["intensity"] >= 0.82:
                cell.is_blocked = True

    db.add(
        HazardEvent(
            hazard_id=h.id,
            building_id=b.id,
            event_type="detected",
            tick=0,
            intensity=0.85,
            affected_count=len(affected),
            details_json={"note": "Simulated electrical fire in Floor 2 East Surgical Supply", "simulated": True},
        )
    )
    db.add(
        Notification(
            building_id=b.id,
            severity="critical",
            title="Simulated Fire Alert - Floor 2 East Wing",
            message="Smoke & thermal sensors triggered near Floor 2 (Row 3, Col 19). East stairwell (2,21) exposed; rerouting recommended.",
            source="simulation-engine",
        )
    )
    return b


def _create_corporate_building(db: Session, admin_id: int) -> Building:
    b = Building(
        name="Apex Tech Corporate Tower",
        code="BLD-ATC-02",
        building_type="office",
        address="880 Innovation Way, Tech Park",
        description="2-floor modern office complex with open workspaces, server room, dual stairwells, and 3 exits.",
        grid_rows=16,
        grid_cols=20,
        num_floors=2,
        created_by=admin_id,
    )
    db.add(b)
    db.flush()

    ap = AssemblyPoint(
        building_id=b.id,
        name="South Plaza Fountain",
        capacity=120,
        current_count=0,
        zone_label="South Plaza",
        notes="Primary muster station for corporate staff",
    )
    db.add(ap)
    db.flush()

    f1 = Floor(building_id=b.id, floor_number=1, name="Floor 1 - Lobby & Operations", rows=16, cols=20)
    f2 = Floor(building_id=b.id, floor_number=2, name="Floor 2 - Engineering & R&D", rows=16, cols=20)
    db.add_all([f1, f2])
    db.flush()

    def office_walls():
        w = set()
        for r in range(16):
            w.add((r, 0))
            w.add((r, 19))
        for c in range(20):
            w.add((0, c))
            w.add((15, c))
        for r in range(2, 6):
            if r != 4:
                w.add((r, 6))
                w.add((r, 13))
        for c in range(2, 18):
            if c not in (4, 10, 15):
                w.add((10, c))
        return w

    w1 = office_walls()
    w2 = office_walls()
    exits = [
        ("Main Lobby Exit", f1.id, 15, 10, 35, True, ap.id),
        ("West Emergency Door", f1.id, 7, 0, 20, True, ap.id),
        ("East Loading Exit", f1.id, 7, 19, 25, False, ap.id),
    ]
    exit_coords = {(r, c) for (_, _, r, c, _, _, _) in exits}
    w1 -= exit_coords

    _populate_floor_cells(db, f1, w1, [(2, 17, 2), (13, 2, 2)], [(7, 17, 2)], exit_coords)
    _populate_floor_cells(db, f2, w2, [(2, 17, 1), (13, 2, 1)], [(7, 17, 1)], set())

    for name, fl_id, r, c, cap, acc, ap_id in exits:
        db.add(
            Exit(
                building_id=b.id,
                floor_id=fl_id,
                assembly_point_id=ap_id,
                name=name,
                row=r,
                col=c,
                capacity=cap,
                is_accessible=acc,
                status="open",
            )
        )

    occ = [
        ("ATC-P01", "Hannah Sterling", f2.id, 3, 3, "wheelchair", True, "Accessibility desk"),
        ("ATC-P02", "Rajesh Kapoor", f2.id, 4, 10, "elderly", False, "Principal architect"),
        ("ATC-P03", "Elena Rostova", f2.id, 12, 5, "women", False, "Security lead"),
        ("ATC-P04", "David Park", f2.id, 12, 14, "standard", False, "DevOps engineer"),
        ("ATC-P05", "Chloe Bennett", f1.id, 4, 4, "disabled", True, "Hearing impairment"),
        ("ATC-P06", "Omar Hassan", f1.id, 6, 11, "standard", False, "Facilities manager"),
        ("ATC-P07", "Nadia Kowalski", f1.id, 12, 12, "women", False, "HR specialist"),
        ("ATC-P08", "Ethan Wright", f1.id, 8, 15, "standard", False, "IT support"),
    ]
    for code, name, fl_id, r, c, cat, assist, notes in occ:
        tier, score = compute_initial_priority(cat, assist)
        db.add(
            Person(
                building_id=b.id,
                floor_id=fl_id,
                person_code=code,
                name=name,
                mobility_category=cat,
                assistance_required=assist,
                medical_notes=notes,
                priority_tier=tier,
                priority_score=score,
                row=r,
                col=c,
                start_row=r,
                start_col=c,
                start_floor_id=fl_id,
                evacuation_status="waiting",
                qr_token=f"EVAC-{code}-{uuid.uuid4().hex[:8].upper()}",
            )
        )

    s1 = Sensor(
        building_id=b.id,
        floor_id=f1.id,
        sensor_code="ATC-GAS-F1-01",
        sensor_type="gas",
        row=7,
        col=8,
        unit="ppm",
        threshold=30.0,
        status="online",
        last_reading=4.2,
    )
    s2 = Sensor(
        building_id=b.id,
        floor_id=f2.id,
        sensor_code="ATC-SMK-F2-01",
        sensor_type="smoke",
        row=6,
        col=10,
        unit="obscuration%/m",
        threshold=12.0,
        status="online",
        last_reading=1.8,
    )
    db.add_all([s1, s2])
    db.flush()
    db.add(SensorReading(sensor_id=s1.id, value=4.2, is_anomaly=False, is_simulated=True))
    db.add(SensorReading(sensor_id=s2.id, value=1.8, is_anomaly=False, is_simulated=True))
    return b


def seed_database(db: Session) -> None:
    if db.query(Role).count() > 0:
        return

    admin_role = Role(name="admin", description="Full system administrator with configuration and user control")
    coord_role = Role(name="coordinator", description="Emergency coordinator managing live evacuations and overrides")
    resp_role = Role(name="responder", description="First responder viewing routes and assisting occupants")
    viewer_role = Role(name="viewer", description="Read-only observer")
    db.add_all([admin_role, coord_role, resp_role, viewer_role])
    db.flush()

    admin_user = User(
        email="admin@evacuation.ai",
        full_name="System Administrator",
        hashed_password=hash_password("Admin@123"),
        role_id=admin_role.id,
        is_active=True,
    )
    coord_user = User(
        email="coordinator@evacuation.ai",
        full_name="Emergency Coordinator",
        hashed_password=hash_password("Coord@123"),
        role_id=coord_role.id,
        is_active=True,
    )
    db.add_all([admin_user, coord_user])
    db.flush()

    configs = [
        SystemConfig(config_key="hazard_weights", config_value_json=DEFAULT_HAZARD_WEIGHTS, updated_by=admin_user.id),
        SystemConfig(config_key="priority_config", config_value_json=DEFAULT_PRIORITY_CONFIG, updated_by=admin_user.id),
        SystemConfig(config_key="notification_preferences", config_value_json=DEFAULT_NOTIFICATION_PREFS, updated_by=admin_user.id),
        SystemConfig(config_key="sensor_settings", config_value_json=DEFAULT_SENSOR_SETTINGS, updated_by=admin_user.id),
    ]
    db.add_all(configs)
    db.flush()

    _create_hospital_building(db, admin_user.id)
    _create_corporate_building(db, admin_user.id)
    db.commit()
