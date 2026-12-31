"""Texture tools — meg Blender Tools 用モジュール。

- <UDIM> を同じフォルダの実ファイル名へ書き換える
- テクスチャの参照フォルダを、指定フォルダへ一括で差し替える
"""

from __future__ import annotations

import os
from dataclasses import dataclass


UDIM_TOKEN = "<UDIM>"
TILE_MIN = 1001
TILE_MAX = 1100
PREVIEW_LIMIT = 8

FOLDER_SCOPE_ITEMS = (
    (
        "ALL",
        "すべてのオブジェクト",
        "ファイル内の全 Image を対象にする",
    ),
    (
        "SELECTED",
        "選択オブジェクト",
        "選択中のオブジェクトが使う Image だけを対象にする",
    ),
)


@dataclass(frozen=True)
class TileMatch:
    tile: int
    filename: str


@dataclass(frozen=True)
class ResolveDecision:
    status: str
    new_path: str = ""
    tile: int | None = None
    filename: str = ""
    fallback: bool = False
    message: str = ""


def has_udim_token(path: str) -> bool:
    return UDIM_TOKEN in (path or "")


def split_filename(path: str) -> tuple[str, str]:
    """ディレクトリ部分（末尾の区切りを含む）とファイル名に分ける。"""
    slash = path.rfind("/")
    back = path.rfind("\\")
    index = max(slash, back)
    if index < 0:
        return "", path
    return path[: index + 1], path[index + 1 :]


def udim_affix(virtual_filename: str) -> tuple[str, str] | None:
    if UDIM_TOKEN not in virtual_filename:
        return None
    prefix, suffix = virtual_filename.split(UDIM_TOKEN, 1)
    if UDIM_TOKEN in suffix:
        return None
    return prefix, suffix


def match_tile_files(filenames: list[str], virtual_filename: str) -> list[TileMatch]:
    """仮想ファイル名に対し、4 桁タイル番号の実ファイルを返す。"""
    affix = udim_affix(virtual_filename)
    if affix is None:
        return []
    prefix, suffix = affix
    prefix_l = prefix.lower()
    suffix_l = suffix.lower()
    matches: list[TileMatch] = []
    for name in filenames:
        lower = name.lower()
        if not lower.startswith(prefix_l) or not lower.endswith(suffix_l):
            continue
        mid_end = len(name) - len(suffix) if suffix else len(name)
        if mid_end < len(prefix):
            continue
        mid = name[len(prefix) : mid_end]
        if len(mid) != 4 or not mid.isdigit():
            continue
        tile = int(mid)
        if TILE_MIN <= tile <= TILE_MAX:
            matches.append(TileMatch(tile, name))
    matches.sort(key=lambda item: item.tile)
    return matches


def pick_tile(matches: list[TileMatch]) -> tuple[TileMatch, bool] | None:
    """1001 優先、次に唯一の候補、それ以外は最小番号。戻り値の bool は 1001 以外のフォールバック。"""
    if not matches:
        return None
    by_tile = {item.tile: item for item in matches}
    if 1001 in by_tile:
        return by_tile[1001], False
    chosen = min(matches, key=lambda item: item.tile)
    return chosen, True


def apply_chosen_filename(virtual_path: str, chosen_filename: str) -> str:
    directory, _ = split_filename(virtual_path)
    return directory + chosen_filename


def join_dir_filename(directory: str, filename: str) -> str:
    """指定フォルダとファイル名を、元の区切り文字の流儀で結合する。"""
    directory = (directory or "").strip()
    if not directory:
        return filename
    if directory.startswith("//"):
        return directory.replace("\\", "/").rstrip("/") + "/" + filename
    if "\\" in directory and "/" not in directory:
        return directory.rstrip("\\") + "\\" + filename
    return directory.replace("\\", "/").rstrip("/") + "/" + filename


def replace_path_folder(virtual_path: str, dest_dir: str) -> str:
    """パスのフォルダ部分だけを dest_dir に置き換える。ファイル名は維持する。"""
    _, filename = split_filename(virtual_path)
    return join_dir_filename(dest_dir, filename)


def dirs_equal(path_a: str, path_b: str) -> bool:
    """フォルダパスが同じか（末尾区切り・スラッシュ差を無視）。"""
    def norm(value: str) -> str:
        value = (value or "").replace("\\", "/").rstrip("/")
        return value.lower()

    return norm(path_a) == norm(path_b)


