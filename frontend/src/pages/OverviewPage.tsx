import { AlertTriangle, ArrowDown, ArrowRight, ArrowUp, CheckCircle2 } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, download } from "../api/client";
import { DirectionRows, ScoreComposition } from "../components/charts/DirectionBreakdown";
import DailyChart from "../components/charts/DailyChart";
import TrendChart from "../components/charts/TrendChart";
import IndicatorTable, { StreakBadge, type SortMode } from "../components/IndicatorTable";
import { Card, ErrorBox, ExportButtons, Hint, LiveBadge, RankChange, Segmented, Sparkline, Spinner } from "../components/ui";
import { useFilters } from "../lib/filters";
import { agoText, COLORS, fmt2, fmtDate, fmtDateTime, fmtPct, plural, shortPeriod, signed2 } from "../lib/format";
import { useIsPhone } from "../lib/useMedia";
import { SyncState } from "../components/ui";
import { useApi, useLiveTick } from "../lib/useApi";
import type { Dashboard, IndicatorRow, ScoreEvent } from "../types/api";

function Delta({ value, label, title }: { value: number | null; label: string; title?: string }) {
  if (value === null) return null;
  return (
    <span className="whitespace-nowrap text-xs text-ink-soft num" title={title}>
      <b className={value < 0 ? "text-low-text" : "text-ink"}>{signed2(value)}</b> {label}
    </span>
  );
}

