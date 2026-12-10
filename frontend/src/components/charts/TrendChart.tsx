import { CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { COLORS, fmt2, shortPeriod, signed2 } from "../../lib/format";
import type { HistoryPoint } from "../../types/api";

interface TipProps { active?: boolean; payload?: { payload: HistoryPoint }[]; groupLabel: string }

function Tip({ active, payload, groupLabel }: TipProps) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  const gap = p.station_score !== null && p.group_avg_score !== null ? p.station_score - p.group_avg_score : null;
  return (
    <div className="rounded-lg border border-line bg-white px-3 py-2 text-xs shadow-lg num">
      <div className="mb-1 font-semibold text-ink">{p.label}</div>
      <div className="flex justify-between gap-6"><span>Станция</span><b>{p.station_score === null ? "нет результата" : fmt2(p.station_score)}</b></div>
      <div className="flex justify-between gap-6"><span>Среднее, {groupLabel}</span><b>{fmt2(p.group_avg_score)}</b></div>
      <div className="flex justify-between gap-6 text-ink-mute"><span>Норма</span><span>{fmt2(p.baseline_score)}</span></div>
      {gap !== null && <div className="mt-1 border-t border-line pt-1">К среднему: <b>{signed2(Math.round(gap * 100) / 100)}</b></div>}
      {p.rank_group !== null && <div className="text-ink-mute">Место в группе: {p.rank_group}{p.rank !== null ? ` · в ДЦС: ${p.rank}` : ""}</div>}
    </div>
  );
}

export default function TrendChart({ history, selectedId, yearAgoId, groupLabel, height = 250 }: {
  history: HistoryPoint[]; selectedId: number; yearAgoId?: number | null; groupLabel: string; height?: number;
}) {
  const vals = history.flatMap((h) => [h.station_score, h.group_avg_score]).filter((v): v is number => v !== null);
  const min = Math.max(0, Math.floor((Math.min(...vals, 4) - 0.2) * 2) / 2);
  const step = history.length > 12 ? 3 : history.length > 8 ? 2 : 1;
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center gap-4 text-xs text-ink-soft">
        <span className="flex items-center gap-1.5"><i className="h-[2.5px] w-5 rounded bg-primary" />Станция</span>
        <span className="flex items-center gap-1.5"><svg width="20" height="4"><line x1="0" y1="2" x2="20" y2="2" stroke={COLORS.avg} strokeWidth="2" strokeDasharray="4 3" /></svg>Среднее, {groupLabel}</span>
        <span className="flex items-center gap-1.5"><svg width="20" height="4"><line x1="0" y1="2" x2="20" y2="2" stroke={COLORS.norm} strokeWidth="1" strokeDasharray="2 2" /></svg>Норма 4,00</span>
        {yearAgoId && <span className="flex items-center gap-1.5"><svg width="10" height="10"><circle cx="5" cy="5" r="3.5" fill="#fff" stroke={COLORS.primary} strokeWidth="1.5" /></svg>Год назад</span>}
      </div>
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={history} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
            <CartesianGrid stroke={COLORS.grid} vertical={false} />
            <XAxis dataKey="label" tick={{ fontSize: 11, fill: COLORS.mute }} tickLine={false} axisLine={{ stroke: "#E2E8F0" }}
                   interval={step - 1} tickFormatter={shortPeriod} />
            <YAxis domain={[min, 5]} tickCount={6} tick={{ fontSize: 11, fill: COLORS.mute }} tickLine={false} axisLine={false}
                   tickFormatter={(v: number) => fmt2(v)} width={48} />
            <ReferenceLine y={4} stroke={COLORS.norm} strokeDasharray="2 2" />
            <Tooltip content={<Tip groupLabel={groupLabel} />} cursor={{ stroke: "#A1A1AA", strokeDasharray: "3 3" }} />
            <Line type="linear" dataKey="group_avg_score" stroke={COLORS.avg} strokeWidth={1.75} strokeDasharray="5 4"
                  dot={false} activeDot={{ r: 4 }} isAnimationActive={false} />
            <Line type="linear" dataKey="station_score" stroke={COLORS.primary} strokeWidth={2.25} connectNulls={false}
                  isAnimationActive={false}
                  dot={(props: { cx?: number; cy?: number; payload?: HistoryPoint; index?: number }) => {
                    const id = props.payload?.period_id;
                    if (props.cx === undefined || props.cy === undefined || props.payload?.station_score === null)
                      return <g key={props.index} />;
                    if (id === selectedId)
                      return <circle key={props.index} cx={props.cx} cy={props.cy} r={5.5} fill={COLORS.primary} stroke="#fff" strokeWidth={2} />;
                    if (id === yearAgoId)
                      return <circle key={props.index} cx={props.cx} cy={props.cy} r={4} fill="#fff" stroke={COLORS.primary} strokeWidth={1.75} />;
                    return <g key={props.index} />;
                  }}
                  activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
