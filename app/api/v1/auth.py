from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import TokenResponse, UserLogin, UserRead, UserRegister


router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegister,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    if not payload.risk_acknowledged or not payload.terms_accepted:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先阅读并勾选风险提示和相关协议")

    existing = db.scalar(
        select(User).where(or_(User.email == payload.email, User.username == payload.username))
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="邮箱或用户名已存在")

    now = datetime.now(timezone.utc)
    user = User(
        email=payload.email.lower(),
        username=payload.username,
        password_hash=hash_password(payload.password),
        risk_acknowledged=True,
        risk_acknowledged_at=now,
        risk_acknowledged_ip=request.client.host if request.client else None,
        terms_accepted=True,
        terms_accepted_at=now,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(str(user.id))
    return TokenResponse(access_token=token, user=UserRead.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(
    payload: UserLogin,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    account = payload.account.lower()
    user = db.scalar(select(User).where(or_(User.email == account, User.username == payload.account)))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="账号或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已被禁用，请联系管理员")

    now = datetime.now(timezone.utc)
    user.last_login_at = now
    session_id = None
    if not user.is_admin:
        session_id = secrets.token_urlsafe(32)
        user.active_session_id = session_id
        user.active_login_ip = request.client.host if request.client else None
        user.active_user_agent = request.headers.get("user-agent", "")[:255] or None
        user.active_login_at = now
    db.commit()
    db.refresh(user)
    token = create_access_token(str(user.id), session_id=session_id)
    return TokenResponse(access_token=token, user=UserRead.model_validate(user))


@router.get("/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    if not current_user.is_admin:
        current_user.active_session_id = None
        current_user.active_login_ip = None
        current_user.active_user_agent = None
        current_user.active_login_at = None
        db.commit()
