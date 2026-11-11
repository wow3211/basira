from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


def _clean_name(value: str) -> str:
    value = " ".join(value.split())
    if not value:
        raise ValueError("Name is required")
    return value


class UserRegister(BaseModel):
    # The same rules as the registration form, enforced on the server too:
    # the browser check alone can be skipped by calling the API directly.
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    _name = field_validator("full_name")(_clean_name)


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

    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr
    role: UserRole = UserRole.user
    password: str = Field(min_length=8, max_length=128)

    _name = field_validator("full_name")(_clean_name)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
