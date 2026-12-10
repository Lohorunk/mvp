"""FastAPI-приложение «Рейтинг сотрудника» (проект Р191)."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.routers import analytics, auth, dashboard, export, meta, methodology, ratings, work

app = FastAPI(
    title="Рейтинг сотрудника · API",
    description="Веб-кабинет рейтинга станций 3–5 классов: оценка, сравнение в группе, точки роста и меры.",
    version="2.0.0",
    docs_url=None,  # Swagger UI отдаётся из локальных файлов (без CDN), см. ниже
    redoc_url=None,
)
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/api/static", StaticFiles(directory=STATIC_DIR), name="static")
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (auth.router, meta.router, dashboard.router, ratings.router, analytics.router, work.router,
          methodology.router, export.router):
    app.include_router(r)


@app.get("/docs", include_in_schema=False)
def swagger_ui() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url=app.openapi_url or "/openapi.json",
        title=f"{app.title} — Swagger UI",
        swagger_js_url="/api/static/swagger/swagger-ui-bundle.js",
        swagger_css_url="/api/static/swagger/swagger-ui.css",
        swagger_favicon_url="/api/static/swagger/favicon-32x32.png",
        swagger_ui_parameters={"validatorUrl": None, "persistAuthorization": True},
    )


@app.get("/api/health", tags=["Служебное"])
def health() -> dict[str, str]:
    return {"status": "ok"}
