"""Armature Modifier — meg Blender Tools 用モジュール。

選択オブジェクトの Armature モディファイアの Object を、指定 Armature に設定する。
"""

from __future__ import annotations

from dataclasses import dataclass


ARMATURE_MODIFIER_TYPES = frozenset(
    {
        "MESH",
        "CURVE",
        "SURFACE",
        "FONT",
        "LATTICE",
        "VOLUME",
        "GREASEPENCIL",
        "GREASEPENCIL_LEGACY",
    }
)


@dataclass(frozen=True)
class TargetInfo:
    name: str
    object_type: str
    armature_modifier_count: int


def can_have_armature_modifier(object_type: str) -> bool:
    return object_type in ARMATURE_MODIFIER_TYPES


def count_armature_modifiers(modifier_types) -> int:
    return sum(1 for mod_type in modifier_types if mod_type == "ARMATURE")


def validate_setup(
    *,
    has_armature: bool,
    armature_type: str | None,
    object_mode: bool,
    selected_count: int,
    targets: list[TargetInfo],
    add_if_missing: bool,
) -> list[str]:
    """実行前検査。不合格メッセージをすべて返す。空なら合格。"""
    errors: list[str] = []
    if not has_armature:
        errors.append("Armature を指定してください。")
    elif armature_type != "ARMATURE":
        errors.append("指定できるのは Armature だけです。")
    if not object_mode:
        errors.append("オブジェクトモードで実行してください。")
    if selected_count <= 0:
        errors.append("オブジェクトを 1 つ以上選択してください。")

    for target in targets:
        if not can_have_armature_modifier(target.object_type):
            errors.append(f"「{target.name}」は Armature モディファイアを持てません。")
            continue
        if target.armature_modifier_count >= 2:
            errors.append(f"「{target.name}」に Armature モディファイアが複数あります。")
        elif target.armature_modifier_count == 0 and not add_if_missing:
            errors.append(f"「{target.name}」に Armature モディファイアがありません。")
    return errors


def self_test_validate() -> None:
    mesh_ok = TargetInfo("Shirt", "MESH", 1)
    mesh_none = TargetInfo("Hat", "MESH", 0)
    mesh_many = TargetInfo("Body", "MESH", 2)
    empty = TargetInfo("Empty", "EMPTY", 0)

    assert validate_setup(
        has_armature=True,
        armature_type="ARMATURE",
        object_mode=True,
        selected_count=1,
        targets=[mesh_ok],
        add_if_missing=False,
    ) == []

    errors = validate_setup(
        has_armature=False,
        armature_type=None,
        object_mode=True,
        selected_count=1,
        targets=[mesh_ok],
        add_if_missing=False,
    )
    assert errors == ["Armature を指定してください。"], errors

    errors = validate_setup(
        has_armature=True,
        armature_type="MESH",
        object_mode=True,
        selected_count=1,
        targets=[mesh_ok],
        add_if_missing=False,
    )
    assert errors == ["指定できるのは Armature だけです。"], errors

    errors = validate_setup(
        has_armature=True,
        armature_type="ARMATURE",
        object_mode=False,
        selected_count=0,
        targets=[],
        add_if_missing=False,
    )
    assert "オブジェクトモードで実行してください。" in errors
    assert "オブジェクトを 1 つ以上選択してください。" in errors

    errors = validate_setup(
        has_armature=True,
        armature_type="ARMATURE",
        object_mode=True,
        selected_count=2,
        targets=[mesh_none, mesh_many],
        add_if_missing=False,
    )
    assert "「Hat」に Armature モディファイアがありません。" in errors
    assert "「Body」に Armature モディファイアが複数あります。" in errors

    errors = validate_setup(
        has_armature=True,
        armature_type="ARMATURE",
        object_mode=True,
        selected_count=1,
        targets=[mesh_none],
        add_if_missing=True,
    )
    assert errors == []

    errors = validate_setup(
        has_armature=True,
        armature_type="ARMATURE",
        object_mode=True,
        selected_count=1,
        targets=[empty],
        add_if_missing=True,
    )
    assert errors == ["「Empty」は Armature モディファイアを持てません。"], errors

    print("self-test passed")


try:
    import bpy
    from bpy.props import BoolProperty, PointerProperty
    from bpy.types import Operator, Panel, PropertyGroup

    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


