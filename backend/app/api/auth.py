from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from app.database.session import get_db
from app.models.domain import Role, User
from app.schemas.schemas import TokenResponse, UserLogin, UserOut, UserRegister
from app.utils.audit import record_audit

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role.name if user.role else "viewer",
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered")

    # Prevent unauthenticated self-escalation to admin unless first user
    requested_role = payload.role.lower()
    if requested_role not in ("coordinator", "responder", "viewer"):
        requested_role = "coordinator"

    role = db.query(Role).filter(Role.name == requested_role).first()
    if not role:
        role = Role(name=requested_role, description=f"Role {requested_role}")
        db.add(role)
        db.flush()

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    record_audit(
        db,
        user.id,
        "USER_REGISTER",
        "user",
        str(user.id),
        {"email": user.email, "role": role.name},
        request.client.host if request.client else "",
    )
    token = create_access_token({"sub": str(user.id), "role": role.name})
    return TokenResponse(access_token=token, user=_user_to_out(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    role_name = user.role.name if user.role else "viewer"
    token = create_access_token({"sub": str(user.id), "role": role_name})
    record_audit(
        db,
        user.id,
        "USER_LOGIN",
        "user",
        str(user.id),
        {"email": user.email},
        request.client.host if request.client else "",
    )
    return TokenResponse(access_token=token, user=_user_to_out(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return _user_to_out(current_user)


@router.get("/users")
def list_users(
    current_user: User = Depends(require_roles("admin", "coordinator")),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.id.asc()).all()
    return [_user_to_out(u) for u in users]


@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    role_name: str,
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = db.query(Role).filter(Role.name == role_name.lower()).first()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role name")
    user.role_id = role.id
    db.commit()
    record_audit(db, current_user.id, "ROLE_UPDATE", "user", str(user_id), {"new_role": role.name})
    return _user_to_out(user)
