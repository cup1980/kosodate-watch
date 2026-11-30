// サイト全体の設定。サイト名に「不動産情報ライブラリ」を含めることは利用規約で禁止されている
export const SITE = {
  name: "駅ちか子育てデータ（仮）",
  description:
    "東京23区の駅ごとに、徒歩圏（半径1km）の保育園・幼稚園・小児科の数、浸水リスク、地価、将来の子ども人口を公的データで比較できます。",
  url: process.env.SITE_URL ?? "https://example.com",
  radiusLabel: "駅から半径1km",
  // 公開準備が整うまで検索エンジンに載せない。Vercelの環境変数 ALLOW_INDEX=1 で解除
  allowIndex: process.env.ALLOW_INDEX === "1",
};

// 不動産情報ライブラリ API 利用規約 第7条で必須のクレジット表示
export const REINFOLIB_CREDIT =
  "このサービスは、国土交通省の不動産情報ライブラリのAPI機能を使用していますが、提供情報の最新性、正確性、完全性等が保証されたものではありません";
export const ATTRIBUTION =
  "出典：国土交通省 不動産情報ライブラリ（国土数値情報「保育園・幼稚園等」「医療機関」「小学校区」「洪水浸水想定区域」「土砂災害警戒区域」「250mメッシュ別将来推計人口」「駅別乗降客数」、地価公示・地価調査）をもとに作成";
export const MUNICIPAL_SOURCE =
  "待機児童数・保育サービス利用率：東京都福祉局「都内の保育サービスの状況について」（令和8年4月1日現在）";
