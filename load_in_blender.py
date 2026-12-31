"""Blender から meg Blender Tools を一時登録する開発用ローダー。"""

from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
ADDONS_DIR = os.path.join(ROOT, "addons")
if ADDONS_DIR not in sys.path:
    sys.path.insert(0, ADDONS_DIR)

import meg_blender_tools

try:
    meg_blender_tools.unregister()
except Exception:
    pass

meg_blender_tools.register()
print("meg Blender Tools を登録しました。3D ビューのサイドバーで meg タブを確認してください。")
