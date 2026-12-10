"""Интеграционные тесты эндпоинтов (SQLite в памяти или TEST_DATABASE_URL)."""
from __future__ import annotations


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_login_and_me(client, auth_headers):
    me = client.get("/api/auth/me", headers=auth_headers).json()
    assert me["username"] == "chief"
    assert me["station"]["name"] == "Миасс-1"
    assert me["station"]["station_class"] == 4


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", json={"username": "chief", "password": "nope"})
    assert r.status_code == 401


def test_oauth2_form_token(client):
    r = client.post("/api/auth/token", data={"username": "chief", "password": "demo123"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_protected_without_token(client):
    assert client.get("/api/meta/filters").status_code == 401
    assert client.get("/api/dashboard", params={"period_id": 1}, headers={"Authorization": "Bearer bad"}).status_code == 401


def test_filters(filters):
    assert len(filters["stations"]) == 20
    assert {s["station_class"] for s in filters["stations"]} == {3, 4, 5}
    assert len(filters["months"]) == 26  # ноябрь 2024 — декабрь 2026
    assert [p["label"] for p in filters["months"][-6:]] == [
        "Июль 2026", "Август 2026", "Сентябрь 2026", "Октябрь 2026", "Ноябрь 2026", "Декабрь 2026",
    ]
    assert filters["months"][0]["label"] == "Ноябрь 2024"
    assert [p["label"] for p in filters["quarters"]] == [
        "I кв. 2025", "II кв. 2025", "III кв. 2025", "IV кв. 2025", "I кв. 2026", "II кв. 2026", "III кв. 2026",
        "IV кв. 2026",
    ]
    month_ids = {p["id"]: p for p in filters["months"]}
    quarter_ids = {p["id"]: p for p in filters["quarters"]}
    # по умолчанию — текущие периоды, данные в них обновляются автоматически
    assert month_ids[filters["defaults"]["month_period_id"]]["label"] == "Декабрь 2026"
    assert month_ids[filters["defaults"]["month_period_id"]]["is_current"] is True
    assert quarter_ids[filters["defaults"]["quarter_period_id"]]["label"] == "IV кв. 2026"
    assert sum(p["is_current"] for p in filters["months"]) == 1
    assert filters["baseline_score"] == 4.0 and filters["max_score"] == 5.0


def test_dashboard_october(client, auth_headers, filters, oct_id):
    d = client.get("/api/dashboard", params={"period_id": oct_id},
                   headers=auth_headers).json()
    k = d["kpi"]
    assert d["station"]["name"] == "Миасс-1"
    assert k["total_score"] == 4.4 and k["pct"] == 88.0
    assert k["rank"] == 3 and k["rank_total"] == 20 and k["stations_total"] == 20
    assert k["rank_change"] == 1
    assert k["delta_vs_baseline"] == 0.4
    assert round(k["total_score"] - k["dcs_avg_score"], 2) == k["delta_vs_dcs_avg"]
    assert k["indicators_below_max"] == 3 and k["lost_total"] == 0.6
    assert k["filled"] == 21 and k["data_issue"] is None and "status" not in k
    assert [x["code"] for x in d["top_losses"]] == ["2.1", "1.5", "2.7"]
    assert [x["lost_contribution"] for x in d["top_losses"]] == [0.3, 0.2, 0.1]
    assert len(d["indicators"]) == 21
    assert round(sum(x["contribution"] for x in d["indicators"]), 2) == 4.4
    assert round(sum(x["max_contribution"] for x in d["indicators"]), 2) == 5.0
    assert [x["code"] for x in d["directions"]] == ["1", "2", "3", "4"]
    assert round(sum(x["contribution"] for x in d["directions"]), 2) == 4.4
    kmo = next(x for x in d["indicators"] if x["code"] == "2.1")
    assert kmo["weight"] == 0.3 and kmo["score"] == 1 and kmo["max_score"] == 2
    assert len(kmo["criteria"]) == 3 and kmo["source_system"] == "ЕК АСУИ КМО"
    assert kmo["dcs_avg_pct"] is not None and kmo["fact_text"]
    assert len(d["history"]) == 24 and d["history"][-1]["label"] == "Октябрь 2026"
    assert d["period"]["is_current"] is False and d["daily"] == [] and d["events"] == []
    assert d["data_as_of"].startswith("2026-10-31")
    assert all(h["baseline_score"] == 4.0 for h in d["history"])
    # группа сравнения — станции того же класса
    assert k["group_label"] == "4 класс" and k["rank_group"] is not None
    assert k["rank_group_total"] < k["rank_total"]
    assert k["prev_total_score"] == 4.15 and k["delta_vs_prev"] == 0.25
    assert k["year_ago_label"] == "Октябрь 2025" and k["year_ago_score"] is not None
    docs = next(x for x in d["indicators"] if x["code"] == "2.7")
    assert docs["loss_streak"] >= 4 and len(docs["spark"]) == 12  # с июля по октябрь
    assert kmo["why"] and "action" not in kmo and "disputes" not in kmo
    assert d["syncs"] and "can_edit" not in d and "prev_actions" not in d and "data_sources" not in d


def test_dashboard_current_month(client, auth_headers, dec_id):
    """Текущий месяц: итог на сейчас, ход по дням, изменения за 7 дней, свежесть подгрузки."""
    d = client.get("/api/dashboard", params={"period_id": dec_id}, headers=auth_headers).json()
    k = d["kpi"]
    assert d["period"]["is_current"] and d["data_as_of"] == "2026-12-09T14:30"
    assert k["total_score"] == 4.6 and k["prev_total_score"] == 4.5 and k["delta_vs_prev"] == 0.1
    assert [x["date"] for x in d["daily"]][0] == "2026-12-01" and d["daily"][-1]["date"] == "2026-12-09"
    assert d["daily"][-1]["station_score"] == 4.6 and d["daily"][0]["station_score"] == 4.5
    assert k["score_7d_ago"] == 4.5 and k["delta_7d"] == 0.1
    assert [(e["code"], e["old_score"], e["new_score"]) for e in d["events"]] == [("1.2", 2, 1), ("2.1", 1, 2)]
    assert d["events"][1]["delta"] == 0.3 and d["events"][0]["delta"] == -0.2
    kmo = next(x for x in d["indicators"] if x["code"] == "2.1")
    assert kmo["last_change"]["occurred_at"] == "2026-12-05T10:40"
    asutr = next(x for x in d["syncs"] if x["source_system"] == "ЕК АСУТР")
    assert asutr["status"] == "delayed" and asutr["minutes_ago"] == 125
    assert sum(x["status"] == "ok" for x in d["syncs"]) == len(d["syncs"]) - 1
    assert all("next_update" not in x and "planned_at" not in x for x in d["syncs"])


def test_penalty_instead_of_exclusion(client, dcs_headers, filters, dec_id):
    st = next(s for s in filters["stations"] if s["name"] == "Вязовая")
    d = client.get("/api/dashboard", params={"period_id": dec_id, "station_id": st["id"]}, headers=dcs_headers).json()
    k = d["kpi"]
    assert k["rank"] is not None
    assert k["penalty"] == 1.0 and round(k["base_score"] - k["penalty"], 2) == k["total_score"]
    assert k["penalty_reasons"] == ["Событие по ответственности за работниками станции (Д): −1,00"]


def test_dashboard_switch_month_quarter(client, auth_headers, filters, q3_id):
    q = client.get("/api/dashboard", params={"period_id": q3_id},
                   headers=auth_headers).json()
    assert q["period"]["period_type"] == "quarter"
    assert q["kpi"]["total_score"] == 4.5
    assert [h["label"] for h in q["history"]][-3:] == ["I кв. 2026", "II кв. 2026", "III кв. 2026"]
    assert q["kpi"]["year_ago_label"] == "III кв. 2025"
    m = client.get("/api/dashboard", params={"period_id": filters["months"][0]["id"]}, headers=auth_headers).json()
    assert m["period"]["period_type"] == "month"
    assert len(m["history"]) == 1
    assert m["kpi"]["prev_rank"] is None  # у первого месяца нет предыдущего


def test_dashboard_other_station(client, auth_headers, dcs_headers, filters, q3_id):
    syr = next(s for s in filters["stations"] if s["name"] == "Сыростан")
    params = {"period_id": q3_id, "station_id": syr["id"]}
    # начальник станции видит только свою станцию
    assert client.get("/api/dashboard", params=params, headers=auth_headers).status_code == 403
    d = client.get("/api/dashboard", params=params, headers=dcs_headers).json()
    assert d["kpi"]["total_score"] == 4.7 and d["kpi"]["rank"] == 1


def test_dashboard_missing_data_is_system_error(client, dcs_headers, filters, oct_id, dec_id):
    """Нет данных — ошибка обмена: станция остаётся в рейтинге, значение берётся за прошлый период."""
    st = next(s for s in filters["stations"] if s["name"] == "Мурсалимкино")
    for pid in (oct_id, dec_id):
        d = client.get("/api/dashboard", params={"period_id": pid, "station_id": st["id"]}, headers=dcs_headers).json()
        k = d["kpi"]
        assert k["rank"] is not None and k["filled"] == 18
        assert k["data_issue"] == "Не получены данные из ЕК АСУТР (4.1, 4.2, 4.3) — показано значение за прошлый период"
        gaps = [x for x in d["indicators"] if x["no_data"]]
        assert [x["code"] for x in gaps] == ["4.1", "4.2", "4.3"]
        assert all(x["carried"] and x["score"] is not None for x in gaps)


def test_dashboard_404(client, auth_headers):
    assert client.get("/api/dashboard", params={"period_id": 9999}, headers=auth_headers).status_code == 404


def test_ratings(client, auth_headers, filters, oct_id):
    r = client.get("/api/ratings", params={"period_id": oct_id},
                   headers=auth_headers).json()
    s = r["summary"]
    assert s["eligible_count"] == 20 and s["total_count"] == 20
    assert s["your_rank"] == 3 and s["dcs_avg_score"] is not None and s["dcs_median_score"] is not None
    rows = r["rows"]
    assert len(rows) == 20
    ranks = [x["rank"] for x in rows if x["rank"] is not None]
    assert ranks.count(6) == 2 and 7 not in ranks and 8 in ranks
    assert all(x["is_tie"] for x in rows if x["rank"] == 6)
    assert all(x["rank"] is not None and "status" not in x for x in rows)  # исключений и допуска нет
    pen = next(x for x in rows if x["station_name"] == "Бердяуш")
    assert pen["penalty"] == 0.5
    assert pen["penalty_reasons"] == ["Нарушение норм закрепления подвижного состава: −0,50"]
    mur = next(x for x in rows if x["station_name"] == "Мурсалимкино")
    assert mur["data_issue"].startswith("Не получены данные из ЕК АСУТР")


def test_ratings_filters(client, auth_headers, filters, q3_id):
    pid = q3_id
    r3 = client.get("/api/ratings", params={"period_id": pid, "station_class": 3}, headers=auth_headers).json()
    assert r3["rows"] and all(x["station_class"] == 3 for x in r3["rows"])
    assert r3["summary"]["eligible_count"] == 20  # бенчмарки — по всему ДЦС
    se = client.get("/api/ratings", params={"period_id": pid, "search": "кропачево"}, headers=auth_headers).json()
    assert [x["station_name"] for x in se["rows"]] == ["Кропачёво"]


def test_heatmap(client, auth_headers, filters, oct_id):
    h = client.get("/api/analytics/heatmap", params={"period_id": oct_id},
                   headers=auth_headers).json()
    assert h["average_row"]["is_average"] and h["average_row"]["station_name"] == "Среднее по ДЦС"
    assert len(h["average_row"]["cells"]) == 4
    assert len(h["rows"]) == 20
    assert sum(h["zone_counts"].values()) == 20 and h["penalized_count"] == 1 and h["zone_counts"]["nodata"] == 0
    assert len(h["top_weak_indicators"]) == 3
    h4 = client.get("/api/analytics/heatmap", params={"period_id": oct_id,
                                                      "station_class": 4}, headers=auth_headers).json()
    assert all(r["station_class"] == 4 for r in h4["rows"])
    assert h4["average_row"]["total_score"] == h["average_row"]["total_score"]


def test_openapi(client):
    spec = client.get("/openapi.json").json()
    for path in ["/api/auth/login", "/api/auth/me", "/api/meta/filters", "/api/dashboard", "/api/ratings",
                 "/api/analytics/heatmap", "/api/methodology",
                 "/api/notifications", "/api/export/station.xlsx", "/api/export/rating.xlsx"]:
        assert path in spec["paths"]
    assert "/api/disputes" not in spec["paths"] and "/api/actions" not in spec["paths"]  # только просмотр


def test_swagger_offline(client):
    html = client.get("/docs").text
    assert "/api/static/swagger/swagger-ui-bundle.js" in html
    assert "cdn.jsdelivr.net" not in html and "fastapi.tiangolo.com" not in html
    assert client.get("/api/static/swagger/swagger-ui-bundle.js").status_code == 200


def test_roles(client, auth_headers, dcs_headers):
    me = {h: client.get("/api/auth/me", headers=hd).json() for h, hd in
          (("chief", auth_headers), ("dcs", dcs_headers))}
    assert me["chief"]["home"] == "/" and not me["chief"]["can_switch_station"]
    assert me["dcs"]["home"] == "/rating" and me["dcs"]["can_drill_down"] and "can_edit_actions" not in me["dcs"]
    r = client.post("/api/auth/login", json={"username": "analyst", "password": "demo123"})
    assert r.status_code == 401  # роли «Аналитик» нет


def test_ratings_class_scope(client, auth_headers, filters, oct_id):
    pid = oct_id
    r = client.get("/api/ratings", params={"period_id": pid, "scope": "class"}, headers=auth_headers).json()
    assert r["summary"]["scope"] == "class" and r["summary"]["scope_label"] == "4 класс"
    assert all(x["station_class"] == 4 for x in r["rows"])
    me = next(x for x in r["rows"] if x["station_name"] == "Миасс-1")
    assert me["rank"] == r["summary"]["your_rank"] and me["rank_all"] == 3
    assert me["rank"] <= me["rank_all"] and len(me["spark"]) == 12
    assert me["score_change"] == 0.25 and me["can_open"]
    other = next(x for x in r["rows"] if x["station_name"] != "Миасс-1")
    assert other["can_open"] is False  # начальник станции не открывает чужие станции
    assert r["top_progress"] and r["top_progress"][0]["score_change"] >= r["top_progress"][-1]["score_change"]
    ranks = [x["rank"] for x in r["rows"] if x["rank"] is not None]
    assert ranks == sorted(ranks) and ranks[0] == 1


def test_methodology(client, auth_headers):
    mt = client.get("/api/methodology", headers=auth_headers).json()
    assert mt["max_score"] == 5.0 and mt["baseline_pct"] == 80.0 and len(mt["penalties"]) == 3
    assert {p["points"] for p in mt["penalties"]} == {1.0, 0.5}
    inds = [i for d in mt["directions"] for i in d["indicators"]]
    assert len(inds) == 21 and all(i["why"] and i["criteria"] for i in inds)
    assert round(sum(i["max_contribution"] for i in inds), 2) == 5.0


def test_notifications(client, auth_headers, dcs_headers, dec_id):
    n = client.get("/api/notifications", params={"period_id": dec_id}, headers=auth_headers).json()
    assert all(x["station_id"] == n[0]["station_id"] for x in n)
    drops = [x for x in n if x["kind"] == "drop"]
    assert [x["title"] for x in drops] == ["1.2 Выход по графику: 2 → 1"]
    nd = client.get("/api/notifications", params={"period_id": dec_id}, headers=dcs_headers).json()
    assert any(x["kind"] == "penalty" and "Вязовая" in x["title"] for x in nd)
    assert any(x["kind"] == "data" and "Мурсалимкино" in x["title"] for x in nd)
    assert not any(x["kind"] in ("dispute", "overdue") for x in nd)


def test_heatmap_extras(client, dcs_headers, oct_id, dec_id):
    h = client.get("/api/analytics/heatmap", params={"period_id": oct_id}, headers=dcs_headers).json()
    assert len(h["weak_indicators"]) == 21 and len(h["norm_history"]) == 12
    last = h["norm_history"][-1]
    assert last["label"] == "Октябрь 2026" and last["total"] == 20 and 0 < last["at_norm"] < 20
    dist = h["distribution"]
    assert len(dist["stations"]) == 20 and dist["std"] > 0
    assert abs(sum(x["z"] for x in dist["stations"])) < 0.1
    assert sum(b["count"] for b in dist["bins"]) == 20 and dist["bins"][-1]["hi"] == 5.0
    assert [x["station_name"] for x in h["incomplete"]] == ["Мурсалимкино"]
    assert h["syncs"] and "loads" not in h and "disputes" not in h
    hd = client.get("/api/analytics/heatmap", params={"period_id": dec_id}, headers=dcs_headers).json()
    assert hd["norm_history"][-1]["is_current"] and hd["data_as_of"] == "2026-12-09T14:30"


def test_export(client, auth_headers, filters, oct_id):
    pid = oct_id
    for path in ("/api/export/station.xlsx", "/api/export/rating.xlsx"):
        r = client.get(path, params={"period_id": pid}, headers=auth_headers)
        assert r.status_code == 200 and r.content[:2] == b"PK"
