from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import models as m
from app import schemas as s
from app.db import get_db
from app.deps import get_current_user
from app.scoring import BASELINE_PCT, BASELINE_SCORE, PENALTIES, MAX_TOTAL, MIN_STEP, RESERVE_PCT
from app.serializers import f2
from app.services import get_methodology

router = APIRouter(prefix="/api", tags=["Методика"])


@router.get("/methodology", response_model=s.MethodologyFull, summary="Веса, критерии и правила расчёта")
def methodology(
    methodology_id: int | None = Query(None),
    db: Session = Depends(get_db),
    user: m.User = Depends(get_current_user),
) -> s.MethodologyFull:
    b = get_methodology(db, methodology_id)
    dirs = []
    for d in sorted(b.orm.directions, key=lambda x: x.sort_order):
        inds = []
        for i in sorted(d.indicators, key=lambda x: x.sort_order):
            c = i.criteria_json or {}
            inds.append(s.MethodologyIndicator(
                id=i.id, code=i.code, name=i.name, short_name=c.get("short", i.name), source_system=i.source_system,
                weight=f2(i.weight), max_score=i.max_score, max_contribution=f2(i.weight * i.max_score),
                criteria=[s.CriterionLevel(**lvl) for lvl in c.get("levels", [])],
                how_to_max=c.get("how_to_max", ""), why=c.get("why", ""),
            ))
        dirs.append(s.MethodologyDirection(
            code=d.code, name=d.name, max_contribution=f2(b.pure.direction_max(d.code)), indicators=inds,
        ))
    return s.MethodologyFull(
        id=b.orm.id, code=b.orm.code, name=b.orm.name, max_score=float(MAX_TOTAL), baseline_pct=float(BASELINE_PCT),
        baseline_score=float(BASELINE_SCORE), reserve_pct=float(RESERVE_PCT), min_step=float(MIN_STEP),
        penalties=[s.PenaltyOut(reason=t, points=float(p)) for t, p in PENALTIES.values()], directions=dirs,
    )