function Kpi({ label, children, footer, onClick, aside, className = "" }: { label: ReactNode; children: ReactNode; footer?: ReactNode; onClick?: () => void; aside?: ReactNode; className?: string }) {
  const Tag = onClick ? "button" : "div";
  return (
    <Tag onClick={onClick} className={`card flex flex-col px-4 py-4 text-left sm:px-5 break-inside-avoid ${className} ${onClick ? "transition hover:border-primary-line hover:shadow-md" : ""}`}>
      <div className="flex items-start justify-between gap-2 text-[13px] font-medium text-ink-mute">{label}{aside}</div>
      <div className="mt-2">{children}</div>
      {footer && <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1 pt-2.5">{footer}</div>}
    </Tag>
  );
}

/** Bullet-полоса: факт, метка нормы 80%, ромб среднего по группе. */
function Bullet({ pct, avgPct }: { pct: number; avgPct: number | null }) {
  return (
    <div className="relative mt-2.5 h-2 w-full rounded-full bg-[#EDF1F5]">
      <div className="h-full rounded-full" style={{ width: `${Math.min(100, pct)}%`, background: COLORS.primary }} />
      <div className="absolute -top-1 -bottom-1 border-l-2 border-dashed" style={{ left: "80%", borderColor: COLORS.norm }} title="Норма 80%" />
      {avgPct !== null && (
        <div className="absolute -top-[3px] -ml-[5px] h-[10px] w-[10px] rotate-45 rounded-[2px] border-2 border-white" style={{ left: `${avgPct}%`, background: COLORS.avg }} title="Среднее по группе" />
      )}
    </div>
  );
}

function Kpis({ d, onReserve, onData }: { d: Dashboard; onReserve: () => void; onData: () => void }) {
  const k = d.kpi;
  const prevShort = k.prev_period_label ? shortPeriod(k.prev_period_label) : "";
  const avgPct = k.group_avg_score !== null ? (k.group_avg_score / k.max_score) * 100 : null;
  const spark = d.history.slice(-12).map((h) => h.station_score);
  const late = d.syncs.filter((x) => x.status === "delayed");
  const freshest = Math.min(...d.syncs.map((x) => x.minutes_ago));
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
      <Kpi label="Итоговая оценка" className="max-sm:col-span-2"
        aside={<Hint text="Итог за 12 периодов; пунктир — норма 4,00"><Sparkline values={spark} width={72} height={22} refValue={4} /></Hint>}
        footer={<>
          {d.period.is_current && <Delta value={k.delta_7d} label="за 7 дн." title={`7 дней назад: ${fmt2(k.score_7d_ago)}`} />}
          <Delta value={k.delta_vs_prev} label={`к ${prevShort}`} title={`${k.prev_period_label}: ${fmt2(k.prev_total_score)}`} />
          <Delta value={k.delta_vs_group_avg} label="к среднему" title={`Среднее, ${k.group_label}: ${fmt2(k.group_avg_score)}`} />
          <Delta value={k.delta_vs_baseline} label="к норме" title="Норма 4,00 (80%)" />
        </>}>
        <div className="flex items-baseline gap-1.5 whitespace-nowrap num">
          <span className="text-[28px] font-bold leading-none tracking-tight sm:text-[34px]">{fmt2(k.total_score)}</span>
          <span className="text-sm font-medium text-ink-mute">/ 5,00 · {fmtPct(k.pct)}</span>
        </div>
        <Bullet pct={k.pct} avgPct={avgPct} />
        {k.penalty > 0 && (
          <Hint className="mt-2 block" text={k.penalty_reasons.join("; ")}>
            <span className="text-xs text-low-text num">Штраф {signed2(-k.penalty)}: {fmt2(k.base_score)} → {fmt2(k.total_score)}</span>
          </Hint>
        )}
      </Kpi>

      <Kpi label={`Место, ${k.group_label}`}
        footer={<span className="text-xs text-ink-soft num">В ДЦС: <b className="text-ink">{k.rank ?? "—"}</b> из {k.rank_total} <RankChange value={k.rank_change} size="sm" /></span>}>
        <div className="flex items-baseline gap-2 num">
          {k.rank_group !== null ? (
            <><span className="text-[28px] font-bold leading-none tracking-tight sm:text-[34px]">{k.rank_group}</span>
              <span className="text-sm font-medium text-ink-mute">из {k.rank_group_total}</span>
              <span className="ml-1"><RankChange value={k.rank_group_change} /></span></>
          ) : <span className="text-2xl font-bold text-ink-mute">—</span>}
        </div>
        <div className="mt-2 text-xs text-ink-mute">
          {k.rank_group === null ? "—"
            : [d.period.is_current && k.rank_group_7d_ago !== null ? `7 дн. назад: ${k.rank_group_7d_ago}` : "",
               k.rank_group_change === null ? "" : `к ${prevShort}: было ${k.prev_rank_group}`].filter(Boolean).join(" · ")}
        </div>
      </Kpi>

      <Kpi label="Резерв до максимума" onClick={onReserve}
        footer={<span className="inline-flex items-center gap-1 text-xs font-semibold text-primary">К таблице <ArrowRight className="h-3.5 w-3.5" /></span>}>
        <div className="flex items-baseline gap-1.5 num">
          <span className="text-[28px] font-bold leading-none tracking-tight sm:text-[34px]">{k.lost_total > 0 ? signed2(-k.lost_total) : "0,00"}</span>
          <span className="text-sm font-medium text-ink-mute">балла</span>
        </div>
        <div className="mt-2 text-xs text-ink-soft num">
          {k.indicators_below_max} {plural(k.indicators_below_max, "показатель", "показателя", "показателей")} с потерями
        </div>
      </Kpi>

      <Kpi label="Данные" onClick={onData} className="max-sm:col-span-2"
        footer={k.data_issue
          ? <Hint text={k.data_issue}><span className="inline-flex items-center gap-1 text-xs font-semibold text-reserve-text"><AlertTriangle className="h-3.5 w-3.5" />Ошибка обмена данными</span></Hint>
          : <span className="inline-flex items-center gap-1 text-xs font-medium text-ink-soft"><CheckCircle2 className="h-3.5 w-3.5 text-good" />Все показатели получены</span>}>
        <div className="flex items-baseline gap-1.5 num">
          <span className="text-[28px] font-bold leading-none tracking-tight sm:text-[34px]">{k.filled}</span>
          <span className="text-sm font-medium text-ink-mute">из {k.total_indicators} получено</span>
        </div>
        <div className="mt-2 text-xs text-ink-soft num">
          {d.period.is_current
            ? <>Обновлено {agoText(freshest)}{late.length ? <> · <span className="font-medium text-reserve-text">отстаёт: {late.map((x) => x.source_system).join(", ")}</span></> : ""}</>
            : <>Итог периода · {fmtDate(d.period.end_date)}</>}
        </div>
      </Kpi>
    </div>
  );
}

