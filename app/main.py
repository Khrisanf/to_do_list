from fastapi import Body, Depends, FastAPI, HTTPException, status
from sqlalchemy.orm import Session

from app import analytics, crud, models, schemas
from app.auth import create_token, get_current_user, hash_password, verify_password
from app.db import Base, get_db, get_engine

# Основной объект приложения и витрина API
app = FastAPI(title="Task Tracker")


@app.on_event("startup")
def startup() -> None:
    # На старте поднимаем схему БД
    Base.metadata.create_all(bind=get_engine())


# -------------------- AUTH --------------------

@app.post("/auth/register", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def register(user_in: schemas.UserCreate, db: Session = Depends(get_db)) -> schemas.UserOut:
    # Регистрация: проверяем уникальность username, создаём токен, хэшируем пароль, сохраняем пользователя
    existing = crud.get_user_by_username(db, user_in.username)
    if existing:
        # 400: клиент прислал некорректные данные
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username exists")

    token = create_token()
    user = crud.create_user(db, user_in, hash_password(user_in.password), token)
    return user


@app.post("/auth/login", response_model=schemas.TokenOut)
def login(user_in: schemas.UserLogin, db: Session = Depends(get_db)) -> schemas.TokenOut:
    # Логин: находим пользователя и проверяем пароль; при успехе возвращаем уже выданный токен
    user = crud.get_user_by_username(db, user_in.username)
    if not user or not verify_password(user_in.password, user.hashed_password):
        # 401: неверные креды
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    return schemas.TokenOut(token=user.token)


# -------------------- TASKS --------------------

@app.post("/tasks", response_model=schemas.TaskOut)
def create_task(
    task_in: schemas.TaskCreate,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
) -> schemas.TaskOut:
    # Создание задачи (требует авторизации через зависимость get_current_user; результат пользователя не используем => "_")
    if task_in.assignee_id is not None:
        # Валидация ссылочной целостности: назначаемый исполнитель должен существовать
        assignee = crud.get_user_by_id(db, task_in.assignee_id)
        if not assignee:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignee not found")

    return crud.create_task(db, task_in)


@app.get("/tasks", response_model=list[schemas.TaskOut])
def list_tasks(
    status: models.TaskStatus | None = None,
    topic: str | None = None,
    assignee_id: int | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
) -> list[schemas.TaskOut]:
    # Список задач с фильтрами (все параметры опциональны, фильтрация делегирована в слой crud)
    return crud.list_tasks(db, status=status, topic=topic, assignee_id=assignee_id, search=search)


@app.get("/tasks/analytics", response_model=schemas.AnalyticsResponse)
def task_analytics(
    group_by: str = "status",
    with_chart: bool = False,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
) -> schemas.AnalyticsResponse:
    # Аналитика: группировка задач по полю (например status/topic/assignee и т.п.) + опционально график в base64
    # Явно валидируем group_by, чтобы не допустить “произвольных” полей/ошибок в аналитике
    if group_by not in analytics.GROUP_FIELDS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid group_by")

    # Собираем данные из БД в DataFrame для дальнейших агрегатов
    df = analytics.build_task_dataframe(db)
    # Считаем статистику по группам (count по выбранному измерению)
    grouped = analytics.compute_group_stats(df, group_by)
    # По флагу — строим изображение графика и кодируем в base64 для отдачи клиенту
    chart = analytics.build_chart(grouped, group_by) if with_chart else None

    # Приводим агрегированные строки к DTO-структурам ответа
    return schemas.AnalyticsResponse(
        group_by=group_by,
        total=len(df.index),
        data=[schemas.AnalyticsGroup(label=str(row[group_by]), count=row["count"]) for row in grouped],
        chart_base64=chart,
    )


@app.get("/tasks/{task_id}", response_model=schemas.TaskOut)
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
) -> schemas.TaskOut:
    # Получение одной задачи по id (404, если не найдена)
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


@app.put("/tasks/{task_id}", response_model=schemas.TaskOut)
def update_task(
    task_id: int,
    task_in: schemas.TaskUpdate,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
) -> schemas.TaskOut:
    # Полное/обычное обновление задачи (через TaskUpdate; сначала убеждаемся, что задача существует)
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    # Если меняют assignee_id — проверяем, что такой пользователь существует
    if task_in.assignee_id is not None:
        assignee = crud.get_user_by_id(db, task_in.assignee_id)
        if not assignee:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignee not found")

    return crud.update_task(db, task, task_in)


@app.patch("/tasks/{task_id}/status", response_model=schemas.TaskOut)
def update_status(
    task_id: int,
    status_in: models.TaskStatus = Body(...),
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
) -> schemas.TaskOut:
    # Точечное обновление только статуса (PATCH): статус приходит “телом” запроса, не через query/path
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")

    # Переиспользуем общий update_task в слое crud, но передаём только поле status
    return crud.update_task(db, task, schemas.TaskUpdate(status=status_in))


@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(get_current_user),
) -> None:
    # Удаление задачи: 204 No Content при успехе; 404 если задачи нет
    task = crud.get_task(db, task_id)
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    crud.delete_task(db, task)
