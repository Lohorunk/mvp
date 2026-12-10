import { ArrowDown, ArrowUp } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../api/client";
import DistributionChart from "../components/charts/DistributionChart";
import { Card, ClassBadge, DataIssueMark, ErrorBox, Hint, LiveBadge, Segmented, Spinner, SyncState } from "../components/ui";
import { useIsPhone } from "../lib/useMedia";
import { useAuth } from "../lib/auth";
import { useFilters } from "../lib/filters";
import { agoText, BAR, COLORS, fmt2, fmtDateTime, fmtPct, plural, shortPeriod, signed2, ZONE } from "../lib/format";
import { useApi, useLiveTick } from "../lib/useApi";
import type { HeatRow, Heatmap, Zone } from "../types/api";

type SortKey = "rank" | "total" | string;

function HeatCellView({ pct, zone, title, onClick, compact }: { pct: number | null; zone: Zone; title: string; onClick?: () => void; compact?: boolean }) {
  return (
    <Hint className="relative flex w-full" text={title}>
      <button type="button" onClick={onClick} disabled={!onClick}
              className={`flex w-full items-center justify-center rounded-md font-semibold num ${compact ? "h-8 text-xs" : "h-9 text-sm"} ${onClick ? "hover:ring-2 hover:ring-primary/40" : "cursor-default"}`}
              style={{ background: ZONE[zone].soft, color: ZONE[zone].ink }}>
        {fmtPct(pct)}
      </button>
    </Hint>
  );
}

