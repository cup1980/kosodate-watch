"""不動産情報ライブラリ API クライアントと地理計算ユーティリティ。

- 認証: リクエストヘッダー Ocp-Apim-Subscription-Key
- 位置系APIは XYZ タイル指定（z/x/y）で GeoJSON を返す
- データなしのタイルは HTTP 200 + 空配列。一部APIは 404 を返すため空として扱う
- 明確なレート上限は公表されていないが、間隔を空けるよう案内があるため interval_sec で待機する
"""
from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Callable, Iterable

BASE_URL = "https://www.reinfolib.mlit.go.jp/ex-api/external/"

# ---------------------------------------------------------------------------
# タイル計算
# ---------------------------------------------------------------------------

def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    n = 2 ** z
    x = int((lon + 180.0) / 360.0 * n)
    lat_r = math.radians(lat)
    y = int((1.0 - math.asinh(math.tan(lat_r)) / math.pi) / 2.0 * n)
    return x, y


def tile_bounds(x: int, y: int, z: int) -> tuple[float, float, float, float]:
    """(min_lon, min_lat, max_lon, max_lat)"""
    n = 2 ** z

    def lat_of(yy: int) -> float:
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * yy / n))))

    return (x / n * 360.0 - 180.0, lat_of(y + 1), (x + 1) / n * 360.0 - 180.0, lat_of(y))


def tiles_for_bbox(min_lon: float, min_lat: float, max_lon: float, max_lat: float, z: int) -> list[tuple[int, int]]:
    x0, y0 = lonlat_to_tile(min_lon, max_lat, z)
    x1, y1 = lonlat_to_tile(max_lon, min_lat, z)
    return [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def tiles_around(lon: float, lat: float, radius_m: float, z: int) -> list[tuple[int, int]]:
    dlat = radius_m / 111_320.0
    dlon = radius_m / (111_320.0 * math.cos(math.radians(lat)))
    return tiles_for_bbox(lon - dlon, lat - dlat, lon + dlon, lat + dlat, z)


# ---------------------------------------------------------------------------
# 幾何ユーティリティ（外部ライブラリなし）
# ---------------------------------------------------------------------------

def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _iter_coords(geom: dict) -> Iterable[tuple[float, float]]:
    t = geom.get("type")
    c = geom.get("coordinates")
    if t == "Point":
        yield c[0], c[1]
    elif t in ("LineString", "MultiPoint"):
        for p in c:
            yield p[0], p[1]
    elif t in ("Polygon", "MultiLineString"):
        for ring in c:
            for p in ring:
                yield p[0], p[1]
    elif t == "MultiPolygon":
        for poly in c:
            for ring in poly:
                for p in ring:
                    yield p[0], p[1]
    elif t == "GeometryCollection":
        for g in geom.get("geometries", []):
            yield from _iter_coords(g)


def representative_point(geom: dict | None) -> tuple[float, float] | None:
    """座標の平均（点ならそのまま）。駅（曲線）やメッシュ（面）の代表点に使う。"""
    if not geom:
        return None
    pts = list(_iter_coords(geom))
    if not pts:
        return None
    return sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)


def _point_in_ring(lon: float, lat: float, ring: list) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat):
            x_cross = (xj - xi) * (lat - yi) / (yj - yi) + xi
            if lon < x_cross:
                inside = not inside
        j = i
    return inside


def point_in_geometry(lon: float, lat: float, geom: dict | None) -> bool:
    if not geom:
        return False
    t = geom.get("type")
    if t == "Polygon":
        polys = [geom["coordinates"]]
    elif t == "MultiPolygon":
        polys = geom["coordinates"]
    else:
        return False
    for poly in polys:
        if not poly:
            continue
        if _point_in_ring(lon, lat, poly[0]) and not any(_point_in_ring(lon, lat, h) for h in poly[1:]):
            return True
    return False


# ---------------------------------------------------------------------------
# API クライアント
# ---------------------------------------------------------------------------

