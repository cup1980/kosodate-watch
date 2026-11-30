import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { METRICS, rank } from "@/lib/data";
import { lineLabel, num } from "@/lib/format";

export const dynamicParams = false;

export function generateStaticParams() {
  return METRICS.map((m) => ({ metric: m.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ metric: string }> }): Promise<Metadata> {
  const { metric } = await params;
  const m = METRICS.find((x) => x.slug === metric);
  if (!m) return {};
  return { title: `東京23区で${m.title}ランキング`, description: m.lead, alternates: { canonical: `/ranking/${m.slug}/` } };
}

export default async function RankingPage({ params }: { params: Promise<{ metric: string }> }) {
  const { metric } = await params;
  const m = METRICS.find((x) => x.slug === metric);
  if (!m) notFound();
  const rows = rank(m);

  return (
    <>
      <div className="breadcrumb">
        <Link href="/">トップ</Link> › ランキング
      </div>
      <h1>東京23区で{m.title}ランキング</h1>
      <p className="lead">{m.lead}</p>
      <ul className="tags" style={{ marginBottom: 16 }}>
        {METRICS.filter((x) => x.slug !== m.slug).map((x) => (
          <li key={x.slug}><Link href={`/ranking/${x.slug}/`}>{x.title}</Link></li>
        ))}
      </ul>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th className="num">順位</th>
              <th>駅</th>
              <th>路線</th>
              <th className="num">{m.title.replace("駅", "")}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={r.station.id}>
                <td className="num">{i + 1}</td>
                <td className="nowrap"><Link href={`/station/${r.station.id}/`}>{r.station.name}駅</Link></td>
                <td>{r.station.lines.map(lineLabel).join(" / ")}</td>
                <td className="num">{num(r.value, 1)}{m.unit}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
