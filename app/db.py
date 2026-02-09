from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from app.config import settings


# Базовый класс для всех ORM-моделей
class Base(DeclarativeBase):
    pass


def get_engine():
    # Engine для подключения к БД (pool_pre_ping помогает переживать “протухшие” коннекты)
    return create_engine(settings.database_url, pool_pre_ping=True)


# Фабрика сессий SQLAlchemy для работы с БД в запросах
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())


def get_db():
    # FastAPI dependency: выдаёт сессию на запрос и гарантированно закрывает её в конце
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
