"""APIキーなしで集計ロジックを検証するテスト（仮想データをタイル単位で返すモック）。

実行: python test_build.py
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import urllib.parse

import build_station_data as b
from reinfolib_client import ReinfolibClient, representative_point, tile_bounds

# 東京側の駅A（三鷹付近）、東京側の駅B（2km東）、神奈川側の駅C（武蔵小杉付近）
A = (139.5600, 35.7030)
B = (139.5820, 35.7030)
C = (139.6570, 35.5760)
D = (139.6200, 35.5300)   # 横浜市内（保育データ非公開）


def point(lon, lat, **props):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": props}


def square(lon, lat, half_deg, **props):
    ring = [
        [lon - half_deg, lat - half_deg],
        [lon + half_deg, lat - half_deg],
        [lon + half_deg, lat + half_deg],
        [lon - half_deg, lat + half_deg],
        [lon - half_deg, lat - half_deg],
    ]
    return {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]}, "properties": props}


def station_line(lon, lat, name, code, group, op, line, pax, dup="1"):
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [[lon - 0.001, lat], [lon + 0.001, lat]]},
        "properties": {
            "S12_001_ja": name, "S12_001c": code, "S12_001g": group,
            "S12_002_ja": op, "S12_003_ja": line,
            "2023_duplicate_code": dup, "2023_data_availability_code": "1", "2023_passenger_count": pax,
            "2022_duplicate_code": "1", "2022_data_availability_code": "1", "2022_passenger_count": 1,
        },
    }


WORLD = {
    "XKT015": [
        station_line(*A, "駅A", "S1", "G1", "JR東日本", "中央線", 100000),
        station_line(*A, "駅A", "S2", "G1", "京王電鉄", "井の頭線", 50000),
        station_line(*A, "駅A", "S3", "G1", "JR東日本", "総武線", 99999, dup="2"),  # 他路線に記載→合算しない
        station_line(*B, "駅B", "S4", "G2", "JR東日本", "中央線", 80000),
        station_line(*C, "駅C", "S5", "G3", "東急電鉄", "東横線", 120000),
        station_line(*D, "駅D", "S6", "G4", "東急電鉄", "田園都市線", 70000),
        # 駅Aと同名で400m離れた別グループ（まとめられるべき）
        station_line(A[0] + 0.0044, A[1], "駅A", "S7", "G9", "東京地下鉄", "副都心線", 30000),
        # 休止路線の駅（除外されるべき）
        station_line(B[0], B[1] + 0.004, "休止駅", "S8", "G8", "東京都", "上野懸垂線", 100),
    ],
    "XKT007": [
        point(A[0] + 0.002, A[1], administrativeAreaCode="13204", preSchoolName_ja="幼A1", schoolClassCode=1),
        point(A[0] - 0.003, A[1], administrativeAreaCode="13204", preSchoolName_ja="保A1", welfareFacilityClassCode="03"),
        point(A[0], A[1] + 0.004, administrativeAreaCode="13204", preSchoolName_ja="保A2", welfareFacilityClassCode="03"),
        point(A[0] + 0.05, A[1], administrativeAreaCode="13204", preSchoolName_ja="遠い保", welfareFacilityClassCode="03"),
        point(C[0] + 0.002, C[1], administrativeAreaCode="14135", preSchoolName_ja="保C1", welfareFacilityClassCode="03"),
        point(C[0] - 0.002, C[1], administrativeAreaCode="14135", preSchoolName_ja="幼C1", schoolClassCode=1),
    ],
    "XKT010": [
        point(A[0] + 0.001, A[1], P04_001_name_ja="診療所", medical_subject_ja="小児科", P04_004="小児科"),
        point(A[0] + 0.001, A[1] + 0.001, P04_001_name_ja="病院", P04_004="内科", P04_005="小児科"),
        point(A[0] - 0.001, A[1], P04_001_name_ja="診療所", P04_004="内科"),
    ],
    "XKT004": [
        square(*A, 0.01, A27_001="13204", A27_004_ja="第一小学校"),
        square(*C, 0.01, A27_001="14135", A27_004_ja="中原小学校"),
    ],
    "XKT026": [square(*B, 0.003, A31a_205=3), square(*B, 0.001, A31a_205=4)],
    "XKT029": [point(C[0] + 0.003, C[1], A33_001=1)],
    "XPT002": [
        point(A[0] + 0.002, A[1], u_current_years_price_ja="400,000(円/㎡)", year_on_year_change_rate="3.0"),
        point(A[0] - 0.002, A[1], u_current_years_price_ja="500,000(円/㎡)", year_on_year_change_rate="5.0"),
    ],
    "XKT013": [
        square(*A, 0.0012, MESH_ID="M_A", SHICODE="13204", PTA_2025=1000, PTA_2035=800, PTA_2045=700),
        square(A[0] + 0.0025, A[1], 0.0012, MESH_ID="M_A2", SHICODE="13204", PTA_2025=500, PTA_2035=500),
        square(*B, 0.0012, MESH_ID="M_B", SHICODE="13204", PTA_2025=300, PTA_2035=330),
        square(*C, 0.0012, MESH_ID="M_C", SHICODE="14135", PTA_2025=2000, PTA_2035=2100),
        square(*D, 0.0012, MESH_ID="M_D", SHICODE="14117", PTA_2025=900, PTA_2035=850),
    ],
}


def intersects_tile(feature, bounds) -> bool:
    """面はバウンディングボックスがタイルと重なれば返す（実APIのタイル切り出しに近い挙動）。"""
    coords = []
    g = feature["geometry"]
    if g["type"] == "Point":
        coords = [g["coordinates"]]
    elif g["type"] == "LineString":
        coords = g["coordinates"]
    elif g["type"] == "Polygon":
        coords = g["coordinates"][0]
    xs, ys = [c[0] for c in coords], [c[1] for c in coords]
    return not (max(xs) < bounds[0] or min(xs) > bounds[2] or max(ys) < bounds[1] or min(ys) > bounds[3])


class MockTransport:
    def __init__(self):
        self.calls = 0

    def __call__(self, url, headers):
        self.calls += 1
        assert headers["Ocp-Apim-Subscription-Key"] == "dummy"
        parsed = urllib.parse.urlparse(url)
        api_id = parsed.path.rsplit("/", 1)[-1]
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        assert q["response_format"] == "geojson"
        if api_id == "XPT002":
            assert q["year"] == "2026" and q["useCategoryCode"] == "00"
        bounds = tile_bounds(int(q["x"]), int(q["y"]), int(q["z"]))
        feats = [f for f in WORLD.get(api_id, []) if intersects_tile(f, bounds)]
        return 200, json.dumps({"type": "FeatureCollection", "features": feats}).encode()


def run():
    tmp = tempfile.mkdtemp()
    try:
        transport = MockTransport()
        client = ReinfolibClient("dummy", cache_dir=os.path.join(tmp, "cache"), interval_sec=0, transport=transport)
        out = os.path.join(tmp, "data")
        bbox = "139.4,35.5,139.8,35.8"
        csv_path = os.path.join(tmp, "muni.csv")
        with open(csv_path, "w", encoding="utf-8") as f:
            f.write("code,name,waiting_children\n13204,三鷹市,0\n14130,川崎市,5\n")
        rc = b.main(["--out", out, "--bbox", bbox, "--landprice-year", "2026", "--municipal-csv", csv_path], client=client)
        assert rc == 0

        index = {s["name"]: s for s in json.load(open(os.path.join(out, "stations_index.json"), encoding="utf-8"))}
        assert set(index) == {"駅A", "駅B", "駅C", "駅D"}, index.keys()

        a = json.load(open(os.path.join(out, "stations", "G1.json"), encoding="utf-8"))
        assert a["passengers"] == {"year": 2023, "count": 180000}, a["passengers"]  # dup=2 は除外、同名駅G9を合算
        assert a["lines"] == ["JR東日本 中央線", "JR東日本 総武線", "京王電鉄 井の頭線", "東京地下鉄 副都心線"], a["lines"]
        assert not os.path.exists(os.path.join(out, "stations", "G9.json"))  # 同名駅は代表に統合
        assert a["municipality_code"] == "13204"
        k = a["kosodate"]
        assert k["nursery_count"] == 2, k          # 5km先の保育園は数えない
        assert k["kindergarten_count"] == 1, k
        assert k["pediatric_clinic_count"] == 2, k  # 診療科目2に小児科がある病院も含む
        assert k["hospital_count"] == 1, k
        assert k["elementary_district"] == "第一小学校", k
        assert a["land_price"]["residential_avg_yen_m2"] == 450000, a["land_price"]
        assert a["land_price"]["yoy_avg_pct"] == 4.0
        cp = a["child_population"]
        assert cp["years"]["2025"] == 1500 and cp["years"]["2035"] == 1300, cp
        assert cp["change_pct_10y"] == -13.3, cp
        assert a["risk"]["flood_depth_rank_at_station"] == 0
        assert a["risk"]["landslide"] == {"zones_within_radius": 0}

        bst = json.load(open(os.path.join(out, "stations", "G2.json"), encoding="utf-8"))
        assert bst["risk"]["flood_depth_rank_at_station"] == 4, bst["risk"]

        c = json.load(open(os.path.join(out, "stations", "G3.json"), encoding="utf-8"))
        assert c["municipality_code"] == "14135"
        assert c["kosodate"]["nursery_count"] == 1, c["kosodate"]      # 川崎市は保育所の商用利用可
        assert c["kosodate"]["kindergarten_count"] == 1
        assert c["risk"]["landslide"] is None                          # 神奈川の土砂災害は確認まで非表示
        assert "不動産情報ライブラリのAPI機能を使用" in c["meta"]["credit"]
        assert a["municipal"] == {"name": "三鷹市", "waiting_children": "0"}, a["municipal"]
        assert c["municipal"]["name"] == "川崎市", c["municipal"]   # 区→政令市へのフォールバック

        d = json.load(open(os.path.join(out, "stations", "G4.json"), encoding="utf-8"))
        assert d["municipality_code"] == "14117"
        assert d["kosodate"]["nursery_count"] is None, d["kosodate"]  # 横浜市は0件ではなく非表示

        pairs = json.load(open(os.path.join(out, "compare_pairs.json"), encoding="utf-8"))
        assert [p["ids"] for p in pairs] == [["G1", "G2"]], pairs   # 駅Cは5km超なので比較対象外
        assert pairs[0]["shared_lines"] == ["JR東日本 中央線"]

        # 2回目はディスクキャッシュのみで完了すること
        calls_before = transport.calls
        client2 = ReinfolibClient("dummy", cache_dir=os.path.join(tmp, "cache"), interval_sec=0, transport=transport)
        assert b.main(["--out", out, "--bbox", bbox, "--landprice-year", "2026", "--municipal-csv", ""], client=client2) == 0
        assert transport.calls == calls_before, "キャッシュが効いていない"

        # 自治体コードでの絞り込み（東京の駅A・Bだけ残る）
        out2 = os.path.join(tmp, "data_tokyo")
        assert b.main(["--out", out2, "--bbox", bbox, "--muni-prefix", "13", "--municipal-csv", ""], client=client2) == 0
        names = {s["name"] for s in json.load(open(os.path.join(out2, "stations_index.json"), encoding="utf-8"))}
        assert names == {"駅A", "駅B"}, names

        print(f"OK: 全テスト通過（APIリクエスト {calls_before} 回、2回目は0回）")
    finally:
        shutil.rmtree(tmp)


if __name__ == "__main__":
    run()
