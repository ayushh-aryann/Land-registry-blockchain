from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.models.database import get_db
from backend.models.user import User
from backend.utils.auth import create_jwt, hash_password, verify_password
from backend.utils.did_generator import generate_did

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=6)
    role: str = Field("citizen")  # citizen|registrar|auditor|admin


class LoginIn(BaseModel):
    username: str
    password: str


@router.post("/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter_by(username=body.username).first():
        raise HTTPException(status_code=409, detail="username already exists")
    if body.role not in ("citizen", "registrar", "auditor", "admin"):
        raise HTTPException(status_code=400, detail="invalid role")
    user = User(
        username=body.username,
        password_hash=hash_password(body.password),
        role=body.role,
        did=generate_did(body.username),
    )
    db.add(user); db.commit(); db.refresh(user)
    return {"user": user.to_public(), "token": create_jwt(user)}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(username=body.username).first()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="invalid credentials")
    return {"user": user.to_public(), "token": create_jwt(user)}
