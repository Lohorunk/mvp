import { COLORS, fmt2, fmtPct, signedPct, ZONE } from "../../lib/format";
import type { DirectionResult } from "../../types/api";
import { Hint } from "../ui";

/** Состав итоговой оценки: сегменты-вклады направлений на шкале 0–5,00 и резерв. */
export function ScoreComposition({ directions, total, max }: { directions: DirectionResult[]; total: number; max: number }) {
  const lost = max - total;
  return (
    <div>
      <div className="flex h-8 w-full overflow-hidden rounded-md">
        {directions.map((d, i) => (
          <Hint key={d.code} className="relative flex h-full" style={{ width: `${(d.contribution / max) * 100}%` }}
                text={<span className="num">{d.name}: {fmt2(d.contribution)} из {fmt2(d.max_contribution)}</span>}>
            <div className={`flex h-full w-full items-center justify-center text-xs font-semibold text-white num ${i > 0 ? "border-l-2 border-white" : ""}`}
                 style={{ background: COLORS.primary, opacity: 1 - i * 0.14 }}>
              {d.contribution >= 0.3 && fmt2(d.contribution)}
            </div>
          </Hint>
        ))}
        {lost > 0.001 && (
          <Hint className="relative flex h-full" style={{ width: `${(lost / max) * 100}%` }}
                text={<span className="num">Резерв до максимума: {fmt2(lost)} балла</span>}>
            <div className="flex h-full w-full items-center justify-center border-l-2 border-white text-xs font-semibold text-ink-soft num"
                 style={{ background: "repeating-linear-gradient(135deg,#EEF2F6 0 6px,#E2E8F0 6px 8px)" }}>
              −{fmt2(lost)}
            </div>
          </Hint>
        )}
      </div>
      <div className="mt-1.5 flex text-[11px] text-ink-mute">
        {directions.map((d) => (
          <div key={d.code} className="truncate pr-2" style={{ width: `${(d.contribution / max) * 100}%` }}>
            <span className="sm:hidden">{d.code}</span><span className="hidden sm:inline">{d.code}. {d.name}</span>
          </div>
        ))}
        {lost > 0.001 && <div className="truncate" style={{ width: `${(lost / max) * 100}%` }}>Резерв</div>}
      </div>
    </div>
  );
}

/** Направления: вклад, bullet-полоса % (норма 80% и среднее по группе), отклонение от среднего группы. */
export function DirectionRows({ directions, groupLabel }: { directions: DirectionResult[]; groupLabel: string }) {
  const grid = "grid grid-cols-[minmax(150px,1.3fr)_100px_minmax(160px,2.4fr)_56px_80px] items-center gap-x-4";
  const bar = (d: DirectionResult) => (
    <div className="relative h-6 w-full">
      <div className="absolute inset-y-[7px] left-0 right-0 rounded-full bg-[#EDF1F5]" />
      <div className="absolute inset-y-[7px] left-0 rounded-full" style={{ width: `${d.pct}%`, background: COLORS.primary }} />
      <div className="absolute inset-y-0 border-l-2 border-dashed" style={{ left: "80%", borderColor: COLORS.norm }} />
      {d.group_avg_pct !== null && (
        <div className="absolute top-[3px] -ml-[7px] h-[14px] w-[14px] rotate-45 rounded-[2px] border-2 border-white"
             style={{ left: `${d.group_avg_pct}%`, background: COLORS.avg }} />
      )}
    </div>
  );
  const legend = (
    <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-ink-soft">
      <span className="flex items-center gap-1.5"><i className="h-2 w-5 rounded-full" style={{ background: COLORS.primary }} />Станция</span>
      <span className="flex items-center gap-1.5"><i className="h-2.5 w-2.5 rotate-45 rounded-[2px]" style={{ background: COLORS.avg }} />Среднее, {groupLabel}</span>
      <span className="flex items-center gap-1.5"><i className="h-3.5 border-l-2 border-dashed" style={{ borderColor: COLORS.norm }} />Норма 80%</span>
    </div>
  );
  return (
    <>
    {/* телефон: направление в две строки — вклад справа, полоса с процентом под названием */}
    <div className="sm:hidden">
      {directions.map((d) => (
        <div key={d.code} className="border-b border-line py-2.5 last:border-0">
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-sm font-medium text-ink"><span className="text-ink-mute num">{d.code}.</span> {d.name}</span>
            <span className="shrink-0 text-sm num"><b>{fmt2(d.contribution)}</b><span className="text-ink-mute"> из {fmt2(d.max_contribution)}</span></span>
          </div>
          <div className="mt-1 flex items-center gap-3">
            <div className="flex-1">{bar(d)}</div>
            <span className="w-10 text-right text-sm font-semibold num">{fmtPct(d.pct)}</span>
            <span className={`w-11 text-right text-xs font-semibold num ${d.delta_vs_group_pct !== null && d.delta_vs_group_pct < 0 ? "text-low-text" : "text-ink-soft"}`}>
              {d.delta_vs_group_pct !== null && signedPct(d.delta_vs_group_pct)}
            </span>
          </div>
        </div>
      ))}
      {legend}
      <div className="mt-1 text-[11px] text-ink-mute">Справа — % от максимума и разница со средним, {groupLabel}.</div>
    </div>
    <div className="hidden overflow-x-auto sm:block">
      <div className="min-w-[620px]">
        <div className={`${grid} border-b border-line pb-2 text-[11px] font-medium uppercase tracking-wide text-ink-mute`}>
          <div>Направление</div>
          <div className="text-right">Вклад</div>
          <div>% от максимума</div>
          <div className="text-right">Факт</div>
          <div className="text-right">К среднему</div>
        </div>
        {directions.map((d) => (
          <div key={d.code} className={`${grid} border-b border-line py-2.5 last:border-0`}>
            <div className="text-sm font-medium text-ink"><span className="text-ink-mute num">{d.code}.</span> {d.name}</div>
            <div className="text-right text-sm num"><b>{fmt2(d.contribution)}</b><span className="text-ink-mute"> из {fmt2(d.max_contribution)}</span></div>
            <Hint className="relative block w-full"
                  text={<span className="num">{d.name}<br />Станция: {fmtPct(d.pct, 1)}<br />Среднее, {groupLabel}: {fmtPct(d.group_avg_pct, 1)}<br />Среднее по ДЦС: {fmtPct(d.dcs_avg_pct, 1)}<br />Норма: 80%</span>}>
              {bar(d)}
            </Hint>
            <div className="flex items-center justify-end gap-1.5 text-sm font-semibold num">
              {d.zone !== "good" && <i className="h-2 w-2 rounded-full" style={{ background: ZONE[d.zone].color }} title={ZONE[d.zone].label} />}
              {fmtPct(d.pct)}
            </div>
            <div className="text-right text-sm font-semibold num">
              {d.delta_vs_group_pct !== null && (
                <span className={d.delta_vs_group_pct >= 0 ? "text-ink" : "text-low-text"}>{signedPct(d.delta_vs_group_pct)}</span>
              )}
            </div>
          </div>
        ))}
        {legend}
      </div>
    </div>
    </>
  );
}
