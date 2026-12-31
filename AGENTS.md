# AGENTS.md

> 2026年版（2026-12-18）。コードから読み取れない決定・制約・理由だけを残す。コードの説明はコード内のdocstring・コメントに書く。

このファイルがプロジェクト指示の正本。`CLAUDE.md` はここを読み込むだけにし、プロジェクトの説明を重複させない。

2つの独立したサブシステムを収めたモノレポ。依存関係（`requirements.txt`）・実行環境・CIのジョブは分かれていて、互いのデプロイに影響しない。

| サブシステム | 責務 | 実行環境 |
|---|---|---|
| `vod_bot/` | 劇場公開中フラグを確認・更新する。VODの配信状況の自動巡回は廃止した（下の「vod_bot」） | ローカル（手動） |
| `news_bot/` | 劇場公開・VOD配信の情報を集めて記事にする。人間の承認を経て、WordPressの投稿とSNS投稿案を作る | Claudeルーティン / ローカル（手動） |

`utils/` には両方から使う汎用コードだけを置く。WordPress・JustWatch・Slackのクライアントなど、片方に閉じたコードはそれぞれのディレクトリに置く。

## 確認コマンド

サブシステムごとに、そのディレクトリで実行する（CIの `.github/workflows/test.yml` と同じ）。

```sh
cd vod_bot  && pip install -r requirements-dev.txt && PYTHONPATH=.. python -m pytest tests/ -v
cd news_bot && pip install -r requirements-dev.txt && PYTHONPATH=.. python -m pytest tests/ -v
```

変更したサブシステムのテストを実行して結果を報告する。実行できなかったものは理由とともに書く。

## コード内ドキュメント（docstring・コメント）

設計の理由はこのファイルではなく、コードの近くに書く。エージェントも人もまず触るコードを読むので、理由がそこにあれば守られやすく、コードと一緒に更新される。

- 言語は日本語。識別子・製品名・コマンド例・ツールの指示（`# type: ignore`、`# noqa` など）は元の表記のまま。
- 関数とクラスには、本体の先頭にdocstringを置き、役割を簡潔に書く。呼び出し側が必要とするなら、引数・戻り値の意味、例外、副作用（WordPress・スプレッドシートへの書き込み、Slack通知、有料APIの呼び出しなど）も書く。
- スクレイピング先のサイトの癖、ロボット検出への対処、リトライなど、理由がコードから読み取りにくい分岐には `#` コメントを書く。サイトの仕様変更で直すときに、なぜその書き方なのかが分かるようにするため。条件式の言い換えは書かない。
- 下の「守ること」を実装しているコード（`承認待ち` での保存、タイトル完全一致の照合など）には、どの決まりのためかを短く書く。
- コードを変えたら、同じ変更で説明も実装に合わせる。

## PRの作り方

- Claude Codeでは `/create-pr`、Agent・Codexでは `create-pr` または `$create-pr` で、`.agents/skills/create-pr/SKILL.md` の手順に従ってDraft PRを作る。
- PRには `patch`・`minor`・`major` のどれか1つのラベルを付ける。マージ時に共通ワークフロー `release-tag` が、`major` なら1桁目、`minor` なら2桁目、`patch` なら3桁目を上げる。ラベルなしも3桁目が上がるが、付け忘れと区別するため `patch` を付ける。複数あると `major`、`minor`、`patch` の順に優先される。マージ後に付けても打たれたタグは変わらないので、マージ前に付ける。どれにするか決められないときは利用者に確認する。
- デプロイはない。`vod_bot` のCloud Runへの自動デプロイ（`deploy.yml`）は、VODの自動巡回をやめて使わなくなったため2026-12-31に廃止した。`main.py`・`Dockerfile` は当時のまま残している。

## news_bot のパイプライン

発見と公開のあいだに、必ず人間の承認を2回入れる。AIが集めた情報の誤りを、そのまま記事にしないため。

