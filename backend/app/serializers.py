"""Преобразование результатов расчёта в схемы ответа."""
from __future__ import annotations

from decimal import Decimal

from app import models as m
from app import schemas as s
from app.config import now
from app.scoring import IndicatorResult, q2

def f2(v: Decimal | None) -> float | None:
    return None if v is None else float(q2(Decimal(v)))


def f1(v: Decimal | None) -> float | None:
    return None if v is None else float(Decimal(v).quantize(Decimal("0.1")))


def station_out(st: m.Station) -> s.StationOut:
    return s.StationOut(id=st.id, name=st.name, station_class=st.station_class, dcs_id=st.dcs_id)


def period_out(p: m.ReportingPeriod) -> s.PeriodOut:
    return s.PeriodOut(
        id=p.id, period_type=p.period_type, code=p.code, label=p.label,
        start_date=p.start_date.isoformat(), end_date=p.end_date.isoformat(), sort_order=p.sort_order,
        is_current=p.start_date <= now().date() <= p.end_date,
    )


def methodology_out(mv: m.MethodologyVersion) -> s.MethodologyOut:
    return s.MethodologyOut(id=mv.id, code=mv.code, name=mv.name, is_active=mv.is_active)


def dcs_out(d: m.DcsUnit) -> s.DcsOut:
    return s.DcsOut(id=d.id, name=d.name, code=d.code)


def indicator_row(
    r: IndicatorResult,
    orm: m.Indicator,
    direction_name: str,
    dcs_avg_pct: Decimal | None,
    score_row: m.IndicatorScore | None,
) -> s.IndicatorRow:
    crit = orm.criteria_json or {}
    return s.IndicatorRow(
        id=orm.id,
        code=orm.code,
        name=orm.name,
        short_name=crit.get("short", orm.name),
        direction_code=r.indicator.direction_code,
        direction_name=direction_name,
        source_system=orm.source_system,
        weight=f2(r.indicator.weight),
        score=r.score,
        max_score=orm.max_score,
        contribution=f2(r.contribution),
        max_contribution=f2(r.max_contribution),
        lost_contribution=f2(r.lost_contribution if r.score is not None else Decimal(0)),
        pct=f1(r.pct),
        zone=r.zone,
        dcs_avg_pct=f1(dcs_avg_pct),
        fact_text=score_row.fact_text if score_row else None,
        comment=score_row.comment if score_row else None,
        criteria=[s.CriterionLevel(**lvl) for lvl in crit.get("levels", [])],
        how_to_max=crit.get("how_to_max", orm.description or ""),
        why=crit.get("why", ""),
    )


ROLE_LABELS = {"station_chief": "Начальник станции", "group_head": "Руководитель ДЦС"}
ROLE_HOME = {"station_chief": "/", "group_head": "/rating"}


def _dt(v) -> str | None:
    return v.isoformat(timespec="minutes") if v else None


def sync_rows(db, bundle) -> list[s.SyncOut]:
    """Свежесть автоматической подгрузки по системам-источникам: когда был последний обмен."""
    from sqlalchemy import select

    by_source: dict[str, list[str]] = {}
    for ind in sorted(bundle.indicators.values(), key=lambda x: x.sort_order):
        by_source.setdefault(ind.source_system, []).append(ind.code)
    cur = now()
    out = []
    for x in db.scalars(select(m.SourceSync).order_by(m.SourceSync.source_system)):
        ago = max(0, int((cur - x.last_sync_at).total_seconds() // 60))
        out.append(s.SyncOut(
            source_system=x.source_system, last_sync_at=_dt(x.last_sync_at), minutes_ago=ago,
            interval_minutes=x.interval_minutes, status="delayed" if ago > 2 * x.interval_minutes else "ok",
            indicators=by_source.get(x.source_system, []),
        ))
    return out


def event_out(e: m.IndicatorEvent, station: m.Station, ind: m.Indicator) -> s.EventOut:
    old, new = e.old_score or 0, e.new_score or 0
    return s.EventOut(
        occurred_at=_dt(e.occurred_at), station_id=station.id, station_name=station.name, indicator_id=ind.id,
        code=ind.code, short_name=(ind.criteria_json or {}).get("short", ind.name), old_score=e.old_score,
        new_score=e.new_score, max_score=ind.max_score, delta=f2(Decimal(ind.weight) * (new - old)),
        fact_text=e.fact_text,
    )


def user_out(u: m.User) -> s.UserOut:
    return s.UserOut(
        id=u.id, username=u.username, full_name=u.full_name, position=u.position, role=u.role,
        role_label=ROLE_LABELS.get(u.role, u.role), home=ROLE_HOME.get(u.role, "/"),
        can_switch_station=u.role != "station_chief", can_drill_down=u.role != "station_chief",
        station=station_out(u.station) if u.station else None,
    )


def data_issue(bundle, pd, station_id: int) -> str | None:
    """Текст о сбое обмена: из каких систем не пришли данные и что показано вместо них."""
    ids = pd.missing.get(station_id)
    if not ids:
        return None
    inds = [bundle.indicators[i] for i in ids]
    srcs = sorted({i.source_system for i in inds})
    codes = ", ".join(i.code for i in sorted(inds, key=lambda x: x.sort_order))
    tail = " — показано значение за прошлый период" if pd.carried.get(station_id) else " — вклад не учтён"
    return f"Не получены данные из {', '.join(srcs)} ({codes}){tail}"
