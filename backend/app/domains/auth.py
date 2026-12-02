from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, get_current_claims, verify_password
from app.db.models import User
from app.db.session import get_db

router = APIRouter(prefix="/auth", tags=["Auth & Users"])


class LoginRequest(BaseModel):
    login_id: str
    password: str


class DemoUserOut(BaseModel):
    login_id: str
    full_name: str
    role: str
    designation: str
    branch: str


@router.post("/login")
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> dict[str, Any]:
    user = await db.scalar(select(User).where(User.login_id == payload.login_id))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid login_id or password",
        )
    token = create_access_token(
        subject=str(user.id),
        extra_claims={
            "login_id": user.login_id,
            "full_name": user.full_name,
            "role": user.role,
            "branch": user.branch,
            "brand": user.brand,
            "designation": user.designation,
        },
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "login_id": user.login_id,
            "full_name": user.full_name,
            "role": user.role,
            "designation": user.designation,
            "branch": user.branch,
            "brand": user.brand,
        },
    }


@router.get("/me")
async def me(claims: dict[str, Any] = Depends(get_current_claims)) -> dict[str, Any]:
    return claims


@router.get("/demo-users", response_model=list[DemoUserOut])
async def list_demo_users(db: AsyncSession = Depends(get_db)) -> list[DemoUserOut]:
    users = (await db.scalars(select(User).order_by(User.id))).all()
    return [
        DemoUserOut(
            login_id=u.login_id,
            full_name=u.full_name,
            role=u.role,
            designation=u.designation,
            branch=u.branch,
        )
        for u in users
    ]