```
発見（ルーティン：Claudeのサブスク内）→ news_bot/routine_data/ を更新するPR
  ↓ 人間がレビューしてマージ（1次承認：情報が事実として妥当か）
月次まとめ（Claudeのスケジュール実行 + MCPの wordpress_create_release_summary）→ WordPressのCPTに pending で投稿
  ↓ 人間がWordPressで確認して公開（2次承認：記事に載せるか）
```

- 月次まとめの投稿は、MCPサーバーへ移行中（`katsumascore-wordpress-mcp-server` の `docs/release-summary-schedule.md`）。
- `news_bot` を動かす GitHub Actions のワークフローはない。シートへの取り込み（`*_import`）・Slack承認の反映・公開（`*_publish`）・RSS / 公式Xの取得・URLの追記は2026-12-31に定期実行をやめた。コードは旧方式の手動用に残しており、必要なときは `python -m news_bot.main <コマンド>` を手元で実行する（[news_bot/README.md](news_bot/README.md)）。
- ルーティンは「実行日の翌月」分を集める。`*_publish` は当月（1日〜末日）の承認済みの行を1記事にまとめる。
- 劇場公開は公開日別、VOD配信はサービス別にまとめる。投稿先のCPTは `theater_release` / `vod_release`。
- ルーティンはAIからは設定・起動できない。人間が `/schedule` から設定する（プロンプトは [docs/feature/routine-prompts.md](docs/feature/routine-prompts.md)）。
- `*_discover`（AI APIを使う方式）はcronを止めてあるが、ルーティンが止まったときの手動のフォールバックとしてコードを残している。従量課金が発生するので、実行するときは利用者に確認する。
- 「劇場公開予定」「VOD配信予定」シート（旧方式）の投稿状態は、`承認待ち`（`*_import` / `*_discover` が設定）、`承認済み`（人間がシートで設定）、`投稿済み`（`*_publish` が設定）の3値で運用する。各仕様書の「8.」にある `投稿候補` / `保存のみ` などは初期設計のもので、実装では使っていない。

## 守ること

### 共通

- 環境変数は `os.environ` で読み、値をハードコードしない。
- 未登録のGitHub Secretは空文字で渡ってくる。既定値へのフォールバックは、`os.environ.get(k, default)` ではなく `os.environ.get(k) or default` と書く（前者だと空文字がそのまま使われるため）。
- WordPressのパスワードやAPIキーをコードやドキュメントに書かない。ドキュメントでは `YOUR_PASSWORD` などのプレースホルダーを使う。`.env` はコミットしない。

### vod_bot

- VODの配信状況の週次パッチ（`weekly-patch.yml` と `POST /weekly-patch`）は2026-12-31に廃止した。主要な配信サービスが自動アクセスを規約で禁止しているため（[docs/feature/vod-sources-candidates.md](docs/feature/vod-sources-candidates.md)）。人が公式ページを見て、WordPress管理画面の「VOD確認」で登録する。`weekly_patch.py` とチェッカーのコードは残しているが、定期実行に戻さない。
- チェッカーは `vod_bot/checkers/` に、`check(self, url: str) -> dict` を持つ `*Checker` クラスとして実装する。戻り値は `{"status": str, "price": float | None}` にそろえる。追加したら `vod_bot/weekly_patch.py` の `_CHECKER_MAP` にも登録する。
- ロボット検出やサーバーエラーのときは `RuntimeError` を投げる。呼び出し元がその作品をスキップし、誤って「配信なし」で上書きしないようにするため。
- `status` の値は `streaming`（見放題）、`rental` / `purchase`（`price` に金額）、`unavailable`（配信なし）、`ended`（配信終了、404など）、`''`（未取得）。WordPressとNext.jsがこの値に依存している（[docs/json-output.md](docs/json-output.md)）。
- JavaScriptで描画されるサービス（U-NEXT、DMM TV、Crunchyroll）はPlaywrightで取得する。
- Amazonは、Cloud Run上では `/gp/video/detail/{id}` の形式を使う。`/dp/{asin}` はブロックされることがあるため。
- Crunchyrollは、アニメのカテゴリ（slug `anime`）の英語の作品だけが対象。
- 劇場公開のチェック（`theater_patch.py`）では、外部の映画情報サイトを参照しない。見に行くのは、記事に登録された劇場のURLだけ（[docs/feature/theater-sources-candidates.md](docs/feature/theater-sources-candidates.md)）。

