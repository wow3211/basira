from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.security import hash_password
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserCreateByAdmin, UserOut

router = APIRouter(prefix="/api/admin/users", tags=["admin-users"])


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def add_user(payload: UserCreateByAdmin, db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    """UC07 - Add User."""
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="User already exists")

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        role=payload.role,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("", response_model=list[UserOut])
def view_all_users(db: Session = Depends(get_db), _admin: User = Depends(require_admin)):
    """UC09 - View All Users."""
    users = db.query(User).all()
    return users


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: str, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """UC08 - Delete User. An admin cannot delete their own account, and the
    last admin account can never be deleted - otherwise nobody could manage
    the system any more."""
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot delete your own account")
    if user.is_admin and db.query(User).filter(User.role == UserRole.admin).count() <= 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The last admin account cannot be deleted")
    db.delete(user)
    db.commit()
