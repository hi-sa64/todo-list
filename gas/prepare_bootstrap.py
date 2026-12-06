"""Apps Script に貼り付ける Code.gs と、秘密キーを登録する関数をまとめて生成する。

使い方（プロジェクトのルートで）:  uv run python gas/prepare_bootstrap.py
生成物: gas/.secret（.env.local の APPS_SCRIPT_SECRET に設定）と gas/.bootstrap.gs
"""

from __future__ import annotations

import json
import secrets
from pathlib import Path

GAS_DIR = Path(__file__).resolve().parent


def main() -> None:
    secret = secrets.token_urlsafe(24)
    (GAS_DIR / ".secret").write_text(secret, encoding="utf-8")
    code = (GAS_DIR / "Code.gs").read_text(encoding="utf-8")
    extra = (
        "\nfunction setupSecret() {\n"
        f'  PropertiesService.getScriptProperties().setProperty("SECRET", {json.dumps(secret)});\n'
        "}\n"
    )
    (GAS_DIR / ".bootstrap.gs").write_text(code + extra, encoding="utf-8")
    print("gas/.secret と gas/.bootstrap.gs を作成しました。")


if __name__ == "__main__":
    main()
