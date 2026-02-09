from io import BytesIO
import base64

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy.orm import Session

from app.models import Task, TaskStatus


# Разрешённые поля для group_by (используется для валидации параметра на уровне API)
GROUP_FIELDS = {
    "status": Task.status,
    "topic": Task.topic,
    "assignee": Task.assignee_id,
}


def build_task_dataframe(db: Session) -> pd.DataFrame:
    # Забираем задачи из БД и приводим к “плоской” таблице для группировок/графика
    tasks = db.query(Task).all()
    data = [
        {
            "status": task.status.value if isinstance(task.status, TaskStatus) else task.status,
            "topic": task.topic or "Unspecified",
            "assignee": task.assignee_id or 0,
        }
        for task in tasks
    ]
    return pd.DataFrame(data)


def compute_group_stats(df: pd.DataFrame, group_by: str) -> list[dict]:
    # GroupBy -> подсчёт задач по категориям; формат list[dict] удобен для JSON-ответа
    if df.empty:
        return []
    grouped = df.groupby(group_by).size().reset_index(name="count")
    return grouped.to_dict(orient="records")


def build_chart(grouped: list[dict], group_by: str) -> str | None:
    # Строим bar chart и возвращаем PNG как base64 (для встраивания в API-ответ)
    if not grouped:
        return None
    chart_df = pd.DataFrame(grouped)
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(6, 4))
    sns.barplot(data=chart_df, x=group_by, y="count", ax=ax)
    ax.set_title(f"Tasks by {group_by}")
    fig.tight_layout()
    buffer = BytesIO()
    fig.savefig(buffer, format="png")
    plt.close(fig)  # не копим фигуры в памяти сервера
    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")
