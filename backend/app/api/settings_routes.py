from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import require_roles
from app.database.session import get_db
from app.models.domain import SystemConfig, User
from app.schemas.schemas import ConfigUpdateRequest
from app.utils.audit import record_audit

router = APIRouter(prefix="/api/settings", tags=["System Configuration"])


@router.get("")
def get_all_settings(db: Session = Depends(get_db)):
    configs = db.query(SystemConfig).all()
    return {c.config_key: c.config_value_json for c in configs}


@router.put("/{config_key}")
def update_setting(
    config_key: str,
    payload: ConfigUpdateRequest,
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    allowed_keys = {"hazard_weights", "priority_config", "notification_preferences", "sensor_settings"}
    if config_key not in allowed_keys:
        raise HTTPException(status_code=400, detail="Unsupported config key")

    cfg = db.query(SystemConfig).filter(SystemConfig.config_key == config_key).first()
    if not cfg:
        cfg = SystemConfig(config_key=config_key, config_value_json=payload.config_value, updated_by=current_user.id)
        db.add(cfg)
    else:
        cfg.config_value_json = payload.config_value
        cfg.updated_by = current_user.id

    db.commit()
    record_audit(db, current_user.id, "CONFIG_UPDATE", "system_config", config_key, payload.config_value)
    return {"config_key": config_key, "config_value": cfg.config_value_json}
