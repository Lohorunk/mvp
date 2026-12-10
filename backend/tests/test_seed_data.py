"""Проверка детерминированного генератора и эталонов методики (без БД)."""
from __future__ import annotations

from decimal import Decimal

import pytest

from app.reference import DIRECTIONS, INDICATORS, STATIONS
from app.scoring import (
    AssessmentInput,
    DirectionDef,
    IndicatorDef,
    Methodology,
    compute_period,
    top_losses,
)
from app.seed_data import build_dataset, build_events

D = Decimal
METH = Methodology(
    directions=tuple(DirectionDef(d["code"], d["name"], d["sort_order"]) for d in DIRECTIONS),
    indicators=tuple(
        IndicatorDef(i["sort_order"], i["code"], i["name"], i["direction"], i["weight"], i["max_score"], i["sort_order"])
        for i in INDICATORS
    ),
)
CODE_TO_ID = {i.code: i.id for i in METH.indicators}
NAMES = [n for n, _ in STATIONS]


@pytest.fixture(scope="module")
def dataset():
    return build_dataset()


def period_results(dataset, period: str):
    inputs = []
    for row in dataset:
        if row.period != period:
            continue
        inputs.append(
            AssessmentInput(
                NAMES.index(row.station),
                {CODE_TO_ID[c]: s.score for c, s in row.scores.items()},
                **row.flags,
            )
        )
    results, bench = compute_period(METH, inputs)
    return {NAMES[r.station_id]: r for r in results}, bench


def test_deterministic(dataset):
    again = build_dataset()
    assert [(r.station, r.period, {c: s.score for c, s in r.scores.items()}) for r in dataset] == [
        (r.station, r.period, {c: s.score for c, s in r.scores.items()}) for r in again
    ]
    assert [s.fact_text for r in dataset for s in r.scores.values()] == [
        s.fact_text for r in again for s in r.scores.values()
    ]


def test_volume(dataset):
    # предыстория 18 мес. + 4 кв., эталонные 6 мес. + 3 кв., текущие ноябрь, декабрь и IV кв. 2026
    assert len(dataset) == 20 * (22 + 9 + 3)
    assert all(len(r.scores) == 21 for r in dataset)


@pytest.mark.parametrize("station, expected", [("Сыростан", "4.70"), ("Хребет", "3.05"), ("Флюсовая", "2.35")])
def test_reference_stations_q3(dataset, station, expected):
    res, _ = period_results(dataset, "2026-Q3")
    assert res[station].total_score == D(expected)
    assert res[station].status == "eligible"


def test_miass_october_scenario(dataset):
    res, bench = period_results(dataset, "2026-10")
    miass = res["Миасс-1"]
    assert miass.total_score == D("4.40")
    losses = top_losses(miass)
    assert [x.indicator.code for x in losses] == ["2.1", "1.5", "2.7"]
    lost = [x.lost_contribution for x in losses]
    assert lost == [D("0.30"), D("0.20"), D("0.10")]
    assert len(set(lost)) == 3  # разные потери — однозначный ответ на задание опроса
    assert len({x.indicator.weight for x in losses}) == 3
    assert miass.total_score > bench.dcs_avg_score
    assert miass.rank == 3 and bench.eligible_count == 20


def test_miass_q3_and_dynamics(dataset):
    res, _ = period_results(dataset, "2026-Q3")
    assert res["Миасс-1"].total_score == D("4.50")
    months = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]
    totals = [period_results(dataset, p)[0]["Миасс-1"].total_score for p in months]
    assert min(totals[2:4]) >= D("3.85") and max(totals[2:4]) <= D("3.95")  # летняя просадка
    assert totals[-1] > totals[3]  # восстановление к осени
    sep_rank = period_results(dataset, "2026-09")[0]["Миасс-1"].rank
    assert sep_rank == 4  # в октябре ▲ +1 место


