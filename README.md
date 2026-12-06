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
todo_app/line.py    LINE Messaging API への送信
todo_app/reminders.py  前日通知（明日が期日のものを集めて送る）
templates/          画面（Jinja2）
gas/Code.gs         スプレッドシート側の Apps Script
tests/              pytest
```

## LINE 通知（期日の前日）

毎朝 9:00（日本時間）に、**明日が期日のやること**を LINE に1通でまとめて送ります。
Hobby プランでは実行時刻が最大15分ずれます。明日が期日のものがない日は送りません。

```
【明日の予定】2026年12月8日（火）

・レポート提出
・資料の準備

全2件
```

LINE Notify は2025年3月で終了したため、LINE 公式アカウントの **Messaging API** を使います。
無料プランの送信上限は月200通で、この通知は多くても1日1通です。

### 設定手順

1. [LINE Official Account Manager](https://manager.line.biz/) で LINE 公式アカウントを作成し、
   設定の「Messaging API」から Messaging API を有効にする
2. [LINE Developers](https://developers.line.biz/console/) で、作成されたチャネルを開く
   - 「チャネル基本設定」の **あなたのユーザーID**（`U` で始まる文字列）を控える
   - 「Messaging API設定」で **チャネルアクセストークン（長期）** を発行して控える
3. 「Messaging API設定」の QR コードから、公式アカウントを自分の LINE で**友だち追加**する
   （友だちになっていないと届きません）
4. Vercel に環境変数を登録して、再デプロイする

   ```bash
   vercel env add LINE_CHANNEL_ACCESS_TOKEN production
   vercel env add LINE_USER_ID production
   vercel deploy --prod
   ```

5. すぐに試すには、スケジュールを手動で実行する

   ```bash
   vercel schedules invoke line-reminder
   ```

通知の処理は `/api/cron/line-reminder` です。Vercel Schedules が送る `CRON_SECRET`
（Vercel の環境変数）で守られていて、ほかの人は実行できません。
同じ日の通知は、何度実行しても1通しか届きません。

## デプロイ（Vercel）

`vercel.json` で Flask を指定しています。Vercel のプロジェクト設定で環境変数
`APPS_SCRIPT_URL` と `APPS_SCRIPT_SECRET` を設定してからデプロイしてください。

GitHub リポジトリと連携済みのため、デプロイは自動で行われます。

- `main` ブランチへの push → 本番（Production）に自動デプロイ
- それ以外のブランチへの push やプルリクエスト → プレビュー環境に自動デプロイ