function HeatTable({ data, selectedId, canOpen, open, compact }: {
  data: Heatmap; selectedId: number | null; canOpen: boolean; open: (stationId: number, direction?: string) => void; compact: boolean;
}) {
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: "rank", desc: false });
  const rows = useMemo(() => {
    const val = (r: HeatRow) => sort.key === "rank" ? -(r.rank ?? 99) : sort.key === "total" ? r.total_score ?? -1
      : r.cells.find((c) => c.direction_code === sort.key)?.pct ?? -1;
    return [...data.rows].sort((a, b) => (sort.desc ? val(b) - val(a) : val(a) - val(b)) * (sort.key === "rank" ? -1 : 1));
  }, [data.rows, sort]);
  const head = (key: SortKey, children: React.ReactNode) => {
    const active = sort.key === key;
    return (
      <button className={`inline-flex items-center gap-1 ${active ? "text-ink" : ""}`}
              onClick={() => setSort({ key, desc: active ? !sort.desc : key !== "rank" })}>
        {children}{active && (sort.desc ? <ArrowDown className="h-3 w-3" /> : <ArrowUp className="h-3 w-3" />)}
      </button>
    );
  };
  const row = (r: HeatRow, avg = false) => {
    const sel = r.station_id === selectedId;
    const muted = false;
    return (
      <tr key={r.station_id ?? "avg"} className={`${avg ? "bg-avg-soft/50" : "border-b border-line"} ${sel ? "bg-primary-soft/70" : ""}`}>
        <td className={`py-1 ${compact ? "pl-1 pr-1" : "pl-4 pr-3"} ${sel ? "border-l-4 border-primary" : "border-l-4 border-transparent"}`}>
          <div className={`flex items-center ${compact ? "gap-1 text-xs" : "gap-2"}`}>
            <span className={`${compact ? "w-4" : "w-5"} shrink-0 text-right text-xs text-ink-mute num`}>{r.rank ?? ""}</span>
            <span className={`${avg || sel ? "font-semibold" : "font-medium"} ${avg ? "text-avg-text" : ""} ${compact ? "truncate" : ""}`}>
              {compact && avg ? "Среднее" : r.station_name}
            </span>
            {r.station_class && !compact && <ClassBadge cls={r.station_class} />}
            {compact && (r.data_issue || r.penalty > 0) && <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-low" title={r.data_issue ?? r.penalty_reasons.join("; ")} />}
          </div>
        </td>
        {r.cells.map((c) => {
          const d = data.directions.find((x) => x.code === c.direction_code)!;
          const zone: Zone = c.zone;
          return (
            <td key={c.direction_code} className={`${compact ? "px-0.5" : "px-1"} py-1 ${muted ? "opacity-50" : ""}`}>
              <HeatCellView compact={compact} pct={c.pct} zone={zone} title={`${r.station_name} · ${d.name}: ${fmt2(c.contribution)} из ${fmt2(c.max_contribution)}`}
                            onClick={!avg && canOpen && r.station_id ? () => open(r.station_id!, c.direction_code) : undefined} />
            </td>
          );
        })}
        <td className={`px-1 py-1 ${muted ? "opacity-50" : ""}`}>
          <div className={`flex items-center justify-center font-bold num ${compact ? "h-8 text-xs" : "h-9 text-sm"}`}>{fmt2(r.total_score)}</div>
        </td>
        {!compact && <td className="py-1 pl-3 pr-4">
          {avg ? <span className="text-xs text-avg-text">{r.note}</span>
            : r.data_issue ? <DataIssueMark text={r.data_issue} />
            : r.penalty > 0 ? (
              <Hint text={r.penalty_reasons.join("; ")}>
                <span className="inline-flex whitespace-nowrap rounded-md bg-low-soft px-1.5 py-0.5 text-[11px] font-semibold text-low-text num">Штраф {signed2(-r.penalty)}</span>
              </Hint>
            ) : null}
        </td>}
      </tr>
    );
  };
  return (
    <div className={compact ? "" : "max-h-[640px] overflow-auto"}>
      <table className={`w-full border-separate border-spacing-0 ${compact ? "table-fixed text-xs" : "min-w-[860px] text-sm"}`}>
        {compact && <colgroup><col className="w-[30%]" />{data.directions.map((d) => <col key={d.code} />)}<col className="w-[14%]" /></colgroup>}
        <thead className={compact ? "bg-white" : "sticky top-0 z-10 bg-white"}>
          <tr className="text-left text-xs font-medium text-ink-mute">
            <th className={`border-b border-line py-2.5 ${compact ? "pl-2" : "pl-4"}`}>{head("rank", "Станция")}</th>
            {data.directions.map((d) => (
              <th key={d.code} className="border-b border-line px-1 py-2.5 text-center">
                {compact ? head(d.code, <span className="text-xs font-semibold text-ink">{d.code}</span>) : (
                  <>
                    {head(d.code, <span className="text-[13px] font-semibold text-ink">{d.code}. {d.name}</span>)}
                    <div className="text-[11px] font-normal num">макс. {fmt2(d.max_contribution)}</div>
                  </>
                )}
              </th>
            ))}
            <th className="border-b border-line px-1 py-2.5 text-center">{head("total", <span className={`${compact ? "text-xs" : "text-[13px]"} font-semibold text-ink`}>Итог</span>)}</th>
            {!compact && <th className="border-b border-line py-2.5 pl-3 pr-4" />}
          </tr>
          {row(data.average_row, true)}
        </thead>
        <tbody>{rows.map((r) => row(r))}</tbody>
      </table>
      {compact && (
        <div className="space-y-0.5 border-t border-line px-2 pt-2 text-[11px] text-ink-mute">
          {data.directions.map((d) => <div key={d.code}><b className="font-semibold text-ink-soft">{d.code}</b> — {d.name}, макс. {fmt2(d.max_contribution)}</div>)}
          <div className="flex items-center gap-1.5"><span className="h-1.5 w-1.5 rounded-full bg-low" />штраф или ошибка обмена данными</div>
        </div>
      )}
    </div>
  );
}

