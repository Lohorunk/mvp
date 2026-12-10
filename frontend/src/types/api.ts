export type Zone = "good" | "reserve" | "low" | "nodata";
export type PeriodType = "month" | "quarter";

export interface Station { id: number; name: string; station_class: number; dcs_id: number }
export type Role = "station_chief" | "group_head";
export interface User {
  id: number; username: string; full_name: string; position: string; station: Station | null;
  role: Role; role_label: string; home: string;
  can_switch_station: boolean; can_drill_down: boolean;
}
export interface Dcs { id: number; name: string; code: string }
export interface Period {
  id: number; period_type: PeriodType; code: string; label: string;
  start_date: string; end_date: string; sort_order: number; is_current: boolean;
}
export interface Methodology { id: number; code: string; name: string; is_active: boolean }

export interface Filters {
  dcs_units: Dcs[];
  stations: Station[];
  months: Period[];
  quarters: Period[];
  methodologies: Methodology[];
  defaults: { station_id: number | null; methodology_id: number | null; month_period_id: number | null; quarter_period_id: number | null };
  baseline_pct: number;
  baseline_score: number;
  max_score: number;
}

export interface CriterionLevel { score: number; text: string }
export interface Sync {
  source_system: string; last_sync_at: string; minutes_ago: number; interval_minutes: number;
  status: "ok" | "delayed"; indicators: string[];
}
export interface ScoreEvent {
  occurred_at: string; station_id: number; station_name: string; indicator_id: number; code: string; short_name: string;
  old_score: number | null; new_score: number | null; max_score: number; delta: number; fact_text: string | null;
}
export interface DailyPoint {
  date: string; station_score: number | null; group_avg_score: number | null; dcs_avg_score: number | null;
  rank_group: number | null; baseline_score: number;
}
export interface IndicatorRow {
  id: number; code: string; name: string; short_name: string;
  direction_code: string; direction_name: string; source_system: string;
  weight: number; score: number | null; max_score: number;
  contribution: number; max_contribution: number; lost_contribution: number;
  pct: number | null; zone: Zone; dcs_avg_pct: number | null;
  fact_text: string | null; comment: string | null;
  criteria: CriterionLevel[]; how_to_max: string;
  why: string; group_avg_pct: number | null; loss_streak: number; spark: (number | null)[];
  no_data: boolean; carried: boolean; last_change: ScoreEvent | null;
}
export interface Kpi {
  total_score: number; max_score: number; pct: number; zone: Zone;
  rank: number | null; rank_total: number; stations_total: number;
  prev_rank: number | null; rank_change: number | null; prev_period_label: string | null;
  dcs_avg_score: number | null; delta_vs_dcs_avg: number | null;
  baseline_score: number; delta_vs_baseline: number;
  lost_total: number; indicators_below_max: number;
  filled: number; total_indicators: number;
  data_issue: string | null; penalty: number; base_score: number; penalty_reasons: string[];
  group_label: string; rank_group: number | null; rank_group_total: number;
  prev_rank_group: number | null; rank_group_change: number | null;
  group_avg_score: number | null; delta_vs_group_avg: number | null;
  prev_total_score: number | null; delta_vs_prev: number | null;
  year_ago_label: string | null; year_ago_score: number | null; delta_vs_year_ago: number | null;
  score_7d_ago: number | null; delta_7d: number | null; rank_group_7d_ago: number | null;
}
export interface DirectionResult {
  code: string; name: string; contribution: number; max_contribution: number; pct: number; zone: Zone;
  dcs_avg_pct: number | null; dcs_avg_contribution: number | null; delta_vs_dcs_pct: number | null;
  baseline_pct: number; lost_contribution: number;
  group_avg_pct: number | null; delta_vs_group_pct: number | null;
}
export interface HistoryPoint {
  period_id: number; label: string; station_score: number | null;
  dcs_avg_score: number | null; baseline_score: number; gap: number | null; rank: number | null;
  group_avg_score: number | null; rank_group: number | null;
}
export interface Dashboard {
  station: Station; period: Period; methodology: Methodology; dcs: Dcs;
  kpi: Kpi; directions: DirectionResult[]; top_losses: IndicatorRow[];
  history: HistoryPoint[]; indicators: IndicatorRow[];
  prev_period_label: string | null;
  events: ScoreEvent[]; daily: DailyPoint[]; syncs: Sync[]; data_as_of: string;
}