Transport = Callable[[str, dict], tuple[int, bytes]]


class ReinfolibClient:
    def __init__(
        self,
        api_key: str,
        cache_dir: str = ".cache/reinfolib",
        interval_sec: float = 0.5,
        max_retries: int = 4,
        cache_max_age_days: float = 25,
        transport: Transport | None = None,
    ) -> None:
        self.api_key = api_key
        self.cache_dir = cache_dir
        self.interval_sec = interval_sec
        self.max_retries = max_retries
        self.cache_max_age_sec = cache_max_age_days * 86400
        self.transport = transport or self._http_get
        self._mem: dict[str, list] = {}
        self._last_request = 0.0
        self.stats = {"requests": 0, "cache_hits": 0, "errors": 0}

    # --- HTTP -------------------------------------------------------------
    def _http_get(self, url: str, headers: dict) -> tuple[int, bytes]:
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as res:
                return res.status, res.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read() if e.fp else b""

    def _throttle(self) -> None:
        wait = self.interval_sec - (time.time() - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.time()

    @staticmethod
    def _decode(body: bytes) -> list:
        if body[:2] == b"\x1f\x8b":  # gzip 化された JSON
            body = gzip.decompress(body)
        if not body.strip():
            return []
        data = json.loads(body.decode("utf-8"))
        if isinstance(data, dict):
            return data.get("features", []) or []
        if isinstance(data, list):
            return data
        return []

    # --- キャッシュ ---------------------------------------------------------
    def _cache_path(self, api_id: str, z: int, x: int, y: int, params: dict) -> str:
        ph = hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()[:8]
        return os.path.join(self.cache_dir, api_id, str(z), str(x), f"{y}_{ph}.json")

    def get_features(self, api_id: str, z: int, x: int, y: int, **params) -> list:
        key = f"{api_id}/{z}/{x}/{y}/{json.dumps(params, sort_keys=True)}"
        if key in self._mem:
            return self._mem[key]

        path = self._cache_path(api_id, z, x, y, params)
        if os.path.exists(path) and time.time() - os.path.getmtime(path) < self.cache_max_age_sec:
            with open(path, encoding="utf-8") as f:
                feats = json.load(f)
            self._mem[key] = feats
            self.stats["cache_hits"] += 1
            return feats

        query = {"response_format": "geojson", "z": z, "x": x, "y": y, **params}
        url = BASE_URL + api_id + "?" + urllib.parse.urlencode(query)
        headers = {"Ocp-Apim-Subscription-Key": self.api_key, "Accept-Encoding": "gzip"}

        feats: list | None = None
        for attempt in range(self.max_retries):
            self._throttle()
            self.stats["requests"] += 1
            status, body = self.transport(url, headers)
            if status == 200:
                feats = self._decode(body)
                break
            if status == 404:  # データなし扱い
                feats = []
                break
            if status in (401, 403):
                raise RuntimeError(f"認証エラー({status})。APIキーを確認してください: {api_id}")
            # 429 / 5xx は指数バックオフで再試行
            time.sleep(2 ** attempt)
        if feats is None:
            self.stats["errors"] += 1
            raise RuntimeError(f"取得失敗: {url}")

        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(feats, f, ensure_ascii=False)
        self._mem[key] = feats
        return feats

    def get_features_around(self, api_id: str, lon: float, lat: float, radius_m: float, z: int, **params) -> list:
        """半径をカバーするタイルをまとめて取得（タイル境界の重複は除去）。"""
        seen: set[str] = set()
        out: list = []
        for x, y in tiles_around(lon, lat, radius_m, z):
            for f in self.get_features(api_id, z, x, y, **params):
                sig = json.dumps(f.get("properties", {}), sort_keys=True, ensure_ascii=False) + json.dumps(
                    representative_point(f.get("geometry"))
                )
                if sig in seen:
                    continue
                seen.add(sig)
                out.append(f)
        return out
