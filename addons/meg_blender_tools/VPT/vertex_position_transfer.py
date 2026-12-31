"""Vertex Position Transfer — meg Blender Tools 用モジュール。

- 2 メッシュ: 選択頂点を同じ位置へ 1 対 1 で転写する
- 同一メッシュ: 選択頂点を指定軸の対称対として揃える
"""

from __future__ import annotations

import numpy as np

try:
    import bmesh
    import bpy
    from bpy.props import BoolProperty, EnumProperty, FloatProperty, PointerProperty
    from bpy.types import Operator, Panel, PropertyGroup
    from mathutils import Vector

    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


HUNGARIAN_MAX_N = 500
PLANE_EPS = 1e-8

MATCH_METHOD_ITEMS = (
    (
        "HUNGARIAN",
        "空間（最小コスト）",
        "距離の総和が最小になる 1 対 1 対応（ハンガリアン法）",
    ),
    (
        "INDEX",
        "インデックス順",
        "選択頂点インデックスの昇順で同じ順位同士を組にする",
    ),
    (
        "GREEDY",
        "貪欲最近傍",
        "距離が小さい組から順に一意割り当てする",
    ),
)

SYMMETRY_AXIS_ITEMS = (
    (
        "X",
        "X軸",
        "原点を通る YZ 平面で鏡映した対を揃える（左右対称）",
    ),
    (
        "Y",
        "Y軸",
        "原点を通る XZ 平面で鏡映した対を揃える",
    ),
    (
        "Z",
        "Z軸",
        "原点を通る XY 平面で鏡映した対を揃える",
    ),
)

SOURCE_SIDE_ITEMS = (
    (
        "POSITIVE",
        "正側を基準",
        "軸座標が正の頂点は動かさず、負側を対称位置へ移動する",
    ),
    (
        "NEGATIVE",
        "負側を基準",
        "軸座標が負の頂点は動かさず、正側を対称位置へ移動する",
    ),
)

_MIRROR_AXIS_INDEX = {"X": 0, "Y": 1, "Z": 2}
_AXIS_LABEL = {"X": "X軸", "Y": "Y軸", "Z": "Z軸"}


def hungarian_assign(cost: np.ndarray) -> np.ndarray:
    """正方コスト行列に対する最小コスト 1 対 1 割り当て（ハンガリアン法）。"""
    cost = np.asarray(cost, dtype=np.float64)
    if cost.ndim != 2 or cost.shape[0] != cost.shape[1]:
        raise ValueError("cost は正方行列である必要があります。")

    n = cost.shape[0]
    if n == 0:
        return np.zeros(0, dtype=np.int64)
    if n == 1:
        return np.zeros(1, dtype=np.int64)

    inf = 1.0e100
    a = np.zeros((n + 1, n + 1), dtype=np.float64)
    a[1:, 1:] = cost
    u = np.zeros(n + 1, dtype=np.float64)
    v = np.zeros(n + 1, dtype=np.float64)
    p = np.zeros(n + 1, dtype=np.int64)
    way = np.zeros(n + 1, dtype=np.int64)

    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = np.full(n + 1, inf, dtype=np.float64)
        used = np.zeros(n + 1, dtype=bool)
        while True:
            used[j0] = True
            i0 = int(p[j0])
            delta = inf
            j1 = 0
            for j in range(1, n + 1):
                if used[j]:
                    continue
                cur = a[i0, j] - u[i0] - v[j]
                if cur < minv[j]:
                    minv[j] = cur
                    way[j] = j0
                if minv[j] < delta:
                    delta = minv[j]
                    j1 = j
            for j in range(n + 1):
                if used[j]:
                    u[int(p[j])] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = int(way[j0])
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    assignment = np.zeros(n, dtype=np.int64)
    for j in range(1, n + 1):
        assignment[int(p[j]) - 1] = j - 1
    return assignment


