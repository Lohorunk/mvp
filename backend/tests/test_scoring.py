"""Юнит-тесты чистого сервиса расчёта (без БД)."""
from __future__ import annotations

from decimal import Decimal

import pytest

from app.reference import DIRECTIONS, INDICATORS
from app.scoring import (
    STATUS_ELIGIBLE,
    AssessmentInput,
    DirectionDef,
    IndicatorDef,
    Methodology,
    assign_ranks,
    compute_period,
    compute_station,
    top_losses,
    zone_for_pct,
)

D = Decimal


@pytest.fixture(scope="module")
def meth() -> Methodology:
    return Methodology(
        directions=tuple(DirectionDef(d["code"], d["name"], d["sort_order"]) for d in DIRECTIONS),
        indicators=tuple(
            IndicatorDef(i["sort_order"], i["code"], i["name"], i["direction"], i["weight"], i["max_score"], i["sort_order"])
            for i in INDICATORS
        ),
    )


def full_scores(meth: Methodology, **overrides: int) -> dict[int, int]:
    by_code = {i.code: i for i in meth.indicators}
    scores = {i.id: i.max_score for i in meth.indicators}
    for code, s in overrides.items():
        scores[by_code[code.replace("_", ".")].id] = s
    return scores


def test_max_total_is_five(meth):
    assert len(meth.indicators) == 21
    assert meth.max_total == D("5.00")


def test_direction_maxima(meth):
    assert meth.direction_max("1") == D("1.10")
    assert meth.direction_max("2") == D("2.05")
    assert meth.direction_max("3") == D("0.85")
    assert meth.direction_max("4") == D("1.00")


def test_perfect_station(meth):
    r = compute_station(meth, AssessmentInput(1, full_scores(meth)))
    assert r.total_score == D("5.00")
    assert r.pct == D("100.0")
    assert r.lost_total == 0
    assert top_losses(r) == []
    assert r.status == STATUS_ELIGIBLE


def test_contribution_and_lost(meth):
    # 1.2 «Выход по графику»: 1 балл × 0,20 = 0,20; максимум 2 × 0,20 = 0,40; потеря 0,20
    r = compute_station(meth, AssessmentInput(1, full_scores(meth, **{"1_2": 1})))
    row = next(x for x in r.indicators if x.indicator.code == "1.2")
    assert row.contribution == D("0.20")
    assert row.max_contribution == D("0.40")
    assert row.lost_contribution == D("0.20")
    assert r.total_score == D("4.80")


def test_top_losses_sorted_by_lost_contribution(meth):
    # Сценарий опроса: КМО 1 из 2 (−0,30), ТМЦ 0 (−0,20), документы 0 (−0,10)
    r = compute_station(meth, AssessmentInput(1, full_scores(meth, **{"2_1": 1, "1_5": 0, "2_7": 0})))
    losses = top_losses(r)
    assert [x.indicator.code for x in losses] == ["2.1", "1.5", "2.7"]
    assert [x.lost_contribution for x in losses] == [D("0.30"), D("0.20"), D("0.10")]
    assert r.total_score == D("4.40")
    assert r.lost_total == D("0.60")
    # «Красный» показатель (0 баллов) может бить по итогу слабее «жёлтого»
    assert losses[0].zone == "reserve" and losses[1].zone == "low"


def test_top_losses_tie_break_by_lower_pct(meth):
    # Равная потеря 0,20: 1.2 (1 из 2, 50%) и 1.5 (0 из 1, 0%) → сначала 1.5
    r = compute_station(meth, AssessmentInput(1, full_scores(meth, **{"1_2": 1, "1_5": 0})))
    assert [x.indicator.code for x in top_losses(r)] == ["1.5", "1.2"]


@pytest.mark.parametrize(
    "pct, zone",
    [(D("100"), "good"), (D("80"), "good"), (D("79.9"), "reserve"), (D("50"), "reserve"), (D("49.9"), "low"), (None, "nodata")],
)
def test_traffic_light(pct, zone):
    assert zone_for_pct(pct) == zone


def test_score_out_of_range(meth):
    with pytest.raises(ValueError):
        compute_station(meth, AssessmentInput(1, full_scores(meth, **{"1_1": 2})))


def test_penalty_and_missing_data(meth):
    pen = compute_station(meth, AssessmentInput(1, full_scores(meth), has_securing_violation=True))
    assert pen.status == STATUS_ELIGIBLE
    assert pen.base_score == D("5.00") and pen.penalty == D("0.50") and pen.total_score == D("4.50")
    assert pen.penalty_reasons == ["Нарушение норм закрепления подвижного состава: −0,50"]
    both = compute_station(meth, AssessmentInput(2, full_scores(meth), has_safety_event=True, has_injury=True))
    assert both.total_score == D("3.00")
    scores = full_scores(meth)
    for code in ("4.1", "4.2", "4.3"):
        scores[next(i.id for i in meth.indicators if i.code == code)] = None
    inc = compute_station(meth, AssessmentInput(3, scores))
    assert inc.status == STATUS_ELIGIBLE  # исключений нет
    assert inc.filled == 18


def test_everyone_ranked(meth):
    inputs = [
        AssessmentInput(1, full_scores(meth)),  # 5.00
        AssessmentInput(2, full_scores(meth, **{"1_4": 0})),  # 4.70
        AssessmentInput(3, full_scores(meth), has_injury=True),  # 5.00 − 1.00 = 4.00
        AssessmentInput(4, {i.id: 0 for i in meth.indicators[:20]}),  # не заполнен 1 показатель
    ]
    results, bench = compute_period(meth, inputs)
    by_id = {r.station_id: r for r in results}
    assert bench.eligible_count == 4 and bench.total_count == 4
    assert by_id[1].rank == 1 and by_id[2].rank == 2 and by_id[3].rank == 3 and by_id[4].rank == 4
    assert bench.leader_station_ids == [1]


def test_competition_ranking_with_ties(meth):
    totals = {1: {"1_4": 0}, 2: {"2_1": 0, "1_1": 0}, 3: {"2_3": 0, "3_2": 0}, 4: {"1_1": 0}, 5: {"2_1": 0, "1_1": 0}}
    # итоги: 4.70, 4.30, 4.60, 4.90, 4.30
    inputs = [AssessmentInput(sid, full_scores(meth, **ov)) for sid, ov in totals.items()]
    results, _ = compute_period(meth, inputs)
    ranks = {r.station_id: r.rank for r in results}
    assert ranks == {4: 1, 1: 2, 3: 3, 2: 4, 5: 4}


def test_six_six_eight_ranking(meth):
    vals = ["4.90", "4.80", "4.70", "4.60", "4.50", "4.30", "4.30", "4.10"]
    results = []
    for i, v in enumerate(vals, start=1):
        r = compute_station(meth, AssessmentInput(i, full_scores(meth)))
        r.total_score = D(v)
        results.append(r)
    assign_ranks(results)
    assert [r.rank for r in results] == [1, 2, 3, 4, 5, 6, 6, 8]


def test_benchmark_direction_and_indicator_averages(meth):
    inputs = [
        AssessmentInput(1, full_scores(meth)),
        AssessmentInput(2, full_scores(meth, **{"2_1": 0})),
    ]
    _, bench = compute_period(meth, inputs)
    kmo = next(i for i in meth.indicators if i.code == "2.1")
    assert bench.dcs_avg_indicator_pct[kmo.id] == D("50.0")
    # направление 2: (2.05 + 1.45) / 2 = 1.75 → 85,4%
    assert bench.dcs_avg_direction_contribution["2"] == D("1.75")
    assert bench.dcs_avg_direction_pct["2"] == D("85.4")