function GrowthPoints({ d, periodWord, onPick }: {
  d: Dashboard; periodWord: string; onPick: (r: IndicatorRow) => void;
}) {
  const items = d.top_losses;
  const maxLost = Math.max(...items.map((i) => i.lost_contribution), 0.01);
  return (
    <Card title="Точки роста" right={items.length ? <span className="text-sm font-semibold text-ink-soft num">{signed2(-d.kpi.lost_total)}</span> : undefined}
          bodyClass="px-4 sm:px-5 pb-4 pt-2">
      {!items.length ? (
        <div className="py-6 text-sm text-ink-soft">Все показатели на максимуме.</div>
      ) : (
        <div className="flex h-full flex-col">
          <ol className="-mx-2 divide-y divide-line">
            {items.slice(0, 4).map((r, i) => (
              <li key={r.id} className="px-2 py-2.5">
                <div className="flex items-start gap-3">
                  <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-slate-100 text-[11px] font-bold text-ink-soft num">{i + 1}</span>
                  <div className="min-w-0 flex-1">
                    <button onClick={() => onPick(r)} className="flex w-full items-start justify-between gap-3 text-left">
                      <span className="text-sm font-semibold leading-snug text-ink hover:text-primary"><span className="mr-1 font-medium text-ink-mute num">{r.code}</span>{r.short_name}</span>
                      <span className="shrink-0 text-base font-bold leading-none num">{signed2(-r.lost_contribution)}</span>
                    </button>
                    <div className="mt-1.5 h-1 w-full rounded-full bg-[#EDF1F5]">
                      <div className="h-full rounded-full" style={{ width: `${(r.lost_contribution / maxLost) * 100}%`, background: COLORS.primary }} />
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-mute num">
                      <span>{r.score} из {r.max_score} · вес {fmt2(r.weight)}</span>
                      <StreakBadge n={r.loss_streak} word={periodWord} />
                    </div>
                    {r.fact_text && <div className="mt-1 truncate text-xs text-ink-soft" title={r.fact_text}>{r.fact_text}</div>}
                  </div>
                </div>
              </li>
            ))}
          </ol>
          {items.length > 4 && <div className="pt-1 text-xs text-ink-mute">и ещё {items.length - 4} в таблице показателей</div>}
          <div className="mt-auto space-y-1 border-t border-line pt-2.5 text-xs text-ink-soft num">
            <div>Если устранить все: <b className="text-ink">{fmt2(d.kpi.total_score)} → {fmt2(d.kpi.total_score + d.kpi.lost_total)}</b></div>
          </div>
        </div>
      )}
    </Card>
  );
}