def greedy_unique_assign(cost: np.ndarray) -> np.ndarray:
    """距離が小さい組から埋める一意最近傍。ハンガリアン法の大規模フォールバック。"""
    cost = np.asarray(cost, dtype=np.float64)
    n = cost.shape[0]
    if n == 0:
        return np.zeros(0, dtype=np.int64)

    order = np.argsort(cost, axis=None)
    assignment = np.full(n, -1, dtype=np.int64)
    used_a = np.zeros(n, dtype=bool)
    used_b = np.zeros(n, dtype=bool)
    matched = 0
    for flat in order:
        i = int(flat // n)
        j = int(flat % n)
        if used_b[i] or used_a[j]:
            continue
        assignment[i] = j
        used_b[i] = True
        used_a[j] = True
        matched += 1
        if matched == n:
            break
    return assignment


def destination_positions(pos_a: np.ndarray, mirror_axis: str) -> np.ndarray:
    """指定軸の座標だけを符号反転した位置を返す。"""
    out = np.array(pos_a, dtype=np.float64, copy=True)
    axis_index = _MIRROR_AXIS_INDEX.get(mirror_axis)
    if axis_index is not None and out.size:
        out[:, axis_index] *= -1.0
    return out


def axis_side_masks(
    pos: np.ndarray,
    axis: str,
    source_positive: bool,
    plane_eps: float = PLANE_EPS,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """軸座標の符号で基準側・移動側・平面上を分ける。"""
    axis_index = _MIRROR_AXIS_INDEX[axis]
    coords = np.asarray(pos, dtype=np.float64)[:, axis_index]
    on_plane = np.abs(coords) <= plane_eps
    if source_positive:
        src = coords > plane_eps
        dst = coords < -plane_eps
    else:
        src = coords < -plane_eps
        dst = coords > plane_eps
    return src, dst, on_plane


def pairwise_distances(pos_b: np.ndarray, pos_a: np.ndarray) -> np.ndarray:
    """B と A の頂点間ユークリッド距離行列 (n, n)。"""
    diff = pos_b[:, None, :] - pos_a[None, :, :]
    return np.linalg.norm(diff, axis=2)


def assign_vertices(pos_b: np.ndarray, pos_a: np.ndarray, method: str) -> np.ndarray:
    """対応方法に応じて B→A の割り当てを返す。"""
    n = pos_b.shape[0]
    if method == "INDEX":
        return np.arange(n, dtype=np.int64)
    if method == "GREEDY":
        return greedy_unique_assign(pairwise_distances(pos_b, pos_a))

    cost = pairwise_distances(pos_b, pos_a)
    if method == "HUNGARIAN" and n > HUNGARIAN_MAX_N:
        return greedy_unique_assign(cost)
    return hungarian_assign(cost)


def assignment_distances(pos_b: np.ndarray, pos_a: np.ndarray, assignment: np.ndarray) -> np.ndarray:
    """各 B 頂点の移動距離。"""
    if assignment.size == 0:
        return np.zeros(0, dtype=np.float64)
    delta = pos_b - pos_a[assignment]
    return np.linalg.norm(delta, axis=1)


def self_test_hungarian() -> None:
    """Blender 外でも実行できる対応計算の自己テスト。"""
    import itertools

    cost = np.array(
        [
            [4.0, 1.0, 3.0],
            [2.0, 0.0, 5.0],
            [3.0, 2.0, 2.0],
        ]
    )
    assignment = hungarian_assign(cost)
    total = float(cost[np.arange(3), assignment].sum())
    assert total == 5.0, total

    rng = np.random.default_rng(0)
    pts_a = rng.normal(size=(12, 3))
    perm = rng.permutation(12)
    pts_b = pts_a[perm]
    recovered = assign_vertices(pts_b, pts_a, "HUNGARIAN")
    assert np.array_equal(recovered, perm), (recovered, perm)

    greedy = greedy_unique_assign(pairwise_distances(pts_b, pts_a))
    assert np.array_equal(greedy, perm), greedy

    index = assign_vertices(pts_a, pts_a, "INDEX")
    assert np.array_equal(index, np.arange(12))

    pts = np.array([[1.0, 2.0, 3.0], [-4.0, 5.0, -6.0]])
    assert np.allclose(destination_positions(pts, "X"), np.array([[-1.0, 2.0, 3.0], [4.0, 5.0, -6.0]]))
    assert np.allclose(destination_positions(pts, "Y"), np.array([[1.0, -2.0, 3.0], [-4.0, -5.0, -6.0]]))
    assert np.allclose(destination_positions(pts, "Z"), np.array([[1.0, 2.0, -3.0], [-4.0, 5.0, 6.0]]))

    pos = np.array(
        [
            [1.0, 0.0, 0.0],
            [-1.0, 0.0, 0.0],
            [2.0, 1.0, 0.0],
            [-2.0, 1.0, 0.0],
            [0.0, 0.0, 0.0],
        ]
    )
    src, dst, plane = axis_side_masks(pos, "X", True)
    assert src.tolist() == [True, False, True, False, False]
    assert dst.tolist() == [False, True, False, True, False]
    assert plane.tolist() == [False, False, False, False, True]

    src_n, dst_n, _ = axis_side_masks(pos, "X", False)
    assert src_n.tolist() == [False, True, False, True, False]
    assert dst_n.tolist() == [True, False, True, False, False]

    src_pos = pos[src]
    dst_pos = pos[dst]
    dest = destination_positions(src_pos, "X")
    recovered_sym = assign_vertices(dst_pos, dest, "HUNGARIAN")
    moved = dest[recovered_sym]
    assert np.allclose(moved, np.array([[-1.0, 0.0, 0.0], [-2.0, 1.0, 0.0]]))

    assert hungarian_assign(np.zeros((0, 0))).size == 0
    assert np.array_equal(hungarian_assign(np.array([[3.0]])), np.array([0]))

    swap = hungarian_assign(np.array([[10.0, 0.1], [0.2, 10.0]]))
    assert np.array_equal(swap, np.array([1, 0])), swap

    def brute_min_cost(matrix: np.ndarray) -> float:
        n = matrix.shape[0]
        best = None
        for perm in itertools.permutations(range(n)):
            value = float(matrix[np.arange(n), perm].sum())
            if best is None or value < best:
                best = value
        return float(best)

    rng = np.random.default_rng(1)
    for n in range(2, 7):
        random_cost = rng.random((n, n))
        assigned = hungarian_assign(random_cost)
        got = float(random_cost[np.arange(n), assigned].sum())
        expected = brute_min_cost(random_cost)
        assert abs(got - expected) < 1e-9, (n, got, expected)

    print("self-test passed")


if IN_BLENDER:
    def _mesh_objects_in_mode(context):
        return [obj for obj in context.objects_in_mode if obj.type == "MESH"]

    def _selected_verts(bm):
        bm.verts.ensure_lookup_table()
        return [v for v in bm.verts if v.select]

    def _vert_positions(verts, matrix):
        if matrix is None:
            return np.array([v.co[:] for v in verts], dtype=np.float64)
        return np.array([(matrix @ v.co)[:] for v in verts], dtype=np.float64)

    def _write_vert_positions(verts, dest_positions, obj, use_world):
        if use_world:
            inv_world = obj.matrix_world.inverted()
            for vert, world_co in zip(verts, dest_positions):
                vert.co = inv_world @ Vector(world_co)
        else:
            for vert, local_co in zip(verts, dest_positions):
                vert.co = Vector(local_co)

    def _maybe_cancel_for_distance(operator, distances, warn_distance, cancel_if_over_threshold):
        max_dist = float(distances.max()) if distances.size else 0.0
        median_dist = float(np.median(distances)) if distances.size else 0.0
        if warn_distance > 0.0 and max_dist > warn_distance:
            message = (
                "対応付けの距離が大きい頂点があります。"
                "意図と異なる可能性があります。"
                f"（最大 {max_dist:.6f}）"
            )
            if cancel_if_over_threshold:
                operator.report({"WARNING"}, message)
                return None
            operator.report({"WARNING"}, message)
        return max_dist, median_dist

    def _copy_shared_props(op, props):
        op.match_method = props.match_method
        op.use_world = props.use_world
        op.warn_distance = props.warn_distance
        op.cancel_if_over_threshold = props.cancel_if_over_threshold

    def _draw_shared_match_props(layout, props):
        layout.prop(props, "match_method")
        layout.prop(props, "use_world")
        layout.prop(props, "warn_distance")
        layout.prop(props, "cancel_if_over_threshold")

    class MEG_VPT_props(PropertyGroup):
        match_method: EnumProperty(
            name="対応方法",
            description="選択頂点を 1 対 1 で組にする方法",
            items=MATCH_METHOD_ITEMS,
            default="HUNGARIAN",
        )
        use_world: BoolProperty(
            name="ワールド座標",
            description="オンならオブジェクトの位置・回転・スケールを含めた座標で合わせる",
            default=True,
        )
        warn_distance: FloatProperty(
            name="警告距離",
            description="対応距離がこの値を超えた頂点があれば警告する。0 で無効",
            default=0.0,
            min=0.0,
            unit="LENGTH",
        )
        cancel_if_over_threshold: BoolProperty(
            name="閾値超過で中止",
            description="警告距離を超えた組がある場合、変更せず終了する",
            default=False,
        )
        symmetry_axis: EnumProperty(
            name="対称軸",
            description="同一メッシュで対にするときの鏡映軸",
            items=SYMMETRY_AXIS_ITEMS,
            default="X",
        )
        source_side: EnumProperty(
            name="基準側",
            description="動かさない側。反対側を対称位置へ移動する",
            items=SOURCE_SIDE_ITEMS,
            default="POSITIVE",
        )

    class MESH_OT_meg_vertex_position_transfer(Operator):
        """2 メッシュ間で、選択頂点の位置を同じ位置へ転写する"""

        bl_idname = "mesh.meg_vertex_position_transfer"
        bl_label = "同じ位置に揃える"
        bl_options = {"REGISTER", "UNDO"}

        match_method: EnumProperty(
            name="対応方法",
            items=MATCH_METHOD_ITEMS,
            default="HUNGARIAN",
        )
        use_world: BoolProperty(name="ワールド座標", default=True)
        warn_distance: FloatProperty(name="警告距離", default=0.0, min=0.0, unit="LENGTH")
        cancel_if_over_threshold: BoolProperty(name="閾値超過で中止", default=False)

        @classmethod
        def poll(cls, context):
            return context is not None

        def execute(self, context):
            if context.mode != "EDIT_MESH":
                self.report({"WARNING"}, "編集モードで実行してください。")
                return {"CANCELLED"}

            source = context.active_object
            mesh_objs = _mesh_objects_in_mode(context)
            if len(mesh_objs) != 2:
                self.report({"WARNING"}, "メッシュを 2 つ選択してください。")
                return {"CANCELLED"}
            if any(obj.type != "MESH" for obj in mesh_objs):
                self.report({"WARNING"}, "両方のオブジェクトがメッシュである必要があります。")
                return {"CANCELLED"}
            if source is None or source.type != "MESH" or source not in mesh_objs:
                self.report({"WARNING"}, "アクティブオブジェクトは編集中のメッシュである必要があります。")
                return {"CANCELLED"}

            target = next(obj for obj in mesh_objs if obj != source)

            bm_a = bmesh.from_edit_mesh(target.data)
            bm_b = bmesh.from_edit_mesh(source.data)
            verts_a = _selected_verts(bm_a)
            verts_b = _selected_verts(bm_b)

            if self.match_method == "INDEX":
                verts_a = sorted(verts_a, key=lambda v: v.index)
                verts_b = sorted(verts_b, key=lambda v: v.index)

            n_a = len(verts_a)
            n_b = len(verts_b)
            if n_a == 0 and n_b == 0:
                self.report({"WARNING"}, "頂点が選択されていません。")
                return {"CANCELLED"}
            if n_a != n_b:
                self.report(
                    {"WARNING"},
                    f"選択頂点数が一致しません（A: {n_a} / B: {n_b}）。",
                )
                return {"CANCELLED"}

            matrix_a = target.matrix_world if self.use_world else None
            matrix_b = source.matrix_world if self.use_world else None
            pos_a = _vert_positions(verts_a, matrix_a)
            pos_b = _vert_positions(verts_b, matrix_b)

            used_method = self.match_method
            if used_method == "HUNGARIAN" and n_b > HUNGARIAN_MAX_N:
                used_method = "GREEDY"
                self.report(
                    {"INFO"},
                    f"選択数が {HUNGARIAN_MAX_N} を超えたため、貪欲最近傍で対応付けます。",
                )

            assignment = assign_vertices(pos_b, pos_a, used_method)
            distances = assignment_distances(pos_b, pos_a, assignment)
            stats = _maybe_cancel_for_distance(
                self, distances, self.warn_distance, self.cancel_if_over_threshold
            )
            if stats is None:
                return {"CANCELLED"}
            max_dist, median_dist = stats

            _write_vert_positions(verts_b, pos_a[assignment], source, self.use_world)
            bmesh.update_edit_mesh(source.data, loop_triangles=False, destructive=False)
            source.data.update_tag()

            space = "ワールド" if self.use_world else "ローカル"
            self.report(
                {"INFO"},
                (
                    f"{n_b} 頂点を同じ位置へ揃えました"
                    f"（{space} / 最大距離 {max_dist:.6f} / 中央値 {median_dist:.6f}）。"
                ),
            )
            return {"FINISHED"}

    class MESH_OT_meg_vertex_axis_symmetry(Operator):
        """同一メッシュの選択頂点を、指定軸の対称対として揃える"""

        bl_idname = "mesh.meg_vertex_axis_symmetry"
        bl_label = "軸対称に揃える"
        bl_options = {"REGISTER", "UNDO"}

        match_method: EnumProperty(
            name="対応方法",
            items=MATCH_METHOD_ITEMS,
            default="HUNGARIAN",
        )
        use_world: BoolProperty(name="ワールド座標", default=True)
        warn_distance: FloatProperty(name="警告距離", default=0.0, min=0.0, unit="LENGTH")
        cancel_if_over_threshold: BoolProperty(name="閾値超過で中止", default=False)
        symmetry_axis: EnumProperty(
            name="対称軸",
            items=SYMMETRY_AXIS_ITEMS,
            default="X",
        )
        source_side: EnumProperty(
            name="基準側",
            items=SOURCE_SIDE_ITEMS,
            default="POSITIVE",
        )

        @classmethod
        def poll(cls, context):
            return context is not None

        def execute(self, context):
            if context.mode != "EDIT_MESH":
                self.report({"WARNING"}, "編集モードで実行してください。")
                return {"CANCELLED"}

            obj = context.active_object
            mesh_objs = _mesh_objects_in_mode(context)
            if obj is None or obj.type != "MESH" or obj not in mesh_objs:
                self.report({"WARNING"}, "編集中のメッシュをアクティブにしてください。")
                return {"CANCELLED"}
            if len(mesh_objs) != 1:
                self.report({"WARNING"}, "同一メッシュを 1 つだけ編集してください。")
                return {"CANCELLED"}

            bm = bmesh.from_edit_mesh(obj.data)
            verts = _selected_verts(bm)
            if not verts:
                self.report({"WARNING"}, "頂点が選択されていません。")
                return {"CANCELLED"}

            matrix = obj.matrix_world if self.use_world else None
            pos = _vert_positions(verts, matrix)
            source_positive = self.source_side == "POSITIVE"
            src_mask, dst_mask, plane_mask = axis_side_masks(
                pos, self.symmetry_axis, source_positive
            )

            n_plane = int(plane_mask.sum())
            if n_plane:
                self.report(
                    {"INFO"},
                    f"対称面付近の頂点 {n_plane} 個は対にできないためスキップします。",
                )

            src_indices = np.flatnonzero(src_mask)
            dst_indices = np.flatnonzero(dst_mask)
            n_src = src_indices.size
            n_dst = dst_indices.size
            if n_src == 0 or n_dst == 0:
                self.report(
                    {"WARNING"},
                    "基準側と反対側の両方に選択頂点が必要です。",
                )
                return {"CANCELLED"}
            if n_src != n_dst:
                self.report(
                    {"WARNING"},
                    (
                        f"軸の両側の選択数が一致しません"
                        f"（基準側: {n_src} / 移動側: {n_dst}）。"
                    ),
                )
                return {"CANCELLED"}

            verts_src = [verts[int(i)] for i in src_indices]
            verts_dst = [verts[int(i)] for i in dst_indices]
            if self.match_method == "INDEX":
                order_src = np.argsort([v.index for v in verts_src])
                order_dst = np.argsort([v.index for v in verts_dst])
                verts_src = [verts_src[int(i)] for i in order_src]
                verts_dst = [verts_dst[int(i)] for i in order_dst]
                src_indices = src_indices[order_src]
                dst_indices = dst_indices[order_dst]

            pos_src = pos[src_indices]
            pos_dst = pos[dst_indices]
            dest = destination_positions(pos_src, self.symmetry_axis)

            used_method = self.match_method
            if used_method == "HUNGARIAN" and n_dst > HUNGARIAN_MAX_N:
                used_method = "GREEDY"
                self.report(
                    {"INFO"},
                    f"選択数が {HUNGARIAN_MAX_N} を超えたため、貪欲最近傍で対応付けます。",
                )

            assignment = assign_vertices(pos_dst, dest, used_method)
            distances = assignment_distances(pos_dst, dest, assignment)
            stats = _maybe_cancel_for_distance(
                self, distances, self.warn_distance, self.cancel_if_over_threshold
            )
            if stats is None:
                return {"CANCELLED"}
            max_dist, median_dist = stats

            _write_vert_positions(verts_dst, dest[assignment], obj, self.use_world)
            bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
            obj.data.update_tag()

            space = "ワールド" if self.use_world else "ローカル"
            axis_label = _AXIS_LABEL.get(self.symmetry_axis, self.symmetry_axis)
            side_label = "正側" if source_positive else "負側"
            self.report(
                {"INFO"},
                (
                    f"{n_dst} 頂点を{axis_label}対称に揃えました"
                    f"（基準: {side_label} / {space} / "
                    f"最大距離 {max_dist:.6f} / 中央値 {median_dist:.6f}）。"
                ),
            )
            return {"FINISHED"}

    class VIEW3D_PT_meg_vertex_position_transfer(Panel):
        bl_label = "Vertex Position Transfer"
        bl_idname = "VIEW3D_PT_meg_vertex_position_transfer"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "VPT"

        def draw(self, context):
            layout = self.layout
            if context.mode != "EDIT_MESH":
                layout.label(text="編集モードで実行してください。")
            else:
                layout.label(text="下の 2 つの機能から選んで実行します。")

    class VIEW3D_PT_meg_vpt_two_mesh(Panel):
        bl_label = "2メッシュ：同じ位置"
        bl_idname = "VIEW3D_PT_meg_vpt_two_mesh"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "VPT"
        bl_parent_id = "VIEW3D_PT_meg_vertex_position_transfer"

        def draw(self, context):
            layout = self.layout
            col = layout.column(align=True)
            col.label(text="別メッシュの選択頂点を、同じ位置へ移動します。")
            col.label(text="A = 非アクティブ（基準・動かさない）")
            col.label(text="B = アクティブ（移動）")
            props = getattr(context.scene, "meg_vpt", None)
            if props is None:
                layout.label(text="プロパティを初期化できません。")
                return
            _draw_shared_match_props(layout, props)
            op = layout.operator(MESH_OT_meg_vertex_position_transfer.bl_idname)
            _copy_shared_props(op, props)

    class VIEW3D_PT_meg_vpt_axis_symmetry(Panel):
        bl_label = "同一メッシュ：軸対称"
        bl_idname = "VIEW3D_PT_meg_vpt_axis_symmetry"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"
        bl_category = "VPT"
        bl_parent_id = "VIEW3D_PT_meg_vertex_position_transfer"

        def draw(self, context):
            layout = self.layout
            col = layout.column(align=True)
            col.label(text="1 つのメッシュで、軸の両側の選択頂点を対にします。")
            col.label(text="基準側は動かさず、反対側を対称位置へ移動します。")
            props = getattr(context.scene, "meg_vpt", None)
            if props is None:
                layout.label(text="プロパティを初期化できません。")
                return
            layout.prop(props, "symmetry_axis")
            layout.prop(props, "source_side")
            _draw_shared_match_props(layout, props)
            op = layout.operator(MESH_OT_meg_vertex_axis_symmetry.bl_idname)
            _copy_shared_props(op, props)
            op.symmetry_axis = props.symmetry_axis
            op.source_side = props.source_side

    CORE_CLASSES = (
        MEG_VPT_props,
        MESH_OT_meg_vertex_position_transfer,
        MESH_OT_meg_vertex_axis_symmetry,
    )
    UI_CLASSES = (
        VIEW3D_PT_meg_vertex_position_transfer,
        VIEW3D_PT_meg_vpt_two_mesh,
        VIEW3D_PT_meg_vpt_axis_symmetry,
    )

    def register():
        from .. import registration

        registration.register_classes(CORE_CLASSES)
        bpy.types.Scene.meg_vpt = PointerProperty(type=MEG_VPT_props)

    def unregister():
        from .. import registration

        registration.delete_pointer(bpy.types.Scene, "meg_vpt")
        registration.unregister_classes(CORE_CLASSES)

    def register_ui():
        from .. import registration

        registration.register_classes(UI_CLASSES)

    def unregister_ui():
        from .. import registration

        registration.unregister_classes(UI_CLASSES)


def _run_as_script():
    if not IN_BLENDER:
        self_test_hungarian()
        return
    try:
        unregister_ui()
        unregister()
    except Exception:
        pass
    register()
    register_ui()
    bpy.ops.mesh.meg_vertex_position_transfer()


if __name__ == "__main__":
    _run_as_script()
