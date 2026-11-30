export const num = (v: number | null | undefined, digits = 0): string =>
  v === null || v === undefined ? "—" : v.toLocaleString("ja-JP", { maximumFractionDigits: digits });

export const signed = (v: number | null | undefined): string =>
  v === null || v === undefined ? "—" : `${v > 0 ? "+" : ""}${v.toLocaleString("ja-JP", { maximumFractionDigits: 1 })}`;

// 浸水深ランクの区分は国土数値情報（洪水浸水想定区域データ）の定義に合わせて表示する。
// 区分の文言は公開前に原典の定義と照合すること。
export const floodLabel = (rank: number): string =>
  rank === 0 ? "想定区域外" : `想定区域内（浸水深ランク${rank}）`;
