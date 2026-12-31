"""Weight Transfer — meg Blender Tools 用モジュール。

最初に選択したメッシュの Weight（頂点グループ）を、後から選んだメッシュへ一括転送する。
中身は Blender 標準の Transfer Mesh Data（Vertex Group）と同じ。
"""

from __future__ import annotations


# Transfer Mesh Data の実行オプション。
# ソース側の enum は ACTIVE / ALL / 各頂点グループ名。NAME は無い。
# 行き先側の enum は ACTIVE / NAME / INDEX。ALL は無い。
# UI の「全レイヤーを名前で合わせる」は src=ALL + dst=NAME。
TRANSFER_KWARGS = {
    "use_reverse_transfer": False,
    "use_freeze": False,
    "data_type": "VGROUP_WEIGHTS",
    "use_create": True,
    "vert_mapping": "POLYINTERP_NEAREST",
    "use_auto_transform": False,
    "use_object_transform": True,
    "use_max_distance": False,
    "ray_radius": 5.0,
    "layers_select_src": "ALL",
    "layers_select_dst": "NAME",
    "mix_mode": "REPLACE",
    "mix_factor": 1.0,
}

_MODE_TO_SET = {
    "OBJECT": "OBJECT",
    "EDIT_MESH": "EDIT",
    "PAINT_WEIGHT": "WEIGHT_PAINT",
    "PAINT_VERTEX": "VERTEX_PAINT",
    "PAINT_TEXTURE": "TEXTURE_PAINT",
    "SCULPT": "SCULPT",
    "POSE": "POSE",
}


def resolve_source_and_targets(selected_meshes, tracked_order, active):
    """最初に選択したメッシュを転送元、残りを転送先にする。

    tracked_order はクリック順（新しい選択は末尾）。未記録の選択は、
    アクティブを最後に選んだものとして末尾へ回す。
    """
    if len(selected_meshes) < 2:
        return None, []

    selected_set = set(selected_meshes)
    ordered = [obj for obj in tracked_order if obj in selected_set]
    seen = set(ordered)
    leftovers = [obj for obj in selected_meshes if obj not in seen]
    extras = [obj for obj in leftovers if obj is not active]
    if active in leftovers:
        extras.append(active)
    ordered.extend(extras)

    source = ordered[0]
    targets = list(ordered[1:])
    return source, targets


def self_test_resolve() -> None:
    """選択順の解決だけを Blender 外で検証する。"""

    class Dummy:
        def __init__(self, name: str) -> None:
            self.name = name

        def __repr__(self) -> str:
            return self.name

    body, shirt, jacket = Dummy("Body"), Dummy("Shirt"), Dummy("Jacket")

    source, targets = resolve_source_and_targets(
        [shirt, jacket, body],
        [body, shirt, jacket],
        jacket,
    )
    assert source is body, source
    assert targets == [shirt, jacket], targets

    source, targets = resolve_source_and_targets([shirt, body], [], shirt)
    assert source is body, source
    assert targets == [shirt], targets

    source, targets = resolve_source_and_targets([body], [body], body)
    assert source is None
    assert targets == []

    print("self-test passed")


try:
    import bpy
    from bpy.types import Operator, Panel

    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


