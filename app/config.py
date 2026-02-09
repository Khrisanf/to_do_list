from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # URL подключения к БД
    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5432/task_tracker"

    # Время жизни access-токена в минутах
    access_token_expire_minutes: int = 60 * 24 * 7

    # Длина генерируемого токена (используется при выдаче токена пользователю)
    token_length: int = 32

    # Конфигурация загрузки настроек:
    # - env_file: читаем переменные из файла .env
    # - env_prefix: все переменные должны начинаться с APP_ (например APP_DATABASE_URL)
    model_config = SettingsConfigDict(env_file=".env", env_prefix="APP_")


# Создаём singleton-экземпляр настроек, чтобы импортировать настройки из любого места приложения
settings = Settings()
