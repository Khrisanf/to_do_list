from sqlalchemy.orm import Session

from app import models, schemas


def create_user(db: Session, user_in: schemas.UserCreate, hashed_password: str, token: str) -> models.User:
    # Создаём ORM-сущность пользователя из входного DTO + уже подготовленных derived-полей (hash, token)
    user = models.User(
        username=user_in.username,
        full_name=user_in.full_name,
        hashed_password=hashed_password,
        token=token,
    )
    # Добавляем в Unit of Work и фиксируем транзакцию
    db.add(user)
    db.commit()
    # Обновляем объект из БД
    db.refresh(user)
    return user


def get_user_by_username(db: Session, username: str) -> models.User | None:
    # Поиск пользователя по username; возвращаем первого найденного или None
    return db.query(models.User).filter(models.User.username == username).first()


def get_user_by_id(db: Session, user_id: int) -> models.User | None:
    # Поиск пользователя по первичному ключу; None, если записи нет
    return db.query(models.User).filter(models.User.id == user_id).first()


def create_task(db: Session, task_in: schemas.TaskCreate) -> models.Task:
    # Создаём задачу, распаковывая поля из Pydantic-модели в ORM-модель
    task = models.Task(**task_in.model_dump())
    # Сохраняем задачу в БД и возвращаем уже “актуальный” ORM-объект
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def get_task(db: Session, task_id: int) -> models.Task | None:
    # Получение задачи по id; None, если не найдена
    return db.query(models.Task).filter(models.Task.id == task_id).first()


def list_tasks(
    db: Session,
    status: models.TaskStatus | None = None,
    topic: str | None = None,
    assignee_id: int | None = None,
    search: str | None = None,
) -> list[models.Task]:
    # Базовый запрос, дальше наращиваем фильтры только если параметр передан
    query = db.query(models.Task)

    # Фильтр по статусу (если задан)
    if status:
        query = query.filter(models.Task.status == status)

    # Фильтр по теме/категории (если задана)
    if topic:
        query = query.filter(models.Task.topic == topic)

    # Фильтр по исполнителю (если задан)
    if assignee_id:
        query = query.filter(models.Task.assignee_id == assignee_id)

    # Поиск по части заголовка, case-insensitive (ILIKE)
    if search:
        query = query.filter(models.Task.title.ilike(f"%{search}%"))

    # Сортировка: новые задачи первыми
    return query.order_by(models.Task.created_at.desc()).all()


def update_task(db: Session, task: models.Task, task_in: schemas.TaskUpdate) -> models.Task:
    # Частичное обновление: берём только те поля, которые реально пришли
    data = task_in.model_dump(exclude_unset=True)

    # Проставляем изменения в существующую ORM-сущность
    for key, value in data.items():
        setattr(task, key, value)

    # Сохраняем изменения и обновляем объект из БД
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def delete_task(db: Session, task: models.Task) -> None:
    # Удаление сущности + фиксация транзакции
    db.delete(task)
    db.commit()
