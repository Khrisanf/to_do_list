import secrets
from datetime import datetime, timedelta

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import User

# Контекст для хэширования/проверки паролей (bcrypt) через passlib
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# HTTP Bearer auth: ожидаем заголовок Authorization: Bearer <token>
security = HTTPBearer()


def hash_password(password: str) -> str:
    # Хэшируем “сырой” пароль перед сохранением в БД
    return pwd_context.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    # Проверяем пароль: сравниваем введённый пароль с сохранённым хэшем
    return pwd_context.verify(password, hashed_password)


def create_token() -> str:
    # Генерируем криптографически стойкий токен (будет выдан пользователю и хранится в БД)
    # token_length берётся из настроек
    return secrets.token_urlsafe(settings.token_length)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
) -> User:
    # Dependency для защищённых эндпоинтов:
    # 1) FastAPI парсит Bearer-токен из заголовка
    # 2) по токену ищем пользователя в БД
    token = credentials.credentials
    user = db.query(User).filter(User.token == token).first()

    # Если токен неизвестен - считаем запрос неавторизованным
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    return user


def token_expiration() -> datetime:
    # Вспомогательная функция: вычисляет момент истечения токена относительно текущего UTC времени
    return datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