export interface RatingRow {
  station_id: number; station_name: string; station_class: number;
  rank: number | null; is_tie: boolean; total_score: number; pct: number; zone: Zone;
  delta_vs_dcs_avg: number | null; penalty_reasons: string[]; data_issue: string | null;
  penalty: number; filled: number; total_indicators: number;
  rank_all: number | null; prev_rank: number | null; rank_change: number | null; score_change: number | null;
  spark: (number | null)[]; is_close: boolean; can_open: boolean;
}
export interface ProgressRow {
  station_id: number; station_name: string; station_class: number;
  total_score: number; prev_score: number; score_change: number; rank: number | null;
}
export interface RatingSummary {
  leader_name: string | null; leader_score: number | null;
  dcs_avg_score: number | null; dcs_median_score: number | null;
  your_station_id: number | null; your_score: number | null; your_rank: number | null;
  eligible_count: number; total_count: number; baseline_score: number; max_score: number;
  scope: "all" | "class"; scope_label: string; prev_period_label: string | null; min_step: number;
}
export interface Ratings {
  period: Period; dcs: Dcs; summary: RatingSummary; rows: RatingRow[]; top_progress: ProgressRow[]; data_as_of: string;
}

export interface HeatCell { direction_code: string; pct: number; zone: Zone; contribution: number; max_contribution: number }
export interface HeatRow {
  station_id: number | null; station_name: string; station_class: number | null; is_average: boolean;
  total_score: number | null; total_pct: number | null; total_zone: Zone; rank: number | null;
  note: string; penalty_reasons: string[]; data_issue: string | null; penalty: number; cells: HeatCell[];
}
export interface WeakIndicator {
  code: string; name: string; source_system: string; weight: number;
  stations_below_max: number; stations_considered: number; dcs_avg_pct: number; total_lost: number;
}
export interface Heatmap {
  period: Period; dcs: Dcs;
  directions: { code: string; name: string; max_contribution: number }[];
  average_row: HeatRow; rows: HeatRow[];
  zone_counts: Record<Zone, number>; penalized_count: number;
  top_weak_indicators: WeakIndicator[];
  weak_indicators: WeakIndicator[];
  norm_history: { period_id: number; label: string; at_norm: number; total: number; avg_score: number | null; is_current: boolean }[];
  distribution: {
    mean: number; std: number; median: number;
    stations: { station_id: number; station_name: string; score: number; z: number; penalty: number }[];
    bins: { lo: number; hi: number; count: number; stations: string[] }[];
  } | null;
  incomplete: { station_id: number; station_name: string; filled: number; total: number; missing: string[]; sources: string[]; carried: boolean }[];
  syncs: Sync[];
  data_as_of: string;
}

export interface MethodologyIndicator {
  id: number; code: string; name: string; short_name: string; source_system: string;
  weight: number; max_score: number; max_contribution: number; criteria: CriterionLevel[]; how_to_max: string; why: string;
}
export interface MethodologyFull {
  id: number; code: string; name: string; max_score: number; baseline_pct: number; baseline_score: number;
  reserve_pct: number; min_step: number; penalties: { reason: string; points: number }[];
  directions: { code: string; name: string; max_contribution: number; indicators: MethodologyIndicator[] }[];
}
export interface Notification {
  kind: "red_zone" | "drop" | "penalty" | "data"; title: string; text: string;
  station_id: number | null; indicator_id: number | null; period_id: number | null;
}