### news_bot

- 集めた情報は必ず `承認待ち` で保存し、人間の承認を経ずに公開へ流さない。
- KatsumaScoreの既存記事との照合は、タイトルの完全一致だけで行い、一致しなければリンクを付けない。WordPressの `search` はあいまい検索なので、誤ったリンクを作るくらいなら空欄にする。
- SNSへの自動投稿はしない。Slackに投稿案を出し、人間が手動で投稿する。
- あらすじや紹介文などの表現は、収集も保存もしない。事実の情報だけを扱う。
- データクラスと定数（`TheaterEntry` / `VodEntry` / `SERVICES`）は `*_calendar.py` に置く。`discover_*.py` に置くと、AI SDKに依存しないモジュールまで `anthropic` / `openai` を要求してしまうため。
- プロンプトはコードに直書きせず、`news_bot/prompts/*.md` で管理する。

## 環境変数

### 共通（WordPress）

| 変数名 | 用途 | 必須 |
|---|---|---|
| `WP_API_URL` | WordPress REST API ベース URL | ○ |
| `WP_USER` | WordPress ユーザー名 | ○ |
| `WP_APP_PASSWORD` | WordPress Application Password | ○ |

### vod_bot

| 変数名 | 用途 | 必須 |
|---|---|---|
| `WP_BASIC_USER` | サーバー Basic 認証ユーザー名 | △ |
| `WP_BASIC_PASSWORD` | サーバー Basic 認証パスワード | △ |
| `SLACK_WEBHOOK_URL` | Slack 通知 Webhook URL | △ |
| `THEATER_SHOWING_WEEKS` | 劇場公開チェックで上映終了とみなす経過週数（既定 8） | △ |

### news_bot

| 変数名 | 用途 | 必須 |
|---|---|---|
| `GOOGLE_SHEETS_SPREADSHEET_ID` / `GOOGLE_SHEETS_CREDENTIALS_JSON` | Google Sheets 接続 | ○ |
| `ANTHROPIC_API_KEY` | AI判定・X投稿の構造化抽出 | ○ |
| `OPENAI_API_KEY` | `*_discover` のWeb検索併用（フォールバック時のみ） | △ |
| `X_BEARER_TOKEN` | 公式Xアカウントの投稿取得 | ○ |
| `NEWS_BOT_SLACK_BOT_TOKEN` / `NEWS_BOT_SLACK_APPROVAL_CHANNEL_ID` | Slack通知 | ○ |
| `NEWS_BOT_SLACK_THEATER_CHANNEL_ID` / `NEWS_BOT_SLACK_VOD_CHANNEL_ID` | 専用チャンネル（未設定なら承認チャンネル） | △ |
| `VOD_NEWS_CPT_SLUG` | VOD投稿先CPT（既定 `vod_release`） | △ |
| `THEATER_NEWS_CPT_SLUG` | 劇場投稿先CPT（既定 `theater_release`） | △ |
| `VOD_NEWS_WP_STATUS` / `THEATER_NEWS_WP_STATUS` | 投稿ステータス（既定 `draft`） | △ |

Slack Botは対象のチャンネルに招待しておく（`/invite @bot名`）。招待し忘れると、`chat.postMessage` が `not_in_channel` で失敗する。

## docs/ を変えたとき

`docs/` にドキュメントを追加・削除・大幅に書き直したら、Obsidian Vault側の `../obsidian/vod_scraping_api/_関連マップ.md`（リポジトリ横断なら `../obsidian/_横断マップ.md`）も更新する。新しいファイルの関連付けを足し、削除したファイルの記載を除く。Vaultはこのリポジトリの外（`katsumscore/obsidian/`）にあり、クラウドセッションには無い。その場合は、更新が必要なことを報告に書く。
