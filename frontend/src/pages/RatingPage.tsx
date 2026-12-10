import { Search } from "lucide-react";
import { Fragment, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, download } from "../api/client";
import StationBars from "../components/charts/StationBars";
import { Card, ClassBadge, ErrorBox, ExportButtons, Hint, LiveBadge, Progress, RankChange, Segmented, Sparkline, Spinner, DataIssueMark } from "../components/ui";
import { useAuth } from "../lib/auth";
import { useFilters } from "../lib/filters";
import { fmt2, fmtPct, signed2 } from "../lib/format";
import { useApi, useLiveTick } from "../lib/useApi";
import type { Ratings, RatingRow } from "../types/api";

function Stat({ label, value, sub, className = "" }: { label: string; value: string; sub?: string; className?: string }) {
  return (
    <div className={`card px-4 py-3 ${className}`}>
      <div className="text-xs font-medium text-ink-mute">{label}</div>
      <div className="mt-1 text-2xl font-bold num">{value}</div>
      {sub && <div className="mt-0.5 truncate text-xs text-ink-soft" title={sub}>{sub}</div>}
    </div>
  );
}

type Scope = "class" | "all";

export default function RatingPage() {
  const f = useFilters();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [scope, setScope] = useState<Scope>(user?.role === "station_chief" ? "class" : "all");
  const [search, setSearch] = useState("");
  const ready = f.periodId !== null;
  const [live, setLive] = useState(false);
  const tick = useLiveTick(live);
  const { data, error, loading } = useApi<Ratings>(
    ready ? () => api.ratings({ period_id: f.periodId!, station_id: f.stationId, methodology_id: f.methodologyId, scope }) : null,
    [f.periodId, f.stationId, f.methodologyId, scope, tick],
  );
  useEffect(() => setLive(data?.period.is_current ?? false), [data]);
  const rows = useMemo(() => {
    let r = data?.rows ?? [];
    const needle = search.trim().toLowerCase().replace("ё", "е");
    if (needle) r = r.filter((x) => x.station_name.toLowerCase().replace("ё", "е").includes(needle));
    return r;
  }, [data, search]);

  if (error) return <ErrorBox message={error} />;
  if (!data) return <div className="py-20"><Spinner /></div>;
  const s = data.summary;
  const chartRows = data.rows;
  const me = data.rows.find((r) => r.station_id === s.your_station_id);
  const avgLabel = s.scope === "class" ? `Среднее, ${s.scope_label}` : "Среднее по ДЦС";
  const open = (r: RatingRow) => {
    if (!r.can_open) return;
    f.setStationId(r.station_id);
    navigate("/");
  };
  const prevShort = s.prev_period_label ?? "прошлому периоду";

  return (
    <div className={`space-y-4 ${loading ? "opacity-70" : ""}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-lg font-bold tracking-tight sm:text-xl">Рейтинг <span className="font-medium text-ink-mute">· {data.period.label}</span></h1>
          {data.period.is_current && <LiveBadge asOf={data.data_as_of} />}
          {f.station && (
            <Segmented<Scope> value={scope} onChange={setScope}
              options={[{ value: "class", label: `${f.station.station_class} класс` }, { value: "all", label: "Весь ДЦС" }]} />
          )}
        </div>
        <ExportButtons onExcel={() => download("/export/rating.xlsx", { period_id: data.period.id, station_id: f.stationId, scope }, "rating.xlsx")} />
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        <Stat label={`Лидер · ${s.scope_label}`} value={fmt2(s.leader_score)} sub={s.leader_name ?? "—"} />
        <Stat label={avgLabel} value={fmt2(s.dcs_avg_score)} sub={`по ${s.total_count} станциям`} />
        <Stat label="Медиана" value={fmt2(s.dcs_median_score)} sub="половина станций выше" />
        {me ? (
          <Stat label={me.station_name} value={fmt2(me.total_score)}
                sub={`${me.rank} место · ${signed2(me.delta_vs_dcs_avg)} к среднему`} />
        ) : <Stat label="Станций" value={String(s.total_count)} />}
        <Stat label="На норме (≥ 4,00)" value={`${data.rows.filter((x) => x.total_score >= s.baseline_score).length} из ${data.rows.length}`} sub={s.scope_label} className="max-md:col-span-2" />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title={`Итоговый балл · ${s.scope_label}`}>
          <StationBars rows={chartRows} avg={s.dcs_avg_score} avgLabel={avgLabel} baseline={s.baseline_score} max={s.max_score}
                       currentId={s.your_station_id} onOpen={open} />
        </Card>
        <Card title="Наибольший прирост" subtitle={`к ${prevShort.toLowerCase()}`}>
          {!data.top_progress.length ? <div className="text-sm text-ink-mute">Прироста нет.</div> : (
            <ol className="divide-y divide-line">
              {data.top_progress.map((p, i) => (
                <li key={p.station_id} className={`flex items-center gap-3 py-2.5 ${p.station_id === s.your_station_id ? "font-semibold" : ""}`}>
                  <span className="w-4 text-right text-xs text-ink-mute num">{i + 1}</span>
                  <span className="min-w-0 flex-1 truncate text-sm">{p.station_name}</span>
                  <span className="text-xs text-ink-mute num">{fmt2(p.prev_score)} → {fmt2(p.total_score)}</span>
                  <span className="w-12 text-right text-sm font-semibold num">{signed2(p.score_change)}</span>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>

      <section className="card">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-3.5 sm:px-5">
          <h3 className="card-title">Таблица рейтинга</h3>
          <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto print:hidden">
            <div className="relative w-full sm:w-auto">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-ink-mute" />
              <input className="input w-full pl-8 sm:w-48" placeholder="Поиск станции" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Поиск станции" />
            </div>
          </div>
        </div>
        {/* телефон: компактный список вместо широкой таблицы */}
        <ul className="divide-y divide-line sm:hidden">
          {rows.map((r) => {
            const mine = r.station_id === s.your_station_id;
            return (
              <li key={r.station_id} onClick={() => open(r)}
                  className={`flex items-center gap-3 px-3 py-2.5 ${mine ? "bg-primary-soft/70" : ""} ${r.can_open ? "cursor-pointer" : ""}`}>
                <span className="w-7 shrink-0 text-center num">
                  <b className="block leading-tight">{r.rank ?? "—"}{r.is_tie ? "=" : ""}</b>
                  <RankChange value={r.rank_change} size="sm" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="flex items-center gap-1.5">
                    <span className={`truncate ${mine ? "font-semibold" : "font-medium"}`}>{r.station_name}</span>
                    <ClassBadge cls={r.station_class} />
                    <DataIssueMark text={r.data_issue} />
                  </span>
                  <span className="mt-1 flex items-center gap-2">
                    <span className="flex-1"><Progress pct={r.pct} zone={mine ? "good" : "nodata"} marker={80} barClass={mine ? "bg-primary" : r.zone === "low" ? "bg-low" : "bg-[#C5CFDC]"} /></span>
                    <span className="w-8 text-right text-[11px] text-ink-mute num">{fmtPct(r.pct)}</span>
                  </span>
                </span>
                <span className="min-w-[64px] shrink-0 whitespace-nowrap text-right num">
                  <b className="block">{fmt2(r.total_score)}</b>
                  {r.penalty > 0
                    ? <span className="text-[11px] font-semibold text-low-text">штраф {signed2(-r.penalty)}</span>
                    : r.score_change !== null && <span className={`text-[11px] ${r.score_change < 0 ? "text-low-text" : "text-ink-mute"}`}>{signed2(r.score_change)}</span>}
                </span>
              </li>
            );
          })}
          {!rows.length && <li className="py-10 text-center text-ink-mute">Станции не найдены</li>}
        </ul>
        <div className="hidden overflow-x-auto sm:block">
          <table className="w-full min-w-[960px] text-sm">
            <thead>
              <tr className="border-b border-line text-left text-xs font-medium uppercase tracking-wide text-ink-mute">
                <th className="w-16 py-3 pl-5">Место</th>
                <th className="w-12 py-3 pr-3" title={`Изменение места к ${prevShort.toLowerCase()}`}>±</th>
                <th className="py-3 pr-4">Станция</th>
                <th className="py-3 pr-4 text-right">Итог</th>
                <th className="py-3 pr-4 text-right" title={`Изменение итога к ${prevShort.toLowerCase()}`}>Δ итога</th>
                <th className="py-3 pr-4">12 периодов</th>
                <th className="py-3 pr-4 text-right">К среднему</th>
                <th className="w-48 py-3 pr-4">% от максимума</th>
                <th className="py-3 pr-5">Штраф</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const mine = r.station_id === s.your_station_id;
                return (
                  <Fragment key={r.station_id}>
                    <tr onClick={() => open(r)}
                        className={`border-b border-line ${mine ? "bg-primary-soft/70" : "hover:bg-slate-50"} ${r.can_open ? "cursor-pointer" : ""}`}>
                      <td className="py-2.5 pl-5 num">
                        {r.rank !== null ? (
                          <span className="inline-flex items-center gap-1 font-semibold">
                            {r.rank}
                            {r.is_tie && <Hint text="Одинаковый балл — одинаковое место"><span className="rounded bg-slate-100 px-1 text-[10px] font-medium text-ink-mute">=</span></Hint>}
                            {r.is_close && <Hint text={`Разрыв с соседом меньше ${fmt2(s.min_step)} балла (один критерий) — разница не значима`}><span className="rounded bg-slate-100 px-1 text-[10px] font-medium text-ink-mute">≈</span></Hint>}
                          </span>
                        ) : <span className="text-ink-mute">—</span>}
                      </td>
                      <td className="py-2.5 pr-3"><RankChange value={r.rank_change} size="sm" /></td>
                      <td className="py-2.5 pr-4">
                        <div className="flex items-center gap-2">
                          <span className={mine ? "font-semibold" : "font-medium"}>{r.station_name}</span>
                          <ClassBadge cls={r.station_class} />
                          <DataIssueMark text={r.data_issue} />
                          {s.scope === "class" && r.rank_all !== null && <span className="text-xs text-ink-mute num">{r.rank_all} в ДЦС</span>}
                        </div>
                      </td>
                      <td className="py-2.5 pr-4 text-right num">
                        <b>{fmt2(r.total_score)}</b>
                      </td>
                      <td className="py-2.5 pr-4 text-right num">
                        {r.score_change === null ? <span className="text-ink-mute">—</span>
                          : <span className={r.score_change < 0 ? "text-low-text" : "text-ink"}>{signed2(r.score_change)}</span>}
                      </td>
                      <td className="py-2.5 pr-4"><Sparkline values={r.spark} width={80} height={20} min={2} max={5} color={mine ? "#2D5FA6" : "#64748B"} refValue={4} /></td>
                      <td className="py-2.5 pr-4 text-right num">
                        {r.delta_vs_dcs_avg === null ? <span className="text-ink-mute">—</span> : (
                          <span className={r.delta_vs_dcs_avg < 0 ? "text-low-text" : "text-ink"}>{signed2(r.delta_vs_dcs_avg)}</span>
                        )}
                      </td>
                      <td className="py-2.5 pr-4">
                        <div className="flex items-center gap-2">
                          <div className="flex-1"><Progress pct={r.pct} zone={mine ? "good" : "nodata"} marker={80} barClass={mine ? "bg-primary" : r.zone === "low" ? "bg-low" : "bg-[#C5CFDC]"} /></div>
                          <span className="w-9 text-right text-xs font-semibold text-ink-soft num">{fmtPct(r.pct)}</span>
                        </div>
                      </td>
                      <td className="py-2.5 pr-5">
                        {r.penalty > 0 ? (
                          <Hint text={r.penalty_reasons.join("; ")}>
                            <span className="inline-flex items-center whitespace-nowrap rounded-md bg-low-soft px-1.5 py-0.5 text-[11px] font-semibold text-low-text num">{signed2(-r.penalty)}</span>
                          </Hint>
                        ) : <span className="text-ink-mute">—</span>}
                      </td>
                    </tr>
                  </Fragment>
                );
              })}
              {!rows.length && <tr><td colSpan={9} className="py-10 text-center text-ink-mute">Станции не найдены</td></tr>}
            </tbody>
          </table>
        </div>
        <div className="border-t border-line px-4 py-2.5 text-xs text-ink-mute sm:px-5">
          Одинаковый балл — одинаковое место, следующее пропускается (6, 6, 8). ≈ — разрыв меньше {fmt2(s.min_step)} балла.
          {user?.can_drill_down && " Нажмите на строку, чтобы открыть обзор станции."}
        </div>
      </section>
    </div>
  );
}
