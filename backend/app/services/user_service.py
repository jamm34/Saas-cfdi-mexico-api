from fastapi import HTTPException, status

from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.user import UserCreate
from app.core.security import hash_password


def create_user(db: Session, user_data: UserCreate) -> User:

    username = user_data.username.strip()
    email = str(user_data.email).lower()

    # Comprobar si ya existe el usuario o correo
    statement = select(User).where(
        or_(
            User.username == username,
            User.email == email
        )
    )

    existing_user = db.scalar(statement)

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El usuario o correo electrónico ya está registrado"
        )

    # Crear el usuario con la contraseña protegida
    new_user = User(
        username=username,
        email=email,
        password_hash=hash_password(user_data.password),
        is_active=True
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El usuario o correo electrónico ya está registrado"
        )

    return new_user