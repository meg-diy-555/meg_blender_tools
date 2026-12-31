"""FBX for VRChat — meg Blender Tools 用モジュール。

VRChat / Unity 向け FBX の取り込みと書き出し。書き出しオプションは固定。
"""

from __future__ import annotations

import os


# Blender 4.5 export_scene.fbx。スクショの VRChat / Unity 向け固定値。
# use_selection / use_visible だけ UI から渡す。
VRCHAT_EXPORT_KWARGS = {
    "check_existing": False,
    "use_active_collection": False,
    "global_scale": 1.0,
    "apply_unit_scale": False,
    "apply_scale_options": "FBX_SCALE_ALL",
    "use_space_transform": True,
    "bake_space_transform": False,
    "object_types": {"EMPTY", "ARMATURE", "MESH", "OTHER"},
    "use_mesh_modifiers": True,
    "use_mesh_modifiers_render": True,
    "mesh_smooth_type": "OFF",
    "colors_type": "SRGB",
    "prioritize_active_color": False,
    "use_subsurf": False,
    "use_mesh_edges": False,
    "use_tspace": False,
    "use_triangles": False,
    "use_custom_props": False,
    "add_leaf_bones": False,
    "primary_bone_axis": "Y",
    "secondary_bone_axis": "X",
    "use_armature_deform_only": False,
    "armature_nodetype": "NULL",
    "bake_anim": False,
    "path_mode": "AUTO",
    "embed_textures": False,
    "batch_mode": "OFF",
    "use_metadata": True,
    "axis_forward": "-Z",
    "axis_up": "Y",
}

# 書き出しと同じ向き。ファイル内の軸情報を優先する。
VRCHAT_IMPORT_KWARGS = {
    "use_manual_orientation": False,
    "global_scale": 1.0,
    "bake_space_transform": False,
    "use_custom_normals": True,
    "colors_type": "SRGB",
    "use_image_search": True,
    "use_anim": True,
    "ignore_leaf_bones": False,
    "force_connect_children": False,
    "automatic_bone_orientation": False,
    "primary_bone_axis": "Y",
    "secondary_bone_axis": "X",
    "use_prepost_rot": True,
    "axis_forward": "-Z",
    "axis_up": "Y",
}


def ensure_fbx_extension(path: str) -> str:
    stripped = (path or "").strip()
    if not stripped:
        return stripped
    if stripped.endswith(("/", "\\")):
        return stripped
    root, ext = os.path.splitext(stripped)
    if not root:
        return stripped
    if ext.lower() == ".fbx":
        return stripped
    if ext == "":
        return stripped + ".fbx"
    return stripped


def split_parent(path: str) -> str:
    return os.path.dirname(path)


def needs_shape_key_bake(object_type: str, shape_key_count: int, bake_enabled: bool) -> bool:
    """シェイプキーを現在値でメッシュへ焼き、キー無しで出す対象か。"""
    return bool(bake_enabled) and object_type == "MESH" and shape_key_count > 0


def filter_export_objects(
    objects,
    *,
    use_selection: bool,
    use_visible: bool,
    selected,
    is_visible,
):
    """FBX の Limit to と同じ対象（選択 / 表示 / All）。"""
    source = selected if use_selection else objects
    if not use_visible:
        return list(source)
    return [obj for obj in source if is_visible(obj)]


def describe_export_scope(use_selection: bool, use_visible: bool) -> str:
    if use_selection and use_visible:
        return "Selected かつ Visible"
    if use_selection:
        return "Selected Objects"
    if use_visible:
        return "Visible Objects"
    return "All"


def build_export_kwargs(use_selection: bool, use_visible: bool) -> dict:
    kwargs = dict(VRCHAT_EXPORT_KWARGS)
    kwargs["use_selection"] = bool(use_selection)
    kwargs["use_visible"] = bool(use_visible)
    return kwargs


def validate_filepath(
    path: str,
    *,
    for_import: bool,
    file_exists: bool,
    is_dir: bool,
    parent_exists: bool,
) -> list[str]:
    errors: list[str] = []
    stripped = (path or "").strip()
    if not stripped:
        errors.append("FBX ファイル名を指定してください。")
        return errors
    if is_dir:
        errors.append("ファイル名を指定してください（フォルダは指定できません）。")
        return errors
    if for_import:
        if not file_exists:
            errors.append("指定した FBX ファイルが見つかりません。")
        return errors
    parent = split_parent(stripped)
    if parent and not parent_exists:
        errors.append("保存先フォルダがありません。")
    return errors


