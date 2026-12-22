import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, Field, field_validator

from app.db import pool

SECRET = os.environ["JWT_SECRET"]
router = APIRouter(prefix="/api/auth")
bearer = HTTPBearer(auto_error=False)


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def clean_email(cls, value):
        value = value.strip().lower()
        if "@" not in value:
            raise ValueError("invalid email")
        return value

    @field_validator("password")
    @classmethod
    def limit_password(cls, value):
        if len(value.encode()) > 72:  # bcrypt's limit
            raise ValueError("password is too long")
        return value


class Signup(Login):
    password: str = Field(min_length=6)
    name: str = Field(min_length=1, max_length=50)


def session(user):
    payload = {
        "sub": str(user["id"]),
        "exp": datetime.now(timezone.utc) + timedelta(days=7),
    }
    token = jwt.encode(payload, SECRET, algorithm="HS256")
    public = {k: user[k] for k in ("id", "email", "name", "role")}
    return {"token": token, "user": public}


@router.post("/signup")
def signup(body: Signup):
    hashed = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    try:
        with pool.connection() as conn:
            user = conn.execute(
                "insert into users (email, password_hash, name) "
                "values (%s, %s, %s) returning id, email, name, role",
                (body.email, hashed, body.name),
            ).fetchone()
    except UniqueViolation:
        raise HTTPException(409, "Email already registered")
    return session(user)


@router.post("/login")
def login(body: Login):
    with pool.connection() as conn:
        user = conn.execute(
            "select * from users where email = %s", (body.email,)
        ).fetchone()
    if not user or not bcrypt.checkpw(
        body.password.encode(), user["password_hash"].encode()
    ):
        raise HTTPException(401, "Wrong email or password")
    return session(user)


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if creds is None:
        raise HTTPException(401, "Login required")
    try:
        payload = jwt.decode(creds.credentials, SECRET, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Invalid or expired token")
    with pool.connection() as conn:
        user = conn.execute(
            "select id, email, name, role from users where id = %s",
            (int(payload["sub"]),),
        ).fetchone()
    if not user:
        raise HTTPException(401, "User not found")
    return user


def require_admin(user=Depends(current_user)):
    if user["role"] != "admin":
        raise HTTPException(403, "Admins only")
    return user