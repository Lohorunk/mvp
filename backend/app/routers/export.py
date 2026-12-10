"""Выгрузка в Excel для разбора на совещании (PDF — печать страницы из браузера)."""
from __future__ import annotations

from io import BytesIO
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.orm import Session

from app import models as m
from app.db import get_db
from app.deps import get_current_user
from app.routers.dashboard import dashboard
from app.routers.ratings import build_ratings

router = APIRouter(prefix="/api/export", tags=["Экспорт"])

HEAD = Font(bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="2D5FA6")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _sheet(wb: Workbook, title: str, header: list[str], rows: list[list], widths: list[int], first: bool = False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(vertical="top", wrap_text=True)
    ws.freeze_panes = "A2"
    return ws


def _send(wb: Workbook, name: str) -> StreamingResponse:
    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(buf, media_type=XLSX, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}",
    })


def _questions(d) -> list[str]:
    """Вопросы для разбора на совещании по итогам периода."""
    q = []
    for r in d.top_losses[:3]:
        streak = f", {r.loss_streak}-й период подряд" if r.loss_streak > 1 else ""
        q.append(f"{r.code} {r.short_name}: почему потеряно {r.lost_contribution:.2f}{streak}?".replace(".", ",", 1))
    if d.kpi.delta_vs_prev is not None and d.kpi.delta_vs_prev < 0:
        q.append("Итог снизился к прошлому периоду: какие показатели дали снижение?")
    return q or ["Потерь нет: что помогло удержать результат и можно ли передать опыт другим станциям?"]


@router.get("/station.xlsx", summary="Обзор станции за период (Excel)")
def station_xlsx(
    period_id: int = Query(...), station_id: int | None = Query(None), methodology_id: int | None = Query(None),
    db: Session = Depends(get_db), user: m.User = Depends(get_current_user),
):
    d = dashboard(period_id=period_id, station_id=station_id, methodology_id=methodology_id, db=db, user=user)
    k = d.kpi
    wb = Workbook()
    _sheet(wb, "Итог", ["Показатель", "Значение"], [
        ["Станция", f"{d.station.name}, {d.station.station_class} класс"],
        ["Период", d.period.label],
        ["Итоговая оценка", k.total_score],
        ["% от максимума", k.pct],
        [f"Место в группе ({k.group_label})", f"{k.rank_group or '—'} из {k.rank_group_total}"],
        ["Место в ДЦС", f"{k.rank or '—'} из {k.rank_total}"],
        ["Норма", k.baseline_score],
        [f"Среднее по группе ({k.group_label})", k.group_avg_score],
        ["Среднее по ДЦС", k.dcs_avg_score],
        [f"Прошлый период ({k.prev_period_label or '—'})", k.prev_total_score],
        [f"Год назад ({k.year_ago_label or '—'})", k.year_ago_score],
        ["Резерв до максимума", k.lost_total],
        ["Штраф", -k.penalty if k.penalty else None],
        ["Данные", k.data_issue or f"получены по {k.filled} из {k.total_indicators} показателей"],
    ], [38, 30], first=True)
    _sheet(wb, "Показатели", ["Код", "Показатель", "Источник", "Балл", "Макс.", "Вес", "Вклад", "Потеря",
                              "Подряд с потерей", "Среднее по группе, %", "Факт"],
           [[r.code, r.name, r.source_system, r.score, r.max_score, r.weight, r.contribution, r.lost_contribution,
             r.loss_streak or None, r.group_avg_pct,
             ("Нет данных из источника; значение за прошлый период. " if r.carried else "") + (r.fact_text or "")]
            for r in d.indicators],
           [7, 40, 18, 7, 7, 7, 8, 8, 10, 12, 60])
    _sheet(wb, "Вопросы для разбора", ["Вопрос"], [[q] for q in _questions(d)], [100])
    return _send(wb, f"Обзор {d.station.name} {d.period.label}.xlsx")


@router.get("/rating.xlsx", summary="Рейтинг за период (Excel)")
def rating_xlsx(
    period_id: int = Query(...), station_id: int | None = Query(None), methodology_id: int | None = Query(None),
    scope: Literal["all", "class"] = Query("all"), station_class: int | None = Query(None, ge=3, le=5),
    db: Session = Depends(get_db), user: m.User = Depends(get_current_user),
):
    out, _ = build_ratings(db, user, period_id, methodology_id, station_id, scope, station_class)
    wb = Workbook()
    _sheet(wb, "Рейтинг", ["Место", "Место в ДЦС", "Станция", "Класс", "Итог", "% от макс.", "К среднему",
                           "Изменение итога", "Изменение места", "Штраф", "Причина штрафа", "Данные"],
           [[r.rank, r.rank_all, r.station_name, r.station_class, r.total_score, r.pct, r.delta_vs_dcs_avg,
             r.score_change, r.rank_change, -r.penalty if r.penalty else None, "; ".join(r.penalty_reasons) or None,
             r.data_issue] for r in out.rows],
           [8, 10, 22, 7, 8, 10, 11, 14, 14, 10, 40, 50])
    return _send(wb, f"Рейтинг {out.summary.scope_label} {out.period.label}.xlsx")
