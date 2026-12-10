import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "../api/client";
import type { Filters, Period, PeriodType, Station } from "../types/api";
import { useAuth } from "./auth";

interface FilterState {
  meta: Filters | null;
  error: string | null;
  mode: PeriodType;
  setMode: (m: PeriodType) => void;
  periodId: number | null;
  setPeriodId: (id: number) => void;
  periods: Period[];
  period: Period | null;
  stationId: number | null;
  setStationId: (id: number) => void;
  station: Station | null;
  methodologyId: number | null;
}

const Ctx = createContext<FilterState | null>(null);
const STORE = "rating_p191_filters";

/** Период и объект общие для всех экранов и сохраняются между переходами. */
export function FiltersProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [meta, setMeta] = useState<Filters | null>(null);
  const [error, setError] = useState<string | null>(null);
  const saved = useMemo(() => {
    try {
      return JSON.parse(sessionStorage.getItem(STORE) ?? "{}");
    } catch {
      return {};
    }
  }, []);
  const [mode, setMode] = useState<PeriodType>(saved.mode ?? "month");
  const [monthId, setMonthId] = useState<number | null>(saved.monthId ?? null);
  const [quarterId, setQuarterId] = useState<number | null>(saved.quarterId ?? null);
  const [stationId, setStationId] = useState<number | null>(saved.stationId ?? null);

  useEffect(() => {
    api
      .filters()
      .then((f) => {
        setMeta(f);
        setMonthId((v) => (v && f.months.some((p) => p.id === v) ? v : f.defaults.month_period_id));
        setQuarterId((v) => (v && f.quarters.some((p) => p.id === v) ? v : f.defaults.quarter_period_id));
        setStationId((v) =>
          user?.can_switch_station && v && f.stations.some((s) => s.id === v) ? v : f.defaults.station_id ?? f.stations[0]?.id ?? null,
        );
      })
      .catch((e) => setError(e.message));
  }, [user]);

  useEffect(() => {
    sessionStorage.setItem(STORE, JSON.stringify({ mode, monthId, quarterId, stationId }));
  }, [mode, monthId, quarterId, stationId]);

  const periods = meta ? (mode === "month" ? meta.months : meta.quarters) : [];
  const periodId = mode === "month" ? monthId : quarterId;
  const value: FilterState = {
    meta,
    error,
    mode,
    setMode,
    periodId,
    setPeriodId: (id) => (mode === "month" ? setMonthId(id) : setQuarterId(id)),
    periods,
    period: periods.find((p) => p.id === periodId) ?? null,
    stationId,
    setStationId,
    station: meta?.stations.find((s) => s.id === stationId) ?? null,
    methodologyId: meta?.defaults.methodology_id ?? null,
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useFilters() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useFilters вне FiltersProvider");
  return ctx;
}
