"""
Сервисный слой модуля аутентификации и управления пользователями.

Реализует бизнес-логику регистрации, авторизации и создания
профиля организатора. Не зависит от HTTP-слоя.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.modules.auth.models import Organizer, User, UserRole
from app.modules.auth.schemas import OrganizerCreate, UserCreate


class AuthService:
    """
    Сервис аутентификации и управления пользователями.

    Attributes:
        db: Асинхронная сессия SQLAlchemy.
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_email(self, email: str) -> User | None:
        """
        Ищет пользователя по email.

        Args:
            email: Email для поиска.

        Returns:
            Объект User или None, если не найден.
        """
        result = await self.db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def register(self, data: UserCreate) -> User:
        """
        Регистрирует нового пользователя.

        Хеширует пароль алгоритмом bcrypt перед сохранением.

        Args:
            data: Данные регистрации (name, email, password).

        Returns:
            Созданный объект User.

        Raises:
            HTTPException(409): Если email уже зарегистрирован.
        """
        from fastapi import HTTPException, status

        if await self.get_by_email(data.email):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

        user = User(
            name=data.name,
            email=data.email,
            password_hash=hash_password(data.password),
            role=UserRole.participant,
        )
        self.db.add(user)
        await self.db.commit()
        await self.db.refresh(user)
        return user

    async def login(self, email: str, password: str) -> str:
        """
        Аутентифицирует пользователя и выдаёт JWT access-токен.

        Args:
            email: Email пользователя.
            password: Пароль в открытом виде.

        Returns:
            Подписанный JWT access-токен.

        Raises:
            HTTPException(401): Если учётные данные неверны.
        """
        from fastapi import HTTPException, status

        user = await self.get_by_email(email)
        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
            )
        return create_access_token(user.id, extra={"role": user.role})

    async def create_organizer_profile(self, user: User, data: OrganizerCreate) -> Organizer:
        """
        Создаёт профиль организатора и повышает роль пользователя до organizer.

        Args:
            user: Текущий авторизованный пользователь.
            data: Данные профиля (display_name, organization).

        Returns:
            Созданный объект Organizer.

        Raises:
            HTTPException(409): Если профиль организатора уже существует.
        """
        from fastapi import HTTPException, status

        result = await self.db.execute(select(Organizer).where(Organizer.user_id == user.id))
        if result.scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Organizer profile already exists")

        user.role = UserRole.organizer
        profile = Organizer(user_id=user.id, display_name=data.display_name, organization=data.organization)
        self.db.add(profile)
        await self.db.commit()
        await self.db.refresh(profile)
        return profile
