import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { ATTRIBUTION, MUNICIPAL_SOURCE, REINFOLIB_CREDIT, SITE } from "@/lib/site";
import { IS_SAMPLE } from "@/lib/data";

export const metadata: Metadata = {
  metadataBase: new URL(SITE.url),
  title: { default: `${SITE.name}｜東京23区の駅ごとの保育園・小児科・浸水リスク`, template: `%s｜${SITE.name}` },
  description: SITE.description,
  robots: IS_SAMPLE || !SITE.allowIndex ? { index: false, follow: false } : undefined,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja">
      <body>
        <header className="site">
          <div className="container">
            <Link href="/" className="brand">{SITE.name}</Link>
            <nav>
              <Link href="/ranking/nursery/">ランキング</Link>
              <Link href="/#wards">区から探す</Link>
            </nav>
          </div>
        </header>
        <main>
          <div className="container">
            {IS_SAMPLE && (
              <div className="notice">表示中の駅データはレイアウト確認用のサンプルです（実在の駅ではありません）。</div>
            )}
            {children}
          </div>
        </main>
        <footer className="site">
          <div className="container">
            <p>{REINFOLIB_CREDIT}</p>
            <p>{ATTRIBUTION}</p>
            <p>{MUNICIPAL_SOURCE}</p>
            <p>掲載データは参考情報です。保育園の空き状況や制度の詳細は、各区の公式情報をご確認ください。</p>
          </div>
        </footer>
      </body>
    </html>
  );
}
