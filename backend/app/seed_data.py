"""Детерминированный генератор реалистичных демо-данных (random.seed(42)).

Генератор не знает ничего о БД: он строит чистую структуру данных, которую
затем загружает app/seed.py. Поэтому эталоны можно проверить в pytest без PostgreSQL.

Подход «от целевого итога»: для каждой станции и периода сначала задаётся
целевая общая оценка (профиль станции + сезонность + плавный шум, шаг 0,05),
затем подбирается набор баллов по 21 показателю, дающий ровно этот итог.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from app.reference import (
    HISTORY_MONTHS, HISTORY_QUARTERS, INDICATORS, LIVE_MONTHS, LIVE_QUARTERS, MONTHS, QUARTERS, STATIONS,
)

SEED = 42
UNIT = Decimal("0.05")  # все веса кратны 0,05
TOTAL_UNITS = 100  # 5,00 / 0,05

IND_BY_CODE = {i["code"]: i for i in INDICATORS}
W_UNITS = {i["code"]: int(i["weight"] / UNIT) for i in INDICATORS}

# Насколько часто показатель проседает по ДЦС в целом (относительная вероятность)
BASE_PROPENSITY = {
    "1.1": 0.6, "1.2": 2.2, "1.3": 0.7, "1.4": 0.9, "1.5": 1.4,
    "2.1": 2.0, "2.2": 2.4, "2.3": 0.9, "2.4": 1.0, "2.5": 1.3, "2.6": 1.8, "2.7": 1.5,
    "3.1": 0.9, "3.2": 1.2, "3.3": 1.6, "3.4": 1.0,
    "4.1": 1.1, "4.2": 1.5, "4.3": 0.9, "4.4": 2.0, "4.5": 1.2,
}

# Профиль станции: базовый уровень итоговой оценки и амплитуда колебаний
PROFILES: dict[str, tuple[float, float]] = {
    "Миасс-1": (4.20, 0.0),  # полностью задан вручную ниже
    "Сыростан": (4.65, 0.12),
    "Чебаркуль": (4.50, 0.15),
    "Кисегач": (4.40, 0.15),
    "Златоуст-Вост.": (4.05, 0.20),
    "Полетаево-2": (3.95, 0.20),
    "Кропачёво": (3.85, 0.25),
    "Бишкиль": (3.75, 0.25),
    "Куса": (3.70, 0.25),
    "Бердяуш": (3.65, 0.25),
    "Уржумка": (3.60, 0.25),
    "Нязепетровская": (3.55, 0.25),
    "Аша-Малая": (3.50, 0.25),
    "Сулея": (3.45, 0.25),
    "Вязовая": (3.40, 0.30),
    "Мурсалимкино": (3.30, 0.30),
    "Хребет": (3.15, 0.25),
    "Тундуш": (2.85, 0.25),
    "Единовер": (2.65, 0.25),
    "Флюсовая": (2.40, 0.20),
}

# Сезонность: летняя просадка из-за отпусков и сменности, восстановление к осени
SEASON = {
    "2026-05": 0.0, "2026-06": -0.10, "2026-07": -0.25, "2026-08": -0.25, "2026-09": -0.05, "2026-10": 0.05,
    "2026-Q1": -0.05, "2026-Q2": -0.05, "2026-Q3": 0.0,
}

# Миасс-1: целевые итоги по периодам (уверенно выше среднего, летняя просадка)
MIASS_TARGETS = {
    "2026-05": "4.20", "2026-06": "4.05", "2026-07": "3.90", "2026-08": "3.85", "2026-09": "4.15",
    "2026-10": "4.40",
    "2026-Q1": "4.15", "2026-Q2": "4.10", "2026-Q3": "4.50",
}
# Ровно заданные потери Миасс-1 в текущих периодах: {код: балл}
MIASS_FIXED_SCORES = {
    # Октябрь: 3 показателя ниже максимума с разными весами и потерями
    "2026-10": {"2.1": 1, "1.5": 0, "2.7": 0},  # −0,30 / −0,20 / −0,10 → 4,40
    "2026-Q3": {"2.1": 1, "1.5": 0},  # −0,30 / −0,20 → 4,50
}
MIASS_CHRONIC = ("1.2", "2.1", "1.5", "2.7", "4.4")

# Контрольные станции (эталоны методики) в III кв. 2026
REFERENCE_TARGETS = {
    # Сыростан — единоличный лидер III кв. (остальные станции ниже 4,70)
    ("Сыростан", "2026-Q3"): "4.70",
    ("Хребет", "2026-Q3"): "3.05",
    ("Флюсовая", "2026-Q3"): "2.35",
}

# Точечные корректировки сценария опроса: в октябре Миасс-1 — 3-е место (в сентябре — 4-е)
SCENARIO_TARGETS = {
    ("Кисегач", "2026-10"): "4.35",
    ("Чебаркуль", "2026-Q3"): "4.65",
}

# Граничные случаи: вычет баллов (флаги событий) и неполные данные
PEN_UNITS = {"has_safety_event": 20, "has_injury": 20, "has_securing_violation": 10}  # 1,00 / 1,00 / 0,50
EXCLUDED = {
    ("Бердяуш", "2026-09"): "has_securing_violation",
    ("Бердяуш", "2026-10"): "has_securing_violation",
    ("Бердяуш", "2026-Q3"): "has_securing_violation",
    ("Вязовая", "2026-06"): "has_safety_event",
    ("Вязовая", "2026-Q2"): "has_safety_event",
}
INCOMPLETE = {
    # 18 из 21: не поступили данные из ЕК АСУТР по блоку «Персонал»
    ("Мурсалимкино", "2026-10"): ("4.1", "4.2", "4.3"),
    ("Мурсалимкино", "2026-Q3"): ("4.1", "4.2", "4.3"),
}
# Периоды, в которых обязательно есть ничья (два 6-х места, следующее — 8-е)
TIE_PERIODS = ("2026-10", "2026-Q3")
TIE_RANK = 6

FIXED_STATIONS = {"Миасс-1", "Сыростан", "Хребет", "Флюсовая"}


@dataclass
class ScoreRow:
    score: int | None
    fact_text: str
    comment: str | None = None


@dataclass
class AssessmentRow:
    station: str
    period: str
    scores: dict[str, ScoreRow]
    flags: dict[str, bool] = field(default_factory=dict)

    @property
    def total(self) -> Decimal:
        return sum(
            (IND_BY_CODE[c]["weight"] * r.score for c, r in self.scores.items() if r.score is not None),
            Decimal(0),
        )


# --------------------------------------------------------------------------- #
# Целевые итоги
# --------------------------------------------------------------------------- #
def _round_units(value: float) -> int:
    return int(round(value / 0.05))


def _targets(rng: random.Random) -> dict[tuple[str, str], int]:
    """Целевые итоги в единицах 0,05 для всех станций и периодов."""
    periods = [m[0] for m in MONTHS] + [q[0] for q in QUARTERS]
    out: dict[tuple[str, str], int] = {}
    for name, _cls in STATIONS:
        base, amp = PROFILES[name]
        sens = rng.uniform(0.6, 1.2)
        noise = 0.0
        prev: float | None = None
        for p in periods:
            if p == "2026-Q1":
                noise, prev = 0.0, None  # квартальная серия — отдельная от месячной
            noise = 0.5 * noise + rng.uniform(-amp, amp)
            value = base + SEASON[p] * sens + noise
            if prev is not None:  # плавность: не более ±0,35 балла к прошлому периоду
                value = max(prev - 0.35, min(prev + 0.35, value))
            value = max(2.05, min(4.85, value))
            prev = value
            out[(name, p)] = _round_units(value)
        if name == "Миасс-1":
            for p, t in MIASS_TARGETS.items():
                out[(name, p)] = int(Decimal(t) / UNIT)
    for key, t in {**SCENARIO_TARGETS, **REFERENCE_TARGETS}.items():
        out[key] = int(Decimal(t) / UNIT)
    for p in TIE_PERIODS:
        _force_tie(out, p)
    return out


def _force_tie(targets: dict[tuple[str, str], int], period: str) -> None:
    """Ничья на 6-м месте с учётом вычета баллов: сравниваются итоги после вычета."""
    pen = {n: PEN_UNITS[EXCLUDED[(n, period)]] if (n, period) in EXCLUDED else 0 for n, _ in STATIONS}
    eligible = [n for n, _ in STATIONS if (n, period) not in INCOMPLETE]
    eff = {n: targets[(n, period)] - pen[n] for n in eligible}
    ordered = sorted(eligible, key=lambda n: (-eff[n], n))
    i6, i7 = TIE_RANK - 1, TIE_RANK
    a, b = ordered[i6], ordered[i7]
    movable = b if b not in FIXED_STATIONS else a
    anchor = a if movable == b else b
    t = eff[anchor]
    eff[movable] = t
    # всё выше пары — строго больше, всё ниже — строго меньше
    for n in ordered[:i6]:
        if eff[n] <= t and n not in FIXED_STATIONS:
            eff[n] = t + 1
    for n in ordered[i7 + 1:]:
        if eff[n] >= t and n not in FIXED_STATIONS:
            eff[n] = t - 1
    for n in eligible:
        targets[(n, period)] = eff[n] + pen[n]


# --------------------------------------------------------------------------- #
# Подбор баллов под целевой итог
# --------------------------------------------------------------------------- #
def _pick_losses(
    rng: random.Random,
    loss_units: int,
    propensity: dict[str, float],
    allowed: set[str],
) -> dict[str, int]:
    """Возвращает {код: потерянные «ступени» баллов}, сумма весов = loss_units."""
    for _attempt in range(400):
        levels = {c: 0 for c in sorted(allowed)}
        remaining = loss_units
        while remaining > 0:
            steps = []
            for c in sorted(allowed):  # порядок не зависит от PYTHONHASHSEED
                mx = IND_BY_CODE[c]["max_score"]
                if levels[c] < mx and W_UNITS[c] <= remaining:
                    p = propensity[c] * (0.35 if levels[c] > 0 else 1.0)
                    steps.append((c, p))
            if not steps:
                break
            total_p = sum(p for _, p in steps)
            r = rng.uniform(0, total_p)
            acc = 0.0
            chosen = steps[-1][0]
            for c, p in steps:
                acc += p
                if r <= acc:
                    chosen = c
                    break
            levels[chosen] += 1
            remaining -= W_UNITS[chosen]
        if remaining == 0:
            return {c: l for c, l in levels.items() if l}
    raise RuntimeError(f"Не удалось подобрать баллы под потерю {loss_units}")


# --------------------------------------------------------------------------- #
# Тексты фактов
# --------------------------------------------------------------------------- #
def _plural(n: int, one: str, few: str, many: str) -> str:
    n10, n100 = n % 10, n % 100
    if n10 == 1 and n100 != 11:
        return one
    if 2 <= n10 <= 4 and not 12 <= n100 <= 14:
        return few
    return many


def _fact(code: str, score: int, staff: int, rng: random.Random) -> str:
    ri = rng.randint
    if code == "1.1":
        return "Графики утверждены и внесены в ЕК АСУТР в срок" if score else \
            f"Графики внесены с опозданием на {ri(2, 9)} дн."
    if code == "1.2":
        return {2: f"Выполнение графика смен: {ri(90, 99)}%", 1: f"Выполнение графика смен: {ri(72, 89)}%",
                0: f"Выполнение графика смен: {ri(58, 69)}%"}[score]
    if code == "1.3":
        n = ri(4, 12)
        if score:
            return f"Все приказы по оплате ({n} шт.) оформлены в срок"
        k = ri(1, 3)
        return f"{k} {_plural(k, 'приказ оформлен', 'приказа оформлены', 'приказов оформлено')} после закрытия табеля"
    if code == "1.4":
        n = ri(3, 8)
        return f"Ведомости закрыты в ТФС: {n} из {n}" if score else f"Не закрыто ведомостей: {ri(1, 2)} из {n}"
    if code == "1.5":
        return f"Остатки ТМЦ: {ri(82, 99)}% норматива" if score else \
            f"Превышение норматива ТМЦ: {ri(108, 135)}% (лимит 100%)"
    if code == "2.1":
        n = ri(5, 12)
        if score == 2:
            return f"КМО проведён, замечания устранены: {n} из {n}"
        if score == 1:
            return f"КМО проведён, не устранено в срок {ri(1, 3)} из {n} замечаний"
        return "КМО за период не проведён, результаты не внесены"
    if code == "2.2":
        if score:
            return f"Все {ri(12, 40)} запросов в АСУ ЗМ / КАСАНТ закрыты в срок"
        k = ri(1, 4)
        return f"{k} {_plural(k, 'просроченный ответ', 'просроченных ответа', 'просроченных ответов')} в АСУ ЗМ"
    if code == "2.3":
        if score:
            n = ri(0, 4)
            return "Предписаний ревизоров за период нет" if n == 0 else f"Предписаний АС РБ: {n}, все выполнены в срок"
        return f"Не выполнено в срок предписаний ревизоров: {ri(1, 2)}"
    if code == "2.4":
        return rng.choice(["Зона риска АС ФА: допустимая", "Зона риска АС ФА: нежелательная"]) if score else \
            "Зона риска АС ФА: недопустимая"
    if code == "2.5":
        return f"Отправлено по графику: {ri(91, 100)}% (норматив 90%)" if score else \
            f"Отправлено по графику: {ri(76, 89)}% (норматив 90%)"
    if code == "2.6":
        if score == 2:
            return "Проведено уровней контроля: 3 из 3, мероприятия закрыты"
        if score == 1:
            k = ri(1, 4)
            return f"Не закрыто мероприятий КСОТ-П: {k}"
        return "Контроль III уровня КСОТ-П не проведён"
    if code == "2.7":
        n = ri(6, 14)
        return f"Документы загружены в ЕАСД: {n} из {n}" if score else \
            f"Не загружено в ЕАСД: {ri(2, 4)} из {n} документов"
    if code == "3.1":
        n = ri(1, 5)
        return f"Изменений в ТРА: {n}, все внесены в срок" if score else \
            f"Изменение в ТРА внесено с опозданием на {ri(3, 12)} дн."
    if code == "3.2":
        n = ri(8, 25)
        return f"Поручений исполнено в срок: {n} из {n}" if score else \
            f"Просрочено поручений в ЕАСД: {ri(1, 3)} из {n}"
    if code == "3.3":
        if score:
            return f"Ознакомлено с изменениями: 100% ({staff} чел.)"
        a = staff - ri(2, max(3, staff // 6))
        return f"Ознакомлено: {round(a * 100 / staff)}% ({a} из {staff} чел.)"
    if code == "3.4":
        n = ri(10, 40)
        return f"АОФ приняты без возвратов: {n} из {n}" if score else \
            f"Возвращено на доработку АОФ: {ri(1, 4)} из {n}"
    if code == "4.1":
        if score:
            return f"Медосмотр пройден в срок: {staff} из {staff} чел."
        k = ri(1, 3)
        return f"Просрочен медосмотр у {k} чел."
    if code == "4.2":
        return f"Укомплектованность штата: {ri(95, 100)}%" if score else \
            f"Укомплектованность штата: {ri(84, 93)}% (норматив 95%)"
    if code == "4.3":
        return "Стажировка и аттестация проведены без замечаний" if score else \
            f"Не аттестовано в срок: {ri(1, 2)} чел."
    if code == "4.4":
        n = ri(4, 12)
        return f"Курсы СДО пройдены: {n} из {n}" if score else f"Не завершено курсов СДО: {ri(1, 3)} из {n}"
    if code == "4.5":
        if score:
            return "Явка на техучёбу в ЦПО: 100%"
        k = ri(1, 3)
        return f"Явка на техучёбу: {ri(85, 96)}%, пропусков без уважительной причины: {k}"
    raise KeyError(code)


MIASS_OCT_FACTS = {
    "2.1": ScoreRow(1, "КМО проведён 14.10, не устранено в срок 2 из 7 замечаний (освещение горловины, ограждение)",
                    "Устранение замечаний запланировано до 15.11"),
    "1.5": ScoreRow(0, "Превышение норматива ТМЦ: 118% (излишки верхнего строения пути)",
                    "Заявка на передачу излишков в ДИ направлена 28.10"),
    "2.7": ScoreRow(0, "Не загружено в ЕАСД 3 из 11 подтверждающих документов", None),
}


# --------------------------------------------------------------------------- #
# Сборка набора данных
# --------------------------------------------------------------------------- #
def build_dataset(seed: int = SEED, with_history: bool = True) -> list[AssessmentRow]:
    random.seed(seed)  # требование ТЗ: детерминированность
    rng = random.Random(seed)
    targets = _targets(rng)
    staff_by_station = {
        name: {3: rng.randint(60, 90), 4: rng.randint(30, 55), 5: rng.randint(12, 25)}[cls]
        for name, cls in STATIONS
    }
    chronic: dict[str, tuple[str, ...]] = {}
    codes = [i["code"] for i in INDICATORS]
    for name, _ in STATIONS:
        chronic[name] = MIASS_CHRONIC if name == "Миасс-1" else tuple(rng.sample(codes, 3))

    periods = [m[0] for m in MONTHS] + [q[0] for q in QUARTERS]
    rows: list[AssessmentRow] = []
    for name, _ in STATIONS:
        propensity = {c: BASE_PROPENSITY[c] * (3.0 if c in chronic[name] else 1.0) for c in codes}
        for p in periods:
            target = targets[(name, p)]
            missing = set(INCOMPLETE.get((name, p), ()))
            fixed = MIASS_FIXED_SCORES.get(p, {}) if name == "Миасс-1" else {}
            scores: dict[str, ScoreRow] = {}

            if fixed:
                levels = {c: IND_BY_CODE[c]["max_score"] - s for c, s in fixed.items()}
            else:
                allowed = set(codes) - missing
                # недостающие показатели при подсчёте итога дают 0 — учитываем их «потерю»
                missing_units = sum(W_UNITS[c] * IND_BY_CODE[c]["max_score"] for c in missing)
                loss = TOTAL_UNITS - target - missing_units
                levels = _pick_losses(rng, max(loss, 0), propensity, allowed)

            for c in codes:
                mx = IND_BY_CODE[c]["max_score"]
                if c in missing:
                    scores[c] = ScoreRow(None, "Нет данных: выгрузка из ЕК АСУТР за период не поступила")
                    continue
                s = mx - levels.get(c, 0)
                if name == "Миасс-1" and p == "2026-10" and c in MIASS_OCT_FACTS:
                    scores[c] = MIASS_OCT_FACTS[c]
                else:
                    scores[c] = ScoreRow(s, _fact(c, s, staff_by_station[name], rng))

            flags = {"has_safety_event": False, "has_injury": False, "has_securing_violation": False}
            if (name, p) in EXCLUDED:
                flags[EXCLUDED[(name, p)]] = True
            rows.append(AssessmentRow(station=name, period=p, scores=scores, flags=flags))
    if with_history:
        rows = _build_history(seed, rows, staff_by_station, chronic) + rows + \
            _build_live(seed, rows, staff_by_station, chronic)
    return rows


# --------------------------------------------------------------------------- #
# Предыстория (ноябрь 2024 — апрель 2026, 2025 год по кварталам)
# --------------------------------------------------------------------------- #
# Сезонность по номеру месяца: летняя просадка, зимнее проседание по персоналу
MONTH_SEASON = {1: -0.10, 2: -0.05, 3: 0.0, 4: 0.0, 5: 0.0, 6: -0.10, 7: -0.25, 8: -0.25,
                9: -0.05, 10: 0.05, 11: 0.0, 12: -0.05}
HIST_EXCLUDED = {("Тундуш", "2025-03"): "has_safety_event", ("Тундуш", "2025-Q1"): "has_safety_event",
                 ("Куса", "2025-11"): "has_securing_violation"}
HIST_INCOMPLETE = {("Единовер", "2025-08"): ("4.4", "4.5"), ("Сулея", "2026-01"): ("3.3",)}


def _hist_targets(rng: random.Random, main: dict[tuple[str, str], Decimal]) -> dict[tuple[str, str], int]:
    """Строит ряд назад от первого текущего периода: сезонность, медленный рост (~0,1 в год), шум."""
    out: dict[tuple[str, str], int] = {}
    series = (
        ([m[0] for m in HISTORY_MONTHS], "2026-05", lambda c: MONTH_SEASON[int(c[5:7])]),
        ([q[0] for q in HISTORY_QUARTERS], "2026-Q1", lambda c: {"1": -0.05, "2": -0.05, "3": -0.08, "4": 0.0}[c[-1]]),
    )
    for codes, anchor, season in series:
        step_trend = 0.0085 if anchor == "2026-05" else 0.025
        for name, _cls in STATIONS:
            base, amp = PROFILES[name]
            amp = amp or 0.12
            sens = rng.uniform(0.6, 1.2)
            v = float(main[(name, anchor)])
            nxt = anchor
            for c in reversed(codes):
                drift = (season(c) - season(nxt)) * sens - step_trend
                pull = 0.2 * ((base - 0.1) - v)
                nv = v + drift + pull + rng.uniform(-amp, amp) * 0.6
                nv = max(v - 0.3, min(v + 0.3, nv))
                v = max(2.05, min(4.85, nv))
                out[(name, c)] = _round_units(v)
                nxt = c
    return out


def _build_history(
    seed: int, main_rows: list[AssessmentRow], staff: dict[str, int], chronic: dict[str, tuple[str, ...]],
) -> list[AssessmentRow]:
    rng = random.Random(seed + 1000)  # отдельный генератор: текущие периоды не меняются
    main = {(r.station, r.period): r.total for r in main_rows}
    targets = _hist_targets(rng, main)
    codes = [i["code"] for i in INDICATORS]
    rows: list[AssessmentRow] = []
    for name, _ in STATIONS:
        propensity = {c: BASE_PROPENSITY[c] * (3.0 if c in chronic[name] else 1.0) for c in codes}
        for p in [m[0] for m in HISTORY_MONTHS] + [q[0] for q in HISTORY_QUARTERS]:
            missing = set(HIST_INCOMPLETE.get((name, p), ()))
            missing_units = sum(W_UNITS[c] * IND_BY_CODE[c]["max_score"] for c in missing)
            loss = TOTAL_UNITS - targets[(name, p)] - missing_units
            levels = _pick_losses(rng, max(loss, 0), propensity, set(codes) - missing)
            scores: dict[str, ScoreRow] = {}
            for c in codes:
                if c in missing:
                    scores[c] = ScoreRow(None, "Нет данных: выгрузка за период не поступила")
                    continue
                sc = IND_BY_CODE[c]["max_score"] - levels.get(c, 0)
                scores[c] = ScoreRow(sc, _fact(c, sc, staff[name], rng))
            flags = {"has_safety_event": False, "has_injury": False, "has_securing_violation": False}
            if (name, p) in HIST_EXCLUDED:
                flags[HIST_EXCLUDED[(name, p)]] = True
            rows.append(AssessmentRow(station=name, period=p, scores=scores, flags=flags))
    return rows


# --------------------------------------------------------------------------- #
# Текущие периоды: ноябрь 2026 (закрыт), декабрь 2026 и IV кв. (идут, данные на DEMO_NOW)
# --------------------------------------------------------------------------- #
LIVE_FIXED = {  # Миасс-1: {код: балл}, остальные показатели на максимуме
    "2026-11": {"2.1": 1, "4.4": 0},  # 4,50
    "2026-12": {"1.2": 1, "4.4": 0},  # 4,60 на 9 декабря
    "2026-Q4": {"2.1": 1, "4.4": 0},  # 4,50
}
LIVE_PENALTY = {("Бердяуш", "2026-11"): "has_securing_violation", ("Бердяуш", "2026-Q4"): "has_securing_violation",
                ("Вязовая", "2026-12"): "has_safety_event"}
# В декабре по Мурсалимкино не пришли данные ЕК АСУТР по блоку «Персонал» (сбой обмена)
LIVE_MISSING = {("Мурсалимкино", "2026-12"): ("4.1", "4.2", "4.3")}
LIVE_FACTS = {  # Миасс-1, декабрь
    "1.2": "Выполнение графика смен на 08.12: 86% (2 больничных без подмены)",
    "4.4": "Не завершено курсов СДО: 2 из 9 (срок — 25.12)",
}


def _build_live(
    seed: int, main_rows: list[AssessmentRow], staff: dict[str, int], chronic: dict[str, tuple[str, ...]],
) -> list[AssessmentRow]:
    rng = random.Random(seed + 2000)
    main = {(r.station, r.period): r.total for r in main_rows}
    codes = [i["code"] for i in INDICATORS]
    plan = (("2026-11", "2026-10", 0.0), ("2026-12", "2026-11", -0.05), ("2026-Q4", "2026-Q3", 0.0))
    rows: list[AssessmentRow] = []
    for name, _ in STATIONS:
        base, amp = PROFILES[name]
        propensity = {c: BASE_PROPENSITY[c] * (3.0 if c in chronic[name] else 1.0) for c in codes}
        totals = dict(main)
        for p, prev, season in plan:
            if name == "Миасс-1":
                levels = {c: IND_BY_CODE[c]["max_score"] - sc for c, sc in LIVE_FIXED[p].items()}
            else:
                v = float(totals[(name, prev)]) + season + 0.25 * (base - float(totals[(name, prev)])) \
                    + rng.uniform(-amp, amp) * 0.6
                v = max(2.05, min(4.85, v))
                target = _round_units(v)
                levels = _pick_losses(rng, TOTAL_UNITS - target, propensity, set(codes))
            scores = {}
            for c in codes:
                sc = IND_BY_CODE[c]["max_score"] - levels.get(c, 0)
                fact = LIVE_FACTS[c] if (name == "Миасс-1" and p == "2026-12" and c in LIVE_FACTS) else \
                    _fact(c, sc, staff[name], rng)
                scores[c] = ScoreRow(sc, fact)
            flags = {"has_safety_event": False, "has_injury": False, "has_securing_violation": False}
            if (name, p) in LIVE_PENALTY:
                flags[LIVE_PENALTY[(name, p)]] = True
            for c in LIVE_MISSING.get((name, p), ()):
                scores[c] = ScoreRow(None, None)
            row = AssessmentRow(station=name, period=p, scores=scores, flags=flags)
            totals[(name, p)] = row.total
            rows.append(row)
    return rows


@dataclass
class EventRow:
    station: str
    period: str
    code: str
    old: int | None
    new: int | None
    at: datetime
    fact: str


# Миасс-1, декабрь: ключевые события задаются вручную
MIASS_EVENTS = {
    ("2026-12", "2.1"): datetime(2026, 12, 5, 10, 40),
    ("2026-12", "1.2"): datetime(2026, 12, 8, 7, 15),
}
EVENT_FACTS = {("2026-12", "2.1"): "КМО: все замечания устранены 7 из 7 (освещение горловины, ограждение)"}


def build_events(rows: list[AssessmentRow], seed: int = SEED, demo_now: datetime | None = None) -> list[EventRow]:
    """Изменения показателей внутри текущих месяцев: разница с итогом прошлого месяца,
    распределённая по дням до DEMO_NOW. Из событий строится ход итога по дням."""
    now = demo_now or datetime(2026, 12, 9, 14, 30)
    rng = random.Random(seed + 3000)
    by = {(r.station, r.period): r for r in rows}
    out: list[EventRow] = []
    for period, prev, last_day in (("2026-11", "2026-10", 30), ("2026-12", "2026-11", now.day)):
        y, mo = int(period[:4]), int(period[5:7])
        for name, _ in STATIONS:
            a, b = by[(name, prev)], by[(name, period)]
            for c in (i["code"] for i in INDICATORS):
                old, new = a.scores[c].score, b.scores[c].score
                if old == new or new is None:  # данные не пришли — изменение не фиксируется
                    continue
                at = MIASS_EVENTS.get((period, c)) if name == "Миасс-1" else None
                if at is None:
                    day = rng.randint(1, last_day)
                    hour = rng.randint(6, 21 if day < now.day or period != "2026-12" else max(6, now.hour - 1))
                    at = datetime(y, mo, day, hour, rng.choice([0, 10, 20, 30, 40, 50]))
                    if at > now:
                        at = now.replace(minute=0)
                fact = EVENT_FACTS.get((period, c)) if name == "Миасс-1" else None
                out.append(EventRow(name, period, c, old, new, at, fact or b.scores[c].fact_text))
    out.sort(key=lambda e: (e.at, e.station, e.code))
    return out
