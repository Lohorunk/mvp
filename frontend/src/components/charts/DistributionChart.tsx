import { useState } from "react";
import { BAR, COLORS, fmt2 } from "../../lib/format";
import { useWidth } from "../../lib/useMedia";

interface Bin { lo: number; hi: number; count: number; stations: string[] }

const L = 34, R = 14, T = 26, B = 36;
const CURVE = "#334155";

/** Сколько станций с каким итогом (шаг 0,25) и поверх — сглаженная линия общей картины по группе
 *  (нормальное распределение по среднему и разбросу; в интерфейсе без терминов). Выбранная станция выделена. */
export default function DistributionChart({ bins, mean, std, n, selectedName, selectedScore, baseline }: {
  bins: Bin[]; mean: number; std: number; n: number; selectedName: string | null; selectedScore: number | null; baseline: number;
}) {
  const [hover, setHover] = useState<Bin | null>(null);
  // ширина в px по контейнеру — на телефоне подписи остаются читаемыми, а не уменьшаются вместе с картинкой
  const [box, boxW] = useWidth<HTMLDivElement>();
  const W = boxW || 640, H = W < 480 ? 230 : 270;
  const lo = bins[0]?.lo ?? 2, hi = bins.at(-1)?.hi ?? 5;
  const step = bins.length ? bins[0].hi - bins[0].lo : 0.25;
  const dens = (v: number) => (std ? (n * step * Math.exp(-0.5 * ((v - mean) / std) ** 2)) / (std * Math.sqrt(2 * Math.PI)) : 0);
  const peak = Math.max(...bins.map((b) => b.count), dens(mean));
  const yMax = Math.max(2, Math.ceil(peak + 0.5));
  const x = (v: number) => L + ((v - lo) / (hi - lo)) * (W - L - R);
  const y = (v: number) => H - B - (v / yMax) * (H - B - T);

  const pts: string[] = [];
  for (let v = lo; v <= hi + 1e-9; v += (hi - lo) / 120) pts.push(`${x(v).toFixed(1)},${y(dens(v)).toFixed(1)}`);
  const yTicks = Array.from({ length: yMax + 1 }, (_, i) => i).filter((i) => yMax <= 6 || i % 2 === 0);
  const xTicks: number[] = [];
  for (let v = Math.ceil(lo * 2) / 2; v <= hi + 1e-9; v += 0.5) xTicks.push(Math.round(v * 100) / 100);
  const selBin = selectedName ? bins.find((b) => b.stations.includes(selectedName)) : undefined;

  return (
    <div className="relative" ref={box}>
      <svg viewBox={`0 0 ${W} ${H}`} className="h-auto w-full" role="img"
           aria-label={`Сколько станций с каким итогом; средний итог ${fmt2(mean)}`}>
        {yTicks.map((t) => (
          <g key={t}>
            <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} stroke={COLORS.grid} />
            <text x={L - 8} y={y(t) + 4} textAnchor="end" fontSize={11} fill={COLORS.mute}>{t}</text>
          </g>
        ))}
        {bins.map((b) => {
          const sel = b === selBin;
          const x0 = x(b.lo) + 1, w = Math.max(0, x(b.hi) - x(b.lo) - 2);
          const h = H - B - y(b.count);
          return (
            <g key={b.lo} onMouseEnter={() => setHover(b)} onMouseLeave={() => setHover(null)}>
              <rect x={x(b.lo)} y={T} width={x(b.hi) - x(b.lo)} height={H - B - T} fill="transparent" />
              {b.count > 0 && <path d={`M${x0},${H - B} v${-(h - 3)} q0,-3 3,-3 h${w - 6} q3,0 3,3 v${h - 3} z`}
                                    fill={sel ? BAR.mine : BAR.neutral} opacity={hover && hover !== b ? 0.7 : 1} />}
              {b.count > 0 && <text x={x0 + w / 2} y={y(b.count) - 5} textAnchor="middle" fontSize={11} fill={COLORS.ink}>{b.count}</text>}
            </g>
          );
        })}
        <polyline points={pts.join(" ")} fill="none" stroke={CURVE} strokeWidth={2} pointerEvents="none" />
        {baseline >= lo && baseline <= hi && (
          <g pointerEvents="none">
            <line x1={x(baseline)} x2={x(baseline)} y1={T - 8} y2={H - B} stroke={COLORS.norm} strokeWidth={1.25} strokeDasharray="2 2" />
            <text x={x(baseline) + 5} y={T - 1} fontSize={11} fill={COLORS.norm}>норма {fmt2(baseline)}</text>
          </g>
        )}
        <line x1={L} x2={W - R} y1={H - B} y2={H - B} stroke="#CBD5E1" />
        {xTicks.map((t) => (
          <text key={t} x={x(t)} y={H - B + 16} textAnchor="middle" fontSize={11} fill={COLORS.mute}>{fmt2(t)}</text>
        ))}
        {selectedScore !== null && selBin && (
          <text x={Math.min(Math.max(x(selectedScore), L + 50), W - R - 50)} y={H - B + 31} textAnchor="middle" fontSize={11} fontWeight={600} fill={COLORS.primary}>
            ▲ {selectedName} {fmt2(selectedScore)}
          </text>
        )}
      </svg>
      {hover && (
        <div className="pointer-events-none absolute rounded-lg border border-line bg-white px-3 py-2 text-xs shadow-lg num"
             style={{ left: `${(x((hover.lo + hover.hi) / 2) / W) * 100}%`, top: 0, transform: "translateX(-50%)", maxWidth: 260 }}>
          <div className="font-semibold text-ink">{fmt2(hover.lo)}–{fmt2(hover.hi)}: {hover.count} {hover.count === 1 ? "станция" : "станций"}</div>
          {hover.stations.length > 0 && <div className="text-ink-soft">{hover.stations.join(", ")}</div>}
        </div>
      )}
    </div>
  );
}