def validate_export_selection(*, use_selection: bool, selected_count: int) -> list[str]:
    if use_selection and selected_count <= 0:
        return ["Selected Objects に制限していますが、選択がありません。"]
    return []


def validate_bake_blendshapes(*, bake_enabled: bool, object_mode: bool) -> list[str]:
    if bake_enabled and not object_mode:
        return ["BlendShape を焼くときはオブジェクトモードで実行してください。"]
    return []


def validate_apply_transforms(*, object_mode: bool, selected_count: int) -> list[str]:
    errors: list[str] = []
    if not object_mode:
        errors.append("オブジェクトモードで実行してください。")
    if selected_count <= 0:
        errors.append("オブジェクトを 1 つ以上選択してください。")
    return errors


def should_confirm_overwrite(*, file_exists: bool, is_dir: bool) -> bool:
    return bool(file_exists) and not is_dir


def self_test() -> None:
    assert ensure_fbx_extension("") == ""
    assert ensure_fbx_extension("  ") == ""
    assert ensure_fbx_extension("avatar") == "avatar.fbx"
    assert ensure_fbx_extension("avatar.fbx") == "avatar.fbx"
    assert ensure_fbx_extension("avatar.FBX") == "avatar.FBX"
    assert ensure_fbx_extension("C:\\out\\avatar") == "C:\\out\\avatar.fbx"
    assert ensure_fbx_extension("C:\\out\\") == "C:\\out\\"

    assert describe_export_scope(False, False) == "All"
    assert describe_export_scope(True, False) == "Selected Objects"
    assert describe_export_scope(False, True) == "Visible Objects"
    assert describe_export_scope(True, True) == "Selected かつ Visible"

    kwargs = build_export_kwargs(True, False)
    assert kwargs["use_selection"] is True
    assert kwargs["use_visible"] is False
    assert kwargs["apply_scale_options"] == "FBX_SCALE_ALL"
    assert kwargs["axis_forward"] == "-Z"
    assert kwargs["axis_up"] == "Y"
    assert kwargs["mesh_smooth_type"] == "OFF"
    assert kwargs["add_leaf_bones"] is False
    assert kwargs["bake_anim"] is False
    assert kwargs["apply_unit_scale"] is False
    assert kwargs["bake_space_transform"] is False
    assert kwargs["object_types"] == {"EMPTY", "ARMATURE", "MESH", "OTHER"}
    assert "CAMERA" not in kwargs["object_types"]
    assert "LIGHT" not in kwargs["object_types"]

    assert validate_filepath("", for_import=True, file_exists=False, is_dir=False, parent_exists=True) == [
        "FBX ファイル名を指定してください。"
    ]
    assert validate_filepath(
        "C:\\a.fbx", for_import=True, file_exists=False, is_dir=False, parent_exists=True
    ) == ["指定した FBX ファイルが見つかりません。"]
    assert (
        validate_filepath(
            "C:\\a.fbx", for_import=True, file_exists=True, is_dir=False, parent_exists=True
        )
        == []
    )
    assert validate_filepath(
        "C:\\out", for_import=False, file_exists=False, is_dir=True, parent_exists=True
    ) == ["ファイル名を指定してください（フォルダは指定できません）。"]
    assert validate_filepath(
        "C:\\missing\\a.fbx",
        for_import=False,
        file_exists=False,
        is_dir=False,
        parent_exists=False,
    ) == ["保存先フォルダがありません。"]
    assert (
        validate_filepath(
            "C:\\out\\a.fbx",
            for_import=False,
            file_exists=True,
            is_dir=False,
            parent_exists=True,
        )
        == []
    )

    assert validate_export_selection(use_selection=True, selected_count=0) == [
        "Selected Objects に制限していますが、選択がありません。"
    ]
    assert validate_export_selection(use_selection=True, selected_count=1) == []
    assert validate_export_selection(use_selection=False, selected_count=0) == []

    errors = validate_apply_transforms(object_mode=False, selected_count=0)
    assert "オブジェクトモードで実行してください。" in errors
    assert "オブジェクトを 1 つ以上選択してください。" in errors
    assert validate_apply_transforms(object_mode=True, selected_count=2) == []

    assert should_confirm_overwrite(file_exists=True, is_dir=False) is True
    assert should_confirm_overwrite(file_exists=False, is_dir=False) is False
    assert should_confirm_overwrite(file_exists=True, is_dir=True) is False

    assert needs_shape_key_bake("MESH", 2, True) is True
    assert needs_shape_key_bake("MESH", 0, True) is False
    assert needs_shape_key_bake("MESH", 2, False) is False
    assert needs_shape_key_bake("ARMATURE", 2, True) is False

    vis = {"Body", "Hair"}
    selected = ["Body"]
    all_objs = ["Body", "Hair", "Hidden"]
    is_vis = lambda n: n in vis
    assert filter_export_objects(
        all_objs, use_selection=False, use_visible=False, selected=selected, is_visible=is_vis
    ) == all_objs
    assert filter_export_objects(
        all_objs, use_selection=True, use_visible=False, selected=selected, is_visible=is_vis
    ) == ["Body"]
    assert filter_export_objects(
        all_objs, use_selection=False, use_visible=True, selected=selected, is_visible=is_vis
    ) == ["Body", "Hair"]

    assert validate_bake_blendshapes(bake_enabled=True, object_mode=False) == [
        "BlendShape を焼くときはオブジェクトモードで実行してください。"
    ]
    assert validate_bake_blendshapes(bake_enabled=True, object_mode=True) == []
    assert validate_bake_blendshapes(bake_enabled=False, object_mode=False) == []

    print("self-test passed")