if IN_BLENDER:
    from .. import registration

    def _armature_poll(_self, obj) -> bool:
        return obj is not None and obj.type == "ARMATURE"

    def _target_info(obj) -> TargetInfo:
        modifiers = getattr(obj, "modifiers", None)
        types = [mod.type for mod in modifiers] if modifiers is not None else []
        return TargetInfo(
            name=obj.name,
            object_type=obj.type,
            armature_modifier_count=count_armature_modifiers(types),
        )

    def _set_armature_modifier(obj, armature, add_if_missing: bool) -> str:
        modifiers = [mod for mod in obj.modifiers if mod.type == "ARMATURE"]
        if not modifiers:
            if not add_if_missing:
                raise RuntimeError(f"「{obj.name}」に Armature モディファイアがありません。")
            added = obj.modifiers.new(name="Armature", type="ARMATURE")
            added.object = armature
            return "added"
        modifiers[0].object = armature
        return "updated"

    class MEG_ARM_props(PropertyGroup):
        armature: PointerProperty(
            name="Armature",
            description="付け替え先の Armature",
            type=bpy.types.Object,
            poll=_armature_poll,
        )
        add_if_missing: BoolProperty(
            name="モディファイアが無ければ追加",
            description="Armature モディファイアが 0 個のオブジェクトに、1 つ追加してから設定する",
            default=False,
        )

    class OBJECT_OT_meg_armature_modifier_set(Operator):
        """選択オブジェクトの Armature モディファイアの Object を設定する（モディファイアの適用ではない）"""

        bl_idname = "object.meg_armature_modifier_set"
        bl_label = "設定"
        bl_options = {"REGISTER", "UNDO"}

        add_if_missing: BoolProperty(
            name="モディファイアが無ければ追加",
            description="Armature モディファイアが 0 個のオブジェクトに、1 つ追加してから設定する",
            default=False,
        )

        @classmethod
        def poll(cls, context):
            return context is not None

        def execute(self, context):
            props = getattr(context.scene, "meg_arm", None)
            armature = getattr(props, "armature", None) if props is not None else None
            selected = list(context.selected_objects)
            targets = [_target_info(obj) for obj in selected]
            errors = validate_setup(
                has_armature=armature is not None,
                armature_type=getattr(armature, "type", None),
                object_mode=context.mode == "OBJECT",
                selected_count=len(selected),
                targets=targets,
                add_if_missing=self.add_if_missing,
            )
            if errors:
                for message in errors[:4]:
                    self.report({"ERROR"}, message)
                if len(errors) > 4:
                    self.report({"ERROR"}, f"ほか {len(errors) - 4} 件の問題があります。")
                return {"CANCELLED"}

            updated = 0
            added = 0
            for obj in selected:
                action = _set_armature_modifier(obj, armature, self.add_if_missing)
                if action == "added":
                    added += 1
                else:
                    updated += 1

            if added:
                self.report(
                    {"INFO"},
                    f"Armature を {updated + added} 件設定しました（追加 {added} / 更新 {updated}）。",
                )
            else:
                self.report({"INFO"}, f"Armature を {updated} 件設定しました。")
            return {"FINISHED"}

    class VIEW3D_PT_meg_armature_modifier(Panel):
        bl_label = "Armature Modifier"
        bl_idname = "VIEW3D_PT_meg_armature_modifier"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Armature"

        def draw(self, context):
            layout = self.layout
            col = layout.column(align=True)
            col.label(text="選択オブジェクトの Armature モディファイアの")
            col.label(text="Object を、指定した Armature に設定します。")
            col.label(text="モディファイアの適用（確定）はしません。")

            props = getattr(context.scene, "meg_arm", None)
            if props is None:
                layout.label(text="プロパティを初期化できません。")
                return
            layout.prop(props, "armature")
            layout.prop(props, "add_if_missing")

            selected = list(context.selected_objects)
            box = layout.box()
            if context.mode != "OBJECT":
                box.label(text="オブジェクトモードで実行してください。")
            elif not selected:
                box.label(text="オブジェクトを 1 つ以上選択してください。")
            else:
                box.label(text=f"選択: {len(selected)} 件")
                for obj in selected[:8]:
                    count = _target_info(obj).armature_modifier_count
                    box.label(text=f"  · {obj.name}（Armature × {count}）")
                if len(selected) > 8:
                    box.label(text=f"  …ほか {len(selected) - 8} 件")

            op = layout.operator(OBJECT_OT_meg_armature_modifier_set.bl_idname)
            op.add_if_missing = props.add_if_missing

    CORE_CLASSES = (
        MEG_ARM_props,
        OBJECT_OT_meg_armature_modifier_set,
    )
    UI_CLASSES = (VIEW3D_PT_meg_armature_modifier,)

    def register():
        registration.register_classes(CORE_CLASSES)
        bpy.types.Scene.meg_arm = PointerProperty(type=MEG_ARM_props)

    def unregister():
        registration.delete_pointer(bpy.types.Scene, "meg_arm")
        registration.unregister_classes(CORE_CLASSES)

    def register_ui():
        registration.register_classes(UI_CLASSES)

    def unregister_ui():
        registration.unregister_classes(UI_CLASSES)


def _run_as_script():
    if not IN_BLENDER:
        self_test_validate()
        return
    try:
        unregister_ui()
        unregister()
    except Exception:
        pass
    register()
    register_ui()


if __name__ == "__main__":
    _run_as_script()
