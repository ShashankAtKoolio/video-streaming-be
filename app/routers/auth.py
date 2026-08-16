from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.auth import create_token, get_current_user, hash_password, verify_password
from app.db import get_db
from app.models import User
from app.serializers import user_public

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    name: str = Field(min_length=1, max_length=100)


class LoginBody(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


@router.post("/register", status_code=201)
def register(body: RegisterBody, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail={"error": "Email already registered"})
    user = User(
        id=uuid4().hex[:24],
        email=email,
        password_hash=hash_password(body.password),
        name=body.name,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"user": user_public(user), "token": create_token(user.id, user.email)}


@router.post("/login")
def login(body: LoginBody, db: Session = Depends(get_db)):
    email = body.email.lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail={"error": "Invalid email or password"})
    return {"user": user_public(user), "token": create_token(user.id, user.email)}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"user": user_public(user)}
