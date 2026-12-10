import { AlertTriangle, ArrowDown, ArrowUp, ChevronDown, ChevronRight, Database } from "lucide-react";
import { Fragment, forwardRef, useMemo } from "react";
import { Link } from "react-router-dom";
import { fmt2, fmtDateTime, fmtDay, fmtPct, plural, signed2, ZONE } from "../lib/format";
import type { DirectionResult, IndicatorRow } from "../types/api";
import { Segmented, Sparkline } from "./ui";

export type SortMode = "code" | "lost";

interface Props {
  rows: IndicatorRow[];
  directions: DirectionResult[];
  direction: string;
  setDirection: (d: string) => void;
  onlyReserve: boolean;
  setOnlyReserve: (v: boolean) => void;
  sort: SortMode;
  setSort: (s: SortMode) => void;
  expanded: number | null;
  setExpanded: (id: number | null) => void;
  groupLabel: string;
  periodWord: string;
}

export function StreakBadge({ n, word }: { n: number; word: string }) {
  if (n < 2) return null;
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded-md bg-reserve-soft px-1.5 py-0.5 text-[11px] font-semibold text-reserve-text num"
          title={`Показатель теряет баллы ${n} ${word} подряд`}>
      {n} {word} подряд
    </span>
  );
}

/** Последнее изменение балла в периоде (пришло с автоматической подгрузкой). */
export function ChangeMark({ r }: { r: IndicatorRow }) {
  const c = r.last_change;
  if (!c || c.old_score === null || c.new_score === null) return null;
  const up = c.new_score > c.old_score;
  return (
    <span className={`inline-flex items-center gap-0.5 whitespace-nowrap text-[11px] font-semibold ${up ? "text-good-text" : "text-low-text"}`}
          title={`${fmtDateTime(c.occurred_at)}: ${c.old_score} → ${c.new_score} (${signed2(c.delta)} к итогу)`}>
      {up ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />}{fmtDay(c.occurred_at)}
    </span>
  );
}

