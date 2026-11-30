import fs from "node:fs";
import path from "node:path";

export type StationIndex = {
  id: string;
  name: string;
  lines: string[];
  lon: number;
  lat: number;
  municipality_code: string | null;
  passengers: number | null;
  nursery_count: number | null;
  kindergarten_count: number;
  pediatric_clinic_count: number;
  hospital_count: number;
  elementary_district: string | null;
  flood_rank: number;
  land_price: number | null;
  child_pop_change_pct_10y: number | null;
  child_pop_base?: number | null;
};

export type Municipal = {
  name: string;
  preschool_population?: string;
  childcare_users?: string;
  childcare_rate_pct?: string;
  waiting_children?: string;
  waiting_children_prev_year?: string;
  waiting_children_date?: string;
  medical_aid_until?: string;
  medical_aid_income_limit?: string;
  medical_aid_copay?: string;
  source?: string;
};

export type StationDetail = StationIndex & {
  passengers: { year: number | null; count: number | null };
  radius_m: number;
  kosodate: {
    nursery_count: number | null;
    kindergarten_count: number;
    pediatric_clinic_count: number;
    hospital_count: number;
    elementary_district: string | null;
  };
  risk: { flood_depth_rank_at_station: number; landslide: { zones_within_radius: number } | null };
  land_price: { year: number; residential_avg_yen_m2: number | null; yoy_avg_pct: number | null; points: number };
  child_population: {
    years: Record<string, number>;
    base_year?: number;
    target_year?: number;
    change_pct_10y: number | null;
  };
  municipal: Municipal | null;
  meta: { generated_at: string };
};

export type ComparePair = { ids: [string, string]; distance_km: number; shared_lines: string[] };

// 実データ（Python が出力する data/）がなければサンプルデータを使う
function resolveDataDir(): string {
  if (process.env.DATA_DIR) return path.resolve(process.env.DATA_DIR);
  const real = path.join(process.cwd(), "data");
  if (fs.existsSync(path.join(real, "stations_index.json"))) return real;
  return path.join(process.cwd(), "data-sample");
}

export const DATA_DIR = resolveDataDir();
export const IS_SAMPLE = path.basename(DATA_DIR) === "data-sample";

function readJson<T>(rel: string): T {
  return JSON.parse(fs.readFileSync(path.join(DATA_DIR, rel), "utf-8")) as T;
}

let _index: StationIndex[] | null = null;
export function getStations(): StationIndex[] {
  if (!_index) _index = readJson<StationIndex[]>("stations_index.json");
  return _index;
}

export function getStation(id: string): StationDetail | null {
  const p = path.join(DATA_DIR, "stations", `${id}.json`);
  return fs.existsSync(p) ? (JSON.parse(fs.readFileSync(p, "utf-8")) as StationDetail) : null;
}

export function getPairs(): ComparePair[] {
  return readJson<ComparePair[]>("compare_pairs.json");
}

export function getMunicipalities(): Record<string, Municipal> {
  const p = path.join(DATA_DIR, "municipalities.json");
  return fs.existsSync(p) ? readJson<Record<string, Municipal>>("municipalities.json") : {};
}

export function pairSlug(a: string, b: string): string {
  const [x, y] = [a, b].sort();
  return `${x}-vs-${y}`;
}

export function pairsFor(id: string): { other: StationIndex; pair: ComparePair }[] {
  const byId = new Map(getStations().map((s) => [s.id, s]));
  return getPairs()
    .filter((p) => p.ids.includes(id))
    .map((p) => ({ other: byId.get(p.ids[0] === id ? p.ids[1] : p.ids[0])!, pair: p }))
    .filter((x) => x.other);
}

// ランキングの定義（指標を増やすときはここに追加）
export type Metric = {
  slug: string;
  title: string;
  lead: string;
  value: (s: StationIndex) => number | null;
  order: "desc" | "asc";
  unit: string;
};

// 子ども人口の増減率ランキングに載せる最低人数（母数が小さいと率が極端になるため）
export const MIN_CHILD_BASE = 2000;

export const METRICS: Metric[] = [
  {
    slug: "nursery",
    title: "保育園が多い駅",
    lead: "駅から半径1km以内にある保育園の数が多い順です。",
    value: (s) => s.nursery_count,
    order: "desc",
    unit: "園",
  },
  {
    slug: "pediatric",
    title: "小児科が多い駅",
    lead: "駅から半径1km以内で小児科を掲げる医療機関の数が多い順です。",
    value: (s) => s.pediatric_clinic_count,
    order: "desc",
    unit: "か所",
  },
  {
    slug: "child-growth",
    title: "子どもが増える駅",
    lead: `駅から半径1kmの0〜14歳人口の10年後の推計増減率が高い順です。もともと子どもが少ない都心の駅で率が極端にならないよう、現在の0〜14歳人口が${MIN_CHILD_BASE.toLocaleString()}人以上の駅に限っています。`,
    value: (s) => ((s.child_pop_base ?? 0) >= MIN_CHILD_BASE ? s.child_pop_change_pct_10y : null),
    order: "desc",
    unit: "%",
  },
  {
    slug: "affordable",
    title: "地価が手ごろな駅",
    lead: "駅から半径1km以内の住宅地の地価（平均）が低い順です。",
    value: (s) => s.land_price,
    order: "asc",
    unit: "円/㎡",
  },
];

export function rank(metric: Metric, limit = 100): { station: StationIndex; value: number }[] {
  return getStations()
    .map((s) => ({ station: s, value: metric.value(s) }))
    .filter((x): x is { station: StationIndex; value: number } => x.value !== null && x.value !== undefined)
    .sort((a, b) => (metric.order === "desc" ? b.value - a.value : a.value - b.value))
    .slice(0, limit);
}