@dataclass(frozen=True)
class FolderReplaceDecision:
    status: str
    new_path: str = ""
    filename: str = ""
    copy_names: tuple[str, ...] = ()
    message: str = ""


def decide_folder_replace(
    virtual_path: str,
    dest_dir: str,
    *,
    packed: bool = False,
    source: str = "FILE",
    image_name: str = "",
    source_filenames: list[str] | None = None,
) -> FolderReplaceDecision:
    """フォルダ差し替えの可否を決める（Blender 非依存）。"""
    label = image_name or split_filename(virtual_path)[1] or virtual_path
    if packed:
        return FolderReplaceDecision(
            status="skip_packed",
            message=f"「{label}」はパックされているためスキップしました。",
        )
    if source in {"GENERATED", "VIEWER"} or not (virtual_path or "").strip():
        return FolderReplaceDecision(
            status="skip_no_file",
            message=f"「{label}」はファイル参照ではないためスキップしました。",
        )
    if not (dest_dir or "").strip():
        return FolderReplaceDecision(
            status="skip_no_dest",
            message="置き換え先フォルダを指定してください。",
        )

    current_dir, filename = split_filename(virtual_path)
    if not filename:
        return FolderReplaceDecision(
            status="skip_no_file",
            message=f"「{label}」のファイル名が空です。",
        )
    if dirs_equal(current_dir, dest_dir):
        return FolderReplaceDecision(
            status="skip_same",
            filename=filename,
            message=f"「{label}」はすでに指定フォルダを参照しています。",
        )

    copy_names: list[str] = []
    if source_filenames is not None:
        if has_udim_token(filename):
            copy_names = [item.filename for item in match_tile_files(source_filenames, filename)]
        else:
            lower = filename.lower()
            for name in source_filenames:
                if name.lower() == lower:
                    copy_names.append(name)
                    break

    return FolderReplaceDecision(
        status="replace",
        new_path=replace_path_folder(virtual_path, dest_dir),
        filename=filename,
        copy_names=tuple(copy_names),
    )


def images_for_scope(all_images, scoped_images, scope: str):
    """ALL なら全件、SELECTED なら scoped_images に含まれるものだけ返す。"""
    if scope != "SELECTED":
        return list(all_images)
    scoped = set(scoped_images)
    return [image for image in all_images if image in scoped]


def decide_from_listing(
    virtual_path: str,
    filenames: list[str],
    *,
    packed: bool = False,
    directory_exists: bool = True,
    image_name: str = "",
) -> ResolveDecision:
    """ディレクトリ列挙結果から、書き換え可否を決める（Blender 非依存）。"""
    label = image_name or split_filename(virtual_path)[1] or virtual_path
    if packed:
        return ResolveDecision(
            status="skip_packed",
            message=f"「{label}」はパックされているためスキップしました。",
        )
    if not has_udim_token(virtual_path):
        return ResolveDecision(status="skip_no_token")
    if not directory_exists:
        return ResolveDecision(
            status="skip_missing_dir",
            message=f"「{label}」の参照先フォルダが見つかりません。",
        )

    _, virtual_filename = split_filename(virtual_path)
    matches = match_tile_files(filenames, virtual_filename)
    picked = pick_tile(matches)
    if picked is None:
        return ResolveDecision(
            status="skip_no_file",
            message=f"「{label}」に対応する実ファイルが見つかりません。",
        )

    chosen, fallback = picked
    new_path = apply_chosen_filename(virtual_path, chosen.filename)
    message = ""
    if fallback:
        message = f"「{label}」は 1001 が無いため {chosen.tile} を使いました。"
    return ResolveDecision(
        status="resolve",
        new_path=new_path,
        tile=chosen.tile,
        filename=chosen.filename,
        fallback=fallback,
        message=message,
    )


