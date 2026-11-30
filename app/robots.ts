import type { MetadataRoute } from "next";
import { IS_SAMPLE } from "@/lib/data";
import { SITE } from "@/lib/site";

export const dynamic = "force-static";

// サンプルデータのまま公開された場合に検索エンジンへ載らないよう、全体をブロックする
export default function robots(): MetadataRoute.Robots {
  return IS_SAMPLE
    ? { rules: { userAgent: "*", disallow: "/" } }
    : { rules: { userAgent: "*", allow: "/" }, sitemap: `${SITE.url}/sitemap.xml` };
}
