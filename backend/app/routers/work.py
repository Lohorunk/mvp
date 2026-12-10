"""Уведомления пользователя (только просмотр)."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app import schemas as s
from app.config import now
from app.db import get_db
from app.deps import get_current_user
from app.scoring import ZONE_LOW
from app.serializers import data_issue
from app.services import (
    ROLE_STATION,
    dcs_for,
    dcs_stations,
    get_methodology,
    get_period,
    is_current,
    load_series,
    series_until,
)

router = APIRouter(prefix="/api", tags=["Уведомления"])


@router.get("/notifications", response_model=list[s.NotificationOut], summary="Уведомления пользователя")
def notifications(
    period_id: int = Query(...),
    db: Session = Depends(get_db),
    user: m.User = Depends(get_current_user),
) -> list[s.NotificationOut]:
    period = get_period(db, period_id)
    bundle = get_methodology(db, None)
    dcs = dcs_for(db, user)
    stations = {st.id: st for st in dcs_stations(db, dcs.id)}
    watch = [user.station_id] if user.role == ROLE_STATION else list(stations)
    series = load_series(db, bundle, series_until(db, period, 2), dcs.id)
    out: list[s.NotificationOut] = []
    if len(series) == 2:
        prev, cur = series
        for sid in watch:
            new_low = [b for a, b in zip(prev.by_station[sid].indicators, cur.by_station[sid].indicators)
                       if b.score is not None and b.zone == ZONE_LOW and a.zone != ZONE_LOW]
            if user.role == ROLE_STATION:
                for b in new_low:
                    out.append(s.NotificationOut(
                        kind="red_zone", title=f"{b.indicator.code} {b.indicator.name}",
                        text=f"Показатель ушёл в красную зону: {b.score} из {b.indicator.max_score}, "
                             f"потеря {str(b.lost_contribution).replace('.', ',')}",
                        station_id=sid, indicator_id=b.indicator.id, period_id=period.id,
                    ))
            elif len(new_low) >= 3 or (cur.by_station[sid].zone == ZONE_LOW and prev.by_station[sid].zone != ZONE_LOW):
                out.append(s.NotificationOut(
                    kind="red_zone", title=f"{stations[sid].name}: ухудшение",
                    text=f"Новых показателей в красной зоне: {len(new_low)} (" + ", ".join(b.indicator.code for b in new_low) + ")",
                    station_id=sid, indicator_id=None, period_id=period.id,
                ))
    # Снижения баллов за последние 7 дней (приходят с автоматической подгрузкой) и штрафы
    if is_current(period):
        since = now() - timedelta(days=7)
        drops = db.scalars(select(m.IndicatorEvent).where(
            m.IndicatorEvent.period_id == period.id, m.IndicatorEvent.station_id.in_(watch),
            m.IndicatorEvent.occurred_at >= since,
        ).order_by(m.IndicatorEvent.occurred_at.desc())).all()
        for e in drops:
            if e.new_score is None or e.old_score is None or e.new_score >= e.old_score:
                continue
            ind = bundle.indicators[e.indicator_id]
            lost = (ind.weight * (e.old_score - e.new_score)).quantize(ind.weight)
            if user.role == ROLE_STATION:
                out.append(s.NotificationOut(
                    kind="drop", title=f"{ind.code} {(ind.criteria_json or {}).get('short', ind.name)}: "
                                       f"{e.old_score} → {e.new_score}",
                    text=f"{e.occurred_at.strftime('%d.%m %H:%M')} · итог −{str(lost).replace('.', ',')}"
                         + (f" · {e.fact_text}" if e.fact_text else ""),
                    station_id=e.station_id, indicator_id=ind.id, period_id=period.id,
                ))
        for sid in watch:
            r = series[-1].by_station[sid]
            if r.penalty > 0:
                out.append(s.NotificationOut(
                    kind="penalty", title=f"{stations[sid].name}: штраф −{str(r.penalty).replace('.', ',')}",
                    text="; ".join(x.rsplit(":", 1)[0] for x in r.penalty_reasons),
                    station_id=sid, indicator_id=None, period_id=period.id,
                ))
    # Сбои обмена: по станции не пришли данные из системы-источника
    cur = series[-1]
    for sid in watch:
        issue = data_issue(bundle, cur, sid)
        if issue:
            out.append(s.NotificationOut(
                kind="data", title=f"{stations[sid].name}: ошибка обмена данными", text=issue,
                station_id=sid, indicator_id=None, period_id=period.id,
            ))
    return out
