import type { MetadataRoute } from "next";
import { getMunicipalities, getPairs, getStations, METRICS, pairSlug } from "@/lib/data";
import { SITE } from "@/lib/site";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  const u = (p: string) => `${SITE.url}${p}`;
  return [
    { url: u("/") },
    ...Object.keys(getMunicipalities()).map((c) => ({ url: u(`/ward/${c}/`) })),
    ...METRICS.map((m) => ({ url: u(`/ranking/${m.slug}/`) })),
    ...getStations().map((s) => ({ url: u(`/station/${s.id}/`) })),
    ...getPairs().map((p) => ({ url: u(`/compare/${pairSlug(p.ids[0], p.ids[1])}/`) })),
  ];
}