if IN_BLENDER:
    from .. import registration

    _MSGBUS_OWNER = object()
    _selection_order: list = []

    def _selected_meshes(context):
        return [obj for obj in context.selected_objects if obj.type == "MESH"]

    def _prune_selection_order(context) -> None:
        selected = set(context.selected_objects)
        _selection_order[:] = [obj for obj in _selection_order if obj in selected]

    def _on_active_changed() -> None:
        try:
            context = bpy.context
            active = context.view_layer.objects.active
        except Exception:
            return
        _prune_selection_order(context)
        if active is None or not active.select_get():
            return
        if active not in _selection_order:
            _selection_order.append(active)

    def _subscribe_selection() -> None:
        bpy.msgbus.clear_by_owner(_MSGBUS_OWNER)
        bpy.msgbus.subscribe_rna(
            key=(bpy.types.LayerObjects, "active"),
            owner=_MSGBUS_OWNER,
            args=(),
            notify=_on_active_changed,
        )

    def _unsubscribe_selection() -> None:
        bpy.msgbus.clear_by_owner(_MSGBUS_OWNER)
        _selection_order.clear()

    def current_source_and_targets(context):
        _prune_selection_order(context)
        return resolve_source_and_targets(
            _selected_meshes(context),
            _selection_order,
            context.view_layer.objects.active,
        )

    def _view3d_override(context, active, selected):
        win = context.window
        screen = win.screen if win is not None else context.screen
        area = context.area if context.area and context.area.type == "VIEW_3D" else None
        region = context.region
        if area is None and screen is not None:
            for candidate in screen.areas:
                if candidate.type != "VIEW_3D":
                    continue
                area = candidate
                for candidate_region in candidate.regions:
                    if candidate_region.type == "WINDOW":
                        region = candidate_region
                        break
                break
        return {
            "window": win,
            "screen": screen,
            "area": area or context.area,
            "region": region,
            "scene": context.scene,
            "view_layer": context.view_layer,
            "active_object": active,
            "object": active,
            "selected_objects": selected,
            "selected_editable_objects": selected,
        }

    def _restore_mode(context, obj, prev_mode: str) -> None:
        target = _MODE_TO_SET.get(prev_mode)
        if target is None or obj is None:
            return
        if context.view_layer.objects.active != obj:
            context.view_layer.objects.active = obj
        if context.mode == prev_mode:
            return
        try:
            bpy.ops.object.mode_set(mode=target)
        except RuntimeError:
            pass

    class OBJECT_OT_meg_weight_transfer(Operator):
        """最初に選んだメッシュの Weight を、後から選んだメッシュへ転送する"""

        bl_idname = "object.meg_weight_transfer"
        bl_label = "Weight を転送"
        bl_options = {"REGISTER", "UNDO"}

        @classmethod
        def poll(cls, context):
            return context is not None

        def execute(self, context):
            source, targets = current_source_and_targets(context)
            if source is None or not targets:
                self.report({"WARNING"}, "メッシュを 2 つ以上選択してください。")
                return {"CANCELLED"}
            if source.type != "MESH" or any(obj.type != "MESH" for obj in targets):
                self.report({"WARNING"}, "転送元と転送先はメッシュである必要があります。")
                return {"CANCELLED"}
            if len(source.vertex_groups) == 0:
                self.report(
                    {"WARNING"},
                    f"転送元「{source.name}」に頂点グループがありません。",
                )
                return {"CANCELLED"}

            prev_mode = context.mode
            prev_active = context.view_layer.objects.active
            prev_selected = list(context.selected_objects)

            if context.mode != "OBJECT":
                try:
                    bpy.ops.object.mode_set(mode="OBJECT")
                except RuntimeError:
                    self.report({"WARNING"}, "オブジェクトモードに切り替えられません。")
                    return {"CANCELLED"}

            for obj in list(context.selected_objects):
                obj.select_set(False)
            selected_now = [source, *targets]
            for obj in selected_now:
                obj.select_set(True)
            context.view_layer.objects.active = source

            try:
                override = _view3d_override(context, source, selected_now)
                with context.temp_override(**override):
                    result = bpy.ops.object.data_transfer(**TRANSFER_KWARGS)
            except RuntimeError as exc:
                self.report({"WARNING"}, f"Weight の転送に失敗しました（{exc}）。")
                return {"CANCELLED"}
            finally:
                for obj in list(context.selected_objects):
                    obj.select_set(False)
                for obj in prev_selected:
                    if obj.name in context.scene.objects:
                        obj.select_set(True)
                if prev_active is not None and prev_active.name in context.scene.objects:
                    context.view_layer.objects.active = prev_active
                _restore_mode(context, prev_active, prev_mode)

            if result != {"FINISHED"}:
                self.report({"WARNING"}, "Weight の転送に失敗しました。")
                return {"CANCELLED"}

            dest_names = ", ".join(obj.name for obj in targets)
            self.report(
                {"INFO"},
                f"「{source.name}」の Weight を {len(targets)} 件へ転送しました（{dest_names}）。",
            )
            return {"FINISHED"}

    class VIEW3D_PT_meg_weight_transfer(Panel):
        bl_label = "Weight Transfer"
        bl_idname = "VIEW3D_PT_meg_weight_transfer"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Weight"

        def draw(self, context):
            layout = self.layout
            col = layout.column(align=True)
            col.label(text="最初に選んだメッシュの Weight を、")
            col.label(text="後から選んだメッシュへ一括転送します。")
            col.label(text="Weight Paint を繰り返す必要はありません。")

            source, targets = current_source_and_targets(context)
            layout.separator()
            box = layout.box()
            if source is None:
                box.label(text="メッシュを 2 つ以上選択してください。")
            else:
                box.label(text=f"転送元: {source.name}")
                box.label(text=f"転送先: {len(targets)} 件")
                for obj in targets[:8]:
                    box.label(text=f"  · {obj.name}")
                if len(targets) > 8:
                    box.label(text=f"  …ほか {len(targets) - 8} 件")

            layout.operator(OBJECT_OT_meg_weight_transfer.bl_idname)

            layout.separator()
            opt = layout.column(align=True)
            opt.label(text="Transfer Mesh Data と同じ設定:")
            opt.label(text="Vertex Group / Nearest Face Interpolated")
            opt.label(text="All Layers → By Name / Replace 1.0")

    CORE_CLASSES = (OBJECT_OT_meg_weight_transfer,)
    UI_CLASSES = (VIEW3D_PT_meg_weight_transfer,)

    def register():
        registration.register_classes(CORE_CLASSES)
        _subscribe_selection()

    def unregister():
        _unsubscribe_selection()
        registration.unregister_classes(CORE_CLASSES)

    def register_ui():
        registration.register_classes(UI_CLASSES)

    def unregister_ui():
        registration.unregister_classes(UI_CLASSES)


def _run_as_script():
    if not IN_BLENDER:
        self_test_resolve()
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