def self_test_udim_resolve() -> None:
    """パス照合とタイル選択の自己テスト。"""
    names = ["skin.1001.png", "skin.1002.png", "other.png"]
    matches = match_tile_files(names, "skin.<UDIM>.png")
    assert [item.tile for item in matches] == [1001, 1002], matches
    picked, fallback = pick_tile(matches)
    assert picked.tile == 1001 and not fallback

    only = match_tile_files(["decal.1002.png"], "decal.<UDIM>.png")
    picked, fallback = pick_tile(only)
    assert picked.tile == 1002 and fallback

    none = match_tile_files(["skin.1001.png"], "x.<UDIM>.png")
    assert none == []
    assert pick_tile([]) is None

    mixed = match_tile_files(["body_1003.png", "body_1011.png"], "body_<UDIM>.png")
    picked, fallback = pick_tile(mixed)
    assert picked.tile == 1003 and fallback

    decision = decide_from_listing(
        "//tex/skin.<UDIM>.png",
        ["skin.1001.png", "skin.1002.png"],
        image_name="Skin",
    )
    assert decision.status == "resolve"
    assert decision.new_path == "//tex/skin.1001.png"
    assert decision.tile == 1001
    assert not decision.fallback

    decision = decide_from_listing(
        "C:\\a\\x.<UDIM>.png",
        ["y.1001.png"],
        image_name="x",
    )
    assert decision.status == "skip_no_file"

    decision = decide_from_listing(
        "//tex/a.<UDIM>.png",
        ["a.1001.png"],
        packed=True,
        image_name="Packed",
    )
    assert decision.status == "skip_packed"

    decision = decide_from_listing(
        "//tex/a.<UDIM>.png",
        ["a.1001.png"],
        directory_exists=False,
        image_name="Missing",
    )
    assert decision.status == "skip_missing_dir"

    decision = decide_from_listing(
        "//tex/decal.<UDIM>.png",
        ["decal.1002.png"],
        image_name="Decal",
    )
    assert decision.status == "resolve"
    assert decision.new_path == "//tex/decal.1002.png"
    assert decision.fallback

    assert has_udim_token("a.<UDIM>.png")
    assert not has_udim_token("a.1001.png")
    assert split_filename("//tex/a.png") == ("//tex/", "a.png")
    assert apply_chosen_filename("C:\\tex\\a.<UDIM>.png", "a.1001.png") == "C:\\tex\\a.1001.png"

    assert replace_path_folder("//old/a.png", "//new") == "//new/a.png"
    assert replace_path_folder("C:\\old\\a.png", "D:\\tex") == "D:\\tex\\a.png"
    assert replace_path_folder("//old/a.<UDIM>.png", "//new") == "//new/a.<UDIM>.png"
    assert dirs_equal("//new/", "//new")
    assert not dirs_equal("//old", "//new")

    folder = decide_folder_replace(
        "//old/skin.<UDIM>.png",
        "//new",
        source_filenames=["skin.1001.png", "skin.1002.png"],
        image_name="Skin",
    )
    assert folder.status == "replace"
    assert folder.new_path == "//new/skin.<UDIM>.png"
    assert folder.copy_names == ("skin.1001.png", "skin.1002.png")

    folder = decide_folder_replace("//new/a.png", "//new/", image_name="A")
    assert folder.status == "skip_same"

    folder = decide_folder_replace("//old/a.png", "//new", packed=True, image_name="Packed")
    assert folder.status == "skip_packed"

    folder = decide_folder_replace("", "//new", source="GENERATED", image_name="Gen")
    assert folder.status == "skip_no_file"

    all_imgs = ["Body", "Shirt", "Unused"]
    selected_imgs = ["Shirt"]
    assert images_for_scope(all_imgs, selected_imgs, "ALL") == all_imgs
    assert images_for_scope(all_imgs, selected_imgs, "SELECTED") == ["Shirt"]
    assert images_for_scope(all_imgs, [], "SELECTED") == []

    print("self-test passed")


try:
    import bpy
    from bpy.props import EnumProperty, PointerProperty, StringProperty
    from bpy.types import Operator, Panel, PropertyGroup

    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


