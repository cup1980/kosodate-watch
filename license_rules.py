"""不動産情報ライブラリ「コンテンツの出典」ページ記載の非商用・条件付き自治体（1都3県分）。

確認日: 2026-11-28 / 出典: https://www.reinfolib.mlit.go.jp/help/contents/
行政区域コードは5桁。条件が確認できたら該当行を削除すれば集計対象に戻る。
"""

# 保育所（国土数値情報「福祉施設」由来の保育園）
# 出典: R5_Terms_of_Use_WelfareInstitution.xlsx（2026-11-28 確認）
#   神奈川県（県所管の市町村）: 「保育関係は商用利用不可」
#   横浜市: 「保育関係は公開不可」「商用利用が必要な場合は、個別にお問い合わせください」
#   川崎市・横須賀市: 商用不可は児童養護施設等のみ / 相模原市: 母子生活支援施設・無料低額宿泊所のみ
NURSERY_RESTRICTED_PREFIXES = ("14",)                    # 神奈川県（下記以外）
NURSERY_ALLOWED_PREFIXES = ("1413", "1415", "14201")     # 川崎市・相模原市（各区含む）・横須賀市

# 小学校区: 非商用の自治体
ELEMENTARY_DISTRICT_NONCOMMERCIAL = {
    "11202",  # 熊谷市
    "11208",  # 所沢市
    "11214",  # 春日部市
    "11221",  # 草加市
    "12210",  # 茂原市
    "13402",  # 青ヶ島村
    "14384",  # 湯河原町
}

# 土砂災害警戒区域（API配信分）: 神奈川県は一部条件付き。確認できるまで表示しない
LANDSLIDE_RESTRICTED_PREF_CODES = {"14"}


def nursery_allowed(admin_code: str | None) -> bool:
    if not admin_code:
        return False
    code = str(admin_code).zfill(5)
    if code.startswith(NURSERY_ALLOWED_PREFIXES):
        return True
    return not code.startswith(NURSERY_RESTRICTED_PREFIXES)


def elementary_district_allowed(admin_code: str | None) -> bool:
    return bool(admin_code) and str(admin_code).zfill(5) not in ELEMENTARY_DISTRICT_NONCOMMERCIAL


def landslide_allowed(pref_code: str | None) -> bool:
    return bool(pref_code) and str(pref_code).zfill(2)[:2] not in LANDSLIDE_RESTRICTED_PREF_CODES


CREDIT_TEXT = (
    "このサービスは、国土交通省の不動産情報ライブラリのAPI機能を使用していますが、"
    "提供情報の最新性、正確性、完全性等が保証されたものではありません"
)
ATTRIBUTION_TEXT = "出典：国土交通省 不動産情報ライブラリ（国土数値情報ほか）をもとに作成"
