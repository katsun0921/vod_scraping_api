"""Cloud Run HTTP エントリーポイント（2026-12-31 からデプロイしていない）。

HTTP POST リクエストを受け取り、劇場公開（上映中フラグ）のチェックを実行する。
認証は Cloud Run の IAM (Bearer トークン) で管理する。

エンドポイント:
    POST /theater-check : 劇場公開（上映中フラグ）の週次チェック
    GET  /health        : ヘルスチェック

VOD配信状況の週次パッチ（POST /weekly-patch）は 2026-12-31 に廃止した。主要な配信サービスが
自動アクセスを規約で禁止しているため（docs/feature/vod-sources-candidates.md）、人が公式ページを見て
WordPress 管理画面の「VOD確認」で登録する方式に変えた。Cloud Scheduler にジョブが残っていても、
この経路は404になり実行されない。
"""

import logging
import sys

from flask import Flask, jsonify, request

from theater_patch import run as theater_check_run

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout,
)

app = Flask(__name__)


@app.route("/theater-check", methods=["POST"])
def theater_check():
    """劇場公開（上映中フラグ）の週次チェックを実行するエンドポイント。

    ACF `cinema_info_filed.is_cinema_showing` が ON の記事について、劇場URLの
    生存と劇場公開日からの経過週数を確認し、上映終了と判定した記事のフラグを
    自動で OFF にする。判定ロジックの詳細は theater_patch.py を参照。

    リクエストボディ（JSON）:
        weeks   (int)  : 上映終了とみなす経過週数。省略時は環境変数 → 既定8週。
        dry_run (bool) : 判定のみ（更新・Slack通知なし）。
        slug    (str)  : 特定 slug のみ処理する。
        post_id (int)  : 特定 post_id のみ処理する（slug より優先）。
        limit   (int)  : 最大処理件数。

    Returns:
        判定結果の JSON。対象一覧の取得に失敗した場合は 502 で `error` を返す。
    """
    body = request.get_json(silent=True) or {}

    def _optional_int(key: str):
        raw = body.get(key)
        if raw is None:
            return None
        try:
            return int(raw)
        except (ValueError, TypeError):
            return None

    result = theater_check_run(
        weeks=_optional_int("weeks"),
        dry_run=bool(body.get("dry_run", False)),
        slug=body.get("slug"),
        post_id=_optional_int("post_id"),
        limit=_optional_int("limit"),
    )
    if result.get("error"):
        return jsonify(result), 502
    return jsonify(result)


@app.route("/health", methods=["GET"])
def health():
    """ヘルスチェックエンドポイント。"""
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
