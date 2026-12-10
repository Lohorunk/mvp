import { CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { COLORS, fmt2, fmtDay, signed2 } from "../../lib/format";
import type { DailyPoint } from "../../types/api";

function Tip({ active, payload, groupLabel }: { active?: boolean; payload?: { payload: DailyPoint }[]; groupLabel: string }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  const gap = p.station_score !== null && p.group_avg_score !== null ? p.station_score - p.group_avg_score : null;
  return (
    <div className="rounded-lg border border-line bg-white px-3 py-2 text-xs shadow-lg num">
      <div className="mb-1 font-semibold text-ink">{fmtDay(p.date)}</div>
      <div className="flex justify-between gap-6"><span>Станция</span><b>{fmt2(p.station_score)}</b></div>
      <div className="flex justify-between gap-6"><span>Среднее, {groupLabel}</span><b>{fmt2(p.group_avg_score)}</b></div>
      {gap !== null && <div className="mt-1 border-t border-line pt-1">К среднему: <b>{signed2(Math.round(gap * 100) / 100)}</b></div>}
      {p.rank_group !== null && <div className="text-ink-mute">Место в группе: {p.rank_group}</div>}
    </div>
  );
}

/** Ход итога по дням текущего месяца: ступенчатая линия, точки — дни, когда итог изменился. */
export default function DailyChart({ daily, monthEnd, groupLabel, height = 330 }: {
  daily: DailyPoint[]; monthEnd: string; groupLabel: string; height?: number;
}) {
  // ось — весь месяц, будущие дни пустые
  const days: DailyPoint[] = [...daily];
  const last = daily.at(-1);
  if (last) {
    const d = new Date(`${last.date}T00:00:00`);
    const end = new Date(`${monthEnd}T00:00:00`);
    for (d.setDate(d.getDate() + 1); d <= end; d.setDate(d.getDate() + 1)) {
      const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      days.push({ date: iso, station_score: null, group_avg_score: null, dcs_avg_score: null, rank_group: null, baseline_score: 4 });
    }
  }
  const vals = daily.flatMap((h) => [h.station_score, h.group_avg_score]).filter((v): v is number => v !== null);
  const min = Math.max(0, Math.floor((Math.min(...vals, 4) - 0.2) * 2) / 2);
  const changed = new Set(daily.filter((p, i) => i > 0 && p.station_score !== daily[i - 1].station_score).map((p) => p.date));
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-4 text-xs text-ink-soft">
        <span className="flex items-center gap-1.5"><i className="h-[2.5px] w-5 rounded bg-primary" />Станция</span>
        <span className="flex items-center gap-1.5"><svg width="20" height="4"><line x1="0" y1="2" x2="20" y2="2" stroke={COLORS.avg} strokeWidth="2" strokeDasharray="4 3" /></svg>Среднее, {groupLabel}</span>
        <span className="flex items-center gap-1.5"><svg width="20" height="4"><line x1="0" y1="2" x2="20" y2="2" stroke={COLORS.norm} strokeWidth="1" strokeDasharray="2 2" /></svg>Норма 4,00</span>
        <span className="flex items-center gap-1.5"><svg width="10" height="10"><circle cx="5" cy="5" r="3.5" fill={COLORS.primary} /></svg>Изменение итога</span>
      </div>
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={days} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
            <CartesianGrid stroke={COLORS.grid} vertical={false} />
            <XAxis dataKey="date" tick={{ fontSize: 11, fill: COLORS.mute }} tickLine={false} axisLine={{ stroke: "#E2E8F0" }}
                   interval={2} tickFormatter={(v: string) => String(Number(v.slice(8, 10)))} />
            <YAxis domain={[min, 5]} tickCount={6} tick={{ fontSize: 11, fill: COLORS.mute }} tickLine={false} axisLine={false}
                   tickFormatter={(v: number) => fmt2(v)} width={48} />
            <ReferenceLine y={4} stroke={COLORS.norm} strokeDasharray="2 2" />
            {last && <ReferenceLine x={last.date} stroke="#CBD5E1" label={{ value: "сегодня", position: "insideTopRight", fontSize: 11, fill: COLORS.mute }} />}
            <Tooltip content={<Tip groupLabel={groupLabel} />} cursor={{ stroke: "#A1A1AA", strokeDasharray: "3 3" }} />
            <Line type="stepAfter" dataKey="group_avg_score" stroke={COLORS.avg} strokeWidth={1.75} strokeDasharray="5 4"
                  dot={false} activeDot={{ r: 4 }} isAnimationActive={false} />
            <Line type="stepAfter" dataKey="station_score" stroke={COLORS.primary} strokeWidth={2.25} isAnimationActive={false}
                  dot={(props: { cx?: number; cy?: number; payload?: DailyPoint; index?: number }) =>
                    props.cx !== undefined && props.cy !== undefined && props.payload && changed.has(props.payload.date)
                      ? <circle key={props.index} cx={props.cx} cy={props.cy} r={4.5} fill={COLORS.primary} stroke="#fff" strokeWidth={2} />
                      : <g key={props.index} />}
                  activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
