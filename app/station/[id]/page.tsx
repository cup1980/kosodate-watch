import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import MetricCard from "@/components/MetricCard";
import { getStation, getStations, pairSlug, pairsFor } from "@/lib/data";
import { floodLabel, lineLabel, num, signed } from "@/lib/format";
import { SITE } from "@/lib/site";

export const dynamicParams = false;

export function generateStaticParams() {
  return getStations().map((s) => ({ id: s.id }));
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const { id } = await params;
  const s = getStation(id);
  if (!s) return {};
  const ward = s.municipal?.name ?? "";
  return {
    title: `${s.name}駅の子育て環境（保育園・小児科・浸水リスク）`,
    description: `${ward}${s.name}駅から半径1kmの保育園${num(s.kosodate.nursery_count)}園、小児科${s.kosodate.pediatric_clinic_count}か所、浸水リスク、地価、将来の子ども人口を公的データでまとめています。`,
    alternates: { canonical: `/station/${s.id}/` },
  };
}

export default async function StationPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const s = getStation(id);
  if (!s) notFound();
  const k = s.kosodate;
  const m = s.municipal;
  const cp = s.child_population;
  const neighbors = pairsFor(s.id);

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "TrainStation",
    name: `${s.name}駅`,
    geo: { "@type": "GeoCoordinates", latitude: s.lat, longitude: s.lon },
  };

  return (
    <>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
      <div className="breadcrumb">
        <Link href="/">トップ</Link>
        {s.municipality_code && m && (
          <>
            {" › "}
            <Link href={`/ward/${s.municipality_code}/`}>{m.name}</Link>
          </>
        )}
        {" › "}
        {s.name}駅
      </div>
      <h1>{s.name}駅の子育て環境データ</h1>
      <p className="lead">
        {m?.name ? `${m.name}・` : ""}
        {SITE.radiusLabel}の施設数と、災害リスク・地価・将来人口をまとめています。
      </p>
      <ul className="tags">
        {s.lines.map((l) => (
          <li key={l}>{lineLabel(l)}</li>
        ))}
      </ul>

      <h2>保育・教育・医療（{SITE.radiusLabel}）</h2>
      <div className="cards">
        <MetricCard
          label="保育園"
          value={k.nursery_count === null ? null : num(k.nursery_count)}
          unit="園"
          note={k.nursery_count === null ? "この地域は公開データの利用条件により掲載していません" : undefined}
        />
        <MetricCard label="幼稚園・認定こども園" value={num(k.kindergarten_count)} unit="園" />
        <MetricCard label="小児科のある医療機関" value={num(k.pediatric_clinic_count)} unit="か所" />
        <MetricCard label="病院" value={num(k.hospital_count)} unit="か所" />
        <MetricCard label="駅がある小学校区" value={k.elementary_district} />
      </div>

      <h2>災害リスク</h2>
      <div className="cards">
        <MetricCard label="洪水（想定最大規模）" value={floodLabel(s.risk.flood_depth_rank_at_station)} note="駅地点での判定" />
        <MetricCard
          label="土砂災害警戒区域"
          value={s.risk.landslide ? `${s.risk.landslide.zones_within_radius}` : null}
          unit="区域"
          note={SITE.radiusLabel}
        />
      </div>

      <h2>地価と将来の子ども人口</h2>
      <div className="cards">
        <MetricCard
          label={`住宅地の平均地価（${s.land_price.year}年）`}
          value={num(s.land_price.residential_avg_yen_m2)}
          unit="円/㎡"
          note={
            s.land_price.points === 0
              ? "半径1km内に住宅地の地価調査地点がありません"
              : `地点数 ${s.land_price.points}・前年比 ${signed(s.land_price.yoy_avg_pct)}%`
          }
        />
        <MetricCard
          label={`0〜14歳人口の増減（${cp.base_year ?? "—"}→${cp.target_year ?? "—"}年）`}
          value={signed(cp.change_pct_10y)}
          unit="%"
          note={
            cp.base_year && cp.target_year
              ? `${num(cp.years[String(cp.base_year)])}人→${num(cp.years[String(cp.target_year)])}人（250mメッシュ別将来推計人口を半径1kmで合算）`
              : "250mメッシュ別将来推計人口を半径1kmで合算"
          }
        />
      </div>

      {m && (
        <>
          <h2>{m.name}の子育て制度・保育状況</h2>
          <div className="table-wrap">
            <table>
              <tbody>
                <tr><th>待機児童数（{m.waiting_children_date ?? ""}）</th><td>{m.waiting_children ?? "—"}人（前年 {m.waiting_children_prev_year ?? "—"}人）</td></tr>
                <tr><th>保育サービス利用率</th><td>{m.childcare_rate_pct ?? "—"}%</td></tr>
                <tr><th>子ども医療費助成</th><td>{m.medical_aid_until ?? "—"}まで・所得制限{m.medical_aid_income_limit ?? "—"}・自己負担{m.medical_aid_copay ?? "—"}</td></tr>
              </tbody>
            </table>
          </div>
        </>
      )}

      {neighbors.length > 0 && (
        <>
          <h2>近くの駅と比べる</h2>
          <ul className="grid-links">
            {neighbors.map(({ other, pair }) => (
              <li key={other.id}>
                <Link href={`/compare/${pairSlug(s.id, other.id)}/`}>
                  {s.name} vs {other.name}（{pair.distance_km}km）
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}

      <p className="note" style={{ fontSize: 12, color: "var(--muted)", marginTop: 28 }}>データ更新日：{s.meta.generated_at}</p>
    </>
  );
}
