import Link from "next/link";
import { getMunicipalities, getStations, METRICS } from "@/lib/data";
import { num } from "@/lib/format";
import { SITE } from "@/lib/site";

export default function Home() {
  const stations = getStations();
  const munis = getMunicipalities();
  const byWard = new Map<string, number>();
  for (const s of stations) if (s.municipality_code) byWard.set(s.municipality_code, (byWard.get(s.municipality_code) ?? 0) + 1);
  const wards = Object.entries(munis).sort(([a], [b]) => a.localeCompare(b));
  const top = [...stations].sort((a, b) => (b.passengers ?? 0) - (a.passengers ?? 0)).slice(0, 24);

  return (
    <>
      <h1>駅ごとの子育て環境を、公的データで比べる</h1>
      <p className="lead">{SITE.description}</p>

      <h2 id="wards">区から探す</h2>
      <ul className="grid-links">
        {wards.map(([code, m]) => (
          <li key={code}>
            <Link href={`/ward/${code}/`}>
              {m.name}（{byWard.get(code) ?? 0}駅）
            </Link>
          </li>
        ))}
      </ul>

      <h2>ランキング</h2>
      <ul className="grid-links">
        {METRICS.map((m) => (
          <li key={m.slug}>
            <Link href={`/ranking/${m.slug}/`}>{m.title}</Link>
          </li>
        ))}
      </ul>

      <h2>利用者の多い駅</h2>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>駅</th>
              <th className="num">保育園</th>
              <th className="num">小児科</th>
              <th className="num">乗降客数/日</th>
            </tr>
          </thead>
          <tbody>
            {top.map((s) => (
              <tr key={s.id}>
                <td><Link href={`/station/${s.id}/`}>{s.name}駅</Link></td>
                <td className="num">{num(s.nursery_count)}</td>
                <td className="num">{num(s.pediatric_clinic_count)}</td>
                <td className="num">{num(s.passengers)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
