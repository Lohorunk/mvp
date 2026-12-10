import { BarChart3, Bell, BookOpen, Grid3x3, LayoutDashboard, LogOut, TrainFront } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { STATIC_DEMO } from "../lib/staticDemo";
import { useAuth } from "../lib/auth";
import { useFilters } from "../lib/filters";
import { plural } from "../lib/format";
import type { Notification, PeriodType } from "../types/api";
import { ErrorBox, Segmented } from "./ui";

const NAV = [
  { to: "/", label: "Обзор станции", short: "Обзор", icon: LayoutDashboard, end: true },
  { to: "/rating", label: "Рейтинг", short: "Рейтинг", icon: BarChart3, end: false },
  { to: "/analytics", label: "Аналитика ДЦС", short: "Аналитика", icon: Grid3x3, end: false },
  { to: "/methodology", label: "Методика", short: "Методика", icon: BookOpen, end: false },
];

function Sidebar() {
  const { user, logout } = useAuth();
  const initials = user?.full_name.split(" ").slice(0, 2).map((w) => w[0]).join("") ?? "";
  return (
    <aside className="fixed inset-y-0 left-0 z-20 hidden w-60 flex-col border-r border-line bg-white lg:flex print:hidden">
      <div className="flex items-center gap-2.5 px-5 py-5">
        <div className="grid h-9 w-9 place-items-center rounded-lg bg-brand text-white">
          <TrainFront className="h-5 w-5" />
        </div>
        <div className="leading-tight">
          <div className="text-[13px] font-bold tracking-wide text-brand">РЖД</div>
          <div className="text-sm font-semibold text-ink">Рейтинг сотрудника</div>
        </div>
      </div>
      <nav className="mt-2 flex-1 space-y-1 px-3">
        {NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive ? "bg-brand-soft text-brand" : "text-ink-soft hover:bg-slate-50 hover:text-ink"
              }`
            }
          >
            {({ isActive }) => (
              <>
                {isActive && <span className="absolute -left-3 top-2 bottom-2 w-1 rounded-r bg-brand" />}
                <Icon className="h-[18px] w-[18px]" />
                {label}
              </>
            )}
          </NavLink>
        ))}
      </nav>
      <div className="m-3 rounded-xl border border-line bg-slate-50 p-3">
        <div className="flex items-center gap-3">
          <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-ink text-xs font-semibold text-white">{initials}</div>
          <div className="min-w-0 leading-tight">
            <div className="truncate text-sm font-semibold" title={user?.full_name}>{user?.full_name}</div>
            <div className="truncate text-xs text-ink-mute" title={user?.position}>{user?.position}</div>
          </div>
        </div>
        {!STATIC_DEMO && <button onClick={logout} className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg py-1.5 text-xs font-medium text-ink-mute hover:bg-white hover:text-ink">
          <LogOut className="h-3.5 w-3.5" /> Выйти
        </button>}
      </div>
    </aside>
  );
}

/** Телефон и планшет: нижняя панель с четырьмя разделами — до неё легко дотянуться большим пальцем. */
function MobileNav() {
  return (
    <nav className="pb-safe fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white/95 backdrop-blur lg:hidden print:hidden"
         aria-label="Разделы">
      <div className="mx-auto grid max-w-lg grid-cols-4">
        {NAV.map(({ to, short, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end}
            className={({ isActive }) => `flex flex-col items-center gap-0.5 pb-1.5 pt-2 text-[11px] font-medium ${isActive ? "text-brand" : "text-ink-mute"}`}>
            {({ isActive }) => (
              <>
                <span className={`grid h-7 w-12 place-items-center rounded-full ${isActive ? "bg-brand-soft" : ""}`}><Icon className="h-[18px] w-[18px]" /></span>
                {short}
              </>
            )}
          </NavLink>
        ))}
      </div>
    </nav>
  );
}

function Notifications() {
  const f = useFilters();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [items, setItems] = useState<Notification[]>([]);
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const latest = f.meta ? (f.mode === "month" ? f.meta.defaults.month_period_id : f.meta.defaults.quarter_period_id) : null;

  useEffect(() => {
    if (latest) api.notifications(latest).then(setItems).catch(() => setItems([]));
  }, [latest]);
  useEffect(() => {
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const go = (n: Notification) => {
    setOpen(false);
    if (n.station_id && (user?.can_switch_station || n.station_id === user?.station?.id)) {
      if (user?.can_switch_station) f.setStationId(n.station_id);
      if (n.period_id) f.setPeriodId(n.period_id);
      navigate(n.indicator_id ? `/?indicator=${n.indicator_id}` : "/");
    }
  };

  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(!open)} className="relative grid h-9 w-9 place-items-center rounded-lg border border-line bg-white text-ink-soft hover:bg-slate-50"
              aria-label={`Уведомления: ${items.length}`}>
        <Bell className="h-4 w-4" />
        {items.length > 0 && (
          <span className="absolute -right-1.5 -top-1.5 grid h-5 min-w-[20px] place-items-center rounded-full bg-low px-1 text-[11px] font-bold text-white num">{items.length}</span>
        )}
      </button>
      {open && (
        <div className="fixed inset-x-3 top-14 z-40 rounded-xl border border-line bg-white shadow-lg sm:absolute sm:inset-x-auto sm:right-0 sm:top-11 sm:w-[360px]">
          <div className="border-b border-line px-4 py-3 text-sm font-semibold">
            {items.length ? `${items.length} ${plural(items.length, "уведомление", "уведомления", "уведомлений")}` : "Новых уведомлений нет"}
          </div>
          <ul className="max-h-[60vh] overflow-auto sm:max-h-[360px]">
            {items.map((n, i) => (
              <li key={i}>
                <button onClick={() => go(n)} className="flex w-full gap-3 border-b border-line px-4 py-3 text-left last:border-0 hover:bg-slate-50">
                  <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${n.kind === "red_zone" || n.kind === "drop" || n.kind === "penalty" ? "bg-low" : n.kind === "data" ? "bg-reserve" : "bg-primary"}`} />
                  <span className="min-w-0">
                    <span className="block text-sm font-medium leading-snug">{n.title}</span>
                    <span className="mt-0.5 block text-xs text-ink-mute">{n.text}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function TopBar() {
  const f = useFilters();
  const { user, logout } = useAuth();
  const byClass = [3, 4, 5].map((c) => ({ cls: c, items: f.meta?.stations.filter((s) => s.station_class === c) ?? [] }));
  const stationSelect = (cls: string) => (
    <select
      aria-label="Станция"
      className={`input font-medium ${cls}`}
      value={f.stationId ?? ""}
      onChange={(e) => f.setStationId(Number(e.target.value))}
    >
      {byClass.map((g) => (
        <optgroup key={g.cls} label={`${g.cls} класс`}>
          {g.items.map((s) => (
            <option key={s.id} value={s.id}>{s.name} · {s.station_class} кл.</option>
          ))}
        </optgroup>
      ))}
    </select>
  );
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-white/95 backdrop-blur max-lg:static print:hidden">
      {/* телефон/планшет: логотип, станция и уведомления */}
      <div className="flex items-center gap-2.5 px-4 pt-2.5 lg:hidden">
        <div className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-brand text-white"><TrainFront className="h-4 w-4" /></div>
        <div className="min-w-0 flex-1 leading-tight">
          <div className="text-[11px] font-bold tracking-wide text-brand">РЖД · Рейтинг сотрудника</div>
          {!user?.can_switch_station && f.station && (
            <div className="truncate text-sm font-semibold text-ink">{f.station.name} · {f.station.station_class} класс</div>
          )}
          {user?.can_switch_station && <div className="truncate text-sm font-semibold text-ink">{user.full_name}</div>}
        </div>
        <Notifications />
        {!STATIC_DEMO && <button onClick={logout} className="grid h-9 w-9 shrink-0 place-items-center rounded-lg text-ink-mute" aria-label="Выйти"><LogOut className="h-4 w-4" /></button>}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2.5 lg:px-8">
        <div className="flex w-full items-center gap-2 sm:w-auto">
          <Segmented<PeriodType>
            value={f.mode}
            onChange={f.setMode}
            options={[{ value: "month", label: "Месяц" }, { value: "quarter", label: "Квартал" }]}
          />
          <select
            aria-label="Отчётный период"
            className="input min-w-0 flex-1 font-medium sm:min-w-[150px] sm:flex-none"
            value={f.periodId ?? ""}
            onChange={(e) => f.setPeriodId(Number(e.target.value))}
          >
            {[...f.periods].reverse().map((p) => (
              <option key={p.id} value={p.id}>{p.label}</option>
            ))}
          </select>
        </div>
        {user?.can_switch_station ? stationSelect("w-full sm:w-auto sm:min-w-[210px]") : f.station && (
          <span className="hidden text-sm font-medium text-ink lg:inline">{f.station.name} · {f.station.station_class} класс</span>
        )}
        <div className="ml-auto hidden items-center gap-3 lg:flex">
          <span className="hidden text-xs text-ink-mute xl:inline">{f.meta?.dcs_units[0]?.name}</span>
          <Notifications />
        </div>
      </div>
    </header>
  );
}

export default function Layout({ children }: { children: ReactNode }) {
  const f = useFilters();
  return (
    <div className="min-h-screen overflow-x-clip">
      <Sidebar />
      <MobileNav />
      <div className="lg:pl-60 print:pl-0">
        <TopBar />
        <main className="mx-auto max-w-[1440px] px-3 pb-24 pt-4 sm:px-4 sm:pt-5 lg:px-8 lg:pb-5 print:max-w-none print:p-0">
          {f.error ? <ErrorBox message={f.error} /> : children}
        </main>
      </div>
    </div>
  );
}
