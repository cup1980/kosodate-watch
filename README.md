# 駅ちか子育てデータ（仮）

| 作業 | コマンド |
|---|---|
| データ取得（23区） | `REINFOLIB_API_KEY=xxx python build_station_data.py --area tokyo23 --out data` |
| テスト | `python test_build.py` |
| サンプルデータ生成 | `npm run sample` |
| サイトのビルド | `npm install && npm run build`（`out/` に静的出力） |

- `data/` があれば実データ、なければ `data-sample/`（架空の駅）で表示します。サンプル表示中は robots.txt で全体をブロックします。
- 本番URLは環境変数 `SITE_URL` で指定します。
- GitHub Secrets に `REINFOLIB_API_KEY` を登録すると、毎月4日に Actions が `data/` を更新してコミットします。
