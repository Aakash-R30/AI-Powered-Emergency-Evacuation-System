import random
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import Notification, Sensor, SensorReading, User
from app.schemas.schemas import SensorCreate, SensorReadingCreate
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/sensors", tags=["IoT Sensors"])


@router.get("")
def list_sensors(building_id: int = Query(...), db: Session = Depends(get_db)):
    sensors = db.query(Sensor).filter(Sensor.building_id == building_id).order_by(Sensor.id.asc()).all()
    return [
        {
            "id": s.id,
            "building_id": s.building_id,
            "floor_id": s.floor_id,
            "sensor_code": s.sensor_code,
            "sensor_type": s.sensor_type,
            "row": s.row,
            "col": s.col,
            "unit": s.unit,
            "threshold": s.threshold,
            "status": s.status,
            "last_reading": s.last_reading,
            "updated_at": s.updated_at,
        }
        for s in sensors
    ]


@router.post("")
def create_sensor(
    payload: SensorCreate,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    code = f"SNS-{payload.sensor_type[:3].upper()}-{uuid.uuid4().hex[:5].upper()}"
    s = Sensor(
        building_id=payload.building_id,
        floor_id=payload.floor_id,
        sensor_code=code,
        sensor_type=payload.sensor_type,
        row=payload.row,
        col=payload.col,
        unit=payload.unit,
        threshold=payload.threshold,
        status="online",
        last_reading=0.0,
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": s.id, "sensor_code": s.sensor_code}


@router.post("/readings")
async def ingest_sensor_reading(payload: SensorReadingCreate, db: Session = Depends(get_db)):
    s = db.query(Sensor).filter(Sensor.id == payload.sensor_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Sensor not found")

    is_anomaly = payload.value >= s.threshold
    s.last_reading = round(payload.value, 2)
    s.status = "alert" if is_anomaly else "online"

    reading = SensorReading(
        sensor_id=s.id,
        value=round(payload.value, 2),
        is_anomaly=is_anomaly,
        is_simulated=payload.is_simulated,
    )
    db.add(reading)

    if is_anomaly:
        db.add(
            Notification(
                building_id=s.building_id,
                severity="critical",
                title=f"Sensor Threshold Exceeded: {s.sensor_code}",
                message=f"{s.sensor_type.replace('_', ' ').title()} sensor at ({s.row},{s.col}) recorded {s.last_reading} {s.unit} (threshold: {s.threshold} {s.unit}). Source: {'Simulated' if payload.is_simulated else 'Hardware API'}.",
                source="iot-sensor-gateway",
            )
        )
    db.commit()

    await ws_manager.broadcast_building(
        s.building_id,
        "sensor_reading",
        {
            "sensor_id": s.id,
            "sensor_code": s.sensor_code,
            "value": s.last_reading,
            "is_anomaly": is_anomaly,
            "is_simulated": payload.is_simulated,
        },
    )
    return {"sensor_id": s.id, "value": s.last_reading, "is_anomaly": is_anomaly, "status": s.status}


@router.post("/simulate/{building_id}")
async def simulate_sensor_tick(building_id: int, db: Session = Depends(get_db)):
    sensors = db.query(Sensor).filter(Sensor.building_id == building_id).all()
    results = []
    for s in sensors:
        # Realistic reading fluctuation; alert sensors hover higher
        if s.status == "alert":
            val = round(s.threshold * random.uniform(1.05, 1.45), 2)
        else:
            val = round(s.threshold * random.uniform(0.08, 0.55), 2)
        is_anom = val >= s.threshold
        s.last_reading = val
        s.status = "alert" if is_anom else "online"
        db.add(SensorReading(sensor_id=s.id, value=val, is_anomaly=is_anom, is_simulated=True))
        results.append({"sensor_code": s.sensor_code, "value": val, "status": s.status})
    db.commit()
    await ws_manager.broadcast_building(building_id, "sensors_simulated", {"readings": results})
    return {"building_id": building_id, "simulated": True, "readings": results}