function Detail({ r }: { r: IndicatorRow }) {
  const c = r.last_change;
  return (
    <div className="grid gap-5 bg-slate-50/70 px-4 py-4 sm:px-6 sm:py-5 md:grid-cols-2">
      <div>
        <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-mute">Факт</div>
        {r.no_data ? (
          <div className="flex gap-2 rounded-lg bg-reserve-soft px-3 py-2 text-sm text-reserve-text">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>Данные из {r.source_system} не получены — ошибка обмена.{r.carried ? " Показано значение за прошлый период." : " Вклад не учтён."}</span>
          </div>
        ) : <div className="text-sm text-ink">{r.fact_text ?? "—"}</div>}
        {r.comment && <div className="mt-2 text-xs text-ink-soft">Комментарий: {r.comment}</div>}
        {c && c.old_score !== null && c.new_score !== null && (
          <div className="mt-2 text-xs text-ink-soft num">
            Изменение {fmtDateTime(c.occurred_at)}: <b className="text-ink">{c.old_score} → {c.new_score}</b> ({signed2(c.delta)} к итогу)
          </div>
        )}
        <div className="mt-3 flex items-center gap-1.5 text-xs text-ink-mute"><Database className="h-3.5 w-3.5" />Источник: {r.source_system}</div>
        {r.why && <div className="mt-3 text-xs text-ink-soft"><b className="font-semibold text-ink">Влияние:</b> {r.why}</div>}
      </div>
      <div>
        <div className="mb-2 flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-ink-mute">
          Критерии
          <Link to={`/methodology#ind-${r.code}`} className="normal-case tracking-normal text-primary hover:underline">Методика</Link>
        </div>
        <ul className="space-y-1.5">
          {[...r.criteria].reverse().map((c) => {
            const current = c.score === r.score;
            return (
              <li key={c.score} className={`flex gap-3 rounded-lg border px-3 py-2 text-sm ${
                current ? "border-primary-line bg-primary-soft font-medium text-ink" : "border-line bg-white text-ink-soft"}`}>
                <span className="w-16 shrink-0 font-semibold num">{c.score} {c.score === 1 ? "балл" : c.score === 0 ? "баллов" : "балла"}</span>
                <span className="flex-1">{c.text}</span>
                {current && <span className="shrink-0 text-xs font-semibold text-primary">сейчас</span>}
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}

const IndicatorTable = forwardRef<HTMLDivElement, Props>(function IndicatorTable(p, ref) {
  const reserveCount = p.rows.filter((r) => r.lost_contribution > 0).length;
  const visible = useMemo(() => {
    let rows = p.rows;
    if (p.direction !== "all") rows = rows.filter((r) => r.direction_code === p.direction);
    if (p.onlyReserve) rows = rows.filter((r) => r.lost_contribution > 0 || r.score === null);
    if (p.sort === "lost") rows = [...rows].sort((a, b) => b.lost_contribution - a.lost_contribution || (a.pct ?? 0) - (b.pct ?? 0));
    return rows;
  }, [p.rows, p.direction, p.onlyReserve, p.sort]);

  return (
    <div ref={ref} className="card scroll-mt-20">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-4 py-4 sm:px-5">
        <h3 className="card-title">Показатели</h3>
        <div className="flex flex-wrap items-center gap-3 print:hidden">
          <button
            onClick={() => p.setOnlyReserve(!p.onlyReserve)}
            className={`btn h-9 border ${p.onlyReserve ? "border-primary bg-primary-soft text-primary-dark" : "border-line bg-white text-ink hover:bg-slate-50"}`}
            aria-pressed={p.onlyReserve}
          >
            С потерями ({reserveCount})
          </button>
          <Segmented<SortMode> size="sm" value={p.sort} onChange={p.setSort}
            options={[{ value: "code", label: "По номеру" }, { value: "lost", label: "По потерям" }]} />
        </div>
      </div>
      <div className="flex gap-1 overflow-x-auto border-b border-line px-2 pt-2 sm:flex-wrap sm:px-5 print:hidden">
        {[{ code: "all", name: "Все направления" }, ...p.directions].map((d) => (
          <button key={d.code} onClick={() => p.setDirection(d.code)}
            className={`-mb-px shrink-0 border-b-2 px-3 py-2 text-sm font-medium transition-colors ${
              p.direction === d.code ? "border-primary text-ink" : "border-transparent text-ink-mute hover:text-ink"}`}>
            {d.code === "all" ? d.name : `${d.code}. ${d.name}`}
          </button>
        ))}
      </div>
      {/* телефон: список карточками вместо широкой таблицы */}
      <ul className="divide-y divide-line sm:hidden">
        {visible.map((r) => {
          const open = p.expanded === r.id;
          return (
            <li key={r.id} data-ind={r.id} className="scroll-mt-4">
              <button onClick={() => p.setExpanded(open ? null : r.id)}
                      className={`flex w-full gap-2 px-3 py-3 text-left ${open ? "bg-slate-50" : ""}`}>
                <span className="mt-0.5 text-ink-mute">{open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}</span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium leading-snug text-ink"><span className="mr-1 text-ink-mute num">{r.code}</span>{r.name}</span>
                  <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-mute num">
                    <span>{r.source_system}</span>
                    <span>вклад {fmt2(r.contribution)} из {fmt2(r.max_contribution)}</span>
                    <ChangeMark r={r} />
                    {r.no_data && <span className="inline-flex items-center gap-0.5 text-[11px] font-semibold text-reserve-text"><AlertTriangle className="h-3 w-3" />нет данных</span>}
                    <StreakBadge n={r.loss_streak} word={p.periodWord} />
                  </span>
                </span>
                <span className="shrink-0 text-right num">
                  <span className="block whitespace-nowrap"><b className="text-base">{r.score ?? "—"}</b><span className="text-ink-mute"> / {r.max_score}</span></span>
                  {r.score !== null && r.lost_contribution > 0
                    ? <span className="block text-xs font-semibold" style={{ color: ZONE[r.zone].ink }}>{signed2(-r.lost_contribution)}</span>
                    : <span className="block text-xs text-ink-mute">0,00</span>}
                </span>
              </button>
              {open && <Detail r={r} />}
            </li>
          );
        })}
        {!visible.length && <li className="py-10 text-center text-sm text-ink-mute">В этом направлении потерь нет.</li>}
      </ul>
      <div className="hidden overflow-x-auto sm:block">
        <table className="w-full min-w-[1000px] text-sm">
          <thead>
            <tr className="border-b border-line text-left text-xs font-medium uppercase tracking-wide text-ink-mute">
              <th className="w-8 py-3 pl-5" />
              <th className="py-3 pr-4">Показатель</th>
              <th className="whitespace-nowrap py-3 pr-4 text-right">Балл</th>
              <th className="whitespace-nowrap py-3 pr-4 text-right">× Вес</th>
              <th className="whitespace-nowrap py-3 pr-4 text-right">= Вклад</th>
              <th className="whitespace-nowrap py-3 pr-4 text-right">Потеря</th>
              <th className="whitespace-nowrap py-3 pr-4">12 {p.periodWord === "мес." ? "мес." : "периодов"}</th>
              <th className="whitespace-nowrap py-3 pr-5 text-right" title={`Средний % выполнения, ${p.groupLabel}`}>Среднее, {p.groupLabel}</th>
            </tr>
          </thead>
          <tbody>
            {visible.map((r) => {
              const open = p.expanded === r.id;
              return (
                <Fragment key={r.id}>
                  <tr data-ind={r.id} onClick={() => p.setExpanded(open ? null : r.id)}
                      className={`cursor-pointer border-b border-line transition-colors hover:bg-slate-50 ${open ? "bg-slate-50" : ""}`}>
                    <td className="py-2.5 pl-5 text-ink-mute">{open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}</td>
                    <td className="py-2.5 pr-4">
                      <div className="font-medium text-ink"><span className="mr-1.5 text-ink-mute num">{r.code}</span>{r.name}</div>
                      <div className="mt-0.5 text-xs text-ink-mute">{r.source_system}</div>
                    </td>
                    <td className="whitespace-nowrap py-2.5 pr-4 text-right num">
                      <b className="text-base">{r.score ?? "—"}</b><span className="text-ink-mute"> / {r.max_score}</span>
                      {r.last_change && <div className="leading-none"><ChangeMark r={r} /></div>}
                      {r.no_data && (
                        <div className="leading-none" title={`Данные из ${r.source_system} не получены — показано значение за прошлый период`}>
                          <span className="inline-flex items-center gap-0.5 text-[11px] font-semibold text-reserve-text"><AlertTriangle className="h-3 w-3" />нет данных</span>
                        </div>
                      )}
                    </td>
                    <td className="whitespace-nowrap py-2.5 pr-4 text-right text-ink-soft num">× {fmt2(r.weight)}</td>
                    <td className="whitespace-nowrap py-2.5 pr-4 text-right num"><b>= {fmt2(r.contribution)}</b><span className="text-xs text-ink-mute"> из {fmt2(r.max_contribution)}</span></td>
                    <td className="whitespace-nowrap py-2.5 pr-4 text-right num">
                      {r.score === null ? <span className="text-ink-mute">нет данных</span> : r.lost_contribution > 0 ? (
                        <span className="font-semibold" style={{ color: ZONE[r.zone].ink }}>{signed2(-r.lost_contribution)}</span>
                      ) : <span className="text-ink-mute">0,00</span>}
                    </td>
                    <td className="py-2.5 pr-4">
                      <div className="flex items-center gap-2">
                        <Sparkline values={r.spark} width={72} height={20} min={0} max={100} />
                        <StreakBadge n={r.loss_streak} word={p.periodWord} />
                      </div>
                    </td>
                    <td className="whitespace-nowrap py-2.5 pr-5 text-right text-ink-soft num">{fmtPct(r.group_avg_pct)}</td>
                  </tr>
                  {open && (
                    <tr className="border-b border-line"><td colSpan={8} className="p-0">
                      <Detail r={r} />
                    </td></tr>
                  )}
                </Fragment>
              );
            })}
            {!visible.length && (
              <tr><td colSpan={8} className="py-10 text-center text-sm text-ink-mute">В этом направлении потерь нет.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="border-t border-line px-4 py-2.5 text-xs text-ink-mute sm:px-5">
        {reserveCount} {plural(reserveCount, "показатель", "показателя", "показателей")} из {p.rows.length} ниже максимума. Вклад = балл × вес.
      </div>
    </div>
  );
});

export default IndicatorTable;
