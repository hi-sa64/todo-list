# やること（Todo リスト）

タイトル・内容・期日を登録して一覧で確認できる Todo リストです。
Python（Flask）で動き、データは Google スプレッドシートに Google Apps Script 経由で保存します。

## 必要なもの

- Python 3.12〜3.14（`.python-version` は 3.13）
- [uv](https://docs.astral.sh/uv/)

## セットアップ

```bash
uv sync                   # .venv を作成し、依存パッケージをインストール
cp .env.example .env.local
```

`.env.local` に Apps Script の URL と秘密キーを設定します。

```
APPS_SCRIPT_URL=https://script.google.com/macros/s/.../exec
APPS_SCRIPT_SECRET=...
```

### Apps Script の準備（初回のみ）

```bash
uv run python gas/prepare_bootstrap.py
```

`gas/.bootstrap.gs` をスプレッドシートの Apps Script に貼り付けて `setupSecret` を一度実行し、
ウェブアプリとしてデプロイします。`gas/.secret` の値を `APPS_SCRIPT_SECRET` に設定してください。

## 開発

```bash
uv run flask --app app run --debug   # http://127.0.0.1:5000
uv run pytest                        # テスト
uv run ruff check . && uv run ruff format .   # Lint / 整形
uv run pyright                       # 型チェック
```

VS Code では推奨拡張機能（Python / Pylance / Ruff）を入れると、`.venv` のインタープリター、
保存時の整形、テストエクスプローラー、F5 でのデバッグ実行（`.vscode/launch.json`）が使えます。

## 構成

```
app.py              Flask アプリ（ルーティング・入力チェック）
todo_app/dates.py   日付の整形と期日の判定（日本時間）
todo_app/todos.py   Apps Script とのやりとり
templates/          画面（Jinja2）
gas/Code.gs         スプレッドシート側の Apps Script
tests/              pytest
```

## デプロイ（Vercel）

`vercel.json` で Flask を指定しています。Vercel のプロジェクト設定で環境変数
`APPS_SCRIPT_URL` と `APPS_SCRIPT_SECRET` を設定してからデプロイしてください。

GitHub リポジトリと連携済みのため、デプロイは自動で行われます。

- `main` ブランチへの push → 本番（Production）に自動デプロイ
- それ以外のブランチへの push やプルリクエスト → プレビュー環境に自動デプロイ
