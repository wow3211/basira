from datetime import datetime

from pydantic import BaseModel, EmailStr, ConfigDict

from app.models.user import UserRole


class UserRegister(BaseModel):
    full_name: str
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: EmailStr
    role: UserRole
    registration_date: datetime


class UserCreateByAdmin(BaseModel):
    """Backs UC07 - Add User: an admin creates an account (with a role) on
    behalf of someone else, distinct from public self-registration."""

    full_name: str
    email: EmailStr
    role: UserRole = UserRole.user
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
