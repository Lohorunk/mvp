import type { Zone } from "../types/api";

const nf2 = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const nf1 = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const nf0 = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 });

/** 4.3 → «4,30» */
export const fmt2 = (v: number | null | undefined) => (v === null || v === undefined ? "—" : nf2.format(v));
/** 88 → «88,0» */
export const fmt1 = (v: number | null | undefined) => (v === null || v === undefined ? "—" : nf1.format(v));
export const fmtPct = (v: number | null | undefined, digits: 0 | 1 = 0) =>
  v === null || v === undefined ? "—" : `${digits ? nf1.format(v) : nf0.format(v)}%`;
/** Знак — настоящий минус «−», плюс у положительных. */
export const signed2 = (v: number | null | undefined) =>
  v === null || v === undefined ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : "±"}${nf2.format(Math.abs(v))}`;
export const signedPct = (v: number | null | undefined) =>
  v === null || v === undefined ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : "±"}${nf0.format(Math.abs(v))}%`;

export function plural(n: number, one: string, few: string, many: string) {
  const n10 = n % 10, n100 = n % 100;
  if (n10 === 1 && n100 !== 11) return one;
  if (n10 >= 2 && n10 <= 4 && (n100 < 12 || n100 > 14)) return few;
  return many;
}

export const ZONE: Record<Zone, { label: string; color: string; soft: string; ink: string; text: string; bg: string; bar: string }> = {
  good: { label: "Хорошо", color: "#2F8A5B", soft: "#E4F2EA", ink: "#23704A", text: "text-good-text", bg: "bg-good-soft", bar: "bg-good" },
  reserve: { label: "Есть резерв", color: "#D08C1E", soft: "#FBF1DE", ink: "#94600E", text: "text-reserve-text", bg: "bg-reserve-soft", bar: "bg-reserve" },
  low: { label: "Низкий результат", color: "#C2413A", soft: "#F9E4E2", ink: "#A3332D", text: "text-low-text", bg: "bg-low-soft", bar: "bg-low" },
  nodata: { label: "Нет полного результата", color: "#94A3B8", soft: "#EEF2F6", ink: "#64748B", text: "text-nodata-text", bg: "bg-nodata-soft", bar: "bg-nodata" },
};

export const zoneForPct = (pct: number | null | undefined): Zone =>
  pct === null || pct === undefined ? "nodata" : pct >= 80 ? "good" : pct >= 50 ? "reserve" : "low";

export const COLORS = {
  ink: "#0F172A",
  mute: "#64748B",
  grid: "#EDF1F5",
  primary: "#2D5FA6",
  primarySoft: "#EAF0F8",
  avg: "#8A9BB5",
  avgText: "#5B6B85",
  norm: "#334155",
  brand: "#E21A1A",
};

const MONTHS_SHORT = ["янв", "фев", "мар", "апр", "май", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"];
/** «Октябрь 2026» → «окт 26», «III кв. 2026» → «III кв. 26» */
export function shortPeriod(label: string) {
  const m = /^(\S+) (\d{4})$/.exec(label);
  const names = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"];
  if (m) {
    const i = names.indexOf(m[1].toLowerCase());
    if (i >= 0) return `${MONTHS_SHORT[i]} ${m[2].slice(2)}`;
  }
  return label.replace(/ (\d{2})(\d{2})$/, " $2");
}

/** «2026-11-15» → «15.11.2026» */
export const fmtDate = (iso: string | null | undefined) => (iso ? iso.slice(0, 10).split("-").reverse().join(".") : "—");
/** «2026-11-04T06:00» → «04.11, 06:00» */
export const fmtDateTime = (iso: string | null | undefined) =>
  iso ? `${iso.slice(8, 10)}.${iso.slice(5, 7)}, ${iso.slice(11, 16)}` : "—";

/** Цвета полос рейтинга: один цвет данных, выделяются только «своя» и низкая зона. */
export const BAR = { neutral: "#C5CFDC", mine: "#2D5FA6", low: "#C2413A" };

/** «2026-12-05» → «5 дек» */
export const fmtDay = (iso: string) => `${Number(iso.slice(8, 10))} ${MONTHS_SHORT[Number(iso.slice(5, 7)) - 1]}`;

/** Сколько минут назад → «5 мин назад», «2 ч 5 мин назад» */
export function agoText(min: number) {
  if (min < 1) return "только что";
  if (min < 60) return `${min} мин назад`;
  const h = Math.floor(min / 60), m = min % 60;
  return m ? `${h} ч ${m} мин назад` : `${h} ч назад`;
}
