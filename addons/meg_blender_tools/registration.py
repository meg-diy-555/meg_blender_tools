"""Blender クラスの登録 / 解除。再読込や無効化→有効化で二重登録しない。"""

from __future__ import annotations

import bpy


def register_class(cls) -> None:
    """同名クラスが残っていれば先に外してから登録する。"""
    existing = getattr(bpy.types, cls.__name__, None)
    if existing is not None:
        try:
            bpy.utils.unregister_class(existing)
        except (RuntimeError, ValueError):
            pass
    bpy.utils.register_class(cls)


def unregister_class(cls) -> None:
    """現在のクラスオブジェクトではなく、登録済みの同名クラスを外す。"""
    existing = getattr(bpy.types, cls.__name__, None)
    target = existing if existing is not None else cls
    try:
        bpy.utils.unregister_class(target)
    except (RuntimeError, ValueError):
        pass


def register_classes(classes) -> None:
    for cls in classes:
        register_class(cls)


def unregister_classes(classes) -> None:
    for cls in reversed(tuple(classes)):
        unregister_class(cls)


def delete_pointer(owner, name: str) -> None:
    if hasattr(owner, name):
        try:
            delattr(owner, name)
        except Exception:
            pass
