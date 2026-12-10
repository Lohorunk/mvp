"""Выгрузка ответов API для статической демо-версии (без бэкенда).

    cd backend && python scripts/export_static_demo.py ../demo-static/data

Поднимает приложение на SQLite в памяти с тем же детерминированным сидом, входит начальником станции
и сохраняет все ответы, которые запрашивает фронтенд: справочники, обзор, рейтинг (класс и ДЦС),
аналитика (все классы), уведомления, методика и Excel-выгрузки — по каждому месяцу и кварталу.
Имена файлов строятся по тому же правилу, что и в frontend/src/lib/staticDemo.ts.
"""
from __future__ import annotations

import json
import sys
from urllib.parse import unquote
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app import models  # noqa: E402,F401
from app.db import Base, get_db, make_engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed  # noqa: E402

USER = "chief"


def key(path: str, params: dict | None, ext: str = ".json") -> str:
    parts = [f"{k}-{v}" for k, v in sorted((params or {}).items())
             if k != "methodology_id" and v not in (None, "")]
    base = path.lstrip("/").replace("/", "_")
    return f"{base}{'__' + '_'.join(parts) if parts else ''}{ext}"


def main(out: Path) -> None:
    engine = make_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as db:
        seed(db, force=True)

    def _get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_db
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    names: dict[str, str] = {}  # файл → имя для скачивания (как в Content-Disposition)
    with TestClient(app) as c:
        token = c.post("/api/auth/login", json={"username": USER, "password": "demo123"}).json()["access_token"]
        h = {"Authorization": f"Bearer {token}"}

        def save(path: str, params: dict | None = None, binary: bool = False) -> dict | None:
            nonlocal n
            r = c.get(f"/api{path}", params={k: v for k, v in (params or {}).items() if v is not None}, headers=h)
            r.raise_for_status()
            n += 1
            if binary:
                k = key(path.removesuffix(".xlsx"), params, ".xlsx")
                (out / k).write_bytes(r.content)
                cd = r.headers.get("content-disposition", "")
                if "filename*=UTF-8''" in cd:
                    names[k] = unquote(cd.split("filename*=UTF-8''", 1)[1].split(";")[0])
                return None
            (out / key(path, params)).write_text(json.dumps(r.json(), ensure_ascii=False, separators=(",", ":")))
            return r.json()

        save("/auth/me")
        f = save("/meta/filters")
        save("/methodology")
        sid, mid = f["defaults"]["station_id"], f["defaults"]["methodology_id"]
        for p in f["months"] + f["quarters"]:
            pid = p["id"]
            save("/dashboard", {"period_id": pid, "station_id": sid, "methodology_id": mid})
            save("/notifications", {"period_id": pid})
            for scope in ("class", "all"):
                save("/ratings", {"period_id": pid, "station_id": sid, "methodology_id": mid, "scope": scope})
                save("/export/rating.xlsx", {"period_id": pid, "station_id": sid, "scope": scope}, binary=True)
            for cls in (None, 3, 4, 5):
                save("/analytics/heatmap", {"period_id": pid, "methodology_id": mid, "station_class": cls})
            save("/export/station.xlsx", {"period_id": pid, "station_id": sid}, binary=True)
    (out / "filenames.json").write_text(json.dumps(names, ensure_ascii=False, indent=0))
    print(f"Сохранено ответов: {n} → {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "../demo-static/data"))