function Changes({ events, isCurrent }: { events: ScoreEvent[]; isCurrent: boolean }) {
  const shown = events.slice(0, 7);
  return (
    <Card title="Последние изменения" subtitle={isCurrent ? "Приходят из систем-источников автоматически" : undefined} bodyClass="px-4 sm:px-5 pb-3 pt-1">
      {!shown.length ? <div className="py-6 text-sm text-ink-soft">Изменений в периоде нет.</div> : (
        <ul className="-mx-2 divide-y divide-line">
          {shown.map((e) => {
            const up = (e.new_score ?? 0) > (e.old_score ?? 0);
            return (
              <li key={`${e.occurred_at}-${e.code}`} className="flex items-start gap-3 px-2 py-2.5">
                <span className={`mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full ${up ? "bg-good-soft text-good-text" : "bg-low-soft text-low-text"}`}>
                  {up ? <ArrowUp className="h-3.5 w-3.5" /> : <ArrowDown className="h-3.5 w-3.5" />}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="truncate text-sm font-semibold"><span className="mr-1 font-medium text-ink-mute num">{e.code}</span>{e.short_name}</span>
                    <span className={`shrink-0 text-sm font-bold num ${up ? "text-ink" : "text-low-text"}`}>{signed2(e.delta)}</span>
                  </div>
                  <div className="mt-0.5 text-xs text-ink-mute num">{fmtDateTime(e.occurred_at)} · балл {e.old_score ?? "—"} → {e.new_score ?? "—"} из {e.max_score}</div>
                  {e.fact_text && <div className="mt-0.5 line-clamp-2 text-xs text-ink-soft">{e.fact_text}</div>}
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {events.length > shown.length && <div className="pt-1 text-xs text-ink-mute">и ещё {events.length - shown.length} за период</div>}
    </Card>
  );
}

function Syncs({ d }: { d: Dashboard }) {
  return (
    <Card title="Синхронизация с источниками" subtitle="Данные подгружаются автоматически" bodyClass="pb-2 pt-3">
      <ul className="divide-y divide-line border-t border-line sm:hidden">
        {d.syncs.map((s) => (
          <li key={s.source_system} className="px-4 py-2.5 text-sm">
            <div className="flex items-center justify-between gap-3">
              <span className="font-medium">{s.source_system}</span>
              <SyncState status={s.status} />
            </div>
            <div className="mt-0.5 text-xs text-ink-mute num">
              {s.indicators.join(", ")} · {agoText(s.minutes_ago)} · каждые {s.interval_minutes >= 60 ? `${s.interval_minutes / 60} ч` : `${s.interval_minutes} мин`}
            </div>
          </li>
        ))}
      </ul>
      <div className="hidden overflow-x-auto sm:block">
        <table className="w-full min-w-[680px] text-sm">
          <thead>
            <tr className="border-y border-line text-left text-xs font-medium uppercase tracking-wide text-ink-mute">
              <th className="py-2 pl-5">Система</th>
              <th className="py-2 pr-4">Показатели</th>
              <th className="py-2 pr-4">Последний обмен</th>
              <th className="py-2 pr-4">Периодичность</th>
              <th className="py-2 pr-5">Состояние</th>
            </tr>
          </thead>
          <tbody>
            {d.syncs.map((s) => (
              <tr key={s.source_system} className="border-b border-line last:border-0">
                <td className="py-2 pl-5 font-medium">{s.source_system}</td>
                <td className="py-2 pr-4 text-ink-soft num">{s.indicators.join(", ")}</td>
                <td className="py-2 pr-4 num">{fmtDateTime(s.last_sync_at)} <span className="text-ink-mute">· {agoText(s.minutes_ago)}</span></td>
                <td className="py-2 pr-4 text-ink-soft num">каждые {s.interval_minutes >= 60 ? `${s.interval_minutes / 60} ч` : `${s.interval_minutes} мин`}</td>
                <td className="py-2 pr-5"><SyncState status={s.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

export default function OverviewPage() {
  const f = useFilters();
  const phone = useIsPhone();
  const [params, setParams] = useSearchParams();
  const ver = 0;
  const ready = f.periodId !== null && f.stationId !== null;
  // текущий период: данные приходят автоматически — экран обновляется сам
  const [live, setLive] = useState(false);
  const tick = useLiveTick(live);
  const { data, error, loading } = useApi<Dashboard>(
    ready ? () => api.dashboard({ period_id: f.periodId!, station_id: f.stationId, methodology_id: f.methodologyId }) : null,
    [f.periodId, f.stationId, f.methodologyId, ver, tick],
  );
  useEffect(() => setLive(data?.period.is_current ?? false), [data]);
  const tableRef = useRef<HTMLDivElement>(null);
  const sourcesRef = useRef<HTMLDivElement>(null);
  const [direction, setDirection] = useState("all");
  const [onlyReserve, setOnlyReserve] = useState(false);
  const [sort, setSort] = useState<SortMode>("code");
  const [expanded, setExpanded] = useState<number | null>(null);
  const [trendMode, setTrendMode] = useState<"days" | "periods">("days");

  useEffect(() => setExpanded(null), [f.periodId, f.stationId]);


  const toTable = (indicatorId?: number) => {
    setDirection("all");
    setSort("lost");
    if (indicatorId) setExpanded(indicatorId);
    else setOnlyReserve(true);
    requestAnimationFrame(() => {
      // строка показателя есть и в таблице, и в списке для телефона — берём видимую
      const el = indicatorId
        ? [...document.querySelectorAll<HTMLElement>(`[data-ind="${indicatorId}"]`)].find((x) => x.offsetParent !== null) ?? tableRef.current
        : tableRef.current;
      el?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  };

  // переход из уведомления (?indicator=ID) или тепловой карты (?direction=код)
  const target = params.get("indicator");
  const dirParam = params.get("direction");
  useEffect(() => {
    if (!data || (!target && !dirParam)) return;
    if (target) toTable(Number(target));
    if (dirParam) {
      setDirection(dirParam);
      setSort("lost");
      requestAnimationFrame(() => tableRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    }
    setParams({}, { replace: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, target, dirParam]);

  if (error) return <ErrorBox message={error} />;
  if (!data) return <div className="py-20"><Spinner /></div>;
  const d = data;
  const periodWord = f.mode === "month" ? "мес." : "кв.";
  const yearAgo = d.history.find((h) => h.label === d.kpi.year_ago_label);
  const showDaily = d.daily.length > 0 && trendMode === "days";

  return (
    <div className={`space-y-4 transition-opacity ${loading ? "opacity-60" : ""}`}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h1 className="text-lg font-bold tracking-tight sm:text-xl">
            {d.station.name} <span className="font-medium text-ink-mute">· {d.station.station_class} класс · {d.period.label}</span>
          </h1>
          {d.period.is_current && <LiveBadge asOf={d.data_as_of} />}
        </div>
        <ExportButtons onExcel={() => download("/export/station.xlsx", { period_id: d.period.id, station_id: d.station.id }, "obzor.xlsx")} />
      </div>

      <Kpis d={d} onReserve={() => toTable()} onData={() => sourcesRef.current?.scrollIntoView({ behavior: "smooth" })} />

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" title="Динамика итога"
          right={<div className="flex items-center gap-3">
            {!showDaily && d.kpi.year_ago_score !== null && (
              <span className="hidden text-xs text-ink-soft num md:inline">{d.kpi.year_ago_label}: <b className="text-ink">{fmt2(d.kpi.year_ago_score)}</b> · <Delta value={d.kpi.delta_vs_year_ago} label="за год" /></span>
            )}
            {d.daily.length > 0 && (
              <span className="print:hidden"><Segmented<"days" | "periods"> size="sm" value={trendMode} onChange={setTrendMode}
                options={[{ value: "days", label: "По дням" }, { value: "periods", label: f.mode === "month" ? "По месяцам" : "По кварталам" }]} /></span>
            )}
          </div>}>
          {showDaily
            ? <DailyChart daily={d.daily} monthEnd={d.period.end_date} groupLabel={d.kpi.group_label} height={phone ? 240 : 330} />
            : <TrendChart history={d.history} selectedId={d.period.id} yearAgoId={yearAgo?.period_id} groupLabel={d.kpi.group_label} height={phone ? 240 : 330} />}
        </Card>
        <GrowthPoints d={d} periodWord={periodWord} onPick={(r) => toTable(r.id)} />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card className={d.events.length ? "xl:col-span-2" : "xl:col-span-3"} title="Оценка по направлениям"
          right={<Link to="/methodology#calc" className="text-xs font-medium text-primary hover:underline print:hidden">Как считается</Link>}>
          <ScoreComposition directions={d.directions} total={d.kpi.total_score} max={d.kpi.max_score} />
          <div className="mt-4"><DirectionRows directions={d.directions} groupLabel={d.kpi.group_label} /></div>
        </Card>
        {d.events.length > 0 && <Changes events={d.events} isCurrent={d.period.is_current} />}
      </div>

      <IndicatorTable
        ref={tableRef}
        rows={d.indicators}
        directions={d.directions}
        direction={direction}
        setDirection={setDirection}
        onlyReserve={onlyReserve}
        setOnlyReserve={setOnlyReserve}
        sort={sort}
        setSort={setSort}
        expanded={expanded}
        setExpanded={setExpanded}
        groupLabel={d.kpi.group_label}
        periodWord={periodWord}
      />

      <div ref={sourcesRef} className="scroll-mt-20"><Syncs d={d} /></div>

    </div>
  );
}
