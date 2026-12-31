"""main.py（Cloud Run のエンドポイント）のユニットテスト。"""

import main


def test_weekly_patch_endpoint_is_removed():
    """Cloud Scheduler にジョブが残っていても、廃止した週次パッチが動かないことを確かめる。"""
    assert main.app.test_client().post("/weekly-patch").status_code == 404


def test_health():
    assert main.app.test_client().get("/health").status_code == 200
