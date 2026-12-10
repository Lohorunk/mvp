import { AlertTriangle, ArrowDown, ArrowUp, CheckCircle2, CircleDashed, FileSpreadsheet, Loader2, MinusCircle, Printer, RefreshCw, XCircle } from "lucide-react";
import { useRef, useState, type CSSProperties, type ReactNode } from "react";
import { COLORS, plural, ZONE } from "../lib/format";
import type { Zone } from "../types/api";

export function Spinner({ label = "Загрузка…" }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 text-sm text-ink-mute">
      <Loader2 className="h-4 w-4 animate-spin" /> {label}
    </div>
  );
}

export function ErrorBox({ message }: { message: string }) {
  return (
    <div className="card flex items-center gap-3 border-low/30 bg-low-soft p-4 text-sm text-low-text">
      <AlertTriangle className="h-5 w-5 shrink-0" /> Не удалось загрузить данные: {message}
    </div>
  );
}

const ZONE_ICON: Record<Zone, typeof CheckCircle2> = {
  good: CheckCircle2,
  reserve: MinusCircle,
  low: XCircle,
  nodata: CircleDashed,
};

export function ZoneBadge({ zone, label, size = "md" }: { zone: Zone; label?: string; size?: "sm" | "md" }) {
  const z = ZONE[zone];
  const Icon = ZONE_ICON[zone];
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap rounded-full font-medium ${z.bg} ${z.text} ${
        size === "sm" ? "px-2 py-0.5 text-[11px]" : "px-2.5 py-1 text-xs"
      }`}
    >
      <Icon className={size === "sm" ? "h-3 w-3" : "h-3.5 w-3.5"} aria-hidden />
      {label ?? z.label}
    </span>
  );
}

/** Ошибка обмена с системой-источником: данные по части показателей не поступили. */
export function DataIssueMark({ text }: { text: string | null | undefined }) {
  if (!text) return null;
  return (
    <Hint text={text}>
      <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-md bg-reserve-soft px-1.5 py-0.5 text-[11px] font-semibold text-reserve-text">
        <AlertTriangle className="h-3 w-3" />нет данных
      </span>
    </Hint>
  );
}

/** Всплывающая подсказка без внешних библиотек. Не выходит за край экрана (важно на телефоне). */
export function Hint({
  text, children, side = "top", className = "relative inline-flex",
  style,
}: { text: ReactNode; children: ReactNode; side?: "top" | "bottom"; className?: string; style?: CSSProperties }) {
  const tip = useRef<HTMLSpanElement>(null);
  const [dx, setDx] = useState(0);
  const place = () => {
    const el = tip.current;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const left = r.left - dx, right = r.right - dx, pad = 8, vw = document.documentElement.clientWidth;
    setDx(right > vw - pad ? vw - pad - right : left < pad ? pad - left : 0);
  };
  return (
    <span className={`group ${className}`} style={style} onPointerEnter={place} onFocus={place}>
      {children}
      <span
        ref={tip}
        role="tooltip"
        style={{ transform: `translateX(calc(-50% + ${dx}px))` }}
        className={`pointer-events-none invisible absolute left-1/2 z-30 w-max max-w-[min(260px,calc(100vw-16px))] rounded-lg bg-ink px-2.5 py-1.5 text-xs font-normal leading-snug text-white opacity-0 shadow-lg transition-opacity group-hover:visible group-hover:opacity-100 ${
          side === "top" ? "bottom-full mb-2" : "top-full mt-2"
        }`}
      >
        {text}
      </span>
    </span>
  );
}

export function ClassBadge({ cls }: { cls: number }) {
  return (
    <span className="inline-flex items-center rounded-md border border-line bg-slate-50 px-1.5 py-0.5 text-[11px] font-medium text-ink-soft num">
      {cls} кл.
    </span>
  );
}

export function Segmented<T extends string>({
  value, onChange, options, size = "md",
}: { value: T; onChange: (v: T) => void; options: { value: T; label: ReactNode }[]; size?: "sm" | "md" }) {
  return (
    <div className="inline-flex rounded-lg bg-slate-100 p-0.5" role="tablist">
      {options.map((o) => (
        <button
          key={o.value}
          role="tab"
          aria-selected={value === o.value}
          onClick={() => onChange(o.value)}
          className={`rounded-md font-medium transition-colors ${size === "sm" ? "px-2.5 py-1 text-xs" : "px-3 py-1.5 text-sm"} ${
            value === o.value ? "bg-white text-ink shadow-sm" : "text-ink-mute hover:text-ink"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function Progress({ pct, zone, height = 6, marker, barClass }: { pct: number; zone: Zone; height?: number; marker?: number; barClass?: string }) {
  return (
    <div className="relative w-full rounded-full bg-slate-100" style={{ height }}>
      <div className={`h-full rounded-full ${barClass ?? ZONE[zone].bar}`} style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} />
      {marker !== undefined && (
        <div className="absolute -top-1 -bottom-1 w-px border-l border-dashed border-ink-soft" style={{ left: `${marker}%` }} />
      )}
    </div>
  );
}

export function SectionHeader({ title, subtitle, right }: { title: ReactNode; subtitle?: ReactNode; right?: ReactNode }) {
  return (
    <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h2 className="text-lg font-semibold text-ink">{title}</h2>
        {subtitle && <p className="mt-0.5 text-sm text-ink-mute">{subtitle}</p>}
      </div>
      {right}
    </div>
  );
}

export function Card({ title, subtitle, right, children, className = "", bodyClass = "px-4 pb-5 pt-3 sm:px-5" }: {
  title: ReactNode; subtitle?: ReactNode; right?: ReactNode; children: ReactNode; className?: string; bodyClass?: string;
}) {
  return (
    <section className={`card flex flex-col break-inside-avoid ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2 px-4 pt-4 sm:px-5">
        <div className="min-w-0">
          <h3 className="card-title">{title}</h3>
          {subtitle && <p className="card-sub mt-0.5">{subtitle}</p>}
        </div>
        {right}
      </div>
      <div className={`min-w-0 flex-1 ${bodyClass}`}>{children}</div>
    </section>
  );
}

/** Мини-тренд без осей: линия по значениям, последняя точка выделена. */
export function Sparkline({ values, width = 84, height = 22, min, max, color = COLORS.primary, refValue }: {
  values: (number | null)[]; width?: number; height?: number; min?: number; max?: number; color?: string; refValue?: number;
}) {
  const nums = values.filter((v): v is number => v !== null);
  if (nums.length < 2) return <svg width={width} height={height} aria-hidden />;
  const lo = min ?? Math.min(...nums, refValue ?? Infinity);
  const hi = max ?? Math.max(...nums, refValue ?? -Infinity);
  const span = hi - lo || 1;
  const x = (i: number) => 2 + (i * (width - 4)) / (values.length - 1);
  const y = (v: number) => height - 3 - ((v - lo) / span) * (height - 6);
  let d = "";
  values.forEach((v, i) => {
    if (v === null) return;
    d += `${d && values[i - 1] !== null ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
  });
  const lastIdx = values.length - 1 - [...values].reverse().findIndex((v) => v !== null);
  const last = values[lastIdx] as number;
  return (
    <svg width={width} height={height} className="overflow-visible" aria-hidden>
      {refValue !== undefined && <line x1={0} x2={width} y1={y(refValue)} y2={y(refValue)} stroke={COLORS.norm} strokeWidth={0.75} strokeDasharray="2 2" />}
      <path d={d} fill="none" stroke={color} strokeWidth={1.5} strokeLinejoin="round" />
      <circle cx={x(lastIdx)} cy={y(last)} r={2.5} fill={color} />
    </svg>
  );
}

/** Изменение места: стрелка + число (цвет дублирует знак). */
export function RankChange({ value, size = "md" }: { value: number | null; size?: "sm" | "md" }) {
  if (value === null) return <span className="text-ink-mute">—</span>;
  const cls = size === "sm" ? "text-xs" : "text-sm";
  if (value === 0) return <span className={`${cls} text-ink-mute num`} title="Место не изменилось">=</span>;
  const up = value > 0;
  const Icon = up ? ArrowUp : ArrowDown;
  return (
    <span className={`inline-flex items-center gap-0.5 font-semibold num ${cls} ${up ? "text-good-text" : "text-low-text"}`}
          title={`${up ? "Поднялась" : "Опустилась"} на ${Math.abs(value)} ${plural(Math.abs(value), "место", "места", "мест")}`}>
      <Icon className={size === "sm" ? "h-3 w-3" : "h-3.5 w-3.5"} />{Math.abs(value)}
    </span>
  );
}

export function ExportButtons({ onExcel }: { onExcel: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  return (
    <div className="flex items-center gap-2 print:hidden">
      <button className="btn-ghost h-9" disabled={busy}
              onClick={async () => { setBusy(true); try { await onExcel(); } finally { setBusy(false); } }}>
        {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileSpreadsheet className="h-4 w-4" />}Excel
      </button>
      <button className="btn-ghost h-9" onClick={() => window.print()}><Printer className="h-4 w-4" />PDF</button>
    </div>
  );
}

/** Метка «данные на …» для текущего (ещё идущего) периода. */
export function LiveBadge({ asOf }: { asOf: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-primary-soft px-2.5 py-1 text-xs font-medium text-primary-dark num"
          title="Период идёт, данные подгружаются из систем-источников автоматически">
      <span className="h-1.5 w-1.5 rounded-full bg-primary" />на {asOf.slice(8, 10)}.{asOf.slice(5, 7)}, {asOf.slice(11, 16)}
    </span>
  );
}

/** Состояние обмена с системой-источником. */
export function SyncState({ status }: { status: string }) {
  return status === "ok"
    ? <span className="inline-flex shrink-0 items-center gap-1 text-xs text-ink-soft"><CheckCircle2 className="h-3.5 w-3.5 text-good" />в норме</span>
    : <span className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-reserve-text"><RefreshCw className="h-3.5 w-3.5" />отстаёт</span>;
}
