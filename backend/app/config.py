"""Настройки приложения (читаются из переменных окружения)."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv(
        "DATABASE_URL", "postgresql+psycopg://rating:rating@localhost:5432/rating"
    )
    jwt_secret: str = os.getenv("JWT_SECRET", "dev-secret-change-me-in-production-0123456789")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    # «Сейчас» для демо-данных: данные декабря 2026 загружены до этого момента.
    # В рабочем контуре задайте DEMO_NOW="" — тогда используется текущее время сервера.
    demo_now: str = os.getenv("DEMO_NOW", "2026-12-09T14:30")
    cors_origins: tuple[str, ...] = tuple(
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:8080").split(",")
        if o.strip()
    )


settings = Settings()


def now():
    from datetime import datetime

    return datetime.fromisoformat(settings.demo_now) if settings.demo_now else datetime.now().replace(microsecond=0)
