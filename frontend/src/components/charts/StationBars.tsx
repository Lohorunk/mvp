import { BAR, COLORS, fmt2, fmtPct, signed2 } from "../../lib/format";
import type { RatingRow } from "../../types/api";
import { ClassBadge, Hint } from "../ui";

/** Ранжированные полосы от нуля (длина пропорциональна баллу), спокойные цвета: все станции серым,
 *  выделена только выбранная. Вычтенный штраф — светлая штриховка после полосы. */
export default function StationBars({
  rows, avg, avgLabel, baseline, max, currentId, onOpen,
}: { rows: RatingRow[]; avg: number | null; avgLabel: string; baseline: number; max: number; currentId: number | null;
     onOpen?: (r: RatingRow) => void }) {
  const lo = 0;
  const x = (v: number) => `${(Math.max(0, v - lo) / (max - lo)) * 100}%`;
  const hasPenalty = rows.some((r) => r.penalty > 0);
  const hatch = "repeating-linear-gradient(135deg, #DCE2EA 0 3px, #fff 3px 6px)";
  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-ink-soft">
        <span className="flex items-center gap-1.5"><i className="h-2.5 w-4 rounded-sm" style={{ background: BAR.mine }} />Выбранная станция</span>
        <span className="flex items-center gap-1.5"><i className="h-2.5 w-4 rounded-sm" style={{ background: BAR.neutral }} />Остальные</span>
        {hasPenalty && <span className="flex items-center gap-1.5"><i className="h-2.5 w-4 rounded-sm border border-[#D5DCE6]" style={{ background: hatch }} />Вычтено штрафом</span>}
        <span className="flex items-center gap-1.5"><svg width="4" height="14"><line x1="2" y1="0" x2="2" y2="14" stroke={COLORS.avg} strokeWidth="2" strokeDasharray="3 2" /></svg>{avgLabel} {fmt2(avg)}</span>
        <span className="flex items-center gap-1.5"><svg width="4" height="14"><line x1="2" y1="0" x2="2" y2="14" stroke={COLORS.norm} strokeWidth="1.5" strokeDasharray="2 2" /></svg>Норма {fmt2(baseline)}</span>
      </div>
      <div className="grid grid-cols-[minmax(96px,128px)_1fr_40px] gap-x-2 sm:grid-cols-[minmax(120px,190px)_1fr_48px] sm:gap-x-3">
        {rows.map((r) => {
          const me = r.station_id === currentId;
          const color = me ? BAR.mine : BAR.neutral;
          const click = onOpen && r.can_open ? () => onOpen(r) : undefined;
          return (
            <div key={r.station_id} className={`contents ${click ? "cursor-pointer" : ""}`} onClick={click}>
              <div className={`flex h-7 items-center gap-2 truncate rounded-l-md pl-1 text-sm ${me ? "bg-primary-soft font-semibold" : ""}`}>
                <span className="w-5 shrink-0 text-right text-xs text-ink-mute num">{r.rank}</span>
                <span className="truncate">{r.station_name}</span>
                <span className="hidden sm:inline"><ClassBadge cls={r.station_class} /></span>
              </div>
              <div className={`relative h-7 ${me ? "bg-primary-soft" : ""}`}>
                <Hint className="absolute inset-y-0 left-0 flex items-center" style={{ width: x(r.total_score) }}
                      text={<span className="num">{r.station_name} · {r.station_class} класс<br />{fmt2(r.total_score)} из {fmt2(max)} ({fmtPct(r.pct, 1)})<br />Место {r.rank ?? "—"}{r.is_tie ? " (разделённое)" : ""} · к среднему {signed2(r.delta_vs_dcs_avg)}{r.penalty > 0 && <><br />Штраф {signed2(-r.penalty)}: {r.penalty_reasons[0]?.split(":")[0]}</>}</span>}>
                  <div className="h-3 w-full rounded-r" style={{ background: color }} />
                </Hint>
                {r.penalty > 0 && (
                  <div className="pointer-events-none absolute top-1/2 h-3 -translate-y-1/2 rounded-r border border-l-0 border-[#D5DCE6]"
                       style={{ left: x(r.total_score), width: x(r.penalty + lo), background: hatch }} />
                )}
                {avg !== null && <div className="pointer-events-none absolute inset-y-0" style={{ left: x(avg), borderLeft: `1.5px dashed ${COLORS.avg}` }} />}
                <div className="pointer-events-none absolute inset-y-0" style={{ left: x(baseline), borderLeft: `1px dashed ${COLORS.norm}` }} />
              </div>
              <div className={`flex h-7 items-center justify-end rounded-r-md pr-1.5 text-sm font-semibold num ${me ? "bg-primary-soft" : ""}`}>
                {fmt2(r.total_score)}
              </div>
            </div>
          );
        })}
        <div />
        <div className="relative mt-1 h-4 text-[11px] text-ink-mute num">
          {[0, 1, 2, 3, 4, 5].map((t) => (
            <span key={t} className="absolute" style={{ left: x(t), transform: t === lo ? "none" : t === max ? "translateX(-100%)" : "translateX(-50%)" }}>
              <span className="sm:hidden">{t}</span><span className="hidden sm:inline">{fmt2(t)}</span>
            </span>
          ))}
        </div>
        <div />
      </div>
    </div>
  );
}
