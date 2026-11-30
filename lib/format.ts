export const num = (v: number | null | undefined, digits = 0): string =>
  v === null || v === undefined ? "—" : v.toLocaleString("ja-JP", { maximumFractionDigits: digits });

export const signed = (v: number | null | undefined): string =>
  v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${v.toLocaleString("ja-JP", { maximumFractionDigits: 1 })}`;

// 浸水深ランクの区分は国土数値情報（洪水浸水想定区域データ）の定義に合わせて表示する。
// 区分の文言は公開前に原典の定義と照合すること。
export const floodLabel = (rank: number): string =>
  rank === 0 ? "想定区域外" : `想定区域内（浸水深ランク${rank}）`;

// 事業者名・路線名を一般的な呼び方に整える（例: 東京地下鉄 4号線丸ノ内線 → 東京メトロ丸ノ内線）
const OPERATOR_ALIAS: Record<string, string> = {
  東日本旅客鉄道: "JR",
  東海旅客鉄道: "JR東海",
  東京地下鉄: "東京メトロ",
  東京都: "都営",
};
export const lineLabel = (raw: string): string => {
  const [op, ...rest] = raw.split(" ");
  const line = rest.join(" ").replace(/^\d+号線/, "");
  const alias = OPERATOR_ALIAS[op];
  return alias ? `${alias}${line}` : `${op} ${line}`.trim();
};
