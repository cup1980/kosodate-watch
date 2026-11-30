import type { MetadataRoute } from "next";
import { IS_SAMPLE } from "@/lib/data";
import { SITE } from "@/lib/site";

export const dynamic = "force-static";

// サンプル表示中か ALLOW_INDEX=1 が未設定の間は、検索エンジンに載らないよう全体をブロックする
export default function robots(): MetadataRoute.Robots {
  return IS_SAMPLE || !SITE.allowIndex
    ? { rules: { userAgent: "*", disallow: "/" } }
    : { rules: { userAgent: "*", allow: "/" }, sitemap: `${SITE.url}/sitemap.xml` };
}
