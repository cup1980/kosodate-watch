"""レイアウト確認用のサンプルデータ（架空の駅）を data-sample/ に出力する。

実データは build_station_data.py が data/ に出力する。data/ があればサイトはそちらを優先する。
自治体データ（待機児童数など）は municipal_sample.csv の実データを使う。
"""
import csv
import json
import math
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data-sample")
random.seed(42)

with open(os.path.join(HERE, "municipal_sample.csv"), encoding="utf-8-sig") as f:
    munis = {r["code"]: {k: v for k, v in r.items() if k != "code"} for r in csv.DictReader(f)}

LINES = ["サンプル鉄道 A線", "サンプル鉄道 B線", "サンプル地下鉄 C線", "サンプル地下鉄 D線"]
codes = sorted(munis)
os.makedirs(os.path.join(OUT, "stations"), exist_ok=True)

index = []
for i in range(46):
    code = codes[i % len(codes)]
    sid = f"SMP{i + 1:03d}"
    lon = round(139.62 + random.random() * 0.25, 6)
    lat = round(35.58 + random.random() * 0.18, 6)
    nursery = random.randint(3, 40)
    base = random.randint(800, 4000)
    change = round(random.uniform(-18, 12), 1)
    price = random.randint(400_000, 2_500_000)
    flood = random.choice([0, 0, 0, 1, 2, 3])
    lines = sorted(random.sample(LINES, random.randint(1, 2)))
    st = {
        "id": sid,
        "name": f"サンプル{i + 1}",
        "lines": lines,
        "lon": lon,
        "lat": lat,
        "passengers": {"year": 2024, "count": random.randint(5_000, 300_000)},
        "municipality_code": code,
        "radius_m": 1000,
        "kosodate": {
            "nursery_count": nursery,
            "kindergarten_count": random.randint(0, 8),
            "pediatric_clinic_count": random.randint(1, 15),
            "hospital_count": random.randint(0, 3),
            "elementary_district": f"サンプル第{random.randint(1, 9)}小学校",
        },
        "risk": {"flood_depth_rank_at_station": flood, "landslide": {"zones_within_radius": random.choice([0, 0, 0, 1])}},
        "land_price": {"year": 2026, "residential_avg_yen_m2": price, "yoy_avg_pct": round(random.uniform(1, 9), 2), "points": random.randint(1, 6)},
        "child_population": {
            "years": {"2025": base, "2035": round(base * (1 + change / 100))},
            "base_year": 2025,
            "target_year": 2035,
            "change_pct_10y": change,
        },
        "municipal": munis[code],
        "meta": {"schema_version": 1, "generated_at": "2026-11-28"},
    }
    with open(os.path.join(OUT, "stations", f"{sid}.json"), "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    index.append({
        "id": sid, "name": st["name"], "lines": lines, "lon": lon, "lat": lat, "municipality_code": code,
        "passengers": st["passengers"]["count"], **st["kosodate"], "flood_rank": flood,
        "land_price": price, "child_pop_change_pct_10y": change,
    })


def dist_km(a, b):
    dx = (a["lon"] - b["lon"]) * 111.32 * math.cos(math.radians(a["lat"]))
    dy = (a["lat"] - b["lat"]) * 110.57
    return math.hypot(dx, dy)


pairs = {}
for a in index:
    near = sorted(((dist_km(a, b), b) for b in index if b["id"] != a["id"]), key=lambda x: x[0])[:4]
    for d, b in near:
        key = tuple(sorted((a["id"], b["id"])))
        pairs.setdefault(key, {"ids": list(key), "distance_km": round(d, 2), "shared_lines": sorted(set(a["lines"]) & set(b["lines"]))})

for name, obj in [("stations_index.json", index), ("compare_pairs.json", sorted(pairs.values(), key=lambda p: p["distance_km"])), ("municipalities.json", munis)]:
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
print(f"sample: {len(index)} stations, {len(pairs)} pairs, {len(munis)} wards")
