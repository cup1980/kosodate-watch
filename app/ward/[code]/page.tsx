import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getMunicipalities, getStations } from "@/lib/data";
import { floodLabel, num, signed } from "@/lib/format";

export const dynamicParams = false;

export function generateStaticParams() {
  return Object.keys(getMunicipalities()).map((code) => ({ code }));
}

export async function generateMetadata({ params }: { params: Promise<{ code: string }> }): Promise<Metadata> {
  const { code } = await params;
  const m = getMunicipalities()[code];
  if (!m) return {};
  return {
    title: `${m.name}の駅別 子育て環境データ`,
    description: `${m.name}の駅ごとに、保育園・小児科の数、浸水リスク、地価、将来の子ども人口を比較できます。待機児童数は${m.waiting_children ?? "—"}人（${m.waiting_children_date ?? ""}）。`,
    alternates: { canonical: `/ward/${code}/` },
  };
}

export default async function WardPage({ params }: { params: Promise<{ code: string }> }) {
  const { code } = await params;
  const m = getMunicipalities()[code];
  if (!m) notFound();
  const stations = getStations()
    .filter((s) => s.municipality_code === code)
    .sort((a, b) => (b.passengers ?? 0) - (a.passengers ?? 0));

  return (
    <>
      <div className="breadcrumb">
        <Link href="/">トップ</Link> › {m.name}
      </div>
      <h1>{m.name}の駅別 子育て環境データ</h1>
      <div className="cards" style={{ marginTop: 16 }}>
        <div className="card"><div className="label">待機児童数（{m.waiting_children_date}）</div><div className="value">{m.waiting_children}<span className="unit">人</span></div><div className="note">前年 {m.waiting_children_prev_year}人</div></div>
        <div className="card"><div className="label">保育サービス利用率</div><div className="value">{m.childcare_rate_pct}<span className="unit">%</span></div><div className="note">就学前児童 {num(Number(m.preschool_population))}人</div></div>
        <div className="card"><div className="label">子ども医療費助成</div><div className="value" style={{ fontSize: 18 }}>{m.medical_aid_until}まで</div><div className="note">所得制限{m.medical_aid_income_limit}・自己負担{m.medical_aid_copay}</div></div>
      </div>

      <h2>{m.name}の駅一覧（{stations.length}駅）</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>駅</th>
              <th className="num">保育園</th>
              <th className="num">小児科</th>
              <th>洪水（駅地点）</th>
              <th className="num">子ども人口10年増減</th>
            </tr>
          </thead>
          <tbody>
            {stations.map((s) => (
              <tr key={s.id}>
                <td><Link href={`/station/${s.id}/`}>{s.name}駅</Link></td>
                <td className="num">{num(s.nursery_count)}</td>
                <td className="num">{num(s.pediatric_clinic_count)}</td>
                <td>{floodLabel(s.flood_rank)}</td>
                <td className="num">{signed(s.child_pop_change_pct_10y)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