@pytest.mark.parametrize("period", ["2026-10", "2026-Q3"])
def test_edge_cases_current_periods(dataset, period):
    res, bench = period_results(dataset, period)
    assert all(r.rank is not None for r in res.values())  # исключений нет
    assert res["Мурсалимкино"].filled == 18  # сбой обмена: 3 показателя не пришли
    # Нарушение закрепления — вычет 0,50 из итога, станция остаётся в рейтинге
    pen = res["Бердяуш"]
    assert pen.penalty == D("0.50") and pen.total_score == pen.base_score - D("0.50")
    assert pen.penalty_reasons == ["Нарушение норм закрепления подвижного состава: −0,50"]
    assert pen.rank is not None
    ranks = sorted(r.rank for r in res.values() if r.rank is not None)
    assert ranks.count(6) == 2 and 7 not in ranks and 8 in ranks  # два 6-х места, затем 8-е
    assert bench.eligible_count == 20 and bench.total_count == 20


def test_realistic_distribution(dataset):
    res, _ = period_results(dataset, "2026-10")
    totals = [r.total_score for r in res.values() if r.status == "eligible"]
    assert sum(1 for t in totals if t >= D("4.30")) >= 3  # лидеры
    assert sum(1 for t in totals if t < D("2.95")) >= 2  # отстающие
    assert sum(1 for t in totals if D("3.20") <= t <= D("4.10")) >= 8  # середняки


def test_smooth_month_to_month(dataset):
    months = ["2026-05", "2026-06", "2026-07", "2026-08", "2026-09", "2026-10"]
    by = {(r.station, r.period): r.total for r in dataset}
    for name in NAMES:
        for a, b in zip(months, months[1:]):
            assert abs(by[(name, b)] - by[(name, a)]) <= D("0.40"), name


def test_deterministic_across_processes():
    """Данные не зависят от PYTHONHASHSEED (порядок обхода множеств)."""
    import os
    import subprocess
    import sys

    code = ("import hashlib; from app.seed_data import build_dataset;"
            "print(hashlib.md5(repr([(r.station, r.period, [s.score for s in r.scores.values()])"
            " for r in build_dataset()]).encode()).hexdigest())")
    digests = {
        subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                       env={**os.environ, "PYTHONHASHSEED": str(h)}).stdout
        for h in (1, 2, 3)
    }
    assert len(digests) == 1


def test_live_periods(dataset):
    """Ноябрь закрыт, декабрь идёт (данные на 09.12 14:30), IV квартал идёт."""
    nov, _ = period_results(dataset, "2026-11")
    dec, _ = period_results(dataset, "2026-12")
    assert nov["Миасс-1"].total_score == D("4.50") and dec["Миасс-1"].total_score == D("4.60")
    assert dec["Вязовая"].penalty == D("1.00")
    assert nov["Бердяуш"].penalty == D("0.50")


def test_events_replay_to_period_result(dataset):
    """Цепочка событий от итога прошлого месяца приводит ровно к результату месяца."""
    events = build_events(dataset)
    by = {(r.station, r.period): r for r in dataset}
    for period, prev in (("2026-11", "2026-10"), ("2026-12", "2026-11")):
        for name in NAMES:
            state = {c: s.score for c, s in by[(name, prev)].scores.items()}
            for e in events:
                if e.station == name and e.period == period:
                    assert state[e.code] == e.old
                    state[e.code] = e.new
            expected = {c: s.score for c, s in by[(name, period)].scores.items()}
            assert {c: v for c, v in state.items() if expected[c] is not None} == \
                {c: v for c, v in expected.items() if v is not None}, (name, period)
    from datetime import datetime
    assert max(e.at for e in events) <= datetime(2026, 12, 9, 14, 30)
    miass = [(e.code, e.old, e.new) for e in events if e.station == "Миасс-1" and e.period == "2026-12"]
    assert miass == [("2.1", 1, 2), ("1.2", 2, 1)]
