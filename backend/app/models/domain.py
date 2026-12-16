from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False, index=True)
    description = Column(String(255), default="")

    users = relationship("User", back_populates="role")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    role = relationship("Role", back_populates="users")
    audit_logs = relationship("AuditLog", back_populates="user")


class Building(Base):
    __tablename__ = "buildings"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False, index=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    building_type = Column(String(60), default="office", nullable=False)
    address = Column(String(255), default="")
    description = Column(Text, default="")
    grid_rows = Column(Integer, default=20, nullable=False)
    grid_cols = Column(Integer, default=20, nullable=False)
    num_floors = Column(Integer, default=1, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    floors = relationship("Floor", back_populates="building", cascade="all, delete-orphan", order_by="Floor.floor_number")
    exits = relationship("Exit", back_populates="building", cascade="all, delete-orphan")
    assembly_points = relationship("AssemblyPoint", back_populates="building", cascade="all, delete-orphan")
    people = relationship("Person", back_populates="building", cascade="all, delete-orphan")
    hazards = relationship("Hazard", back_populates="building", cascade="all, delete-orphan")
    sensors = relationship("Sensor", back_populates="building", cascade="all, delete-orphan")
    sessions = relationship("EvacuationSession", back_populates="building", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="building", cascade="all, delete-orphan")


class Floor(Base):
    __tablename__ = "floors"
    __table_args__ = (UniqueConstraint("building_id", "floor_number", name="uq_building_floor_num"),)

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    floor_number = Column(Integer, nullable=False)
    name = Column(String(100), nullable=False)
    rows = Column(Integer, default=20, nullable=False)
    cols = Column(Integer, default=20, nullable=False)

    building = relationship("Building", back_populates="floors")
    cells = relationship("GridCell", back_populates="floor", cascade="all, delete-orphan")
    obstacles = relationship("Obstacle", back_populates="floor", cascade="all, delete-orphan")
    exits = relationship("Exit", back_populates="floor", cascade="all, delete-orphan")


class GridCell(Base):
    __tablename__ = "grid_cells"
    __table_args__ = (
        UniqueConstraint("floor_id", "row", "col", name="uq_floor_row_col"),
        Index("ix_grid_cell_lookup", "floor_id", "row", "col"),
    )

    id = Column(Integer, primary_key=True, index=True)
    floor_id = Column(Integer, ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True)
    row = Column(Integer, nullable=False)
    col = Column(Integer, nullable=False)
    cell_type = Column(String(30), default="walkable", nullable=False)  # walkable, wall, obstacle, exit, stairs, elevator
    risk_score = Column(Float, default=0.0, nullable=False)
    crowd_count = Column(Integer, default=0, nullable=False)
    is_blocked = Column(Boolean, default=False, nullable=False)
    connector_target_floor = Column(Integer, nullable=True)  # for stairs / elevator linking floors

    floor = relationship("Floor", back_populates="cells")


class AssemblyPoint(Base):
    __tablename__ = "assembly_points"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    capacity = Column(Integer, default=100, nullable=False)
    current_count = Column(Integer, default=0, nullable=False)
    zone_label = Column(String(60), default="North Courtyard")
    notes = Column(String(255), default="")

    building = relationship("Building", back_populates="assembly_points")
    exits = relationship("Exit", back_populates="assembly_point")


class Exit(Base):
    __tablename__ = "exits"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    floor_id = Column(Integer, ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True)
    assembly_point_id = Column(Integer, ForeignKey("assembly_points.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(100), nullable=False)
    row = Column(Integer, nullable=False)
    col = Column(Integer, nullable=False)
    capacity = Column(Integer, default=25, nullable=False)
    current_load = Column(Integer, default=0, nullable=False)
    is_accessible = Column(Boolean, default=True, nullable=False)
    is_blocked = Column(Boolean, default=False, nullable=False)
    status = Column(String(30), default="open", nullable=False)  # open, congested, blocked

    building = relationship("Building", back_populates="exits")
    floor = relationship("Floor", back_populates="exits")
    assembly_point = relationship("AssemblyPoint", back_populates="exits")


class Obstacle(Base):
    __tablename__ = "obstacles"

    id = Column(Integer, primary_key=True, index=True)
    floor_id = Column(Integer, ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True)
    row = Column(Integer, nullable=False)
    col = Column(Integer, nullable=False)
    obstacle_type = Column(String(40), default="wall", nullable=False)  # wall, furniture, debris, locked_door
    is_dynamic = Column(Boolean, default=False, nullable=False)
    description = Column(String(255), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    floor = relationship("Floor", back_populates="obstacles")


class Person(Base):
    __tablename__ = "people"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    floor_id = Column(Integer, ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True)
    person_code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    mobility_category = Column(String(40), default="standard", nullable=False)
    # Categories: disabled, wheelchair, injured, elderly, child, women, standard
    assistance_required = Column(Boolean, default=False, nullable=False)
    medical_notes = Column(String(255), default="")
    priority_tier = Column(Integer, default=4, nullable=False)  # 1 (highest) to 4
    priority_score = Column(Float, default=25.0, nullable=False)
    priority_override = Column(Integer, nullable=True)  # coordinator transparent override
    row = Column(Integer, nullable=False)
    col = Column(Integer, nullable=False)
    start_row = Column(Integer, nullable=False)
    start_col = Column(Integer, nullable=False)
    start_floor_id = Column(Integer, nullable=False)
    evacuation_status = Column(String(30), default="waiting", nullable=False)  # waiting, evacuating, assisted, evacuated, trapped
    assigned_exit_id = Column(Integer, ForeignKey("exits.id", ondelete="SET NULL"), nullable=True)
    estimated_evac_time = Column(Float, default=0.0, nullable=False)
    qr_token = Column(String(64), unique=True, nullable=False, index=True)
    checked_in_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    building = relationship("Building", back_populates="people")
    routes = relationship("EvacuationRoute", back_populates="person", cascade="all, delete-orphan")


class EvacuationSession(Base):
    __tablename__ = "evacuation_sessions"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    started_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    algorithm = Column(String(30), default="astar", nullable=False)  # bfs, dijkstra, astar
    status = Column(String(30), default="active", nullable=False)  # idle, active, paused, completed
    total_people = Column(Integer, default=0, nullable=False)
    evacuated_count = Column(Integer, default=0, nullable=False)
    remaining_count = Column(Integer, default=0, nullable=False)
    avg_evac_time = Column(Float, default=0.0, nullable=False)
    performance_score = Column(Float, default=100.0, nullable=False)
    tick_count = Column(Integer, default=0, nullable=False)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    building = relationship("Building", back_populates="sessions")
    routes = relationship("EvacuationRoute", back_populates="session", cascade="all, delete-orphan")
    snapshots = relationship("SimulationHistory", back_populates="session", cascade="all, delete-orphan")
    analytics = relationship("AnalyticsRecord", back_populates="session", cascade="all, delete-orphan")


class EvacuationRoute(Base):
    __tablename__ = "evacuation_routes"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("evacuation_sessions.id", ondelete="CASCADE"), nullable=True, index=True)
    person_id = Column(Integer, ForeignKey("people.id", ondelete="CASCADE"), nullable=False, index=True)
    exit_id = Column(Integer, ForeignKey("exits.id", ondelete="SET NULL"), nullable=True)
    algorithm = Column(String(30), nullable=False)
    path_json = Column(JSON, nullable=False)  # list of {"floor_id": int, "floor_number": int, "row": int, "col": int}
    alternative_path_json = Column(JSON, nullable=True)
    distance = Column(Float, default=0.0, nullable=False)
    estimated_time = Column(Float, default=0.0, nullable=False)
    total_risk = Column(Float, default=0.0, nullable=False)
    nodes_explored = Column(Integer, default=0, nullable=False)
    execution_time_ms = Column(Float, default=0.0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    session = relationship("EvacuationSession", back_populates="routes")
    person = relationship("Person", back_populates="routes")


class Hazard(Base):
    __tablename__ = "hazards"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    floor_id = Column(Integer, ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True)
    hazard_type = Column(String(40), nullable=False)  # fire, flood, earthquake, gas_leakage, blackout, chemical_spill
    severity = Column(String(30), default="high", nullable=False)  # low, medium, high, critical
    weight = Column(Float, default=5.0, nullable=False)
    intensity = Column(Float, default=0.65, nullable=False)  # 0.0 to 1.0
    spread_radius = Column(Float, default=2.0, nullable=False)
    propagation_rate = Column(Float, default=0.35, nullable=False)
    origin_row = Column(Integer, nullable=False)
    origin_col = Column(Integer, nullable=False)
    affected_cells_json = Column(JSON, default=list, nullable=False)  # [{"row": int, "col": int, "intensity": float}]
    risk_score = Column(Float, default=50.0, nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    building = relationship("Building", back_populates="hazards")
    events = relationship("HazardEvent", back_populates="hazard", cascade="all, delete-orphan")


class HazardEvent(Base):
    __tablename__ = "hazard_events"

    id = Column(Integer, primary_key=True, index=True)
    hazard_id = Column(Integer, ForeignKey("hazards.id", ondelete="CASCADE"), nullable=False, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type = Column(String(50), nullable=False)  # detected, propagated, escalated, contained
    tick = Column(Integer, default=0, nullable=False)
    intensity = Column(Float, default=0.5, nullable=False)
    affected_count = Column(Integer, default=1, nullable=False)
    details_json = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    hazard = relationship("Hazard", back_populates="events")


class Sensor(Base):
    __tablename__ = "sensors"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    floor_id = Column(Integer, ForeignKey("floors.id", ondelete="CASCADE"), nullable=False, index=True)
    sensor_code = Column(String(50), unique=True, nullable=False, index=True)
    sensor_type = Column(String(40), nullable=False)  # smoke, temperature, gas, water_level, motion
    row = Column(Integer, nullable=False)
    col = Column(Integer, nullable=False)
    unit = Column(String(20), default="ppm", nullable=False)
    threshold = Column(Float, default=50.0, nullable=False)
    status = Column(String(20), default="online", nullable=False)  # online, alert, offline
    last_reading = Column(Float, default=0.0, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    building = relationship("Building", back_populates="sensors")
    readings = relationship("SensorReading", back_populates="sensor", cascade="all, delete-orphan")


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, index=True)
    sensor_id = Column(Integer, ForeignKey("sensors.id", ondelete="CASCADE"), nullable=False, index=True)
    value = Column(Float, nullable=False)
    is_anomaly = Column(Boolean, default=False, nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    recorded_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    sensor = relationship("Sensor", back_populates="readings")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=True, index=True)
    severity = Column(String(20), default="info", nullable=False)  # info, warning, critical, safe
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    source = Column(String(60), default="system", nullable=False)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    building = relationship("Building", back_populates="notifications")


class SimulationHistory(Base):
    __tablename__ = "simulation_history"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("evacuation_sessions.id", ondelete="CASCADE"), nullable=True, index=True)
    tick = Column(Integer, default=0, nullable=False)
    sim_speed = Column(Float, default=1.0, nullable=False)
    snapshot_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    session = relationship("EvacuationSession", back_populates="snapshots")


class AnalyticsRecord(Base):
    __tablename__ = "analytics_records"

    id = Column(Integer, primary_key=True, index=True)
    building_id = Column(Integer, ForeignKey("buildings.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("evacuation_sessions.id", ondelete="CASCADE"), nullable=True, index=True)
    algorithm = Column(String(30), nullable=False)
    total_evacuated = Column(Integer, default=0, nullable=False)
    avg_evac_time = Column(Float, default=0.0, nullable=False)
    avg_risk_score = Column(Float, default=0.0, nullable=False)
    total_distance = Column(Float, default=0.0, nullable=False)
    nodes_explored = Column(Integer, default=0, nullable=False)
    execution_time_ms = Column(Float, default=0.0, nullable=False)
    exit_utilization_json = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    session = relationship("EvacuationSession", back_populates="analytics")


class SystemConfig(Base):
    __tablename__ = "system_configs"

    id = Column(Integer, primary_key=True, index=True)
    config_key = Column(String(80), unique=True, nullable=False, index=True)
    config_value_json = Column(JSON, nullable=False)
    updated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(80), nullable=False)
    resource_type = Column(String(60), nullable=False)
    resource_id = Column(String(60), nullable=True)
    details_json = Column(JSON, default=dict, nullable=False)
    ip_address = Column(String(60), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="audit_logs")
