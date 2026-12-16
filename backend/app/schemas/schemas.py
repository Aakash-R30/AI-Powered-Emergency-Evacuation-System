from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(default="coordinator")


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Buildings & Floors ---
class BuildingCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    code: Optional[str] = None
    building_type: str = Field(default="office")
    address: str = ""
    description: str = ""
    grid_rows: int = Field(default=16, ge=5, le=100)
    grid_cols: int = Field(default=20, ge=5, le=100)
    num_floors: int = Field(default=1, ge=1, le=10)


class BuildingUpdate(BaseModel):
    name: Optional[str] = None
    building_type: Optional[str] = None
    address: Optional[str] = None
    description: Optional[str] = None


class FloorCreate(BaseModel):
    floor_number: int = Field(..., ge=1, le=50)
    name: str = Field(..., min_length=1, max_length=100)
    rows: int = Field(default=16, ge=5, le=100)
    cols: int = Field(default=20, ge=5, le=100)


class CellEditItem(BaseModel):
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)
    cell_type: str = Field(..., pattern="^(walkable|wall|obstacle|exit|stairs|elevator)$")
    connector_target_floor: Optional[int] = None
    exit_name: Optional[str] = None
    exit_capacity: Optional[int] = 25
    exit_accessible: Optional[bool] = True


class FloorGridUpdate(BaseModel):
    edits: List[CellEditItem]


class ExitCreate(BaseModel):
    floor_id: int
    name: str
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)
    capacity: int = Field(default=25, ge=1)
    is_accessible: bool = True
    assembly_point_id: Optional[int] = None


class ExitUpdate(BaseModel):
    is_blocked: Optional[bool] = None
    capacity: Optional[int] = None
    is_accessible: Optional[bool] = None
    status: Optional[str] = None


class AssemblyPointCreate(BaseModel):
    building_id: int
    name: str
    capacity: int = Field(default=100, ge=1)
    zone_label: str = "Main Plaza"
    notes: str = ""


# --- People ---
class PersonCreate(BaseModel):
    building_id: int
    floor_id: int
    name: str = Field(..., min_length=1, max_length=120)
    mobility_category: str = Field(
        default="standard",
        pattern="^(disabled|wheelchair|injured|elderly|child|women|standard)$",
    )
    assistance_required: bool = False
    medical_notes: str = ""
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)


class PersonUpdate(BaseModel):
    floor_id: Optional[int] = None
    row: Optional[int] = None
    col: Optional[int] = None
    mobility_category: Optional[str] = None
    assistance_required: Optional[bool] = None
    medical_notes: Optional[str] = None
    evacuation_status: Optional[str] = None
    priority_override: Optional[int] = Field(default=None, ge=1, le=4)


# --- Hazards ---
class HazardCreate(BaseModel):
    building_id: int
    floor_id: int
    hazard_type: str = Field(
        ...,
        pattern="^(fire|flood|earthquake|gas_leakage|blackout|chemical_spill)$",
    )
    severity: str = Field(default="high", pattern="^(low|medium|high|critical)$")
    intensity: float = Field(default=0.7, ge=0.1, le=1.0)
    spread_radius: float = Field(default=2.0, ge=0.5, le=20.0)
    propagation_rate: float = Field(default=0.35, ge=0.05, le=2.0)
    origin_row: int = Field(..., ge=0)
    origin_col: int = Field(..., ge=0)
    is_simulated: bool = True


class HazardUpdate(BaseModel):
    severity: Optional[str] = None
    intensity: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    spread_radius: Optional[float] = Field(default=None, ge=0.5, le=30.0)
    propagation_rate: Optional[float] = None
    is_active: Optional[bool] = None


class HazardSimulateRequest(BaseModel):
    building_id: int
    steps: int = Field(default=1, ge=1, le=15)
    speed_multiplier: float = Field(default=1.0, ge=0.25, le=5.0)


# --- Evacuation ---
class EvacuationStartRequest(BaseModel):
    building_id: int
    algorithm: str = Field(default="astar", pattern="^(bfs|dijkstra|astar)$")


class EvacuationCalculateRequest(BaseModel):
    building_id: int
    algorithm: str = Field(default="astar", pattern="^(bfs|dijkstra|astar)$")


class EvacuationStepRequest(BaseModel):
    building_id: int
    steps: int = Field(default=1, ge=1, le=10)
    speed_multiplier: float = Field(default=1.0, ge=0.25, le=5.0)
    advance_hazards: bool = True


class EvacuationCompleteRequest(BaseModel):
    building_id: int


# --- Sensors ---
class SensorCreate(BaseModel):
    building_id: int
    floor_id: int
    sensor_type: str = Field(..., pattern="^(smoke|temperature|gas|water_level|motion)$")
    row: int = Field(..., ge=0)
    col: int = Field(..., ge=0)
    unit: str = "ppm"
    threshold: float = 35.0


class SensorReadingCreate(BaseModel):
    sensor_id: int
    value: float
    is_simulated: bool = False


# --- AI ---
class RiskPredictRequest(BaseModel):
    hazard_type: str = Field(..., pattern="^(fire|flood|earthquake|gas_leakage|blackout|chemical_spill)$")
    intensity: float = Field(..., ge=0.0, le=1.0)
    distance_from_source: float = Field(..., ge=0.0, le=100.0)
    time_since_detection_min: float = Field(default=2.0, ge=0.0)
    ventilation_index: float = Field(default=0.5, ge=0.0, le=1.0)
    temperature_delta_c: float = Field(default=15.0, ge=0.0)
    local_crowd_density: int = Field(default=2, ge=0)
    model_choice: str = Field(default="best", pattern="^(best|random_forest|gradient_boosting)$")


class RouteRecommendRequest(BaseModel):
    building_id: int
    person_id: int
    max_risk_score: float = 150.0
    require_accessible: Optional[bool] = None


class AssistantQueryRequest(BaseModel):
    building_id: int
    question: str = Field(..., min_length=2, max_length=600)


# --- Settings ---
class ConfigUpdateRequest(BaseModel):
    config_value: Dict[str, Any]