export default function AnalyticsPage() {
  const f = useFilters();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [cls, setCls] = useState<string>("all");
  const phone = useIsPhone();
  const [live, setLive] = useState(false);
  const tick = useLiveTick(live);
  const { data, error, loading } = useApi<Heatmap>(
    f.periodId !== null
      ? () => api.heatmap({ period_id: f.periodId!, methodology_id: f.methodologyId, station_class: cls === "all" ? null : Number(cls) })
      : null,
    [f.periodId, f.methodologyId, cls, tick],
  );
  useEffect(() => setLive(data?.period.is_current ?? false), [data]);
  if (error) return <ErrorBox message={error} />;
  if (!data) return <div className="py-20"><Spinner /></div>;
  const canOpen = !!user?.can_drill_down;
  const open = (stationId: number, direction?: string) => {
    f.setStationId(stationId);
    navigate(direction ? `/?direction=${direction}` : "/");
  };
  const nh = data.norm_history.map((p) => ({ ...p, short: shortPeriod(p.label).replace(/ \d{2}$/, "") }));
  const cur = nh.at(-1);
  const prevN = nh.at(-2);
  const dist = data.distribution;
  const selName = dist?.stations.find((x) => x.station_id === f.stationId)?.station_name ?? null;
  const weak = [...data.weak_indicators].sort((a, b) => b.total_lost - a.total_lost);
  const maxLost = Math.max(...weak.map((w) => w.total_lost), 0.01);
  return (
    <div className={`space-y-4 ${loading ? "opacity-70" : ""}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-lg font-bold tracking-tight sm:text-xl">Аналитика ДЦС <span className="font-medium text-ink-mute">· {data.period.label}</span></h1>
          {data.period.is_current && <LiveBadge asOf={data.data_as_of} />}
        </div>
        <Segmented size="sm" value={cls} onChange={setCls}
          options={[{ value: "all", label: "Все классы" }, { value: "3", label: "3 класс" }, { value: "4", label: "4 класс" }, { value: "5", label: "5 класс" }]} />
      </div>

      <Card title="Станции × направления" subtitle="% от максимума. Сортировка — по заголовку столбца." bodyClass={phone ? "pt-2 pb-3" : "pt-2 pb-1"}
            right={canOpen ? <span className="text-xs text-ink-mute">Клик по ячейке — детали станции</span> : undefined}>
        <HeatTable data={data} selectedId={f.stationId} canOpen={canOpen} open={open} compact={phone} />
      </Card>

      <div className="grid gap-4 xl:grid-cols-5">
        <Card className="xl:col-span-2" title="Станций на норме" subtitle="Итог не ниже 4,00 (80%)"
              right={cur ? <span className="text-sm text-ink-soft num"><b className="text-2xl font-bold text-ink">{cur.at_norm}</b> из {cur.total}
                {prevN && cur.at_norm !== prevN.at_norm && <span className="ml-2 text-xs">{cur.at_norm > prevN.at_norm ? "+" : "−"}{Math.abs(cur.at_norm - prevN.at_norm)} к {shortPeriod(prevN.label)}</span>}</span> : undefined}>
          <div className={phone ? "h-[210px]" : "h-[250px]"}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={nh} margin={{ top: 22, right: phone ? 10 : 16, bottom: 0, left: -24 }}>
                <CartesianGrid stroke={COLORS.grid} vertical={false} />
                <XAxis dataKey="short" tick={{ fontSize: 11, fill: COLORS.mute }} tickLine={false} axisLine={{ stroke: "#E2E8F0" }} interval={phone ? 2 : 0} />
                <YAxis allowDecimals={false} domain={[0, (max: number) => Math.max(max, cur?.total ?? 0)]} tick={{ fontSize: 11, fill: COLORS.mute }} tickLine={false} axisLine={false} />
                <Tooltip cursor={{ stroke: "#A1A1AA", strokeDasharray: "3 3" }}
                         content={({ active, payload }) => {
                           const p = active && payload?.[0]?.payload;
                           if (!p) return null;
                           return (
                             <div className="rounded-lg border border-line bg-white px-3 py-2 text-xs shadow-lg num">
                               <div className="mb-1 font-semibold text-ink">{p.label}{p.is_current ? " · идёт" : ""}</div>
                               <div>На норме: <b>{p.at_norm} из {p.total}</b> ({Math.round((p.at_norm / Math.max(1, p.total)) * 100)}%)</div>
                               <div className="text-ink-mute">Средний итог: {fmt2(p.avg_score)}</div>
                             </div>
                           );
                         }} />
                <Line type="linear" dataKey="at_norm" stroke={COLORS.primary} strokeWidth={2.25} isAnimationActive={false}
                      activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }}
                      dot={(props: { cx?: number; cy?: number; index?: number; payload?: { period_id: number; at_norm: number } }) => {
                        if (props.cx === undefined || props.cy === undefined || !props.payload) return <g key={props.index} />;
                        const sel = props.payload.period_id === data.period.id;
                        return (
                          <g key={props.index}>
                            <circle cx={props.cx} cy={props.cy} r={sel ? 5.5 : 3.5} fill={sel ? COLORS.primary : "#fff"} stroke={COLORS.primary} strokeWidth={sel ? 2 : 1.75} />
                            {sel && <text x={props.cx} y={props.cy - 11} textAnchor="middle" fontSize={12} fontWeight={700} fill={COLORS.ink}>{props.payload.at_norm}</text>}
                          </g>
                        );
                      }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
        <Card className="xl:col-span-3" title="Распределение итогов"
              subtitle={dist ? `${dist.stations.length} ${plural(dist.stations.length, "станция", "станции", "станций")} · средний итог ${fmt2(dist.mean)}` : undefined}>
          {dist ? (
            <>
              <DistributionChart bins={dist.bins} mean={dist.mean} std={dist.std} n={dist.stations.length} baseline={4}
                selectedName={selName} selectedScore={dist.stations.find((x) => x.station_id === f.stationId)?.score ?? null} />
              <div className="mt-1 flex flex-wrap gap-4 text-xs text-ink-soft">
                <span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: BAR.neutral }} />Число станций с таким итогом</span>
                {selName && <span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rounded-sm" style={{ background: BAR.mine }} />Станция «{selName}»</span>}
                <span className="flex items-center gap-1.5"><svg width="20" height="4"><line x1="0" y1="2" x2="20" y2="2" stroke="#334155" strokeWidth="2" /></svg>Общая картина по группе</span>
              </div>
            </>
          ) : <div className="py-6 text-sm text-ink-mute">Недостаточно станций с результатом.</div>}
        </Card>
      </div>

      <Card title="Системные проблемы" subtitle="Где группа теряет больше всего баллов" bodyClass="pb-2 pt-2">
        <ul className="divide-y divide-line border-t border-line sm:hidden">
          {weak.filter((w) => w.total_lost > 0).map((w) => (
            <li key={w.code} className="px-4 py-2.5 text-sm">
              <div className="flex items-start justify-between gap-3">
                <span className="min-w-0"><span className="mr-1.5 text-ink-mute num">{w.code}</span>{w.name}</span>
                <span className="shrink-0 font-semibold num">−{fmt2(w.total_lost)}</span>
              </div>
              <div className="mt-1.5 flex items-center gap-2">
                <div className="h-1.5 flex-1 rounded-full bg-[#EDF1F5]"><div className="h-full rounded-full bg-primary" style={{ width: `${(w.total_lost / maxLost) * 100}%` }} /></div>
              </div>
              <div className="mt-1 text-xs text-ink-mute num">
                {w.source_system} · с потерями {w.stations_below_max} из {w.stations_considered} · в среднем {fmtPct(w.dcs_avg_pct)}
              </div>
            </li>
          ))}
        </ul>
        <div className="hidden overflow-x-auto sm:block">
          <table className="w-full min-w-[780px] text-sm">
            <thead>
              <tr className="border-y border-line text-left text-xs font-medium uppercase tracking-wide text-ink-mute">
                <th className="py-2 pl-5">Показатель</th>
                <th className="py-2 pr-4">Источник</th>
                <th className="w-56 py-2 pr-4">Станций с потерями</th>
                <th className="w-56 py-2 pr-4">Потеряно группой, баллов</th>
                <th className="whitespace-nowrap py-2 pr-5 text-right">Средний %</th>
              </tr>
            </thead>
            <tbody>
              {weak.filter((w) => w.total_lost > 0).map((w) => (
                <tr key={w.code} className="border-b border-line last:border-0">
                  <td className="py-2 pl-5"><span className="mr-1.5 text-ink-mute num">{w.code}</span>{w.name}</td>
                  <td className="py-2 pr-4 text-xs text-ink-mute">{w.source_system}</td>
                  <td className="py-2 pr-4">
                    <div className="flex items-center gap-2">
                      <div className="h-2 flex-1 rounded-full bg-[#EDF1F5]"><div className="h-full rounded-full bg-[#8A9BB5]" style={{ width: `${(w.stations_below_max / w.stations_considered) * 100}%` }} /></div>
                      <span className="w-14 whitespace-nowrap text-right text-xs text-ink-soft num">{w.stations_below_max} из {w.stations_considered}</span>
                    </div>
                  </td>
                  <td className="py-2 pr-4">
                    <div className="flex items-center gap-2">
                      <div className="h-2 flex-1 rounded-full bg-[#EDF1F5]"><div className="h-full rounded-full bg-primary" style={{ width: `${(w.total_lost / maxLost) * 100}%` }} /></div>
                      <span className="w-10 text-right text-xs font-semibold num">{fmt2(w.total_lost)}</span>
                    </div>
                  </td>
                  <td className="py-2 pr-5 text-right text-ink-soft num">{fmtPct(w.dcs_avg_pct)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Синхронизация с источниками" subtitle="Автоматическая подгрузка" bodyClass="pb-2 pt-2">
          <ul className="divide-y divide-line border-t border-line sm:hidden">
            {data.syncs.map((l) => (
              <li key={l.source_system} className="flex items-center justify-between gap-3 px-4 py-2 text-sm">
                <span className="min-w-0">
                  <span className="block">{l.source_system}</span>
                  <span className="block text-xs text-ink-mute num">{fmtDateTime(l.last_sync_at)} · {agoText(l.minutes_ago)}</span>
                </span>
                <SyncState status={l.status} />
              </li>
            ))}
          </ul>
          <table className="hidden w-full text-sm sm:table">
            <thead>
              <tr className="border-y border-line text-left text-xs font-medium uppercase tracking-wide text-ink-mute">
                <th className="py-2 pl-5">Система</th><th className="py-2 pr-4">Последний обмен</th><th className="py-2 pr-5">Состояние</th>
              </tr>
            </thead>
            <tbody>
              {data.syncs.map((l) => (
                <tr key={l.source_system} className="border-b border-line last:border-0">
                  <td className="py-1.5 pl-5">{l.source_system}</td>
                  <td className="py-1.5 pr-4 text-ink-soft num">{fmtDateTime(l.last_sync_at)} · {agoText(l.minutes_ago)}</td>
                  <td className="py-1.5 pr-5"><SyncState status={l.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <div className="space-y-4">
          <Card title="Ошибки обмена данными" subtitle={data.incomplete.length ? `${data.incomplete.length} ${plural(data.incomplete.length, "станция", "станции", "станций")}: данные не получены, показано значение за прошлый период` : "Все данные получены"}>
            {data.incomplete.map((s) => (
              <div key={s.station_id} className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line py-2 text-sm last:border-0">
                <b className="font-medium">{s.station_name}</b>
                <span className="text-ink-soft num">{s.sources.join(", ")} · нет {s.missing.join(", ")}</span>
              </div>
            ))}
          </Card>
        </div>
      </div>
    </div>
  );
}
