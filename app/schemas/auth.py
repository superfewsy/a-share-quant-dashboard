from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, computed_field


class UserRegister(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    password: str = Field(min_length=8, max_length=128)
    risk_acknowledged: bool = False
    terms_accepted: bool = False


class UserLogin(BaseModel):
    account: str = Field(description="Email or username")
    password: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    is_active: bool
    is_admin: bool
    subscription_expires_at: datetime | None = None
    last_login_at: datetime | None = None
    risk_acknowledged: bool = False
    terms_accepted: bool = False

    @computed_field
    @property
    def role(self) -> str:
        return "admin" if self.is_admin else "user"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead
