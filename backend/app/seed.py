"""Идемпотентная загрузка демо-данных в PostgreSQL.

    python -m app.seed           # наполнить, если данных ещё нет (повторный запуск ничего не меняет)
    python -m app.seed --force   # очистить демо-данные и загрузить заново (результат тот же — seed 42)
"""
from __future__ import annotations

import argparse
import logging
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models as m
from app.db import SessionLocal
from app.reference import (
    ALL_MONTHS, ALL_QUARTERS, DCS, DIRECTIONS, INDICATORS, METHODOLOGY, SOURCE_SYSTEMS, STATIONS, USERS,
)
from app.security import hash_password
from app.config import now as demo_now
from app.seed_data import build_dataset, build_events

log = logging.getLogger("seed")


def _clear(db: Session) -> None:
    for model in (
        m.SourceSync, m.IndicatorEvent, m.IndicatorScore, m.StationPeriodAssessment, m.User, m.Indicator, m.Direction,
        m.MethodologyVersion, m.ReportingPeriod, m.Station, m.DcsUnit,
    ):
        db.execute(delete(model))
    db.flush()


def _has_live_gap(db: Session) -> bool:
    """Маркер актуальной версии демо-данных: сбой обмена по Мурсалимкино в декабре 2026."""
    return db.scalar(
        select(m.IndicatorScore.id)
        .join(m.StationPeriodAssessment, m.StationPeriodAssessment.id == m.IndicatorScore.assessment_id)
        .join(m.ReportingPeriod, m.ReportingPeriod.id == m.StationPeriodAssessment.period_id)
        .join(m.Station, m.Station.id == m.StationPeriodAssessment.station_id)
        .where(m.ReportingPeriod.code == "2026-12", m.Station.name == "Мурсалимкино", m.IndicatorScore.score.is_(None))
        .limit(1)
    ) is not None


def seed(db: Session, *, force: bool = False) -> bool:
    """Возвращает True, если данные были загружены, False — если уже были на месте."""
    exists = db.scalar(select(m.DcsUnit).where(m.DcsUnit.code == DCS["code"]))
    # Данные прошлых версий (без текущих периодов и синхронизации источников) перезагружаются автоматически
    current = exists and db.scalar(select(m.SourceSync).limit(1)) and db.scalar(
        select(m.User).where(m.User.username == USERS[-1]["username"])) and _has_live_gap(db)
    if current and not force:
        log.info("Демо-данные уже загружены — пропускаю (используйте --force для перезагрузки)")
        return False
    _clear(db)

    dcs = m.DcsUnit(name=DCS["name"], code=DCS["code"])
    db.add(dcs)
    db.flush()
    stations = {}
    for name, cls in STATIONS:
        st = m.Station(dcs_id=dcs.id, name=name, station_class=cls)
        db.add(st)
        stations[name] = st

    meth = m.MethodologyVersion(**METHODOLOGY)
    db.add(meth)
    db.flush()
    directions = {}
    for d in DIRECTIONS:
        dr = m.Direction(methodology_id=meth.id, **d)
        db.add(dr)
        directions[d["code"]] = dr
    db.flush()
    indicators = {}
    for ind in INDICATORS:
        row = m.Indicator(
            direction_id=directions[ind["direction"]].id,
            code=ind["code"],
            name=ind["name"],
            source_system=ind["source"],
            weight=ind["weight"],
            max_score=ind["max_score"],
            criteria_json={"levels": ind["levels"], "how_to_max": ind["how_to_max"], "short": ind["short"],
                           "why": ind["why"]},
            description=ind["how_to_max"],
            sort_order=ind["sort_order"],
        )
        db.add(row)
        indicators[ind["code"]] = row

    periods = {}
    for ptype, items in (("month", ALL_MONTHS), ("quarter", ALL_QUARTERS)):
        for order, (code, label, start, end) in enumerate(items, start=1):
            pr = m.ReportingPeriod(
                period_type=ptype, code=code, label=label,
                start_date=date.fromisoformat(start), end_date=date.fromisoformat(end), sort_order=order,
            )
            db.add(pr)
            periods[code] = pr
    db.flush()

    dataset = build_dataset()
    for row in dataset:
        a = m.StationPeriodAssessment(
            station_id=stations[row.station].id,
            period_id=periods[row.period].id,
            methodology_id=meth.id,
            **row.flags,
        )
        a.scores = [
            m.IndicatorScore(indicator_id=indicators[c].id, score=s.score, fact_text=s.fact_text, comment=s.comment)
            for c, s in row.scores.items()
        ]
        db.add(a)

    for u in USERS:
        db.add(
            m.User(
                username=u["username"],
                password_hash=hash_password(u["password"]),
                full_name=u["full_name"],
                position=u["position"],
                station_id=stations[u["station"]].id if u["station"] else None,
                role=u["role"],
                dcs_id=dcs.id,
            )
        )
    for e in build_events(dataset, demo_now=demo_now()):
        db.add(m.IndicatorEvent(
            station_id=stations[e.station].id, period_id=periods[e.period].id, indicator_id=indicators[e.code].id,
            occurred_at=e.at, old_score=e.old, new_score=e.new, fact_text=e.fact,
        ))
    _seed_syncs(db)
    db.commit()
    log.info("Демо-данные загружены: %d станций, %d периодов", len(stations), len(periods))
    return True


# Автоматическая подгрузка: интервал обмена с каждой системой-источником, минут.
# Одна система (ЕК АСУТР) в демо отстаёт — последний обмен 2 ч назад.
SYNC_INTERVAL = {"ЕК АСУТР": 30, "ГИД-ВНИИЖТ": 5, "АСУ ЗМ, КАСАНТ, КАСАТ": 15, "КСОТ-П": 60, "СДО": 60, "АОС": 60}
SYNC_LAG = {"ЕК АСУТР": 125}


def _seed_syncs(db: Session) -> None:
    now = demo_now()
    for i, src in enumerate(SOURCE_SYSTEMS):
        interval = SYNC_INTERVAL.get(src, 15)
        lag = SYNC_LAG.get(src, (i * 7) % interval + 1)
        db.add(m.SourceSync(source_system=src, last_sync_at=now - timedelta(minutes=lag), interval_minutes=interval,
                            status="delayed" if lag > 2 * interval else "ok"))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s [seed] %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="перезагрузить демо-данные")
    args = parser.parse_args()
    with SessionLocal() as db:
        seed(db, force=args.force)


if __name__ == "__main__":
    main()