try:
    import bpy
    from bpy.props import BoolProperty, PointerProperty, StringProperty
    from bpy.types import Operator, Panel, PropertyGroup

    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


if IN_BLENDER:
    from .. import registration

    def _abs_path(path: str) -> str:
        raw = (path or "").strip()
        if not raw:
            return ""
        try:
            return os.path.abspath(bpy.path.abspath(raw))
        except Exception:
            return os.path.abspath(raw)

    def _path_state(path: str) -> tuple[str, bool, bool, bool]:
        abs_path = _abs_path(path)
        if not abs_path:
            return "", False, False, False
        is_dir = os.path.isdir(abs_path)
        file_exists = os.path.isfile(abs_path)
        parent = split_parent(abs_path)
        parent_exists = os.path.isdir(parent) if parent else True
        return abs_path, file_exists, is_dir, parent_exists

    def _report_errors(operator: Operator, errors: list[str]) -> None:
        for message in errors[:4]:
            operator.report({"ERROR"}, message)
        if len(errors) > 4:
            operator.report({"ERROR"}, f"ほか {len(errors) - 4} 件の問題があります。")

    def _shape_key_count(obj) -> int:
        mesh = getattr(obj, "data", None)
        keys = getattr(mesh, "shape_keys", None) if mesh is not None else None
        if keys is None:
            return 0
        return len(keys.key_blocks)

    def _bake_shape_key_mix_to_mesh(obj) -> None:
        """現在のシェイプキー混合を頂点に焼き、キーを削除する。"""
        mesh = obj.data
        mix_key = obj.shape_key_add(name="_meg_fbx_mix", from_mix=True)
        coords = [0.0] * (len(mesh.vertices) * 3)
        mix_key.data.foreach_get("co", coords)
        obj.shape_key_clear()
        mesh.vertices.foreach_set("co", coords)
        mesh.update()

    def _swap_meshes_for_blendshape_bake(objects) -> list[tuple]:
        """対象メッシュをコピーして焼き、あとで戻せるようにする。シーンの元データは変えない。"""
        swapped: list[tuple] = []
        try:
            for obj in objects:
                if not needs_shape_key_bake(obj.type, _shape_key_count(obj), True):
                    continue
                original = obj.data
                temp = original.copy()
                obj.data = temp
                try:
                    _bake_shape_key_mix_to_mesh(obj)
                except Exception:
                    obj.data = original
                    if temp.users == 0:
                        bpy.data.meshes.remove(temp)
                    raise
                swapped.append((obj, original, temp))
        except Exception:
            _restore_swapped_meshes(swapped)
            raise
        return swapped

    def _restore_swapped_meshes(swapped: list[tuple]) -> None:
        for obj, original, temp in swapped:
            if obj is not None:
                obj.data = original
            if temp is not None and temp.users == 0:
                bpy.data.meshes.remove(temp)

    def _export_objects(context, use_selection: bool, use_visible: bool):
        return filter_export_objects(
            list(context.scene.objects),
            use_selection=use_selection,
            use_visible=use_visible,
            selected=list(context.selected_objects),
            is_visible=lambda obj: bool(obj.visible_get()),
        )

    class MEG_FBX_props(PropertyGroup):
        filepath: StringProperty(
            name="FBX ファイル",
            description="インポートまたはエクスポートする FBX のパス",
            default="",
            subtype="FILE_PATH",
        )
        use_selection: BoolProperty(
            name="Selected Objects に制限",
            description="オンなら、選択中のオブジェクトだけをエクスポートする",
            default=False,
        )
        use_visible: BoolProperty(
            name="Visible Objects に制限",
            description="オンなら、表示中のオブジェクトだけをエクスポートする。どちらもオフなら All",
            default=True,
        )
        bake_blendshapes: BoolProperty(
            name="現在の BlendShape を形状に焼く",
            description="シェイプキーの今の値をメッシュに焼き、BlendShape 無しで書き出す。シーン上の元データは変えません",
            default=False,
        )

    class IMPORT_SCENE_OT_meg_fbx_vrchat(Operator):
        """VRChat / Unity 向け設定で FBX をインポートする"""

        bl_idname = "import_scene.meg_fbx_vrchat"
        bl_label = "インポート"
        bl_options = {"REGISTER", "UNDO"}

        @classmethod
        def poll(cls, context):
            return context is not None

        def execute(self, context):
            props = getattr(context.scene, "meg_fbx", None)
            raw = getattr(props, "filepath", "") if props is not None else ""
            abs_path, file_exists, is_dir, parent_exists = _path_state(raw)
            errors = validate_filepath(
                abs_path,
                for_import=True,
                file_exists=file_exists,
                is_dir=is_dir,
                parent_exists=parent_exists,
            )
            if errors:
                _report_errors(self, errors)
                return {"CANCELLED"}

            try:
                bpy.ops.import_scene.fbx(filepath=abs_path, **VRCHAT_IMPORT_KWARGS)
            except Exception as exc:
                self.report({"ERROR"}, f"インポートに失敗しました: {exc}")
                return {"CANCELLED"}

            self.report({"INFO"}, f"インポートしました: {os.path.basename(abs_path)}")
            return {"FINISHED"}

    class EXPORT_SCENE_OT_meg_fbx_vrchat(Operator):
        """VRChat / Unity 向け固定オプションで FBX をエクスポートする"""

        bl_idname = "export_scene.meg_fbx_vrchat"
        bl_label = "エクスポート"
        bl_options = {"REGISTER"}

        @classmethod
        def poll(cls, context):
            return context is not None

        def _collect(self, context):
            props = getattr(context.scene, "meg_fbx", None)
            raw = getattr(props, "filepath", "") if props is not None else ""
            use_selection = bool(getattr(props, "use_selection", False)) if props is not None else False
            use_visible = bool(getattr(props, "use_visible", False)) if props is not None else False
            bake_blendshapes = bool(getattr(props, "bake_blendshapes", False)) if props is not None else False
            with_ext = ensure_fbx_extension(raw)
            abs_path, file_exists, is_dir, parent_exists = _path_state(with_ext)
            errors = validate_filepath(
                abs_path,
                for_import=False,
                file_exists=file_exists,
                is_dir=is_dir,
                parent_exists=parent_exists,
            )
            errors.extend(
                validate_export_selection(
                    use_selection=use_selection,
                    selected_count=len(context.selected_objects),
                )
            )
            errors.extend(
                validate_bake_blendshapes(
                    bake_enabled=bake_blendshapes,
                    object_mode=context.mode == "OBJECT",
                )
            )
            return abs_path, use_selection, use_visible, bake_blendshapes, errors, file_exists, is_dir

        def invoke(self, context, event):
            _path, _sel, _vis, _bake, errors, file_exists, is_dir = self._collect(context)
            if errors:
                _report_errors(self, errors)
                return {"CANCELLED"}
            if should_confirm_overwrite(file_exists=file_exists, is_dir=is_dir):
                return context.window_manager.invoke_props_dialog(self, width=360)
            return self.execute(context)

        def draw(self, context):
            col = self.layout.column()
            col.label(text="ファイルが既に存在します。上書きしますか？")
            props = getattr(context.scene, "meg_fbx", None)
            raw = getattr(props, "filepath", "") if props is not None else ""
            col.label(text=ensure_fbx_extension(raw) or "")

        def execute(self, context):
            abs_path, use_selection, use_visible, bake_blendshapes, errors, _exists, _is_dir = self._collect(
                context
            )
            if errors:
                _report_errors(self, errors)
                return {"CANCELLED"}

            kwargs = build_export_kwargs(use_selection, use_visible)
            swapped: list[tuple] = []
            baked = 0
            try:
                if bake_blendshapes:
                    swapped = _swap_meshes_for_blendshape_bake(
                        _export_objects(context, use_selection, use_visible)
                    )
                    baked = len(swapped)
                bpy.ops.export_scene.fbx(filepath=abs_path, **kwargs)
            except Exception as exc:
                self.report({"ERROR"}, f"エクスポートに失敗しました: {exc}")
                return {"CANCELLED"}
            finally:
                _restore_swapped_meshes(swapped)

            props = getattr(context.scene, "meg_fbx", None)
            if props is not None:
                ensured = ensure_fbx_extension((props.filepath or "").strip())
                if ensured:
                    props.filepath = ensured

            scope = describe_export_scope(use_selection, use_visible)
            extra = f"、BlendShape {baked} 件を形状に焼いた" if bake_blendshapes else ""
            self.report(
                {"INFO"},
                f"エクスポートしました（{scope}{extra}）: {os.path.basename(abs_path)}",
            )
            return {"FINISHED"}

    class OBJECT_OT_meg_fbx_apply_all_transform(Operator):
        """選択オブジェクトに Apply → All Transforms を実行する"""

        bl_idname = "object.meg_fbx_apply_all_transform"
        bl_label = "Apply All Transform"
        bl_options = {"REGISTER", "UNDO"}

        @classmethod
        def poll(cls, context):
            return context is not None

        def execute(self, context):
            errors = validate_apply_transforms(
                object_mode=context.mode == "OBJECT",
                selected_count=len(context.selected_objects),
            )
            if errors:
                _report_errors(self, errors)
                return {"CANCELLED"}

            try:
                bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            except Exception as exc:
                self.report({"ERROR"}, f"Apply All Transform に失敗しました: {exc}")
                return {"CANCELLED"}

            count = len(context.selected_objects)
            self.report({"INFO"}, f"All Transforms を {count} 件に適用しました。")
            return {"FINISHED"}

    class VIEW3D_PT_meg_fbx_for_vrchat(Panel):
        bl_label = "FBX for VRChat"
        bl_idname = "VIEW3D_PT_meg_fbx_for_vrchat"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "FBX"

        def draw(self, context):
            layout = self.layout
            col = layout.column(align=True)
            col.label(text="VRChat / Unity 向けの FBX 入出力です。")
            col.label(text="エクスポート設定は固定です。")

            props = getattr(context.scene, "meg_fbx", None)
            if props is None:
                layout.label(text="プロパティを初期化できません。")
                return

            layout.prop(props, "filepath")
            layout.prop(props, "use_selection")
            layout.prop(props, "use_visible")
            layout.prop(props, "bake_blendshapes")

            box = layout.box()
            box.label(text=f"エクスポート対象: {describe_export_scope(props.use_selection, props.use_visible)}")

            row = layout.row(align=True)
            row.operator(IMPORT_SCENE_OT_meg_fbx_vrchat.bl_idname)
            row.operator(EXPORT_SCENE_OT_meg_fbx_vrchat.bl_idname)

            layout.separator()
            layout.operator(OBJECT_OT_meg_fbx_apply_all_transform.bl_idname)
            help_col = layout.column(align=True)
            help_col.label(text="選択オブジェクトに Apply → All Transforms")
            help_col.label(text="（位置・回転・スケール）を実行します。")

    CORE_CLASSES = (
        MEG_FBX_props,
        IMPORT_SCENE_OT_meg_fbx_vrchat,
        EXPORT_SCENE_OT_meg_fbx_vrchat,
        OBJECT_OT_meg_fbx_apply_all_transform,
    )
    UI_CLASSES = (VIEW3D_PT_meg_fbx_for_vrchat,)

    def register():
        registration.register_classes(CORE_CLASSES)
        bpy.types.Scene.meg_fbx = PointerProperty(type=MEG_FBX_props)

    def unregister():
        registration.delete_pointer(bpy.types.Scene, "meg_fbx")
        registration.unregister_classes(CORE_CLASSES)

    def register_ui():
        registration.register_classes(UI_CLASSES)

    def unregister_ui():
        registration.unregister_classes(UI_CLASSES)


def _run_as_script():
    if not IN_BLENDER:
        self_test()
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
