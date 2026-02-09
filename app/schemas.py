from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.models import TaskStatus


# ----------- USERS -----------

class UserCreate(BaseModel):
    # Входная схема для регистрации
    username: str = Field(min_length=3, max_length=50)
    full_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    # Входная схема для логина
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=6, max_length=128)


class UserOut(BaseModel):
    # Выходная схема пользователя (пароль/токен не отдаём)
    id: int
    username: str
    full_name: str
    created_at: datetime

    class Config:
        # Разрешаем строить схему из ORM-объектов SQLAlchemy
        from_attributes = True


class TokenOut(BaseModel):
    # Ответ при логине (Bearer token)
    token: str
    token_type: str = "bearer"


# ----------- TASKS -----------

class TaskBase(BaseModel):
    # Общие поля задачи (используются для input/output)
    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = None
    status: TaskStatus = TaskStatus.new
    topic: Optional[str] = Field(default=None, max_length=100)
    assignee_id: Optional[int] = None


class TaskCreate(TaskBase):
    # Входная схема для создания (все поля берём из TaskBase)
    pass


class TaskUpdate(BaseModel):
    # Входная схема для обновления (все поля опциональные => partial update)
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = None
    status: Optional[TaskStatus] = None
    topic: Optional[str] = Field(default=None, max_length=100)
    assignee_id: Optional[int] = None


class TaskOut(TaskBase):
    # Выходная схема задачи (добавляем системные поля)
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        # Разрешаем строить схему из ORM-объектов SQLAlchemy
        from_attributes = True


# ----------- ANALYTICS -----------

class AnalyticsGroup(BaseModel):
    # Одна группа в аналитике: метка + количество задач
    label: str
    count: int


class AnalyticsResponse(BaseModel):
    # Ответ аналитики: по какому полю группировали + итог + данные + опциональный график
    group_by: str
    total: int
    data: list[AnalyticsGroup]
    chart_base64: Optional[str] = None
