"""環境変数の読み込み。"""

from __future__ import annotations

import os


def env(name: str) -> str:
    """前後の空白と BOM（U+FEFF）を取り除いた値を返す。未設定なら空文字。

    管理画面への貼り付けで BOM が混入することがある。Python の strip() は BOM を消さない。
    """
    return os.environ.get(name, "").strip().strip("\ufeff").strip()
