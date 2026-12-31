"""meg Blender Tools — Blender 4.x アドオン。"""

from __future__ import annotations

bl_info = {
    "name": "meg Blender Tools",
    "author": "meg",
    "version": (1, 11, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > meg",
    "description": "頂点位置転写、Weight 一括転送、テクスチャパス整理、Armature モディファイア設定、FBX for VRChat",
    "category": "3D View",
}

# bpy を後から import する。再読込時は先に旧クラスを外してからサブモジュールを reload する。
if "bpy" in locals():
    import importlib

    _old_unregister = globals().get("unregister")
    if callable(_old_unregister):
        try:
            _old_unregister()
        except Exception:
            pass

    from . import registration
    from .Armature import armature_modifier
    from .FBX import fbx_for_vrchat
    from .Texture import udim_path_resolve
    from .VPT import vertex_position_transfer
    from .Weight import weight_transfer

    importlib.reload(registration)
    importlib.reload(vertex_position_transfer)
    importlib.reload(weight_transfer)
    importlib.reload(udim_path_resolve)
    importlib.reload(armature_modifier)
    importlib.reload(fbx_for_vrchat)
else:
    from . import registration
    from .Armature import armature_modifier
    from .FBX import fbx_for_vrchat
    from .Texture import udim_path_resolve
    from .VPT import vertex_position_transfer
    from .Weight import weight_transfer

import bpy
from bpy.props import BoolProperty, PointerProperty
from bpy.types import AddonPreferences, Panel, PropertyGroup


_READY = False


def get_preferences(context=None):
    """このアドオンの Preferences を返す。未登録なら None。"""
    ctx = context or bpy.context
    addon = ctx.preferences.addons.get(__package__)
    if addon is None:
        return None
    return addon.preferences


def get_visibility(context=None):
    """タブ表示設定。インストール済みなら Preferences、未インストールなら WindowManager。"""
    prefs = get_preferences(context)
    if prefs is not None:
        return prefs
    ctx = context or bpy.context
    return getattr(ctx.window_manager, "meg_tab_visibility", None)


def _tag_redraw_view3d() -> None:
    wm = getattr(bpy.context, "window_manager", None)
    if wm is None:
        return
    for window in wm.windows:
        screen = window.screen
        if screen is None:
            continue
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def refresh_tool_tabs(self=None, context=None) -> None:
    """管理タブのチェックに合わせて、各ツールのサイドバータブを出し入れする。"""
    if not _READY:
        return

    store = get_visibility(context)
    if store is None:
        return

    if store.show_tab_vpt:
        vertex_position_transfer.register_ui()
    else:
        vertex_position_transfer.unregister_ui()

    if getattr(store, "show_tab_weight", True):
        weight_transfer.register_ui()
    else:
        weight_transfer.unregister_ui()

    if getattr(store, "show_tab_texture", getattr(store, "show_tab_udim", True)):
        udim_path_resolve.register_ui()
    else:
        udim_path_resolve.unregister_ui()

    if getattr(store, "show_tab_armature", True):
        armature_modifier.register_ui()
    else:
        armature_modifier.unregister_ui()

    if getattr(store, "show_tab_fbx", True):
        fbx_for_vrchat.register_ui()
    else:
        fbx_for_vrchat.unregister_ui()

    _tag_redraw_view3d()


class MEG_PG_tab_visibility(PropertyGroup):
    show_tab_vpt: BoolProperty(
        name="Vertex Position Transfer（VPT）",
        description="3D ビューのサイドバーに VPT タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )
    show_tab_weight: BoolProperty(
        name="Weight Transfer（Weight）",
        description="3D ビューのサイドバーに Weight タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )
    show_tab_texture: BoolProperty(
        name="Texture（Texture）",
        description="3D ビューのサイドバーに Texture タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )
    show_tab_armature: BoolProperty(
        name="Armature Modifier（Armature）",
        description="3D ビューのサイドバーに Armature タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )
    show_tab_fbx: BoolProperty(
        name="FBX for VRChat（FBX）",
        description="3D ビューのサイドバーに FBX タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )


class MEG_AP_preferences(AddonPreferences):
    bl_idname = __package__

    show_tab_vpt: BoolProperty(
        name="Vertex Position Transfer（VPT）",
        description="3D ビューのサイドバーに VPT タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )
    show_tab_weight: BoolProperty(
        name="Weight Transfer（Weight）",
        description="3D ビューのサイドバーに Weight タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )
    show_tab_texture: BoolProperty(
        name="Texture（Texture）",
        description="3D ビューのサイドバーに Texture タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )
    show_tab_armature: BoolProperty(
        name="Armature Modifier（Armature）",
        description="3D ビューのサイドバーに Armature タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )
    show_tab_fbx: BoolProperty(
        name="FBX for VRChat（FBX）",
        description="3D ビューのサイドバーに FBX タブを表示する",
        default=True,
        update=refresh_tool_tabs,
    )

    def draw(self, context):
        layout = self.layout
        layout.label(text="サイドバータブの表示")
        layout.prop(self, "show_tab_vpt")
        layout.prop(self, "show_tab_weight")
        layout.prop(self, "show_tab_texture")
        layout.prop(self, "show_tab_armature")
        layout.prop(self, "show_tab_fbx")
        layout.separator()
        layout.label(text="同じ設定は 3D ビューの meg タブからも変更できます。")
        layout.label(text="Arrangement .savt 保存は Style3D Bone Converter アドオンを使用してください。")
        layout.label(text="開発中は Uninstall せず、チェックを外して無効化してください。")


class VIEW3D_PT_meg_manager(Panel):
    bl_label = "meg Blender Tools"
    bl_idname = "VIEW3D_PT_meg_manager"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "meg"

    def draw(self, context):
        layout = self.layout
        store = get_visibility(context)
        if store is None:
            layout.label(text="タブ表示設定を取得できません。")
            return

        layout.label(text="ツールタブの表示")
        layout.prop(store, "show_tab_vpt")
        layout.prop(store, "show_tab_weight")
        layout.prop(store, "show_tab_texture")
        layout.prop(store, "show_tab_armature")
        layout.prop(store, "show_tab_fbx")
        layout.separator()
        col = layout.column(align=True)
        col.label(text="オフにしたタブはサイドバーから消えます。")
        col.label(text="この meg タブは常に表示されます。")


classes = (
    MEG_PG_tab_visibility,
    MEG_AP_preferences,
    VIEW3D_PT_meg_manager,
)


def register():
    global _READY
    _READY = False

    registration.register_classes(classes)
    bpy.types.WindowManager.meg_tab_visibility = PointerProperty(type=MEG_PG_tab_visibility)

    vertex_position_transfer.register()
    weight_transfer.register()
    udim_path_resolve.register()
    armature_modifier.register()
    fbx_for_vrchat.register()

    try:
        existing = getattr(bpy.types, "VIEW3D_PT_meg_udim_path_resolve", None)
        if existing is not None:
            bpy.utils.unregister_class(existing)
    except Exception:
        pass

    # 旧 Humanoid→Style3D UI が残っている場合は外す（モジュール削除後の再読込対策）
    try:
        existing = getattr(bpy.types, "VIEW3D_PT_meg_humanoid_to_style3d", None)
        if existing is not None:
            bpy.utils.unregister_class(existing)
    except Exception:
        pass
    try:
        existing = getattr(bpy.types, "ARMATURE_OT_meg_humanoid_to_style3d", None)
        if existing is not None:
            bpy.utils.unregister_class(existing)
    except Exception:
        pass

    _READY = True
    refresh_tool_tabs()


def unregister():
    global _READY
    _READY = False

    try:
        vertex_position_transfer.unregister_ui()
    except Exception:
        pass
    try:
        weight_transfer.unregister_ui()
    except Exception:
        pass
    try:
        udim_path_resolve.unregister_ui()
    except Exception:
        pass
    try:
        armature_modifier.unregister_ui()
    except Exception:
        pass
    try:
        fbx_for_vrchat.unregister_ui()
    except Exception:
        pass
    try:
        vertex_position_transfer.unregister()
    except Exception:
        pass
    try:
        weight_transfer.unregister()
    except Exception:
        pass
    try:
        udim_path_resolve.unregister()
    except Exception:
        pass
    try:
        armature_modifier.unregister()
    except Exception:
        pass
    try:
        fbx_for_vrchat.unregister()
    except Exception:
        pass

    registration.delete_pointer(bpy.types.WindowManager, "meg_tab_visibility")
    registration.unregister_classes(classes)
