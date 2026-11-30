"""駅別×子育てデータを不動産情報ライブラリAPIから集計し、静的サイト用JSONを出力する。

使い方:
  REINFOLIB_API_KEY=xxxx python build_station_data.py --out data
  python build_station_data.py --limit 20            # 動作確認用に20駅だけ
  python build_station_data.py --bbox 139.5,35.5,139.8,35.7

出力:
  data/stations/<駅グループコード>.json   駅ページ用
  data/stations_index.json                一覧・ランキング用（要約）
  data/compare_pairs.json                 比較ページを作る駅の組み合わせ
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date

from license_rules import (
    ATTRIBUTION_TEXT,
    CREDIT_TEXT,
    elementary_district_allowed,
    landslide_allowed,
    nursery_allowed,
)
from reinfolib_client import (
    ReinfolibClient,
    haversine_m,
    point_in_geometry,
    representative_point,
    tiles_for_bbox,
)

# 1都3県をおおむね覆う範囲（min_lon, min_lat, max_lon, max_lat）
DEFAULT_BBOX = (138.9, 34.9, 140.9, 36.3)
STATION_ZOOM = 11      # XKT015 は z=11〜15
DETAIL_ZOOM = 14       # 各APIで共通に使えるズーム（XKT026 が 14〜15 のため）
SCHEMA_VERSION = 1

# 範囲プリセット: (bbox, 行政区域コード前方一致)
AREA_PRESETS = {
    "tokyo23": ("139.56,35.52,139.93,35.82", "131"),   # 東京23区（13101〜13123）
    "shutoken": (",".join(map(str, DEFAULT_BBOX)), "11,12,13,14"),
}


# ---------------------------------------------------------------------------
# 駅マスタ（XKT015 駅別乗降客数）
# ---------------------------------------------------------------------------

def valid_passenger_counts(props: dict) -> dict[int, int]:
    """年→乗降客数。重複コード=1（当該路線駅に記載）かつデータ有無=1 の年だけ採用する。"""
    out: dict[int, int] = {}
    for k, v in props.items():
        m = re.fullmatch(r"(\d{4})_passenger_count", k)
        if not m:
            continue
        year = int(m.group(1))
        if str(props.get(f"{year}_duplicate_code")) != "1":
            continue
        if str(props.get(f"{year}_data_availability_code")) != "1":
            continue
        try:
            out[year] = int(v)
        except (TypeError, ValueError):
            continue
    return out


def build_station_master(client: ReinfolibClient, bbox: tuple) -> list[dict]:
    groups: dict[str, dict] = {}
    for x, y in tiles_for_bbox(*bbox, STATION_ZOOM):
        for f in client.get_features("XKT015", STATION_ZOOM, x, y):
            p = f.get("properties", {})
            gid = str(p.get("S12_001g") or p.get("S12_001c") or "")
            pt = representative_point(f.get("geometry"))
            if not gid or not pt:
                continue
            g = groups.setdefault(gid, {"names": Counter(), "lines": set(), "pts": [], "codes": set(), "pax": {}})
            g["names"][p.get("S12_001_ja", "")] += 1
            g["lines"].add(f"{p.get('S12_002_ja', '')} {p.get('S12_003_ja', '')}".strip())
            g["pts"].append(pt)
            code = str(p.get("S12_001c", ""))
            # 同一駅コードがタイル境界で重複して返る場合があるため駅コード単位で保持
            if code and code not in g["codes"]:
                g["codes"].add(code)
                g["pax"][code] = valid_passenger_counts(p)

    stations = []
    for gid, g in groups.items():
        lon = sum(p[0] for p in g["pts"]) / len(g["pts"])
        lat = sum(p[1] for p in g["pts"]) / len(g["pts"])
        if not (bbox[0] <= lon <= bbox[2] and bbox[1] <= lat <= bbox[3]):
            continue
        # 年が混ざらないよう、グループ内で最新の年に揃えて合算する
        all_years = [y for counts in g["pax"].values() for y in counts]
        pax_year = max(all_years) if all_years else None
        pax_count = sum(c.get(pax_year, 0) for c in g["pax"].values()) if pax_year else None
        stations.append(
            {
                "id": gid,
                "name": g["names"].most_common(1)[0][0],
                "lines": sorted(l for l in g["lines"] if l),
                "lon": round(lon, 6),
                "lat": round(lat, 6),
                "passengers": {"year": pax_year, "count": pax_count},
            }
        )
    stations = merge_same_name(stations)
    stations.sort(key=lambda s: -(s["passengers"]["count"] or 0))
    return stations


# 休止・廃止が決まっている路線（駅ページを作らない）
EXCLUDE_LINE_KEYWORDS = ("上野懸垂線",)


def merge_same_name(stations: list[dict], max_m: float = 1000) -> list[dict]:
    """同じ駅名で1km以内の駅グループを1駅にまとめる（例: 池袋の副都心線、浅草のTX）。

    国土数値情報のグループコードは事業者や構内が離れると別になるため、同名の駅ページが
    重複してしまう。乗降客数の多いグループを代表にし、路線と乗降客数を合算する。
    """
    stations = [s for s in stations if not all(any(k in l for k in EXCLUDE_LINE_KEYWORDS) for l in s["lines"])]
    ordered = sorted(stations, key=lambda s: -(s["passengers"]["count"] or 0))
    merged: list[dict] = []
    for s in ordered:
        host = next(
            (m for m in merged if m["name"] == s["name"] and haversine_m(m["lon"], m["lat"], s["lon"], s["lat"]) <= max_m),
            None,
        )
        if host is None:
            merged.append({**s, "lines": list(s["lines"]), "passengers": dict(s["passengers"])})
            continue
        host["lines"] = sorted(set(host["lines"]) | set(s["lines"]))
        hp, sp = host["passengers"], s["passengers"]
        if sp["count"] is not None and (hp["year"] is None or sp["year"] == hp["year"]):
            hp["count"] = (hp["count"] or 0) + sp["count"]
            hp["year"] = sp["year"]
    return merged


# ---------------------------------------------------------------------------
# 駅ごとの集計
# ---------------------------------------------------------------------------

def _within(features: list, lon: float, lat: float, radius_m: float) -> list:
    out = []
    for f in features:
        pt = representative_point(f.get("geometry"))
        if pt and haversine_m(lon, lat, pt[0], pt[1]) <= radius_m:
            out.append(f)
    return out


def _to_number(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d.\-]", "", str(v).split("(")[0])
    try:
        return float(s) if s not in ("", "-", ".") else None
    except ValueError:
        return None


def municipality_of(client: ReinfolibClient, lon: float, lat: float) -> str | None:
    """駅地点を含む250mメッシュの行政区域コード（XKT013 の SHICODE）。"""
    meshes = client.get_features_around("XKT013", lon, lat, 300, DETAIL_ZOOM)
    for f in meshes:
        if point_in_geometry(lon, lat, f.get("geometry")):
            return str(f["properties"].get("SHICODE", "")).zfill(5) or None
    # 含むメッシュが見つからない場合は最寄りメッシュ
    best, best_d = None, 1e18
    for f in meshes:
        pt = representative_point(f.get("geometry"))
        if pt:
            d = haversine_m(lon, lat, pt[0], pt[1])
            if d < best_d:
                best, best_d = f, d
    return str(best["properties"].get("SHICODE", "")).zfill(5) if best else None


def child_population(client: ReinfolibClient, lon: float, lat: float, radius_m: float) -> dict:
    meshes = client.get_features_around("XKT013", lon, lat, radius_m + 200, DETAIL_ZOOM)
    by_mesh: dict[str, dict] = {}
    for f in meshes:
        mid = str(f["properties"].get("MESH_ID", ""))
        if mid and mid not in by_mesh:  # タイル境界で分割されたメッシュの二重計上を防ぐ
            by_mesh[mid] = f
    totals: dict[int, float] = defaultdict(float)
    for f in _within(list(by_mesh.values()), lon, lat, radius_m):
        for k, v in f["properties"].items():
            m = re.fullmatch(r"PTA_(\d{4})", k)
            n = _to_number(v)
            if m and n is not None:
                totals[int(m.group(1))] += n
    if not totals:
        return {"years": {}, "change_pct_10y": None}
    years = sorted(totals)
    base = 2025 if 2025 in totals else years[0]
    target = base + 10 if base + 10 in totals else years[-1]
    change = None
    if totals[base] > 0 and target != base:
        change = round((totals[target] / totals[base] - 1) * 100, 1)
    return {
        "years": {str(y): round(totals[y]) for y in years},
        "base_year": base,
        "target_year": target,
        "change_pct_10y": change,
    }


def summarize_station(client: ReinfolibClient, st: dict, radius_m: float, landprice_year: int) -> dict:
    lon, lat = st["lon"], st["lat"]
    muni = municipality_of(client, lon, lat)
    pref = muni[:2] if muni else None

    # 保育園・幼稚園等（XKT007）
    pre = _within(client.get_features_around("XKT007", lon, lat, radius_m, DETAIL_ZOOM), lon, lat, radius_m)
    kinder = [f for f in pre if "schoolClassCode" in f.get("properties", {})]
    nursery_all = [f for f in pre if "welfareFacilityClassCode" in f.get("properties", {})]
    nursery_ok = [f for f in nursery_all if nursery_allowed(f["properties"].get("administrativeAreaCode"))]
    # 駅の自治体が利用不可（横浜市のようにデータ自体が非公開で0件になる所も含む）か、
    # 半径内に利用不可の施設が1件でもあれば非表示にする（0件と誤表示しないため）
    nursery_count = (
        len(nursery_ok) if nursery_allowed(muni) and len(nursery_ok) == len(nursery_all) else None
    )

    # 医療機関（XKT010）
    med = _within(client.get_features_around("XKT010", lon, lat, radius_m, DETAIL_ZOOM), lon, lat, radius_m)

    def is_pediatric(p: dict) -> bool:
        fields = [p.get("medical_subject_ja"), p.get("P04_004"), p.get("P04_005"), p.get("P04_006")]
        return any(v and "小児科" in str(v) for v in fields)

    pediatric = [f for f in med if is_pediatric(f.get("properties", {}))]
    hospitals = [f for f in med if str(f.get("properties", {}).get("P04_001_name_ja", "")) == "病院"]

    # 小学校区（XKT004）: 駅地点を含む学区
    district = None
    for f in client.get_features_around("XKT004", lon, lat, 50, DETAIL_ZOOM):
        if point_in_geometry(lon, lat, f.get("geometry")):
            p = f["properties"]
            if elementary_district_allowed(p.get("A27_001")):
                district = p.get("A27_004_ja")
            break

    # 洪水浸水想定（XKT026）: 駅地点の最大浸水深ランク
    flood_rank = 0
    for f in client.get_features_around("XKT026", lon, lat, 50, DETAIL_ZOOM):
        if point_in_geometry(lon, lat, f.get("geometry")):
            r = _to_number(f["properties"].get("A31a_205"))
            if r is not None:
                flood_rank = max(flood_rank, int(r))

    # 土砂災害警戒区域（XKT029）: 半径内に区域があるか
    landslide = None
    if landslide_allowed(pref):
        zones = _within(client.get_features_around("XKT029", lon, lat, radius_m, DETAIL_ZOOM), lon, lat, radius_m)
        landslide = {"zones_within_radius": len(zones)}

    # 地価（XPT002, 住宅地のみ）
    lp = _within(
        client.get_features_around(
            "XPT002", lon, lat, radius_m, DETAIL_ZOOM, year=landprice_year, useCategoryCode="00"
        ),
        lon,
        lat,
        radius_m,
    )
    prices = [n for n in (_to_number(f["properties"].get("u_current_years_price_ja")) for f in lp) if n]
    yoys = [n for n in (_to_number(f["properties"].get("year_on_year_change_rate")) for f in lp) if n is not None]

    return {
        **st,
        "municipality_code": muni,
        "radius_m": radius_m,
        "kosodate": {
            "nursery_count": nursery_count,
            "kindergarten_count": len(kinder),
            "pediatric_clinic_count": len(pediatric),
            "hospital_count": len(hospitals),
            "elementary_district": district,
        },
        "risk": {
            "flood_depth_rank_at_station": flood_rank,
            "landslide": landslide,
        },
        "land_price": {
            "year": landprice_year,
            "residential_avg_yen_m2": round(sum(prices) / len(prices)) if prices else None,
            "yoy_avg_pct": round(sum(yoys) / len(yoys), 2) if yoys else None,
            "points": len(prices),
        },
        "child_population": child_population(client, lon, lat, radius_m),
    }


# ---------------------------------------------------------------------------
# 自治体データの結合・比較ペア
# ---------------------------------------------------------------------------

def load_municipal_csv(path: str | None) -> dict[str, dict]:
    """自治体単位の子育てデータ（待機児童数・医療費助成など）。列: code は必須、他は任意。"""
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8-sig") as f:
        return {str(r["code"]).zfill(5): {k: v for k, v in r.items() if k != "code"} for r in csv.DictReader(f)}


def build_compare_pairs(stations: list[dict], max_km: float = 5.0, per_station: int = 8) -> list[dict]:
    """同一路線を共有するか3km以内の近隣駅に限って比較ページ候補を作る（薄いページの量産を避ける）。"""
    pairs: dict[tuple, dict] = {}
    for a in stations:
        cands = []
        for b in stations:
            if a["id"] == b["id"]:
                continue
            d = haversine_m(a["lon"], a["lat"], b["lon"], b["lat"]) / 1000
            if d > max_km:
                continue
            shared = sorted(set(a["lines"]) & set(b["lines"]))
            if shared or d <= 3.0:
                cands.append((d, b, shared))
        for d, b, shared in sorted(cands, key=lambda c: c[0])[:per_station]:
            key = tuple(sorted((a["id"], b["id"])))
            if key not in pairs:
                pairs[key] = {"ids": list(key), "distance_km": round(d, 2), "shared_lines": shared}
    return sorted(pairs.values(), key=lambda p: p["distance_km"])


# ---------------------------------------------------------------------------
# メイン
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None, client: ReinfolibClient | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data")
    ap.add_argument("--bbox", default=",".join(map(str, DEFAULT_BBOX)))
    ap.add_argument("--radius", type=float, default=1000)
    ap.add_argument("--landprice-year", type=int, default=date.today().year)
    ap.add_argument("--municipal-csv", default="municipal_kosodate.csv")
    ap.add_argument("--limit", type=int, default=0, help="乗降客数の多い順にN駅だけ処理（0=全駅）")
    ap.add_argument("--interval", type=float, default=0.5, help="リクエスト間隔（秒）")
    ap.add_argument("--muni-prefix", default="", help="行政区域コードの前方一致で駅を絞る（例: 131=東京23区, 複数はカンマ区切り）")
    ap.add_argument("--area", choices=sorted(AREA_PRESETS), help="範囲プリセット（--bbox と --muni-prefix を上書き）")
    args = ap.parse_args(argv)
    if args.area:
        args.bbox, args.muni_prefix = AREA_PRESETS[args.area]
    prefixes = tuple(p.strip() for p in args.muni_prefix.split(",") if p.strip())

    if client is None:
        key = os.environ.get("REINFOLIB_API_KEY")
        if not key:
            print("環境変数 REINFOLIB_API_KEY を設定してください", file=sys.stderr)
            return 2
        client = ReinfolibClient(key, interval_sec=args.interval)

    bbox = tuple(float(v) for v in args.bbox.split(","))
    stations = build_station_master(client, bbox)
    if prefixes:
        # 駅地点の自治体で絞り込む（範囲の端にかかる隣接自治体の駅を除く）
        stations = [s for s in stations if (municipality_of(client, s["lon"], s["lat"]) or "").startswith(prefixes)]
    if args.limit:
        stations = stations[: args.limit]
    print(f"駅数: {len(stations)}", file=sys.stderr)

    municipal = load_municipal_csv(args.municipal_csv)
    os.makedirs(os.path.join(args.out, "stations"), exist_ok=True)
    # 統合・廃止で消えた駅のファイルが残らないよう、前回分を消してから書き出す
    for name in os.listdir(os.path.join(args.out, "stations")):
        if name.endswith(".json"):
            os.remove(os.path.join(args.out, "stations", name))

    index = []
    for i, st in enumerate(stations, 1):
        try:
            s = summarize_station(client, st, args.radius, args.landprice_year)
        except RuntimeError as e:
            print(f"[skip] {st['name']}({st['id']}): {e}", file=sys.stderr)
            continue
        mc = s["municipality_code"] or ""
        # 政令市の区（例: 14135 川崎市中原区）は市単位（14130）のデータにフォールバック
        s["municipal"] = municipal.get(mc) or (municipal.get(mc[:4] + "0") if mc else None)
        s["meta"] = {
            "schema_version": SCHEMA_VERSION,
            "generated_at": date.today().isoformat(),
            "attribution": ATTRIBUTION_TEXT,
            "credit": CREDIT_TEXT,
        }
        with open(os.path.join(args.out, "stations", f"{s['id']}.json"), "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
        index.append(
            {
                "id": s["id"],
                "name": s["name"],
                "lines": s["lines"],
                "lon": s["lon"],
                "lat": s["lat"],
                "municipality_code": s["municipality_code"],
                "passengers": s["passengers"]["count"],
                **s["kosodate"],
                "flood_rank": s["risk"]["flood_depth_rank_at_station"],
                "land_price": s["land_price"]["residential_avg_yen_m2"],
                "child_pop_change_pct_10y": s["child_population"]["change_pct_10y"],
                "child_pop_base": s["child_population"]["years"].get(str(s["child_population"].get("base_year")), None),
            }
        )
        if i % 50 == 0:
            print(f"  {i}/{len(stations)} 完了 {client.stats}", file=sys.stderr)

    with open(os.path.join(args.out, "stations_index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out, "compare_pairs.json"), "w", encoding="utf-8") as f:
        json.dump(build_compare_pairs(index), f, ensure_ascii=False, indent=1)
    # サイトの自治体ページ用（CSVをそのままJSON化）
    with open(os.path.join(args.out, "municipalities.json"), "w", encoding="utf-8") as f:
        json.dump(municipal, f, ensure_ascii=False, indent=1)

    print(f"完了: {len(index)}駅 / {client.stats}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
