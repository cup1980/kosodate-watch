import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getPairs, getStation, pairSlug, type StationDetail } from "@/lib/data";
import { floodLabel, num, signed } from "@/lib/format";

export const dynamicParams = false;

export function generateStaticParams() {
  return getPairs().map((p) => ({ pair: pairSlug(p.ids[0], p.ids[1]) }));
}

function load(slug: string): [StationDetail, StationDetail] | null {
  const [a, b] = slug.split("-vs-");
  const sa = a ? getStation(a) : null;
  const sb = b ? getStation(b) : null;
  return sa && sb ? [sa, sb] : null;
}

export async function generateMetadata({ params }: { params: Promise<{ pair: string }> }): Promise<Metadata> {
  const { pair } = await params;
  const st = load(pair);
  if (!st) return {};
  const [a, b] = st;
  return {
    title: `${a.name}駅と${b.name}駅、子育てするならどっち？`,
    description: `${a.name}駅と${b.name}駅の保育園・小児科の数、浸水リスク、地価、将来の子ども人口を並べて比較します。`,
    alternates: { canonical: `/compare/${pair}/` },
  };
}

type Row = { label: string; get: (s: StationDetail) => string; better?: (s: StationDetail) => number | null; higher?: boolean };

const ROWS: Row[] = [
  { label: "区", get: (s) => s.municipal?.name ?? "—" },
  { label: "保育園（半径1km）", get: (s) => (s.kosodate.nursery_count === null ? "掲載なし" : `${s.kosodate.nursery_count}園`), better: (s) => s.kosodate.nursery_count, higher: true },
  { label: "幼稚園・認定こども園", get: (s) => `${s.kosodate.kindergarten_count}園`, better: (s) => s.kosodate.kindergarten_count, higher: true },
  { label: "小児科のある医療機関", get: (s) => `${s.kosodate.pediatric_clinic_count}か所`, better: (s) => s.kosodate.pediatric_clinic_count, higher: true },
  { label: "洪水（駅地点）", get: (s) => floodLabel(s.risk.flood_depth_rank_at_station), better: (s) => s.risk.flood_depth_rank_at_station, higher: false },
  { label: "住宅地の平均地価", get: (s) => `${num(s.land_price.residential_avg_yen_m2)}円/㎡`, better: (s) => s.land_price.residential_avg_yen_m2, higher: false },
  { label: "0〜14歳人口の10年増減", get: (s) => `${signed(s.child_population.change_pct_10y)}%`, better: (s) => s.child_population.change_pct_10y, higher: true },
  { label: "区の待機児童数", get: (s) => `${s.municipal?.waiting_children ?? "—"}人` },
  { label: "1日の乗降客数", get: (s) => num(s.passengers.count) },
];

export default async function ComparePage({ params }: { params: Promise<{ pair: string }> }) {
  const { pair } = await params;
  const st = load(pair);
  if (!st) notFound();
  const [a, b] = st;

  const mark = (row: Row, s: StationDetail, o: StationDetail) => {
    if (!row.better) return false;
    const x = row.better(s), y = row.better(o);
    if (x === null || y === null || x === y) return false;
    return row.higher ? x > y : x < y;
  };

  return (
    <>
      <div className="breadcrumb">
        <Link href="/">トップ</Link> › 比較
      </div>
      <h1>{a.name}駅と{b.name}駅、子育てするならどっち？</h1>
      <p className="lead">駅から半径1kmの公的データを並べました。太字は子育ての観点で有利な側です（地価は低いほう、浸水ランクは低いほう）。</p>
      <div className="table-wrap">
        <table className="compare">
          <thead>
            <tr>
              <th>項目</th>
              <th><Link href={`/station/${a.id}/`}>{a.name}駅</Link></th>
              <th><Link href={`/station/${b.id}/`}>{b.name}駅</Link></th>
            </tr>
          </thead>
          <tbody>
            {ROWS.map((r) => (
              <tr key={r.label}>
                <th>{r.label}</th>
                <td style={{ fontWeight: mark(r, a, b) ? 700 : 400 }}>{r.get(a)}</td>
                <td style={{ fontWeight: mark(r, b, a) ? 700 : 400 }}>{r.get(b)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
