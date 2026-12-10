from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models as m
from app import schemas as s
from app.db import get_db
from app.deps import get_current_user
from app.scoring import BASELINE_PCT, BASELINE_SCORE, MAX_TOTAL
from app.serializers import dcs_out, methodology_out, period_out, station_out
from app.services import default_station_id, periods_of_type, user_dcs_id

router = APIRouter(prefix="/api/meta", tags=["Справочники"])


@router.get("/filters", response_model=s.FiltersOut, summary="ДЦС, станции, периоды и методики для фильтров")
def filters(db: Session = Depends(get_db), user: m.User = Depends(get_current_user)) -> s.FiltersOut:
    dcs_id = user_dcs_id(user)
    dcs = db.scalars(select(m.DcsUnit).where(m.DcsUnit.id == dcs_id)).all()
    stations = db.scalars(
        select(m.Station).where(m.Station.dcs_id == dcs_id).order_by(m.Station.station_class, m.Station.name)
    ).all()
    months = periods_of_type(db, "month")
    quarters = periods_of_type(db, "quarter")
    meths = db.scalars(select(m.MethodologyVersion).order_by(m.MethodologyVersion.id)).all()
    active = next((x for x in reversed(meths) if x.is_active), None)
    return s.FiltersOut(
        dcs_units=[dcs_out(d) for d in dcs],
        stations=[station_out(st) for st in stations],
        months=[period_out(p) for p in months],
        quarters=[period_out(p) for p in quarters],
        methodologies=[methodology_out(x) for x in meths],
        defaults=s.FilterDefaults(
            station_id=default_station_id(db, user),
            methodology_id=active.id if active else None,
            month_period_id=months[-1].id if months else None,
            quarter_period_id=quarters[-1].id if quarters else None,
        ),
        baseline_pct=float(BASELINE_PCT),
        baseline_score=float(BASELINE_SCORE),
        max_score=float(MAX_TOTAL),
    )