if IN_BLENDER:
    import shutil

    from .. import registration

    def _is_packed(image) -> bool:
        if getattr(image, "packed_file", None) is not None:
            return True
        packed_files = getattr(image, "packed_files", None)
        return bool(packed_files)

    def _list_dir_names(abs_dir: str) -> tuple[bool, list[str]]:
        if not abs_dir or not os.path.isdir(abs_dir):
            return False, []
        try:
            return True, [name for name in os.listdir(abs_dir) if os.path.isfile(os.path.join(abs_dir, name))]
        except OSError:
            return False, []

    def _stored_path(abs_file: str) -> str:
        try:
            relative = bpy.path.relpath(abs_file)
        except (ValueError, RuntimeError):
            return abs_file
        if relative.startswith("//"):
            return relative.replace("\\", "/")
        return abs_file

    def plan_image(image) -> ResolveDecision:
        path = image.filepath or ""
        if not has_udim_token(path):
            return ResolveDecision(status="skip_no_token")

        abs_path = bpy.path.abspath(path)
        abs_dir = os.path.dirname(abs_path)
        exists, names = _list_dir_names(abs_dir)
        return decide_from_listing(
            path,
            names,
            packed=_is_packed(image),
            directory_exists=exists,
            image_name=image.name,
        )

    def plan_all_images():
        plans = []
        for image in bpy.data.images:
            if not has_udim_token(image.filepath or ""):
                continue
            plans.append((image, plan_image(image)))
        return plans

    def apply_decision(image, decision: ResolveDecision) -> None:
        image.filepath = decision.new_path
        image.filepath_raw = decision.new_path
        if image.source == "TILED":
            image.source = "FILE"
        try:
            image.reload()
        except RuntimeError:
            pass

    def plan_folder_replace(image, dest_dir: str) -> FolderReplaceDecision:
        path = image.filepath or ""
        abs_path = bpy.path.abspath(path) if path else ""
        abs_src_dir = os.path.dirname(abs_path) if abs_path else ""
        abs_dest = bpy.path.abspath(dest_dir) if dest_dir else ""
        _exists, names = _list_dir_names(abs_src_dir)
        if abs_src_dir and abs_dest and dirs_equal(abs_src_dir, abs_dest):
            _, filename = split_filename(path)
            return FolderReplaceDecision(
                status="skip_same",
                filename=filename,
                message=f"「{image.name}」はすでに指定フォルダを参照しています。",
            )
        return decide_folder_replace(
            path,
            dest_dir,
            packed=_is_packed(image),
            source=getattr(image, "source", "FILE"),
            image_name=image.name,
            source_filenames=names,
        )

    def _iter_node_trees(tree, seen):
        if tree is None or tree in seen:
            return
        seen.add(tree)
        yield tree
        for node in tree.nodes:
            nested = getattr(node, "node_tree", None)
            if nested is not None:
                yield from _iter_node_trees(nested, seen)

    def images_used_by_objects(objects):
        """選択オブジェクトのマテリアル（ノードグループ含む）が参照する Image。"""
        found = []
        seen_images = set()
        seen_trees = set()
        for obj in objects:
            materials = []
            for slot in getattr(obj, "material_slots", []):
                if slot.material is not None:
                    materials.append(slot.material)
            data = getattr(obj, "data", None)
            for material in getattr(data, "materials", []) or []:
                if material is not None:
                    materials.append(material)
            for material in materials:
                if not getattr(material, "use_nodes", False) or material.node_tree is None:
                    continue
                for tree in _iter_node_trees(material.node_tree, seen_trees):
                    for node in tree.nodes:
                        image = getattr(node, "image", None)
                        if image is None or image in seen_images:
                            continue
                        seen_images.add(image)
                        found.append(image)
        return found

    def images_for_folder_replace(context, scope: str):
        all_images = list(bpy.data.images)
        if scope != "SELECTED":
            return all_images
        return images_for_scope(all_images, images_used_by_objects(context.selected_objects), "SELECTED")

    def apply_folder_replace(image, decision: FolderReplaceDecision, abs_dest: str) -> tuple[int, list[str]]:
        copied = 0
        warnings: list[str] = []
        src_dir = os.path.dirname(bpy.path.abspath(image.filepath or ""))
        os.makedirs(abs_dest, exist_ok=True)
        for name in decision.copy_names:
            src = os.path.join(src_dir, name)
            dest = os.path.join(abs_dest, name)
            if not os.path.isfile(src):
                continue
            if os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(dest)):
                continue
            if os.path.isfile(dest):
                warnings.append(f"「{name}」は先に同名ファイルがあるためコピーしませんでした。")
                continue
            shutil.copy2(src, dest)
            copied += 1

        dest_file = os.path.join(abs_dest, decision.filename)
        image.filepath = _stored_path(dest_file)
        image.filepath_raw = image.filepath
        try:
            image.reload()
        except RuntimeError:
            pass
        return copied, warnings

    class MEG_TEX_props(PropertyGroup):
        dest_folder: StringProperty(
            name="置き換え先フォルダ",
            description="テクスチャ参照をこのフォルダへ一括で差し替える",
            default="",
            subtype="DIR_PATH",
        )
        target_scope: EnumProperty(
            name="対象",
            description="フォルダ置き換えの対象範囲",
            items=FOLDER_SCOPE_ITEMS,
            default="ALL",
        )

    class IMAGE_OT_meg_udim_path_resolve(Operator):
        """<UDIM> を含むテクスチャパスを、実ファイルのパスへ書き換える"""

        bl_idname = "image.meg_udim_path_resolve"
        bl_label = "UDIM パスを具体化する"
        bl_options = {"REGISTER", "UNDO"}

        @classmethod
        def poll(cls, context):
            return context is not None

        def execute(self, context):
            plans = plan_all_images()
            if not plans:
                self.report({"WARNING"}, "<UDIM> を含むテクスチャはありません。")
                return {"CANCELLED"}

            resolved = 0
            skipped = 0
            extras: list[str] = []
            for image, decision in plans:
                if decision.status != "resolve":
                    skipped += 1
                    if decision.message:
                        extras.append(decision.message)
                    continue
                apply_decision(image, decision)
                resolved += 1
                if decision.message:
                    extras.append(decision.message)

            for message in extras[:4]:
                self.report({"WARNING"} if "スキップ" in message or "見つかりません" in message else {"INFO"}, message)

            if resolved == 0:
                self.report(
                    {"WARNING"},
                    f"書き換えできたテクスチャはありません（スキップ {skipped} 件）。",
                )
                return {"CANCELLED"}

            self.report(
                {"INFO"},
                f"UDIM パスを {resolved} 件具体化しました（スキップ {skipped} 件）。",
            )
            return {"FINISHED"}

    class IMAGE_OT_meg_texture_folder_replace(Operator):
        """テクスチャの参照フォルダを、指定フォルダへ一括で差し替える"""

        bl_idname = "image.meg_texture_folder_replace"
        bl_label = "フォルダを置き換える"
        bl_options = {"REGISTER", "UNDO"}

        dest_folder: StringProperty(
            name="置き換え先フォルダ",
            description="テクスチャ参照をこのフォルダへ一括で差し替える",
            default="",
            subtype="DIR_PATH",
        )
        target_scope: EnumProperty(
            name="対象",
            description="フォルダ置き換えの対象範囲",
            items=FOLDER_SCOPE_ITEMS,
            default="ALL",
        )

        @classmethod
        def poll(cls, context):
            return context is not None

        def execute(self, context):
            dest_dir = (self.dest_folder or "").strip()
            if not dest_dir:
                self.report({"WARNING"}, "置き換え先フォルダを指定してください。")
                return {"CANCELLED"}

            abs_dest = bpy.path.abspath(dest_dir)
            if not abs_dest:
                self.report({"WARNING"}, "置き換え先フォルダを指定してください。")
                return {"CANCELLED"}

            if self.target_scope == "SELECTED" and not context.selected_objects:
                self.report({"WARNING"}, "オブジェクトを選択してください。")
                return {"CANCELLED"}

            images = images_for_folder_replace(context, self.target_scope)
            if self.target_scope == "SELECTED" and not images:
                self.report({"WARNING"}, "選択オブジェクトが使うテクスチャがありません。")
                return {"CANCELLED"}

            replaced = 0
            skipped = 0
            copied = 0
            extras: list[str] = []
            for image in images:
                decision = plan_folder_replace(image, dest_dir)
                if decision.status != "replace":
                    if decision.status == "skip_no_file" and not (image.filepath or "").strip():
                        continue
                    if decision.status == "skip_no_file" and getattr(image, "source", "") in {"GENERATED", "VIEWER"}:
                        continue
                    skipped += 1
                    if decision.message:
                        extras.append(decision.message)
                    continue
                extra_copied, warnings = apply_folder_replace(image, decision, abs_dest)
                copied += extra_copied
                extras.extend(warnings)
                replaced += 1

            for message in extras[:4]:
                self.report({"WARNING"}, message)

            if replaced == 0:
                self.report(
                    {"WARNING"},
                    f"置き換えできたテクスチャはありません（スキップ {skipped} 件）。",
                )
                return {"CANCELLED"}

            scope_label = "選択" if self.target_scope == "SELECTED" else "全体"
            self.report(
                {"INFO"},
                f"参照フォルダを {replaced} 件差し替えました（{scope_label} / コピー {copied} / スキップ {skipped}）。",
            )
            return {"FINISHED"}

    class VIEW3D_PT_meg_texture(Panel):
        bl_label = "Texture"
        bl_idname = "VIEW3D_PT_meg_texture"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Texture"

        def draw(self, context):
            layout = self.layout
            layout.label(text="下の 2 つの機能から選んで実行します。")

    class VIEW3D_PT_meg_tex_udim(Panel):
        bl_label = "UDIM パス具体化"
        bl_idname = "VIEW3D_PT_meg_tex_udim"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Texture"
        bl_parent_id = "VIEW3D_PT_meg_texture"

        def draw(self, context):
            layout = self.layout
            col = layout.column(align=True)
            col.label(text="<UDIM> 付きパスを、同じフォルダの")
            col.label(text="実ファイル（優先: 1001）へ書き換えます。")

            plans = plan_all_images()
            layout.separator()
            box = layout.box()
            if not plans:
                box.label(text="<UDIM> を含むテクスチャはありません。")
            else:
                box.label(text=f"対象: {len(plans)} 件")
                for image, decision in plans[:PREVIEW_LIMIT]:
                    if decision.status == "resolve":
                        mark = f" → {decision.filename}"
                    else:
                        mark = " （スキップ）"
                    box.label(text=f"  · {image.name}{mark}")
                if len(plans) > PREVIEW_LIMIT:
                    box.label(text=f"  …ほか {len(plans) - PREVIEW_LIMIT} 件")

            layout.operator(IMAGE_OT_meg_udim_path_resolve.bl_idname)

    class VIEW3D_PT_meg_tex_folder(Panel):
        bl_label = "フォルダ一括置き換え"
        bl_idname = "VIEW3D_PT_meg_tex_folder"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "Texture"
        bl_parent_id = "VIEW3D_PT_meg_texture"

        def draw(self, context):
            layout = self.layout
            col = layout.column(align=True)
            col.label(text="テクスチャの参照フォルダを、")
            col.label(text="指定したフォルダへ一括で差し替えます。")
            col.label(text="実ファイルがあれば先へコピーします。")
            col.label(text="共有 Image は他オブジェクトにも影響します。")

            props = getattr(context.scene, "meg_tex", None)
            if props is None:
                layout.label(text="プロパティを初期化できません。")
                return
            layout.prop(props, "target_scope")
            layout.prop(props, "dest_folder")

            box = layout.box()
            if props.target_scope == "SELECTED":
                selected_count = len(context.selected_objects)
                image_count = len(images_for_folder_replace(context, "SELECTED"))
                if selected_count == 0:
                    box.label(text="オブジェクトを選択してください。")
                else:
                    box.label(text=f"選択 {selected_count} オブジェクト / Image {image_count} 件")
            else:
                box.label(text=f"ファイル全体 / Image {len(bpy.data.images)} 件")

            op = layout.operator(IMAGE_OT_meg_texture_folder_replace.bl_idname)
            op.dest_folder = props.dest_folder
            op.target_scope = props.target_scope

    CORE_CLASSES = (
        MEG_TEX_props,
        IMAGE_OT_meg_udim_path_resolve,
        IMAGE_OT_meg_texture_folder_replace,
    )
    UI_CLASSES = (
        VIEW3D_PT_meg_texture,
        VIEW3D_PT_meg_tex_udim,
        VIEW3D_PT_meg_tex_folder,
    )

    def register():
        registration.register_classes(CORE_CLASSES)
        bpy.types.Scene.meg_tex = PointerProperty(type=MEG_TEX_props)

    def unregister():
        registration.delete_pointer(bpy.types.Scene, "meg_tex")
        registration.unregister_classes(CORE_CLASSES)

    def register_ui():
        try:
            existing = getattr(bpy.types, "VIEW3D_PT_meg_udim_path_resolve", None)
            if existing is not None:
                bpy.utils.unregister_class(existing)
        except Exception:
            pass
        registration.register_classes(UI_CLASSES)

    def unregister_ui():
        registration.unregister_classes(UI_CLASSES)


def _run_as_script():
    if not IN_BLENDER:
        self_test_udim_resolve()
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
