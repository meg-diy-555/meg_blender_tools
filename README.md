# meg Blender Tools

Blender 4.x 用アドオン。これまで個別スクリプトだったツールを 1 つのプラグインにまとめています。

```
BlenderScripts/                 … ワークスペース（Script Directories に指定する場所）
  addons/
    meg_blender_tools/          … インストールするアドオン本体
      __init__.py               … meg タブ（管理）
      registration.py
      VPT/                      … VPT タブ
      Weight/                   … Weight タブ
      Texture/                  … Texture タブ
      Armature/                 … Armature タブ
      FBX/                      … FBX タブ
    BoneConverterFromUnityHumanoidToStyle3D/
  load_in_blender.py
  README.md
```

実行・インストールの本体は `addons/meg_blender_tools` です。`BoneConverterFromUnityHumanoidToStyle3D` は `__init__.py` が無いため、Blender のアドオン一覧には出ません。

## 含まれるツール

| サイドバータブ | 内容 |
|----------------|------|
| **meg** | 管理。各ツールタブの表示 / 非表示を切り替える（常に表示） |
| **VPT** | Vertex Position Transfer。2 メッシュの同じ位置への転写、同一メッシュの軸対称 |
| **Weight** | Weight Transfer。最初に選んだメッシュの Weight を、後から選んだメッシュへ一括転送 |
| **Texture** | テクスチャ整理。`<UDIM>` 具体化と、参照フォルダの一括置き換え |
| **Armature** | Armature Modifier。選択オブジェクトの Armature モディファイア Object を一括設定 |
| **FBX** | FBX for VRChat。VRChat / Unity 向け FBX のインポート・エクスポートと Apply All Transform |

## インストール

1. `addons/meg_blender_tools` フォルダを zip 圧縮する（フォルダ自体が zip の直下に入るようにする）。
2. Blender で **Edit → Preferences → Add-ons → Install from Disk**（または Install）。
3. zip を選び、**meg Blender Tools** を有効化する。

### 開発中にソースを直接読む（zip 再インストール不要）

**方法 B（このリポジトリ向け・推奨）: Script Directories**

パスを追加しただけではタブは出ません。一覧でチェックを入れて有効化する必要があります。

**重要: Script Directories 経由のときは Uninstall しないでください。**  
Blender の Uninstall は、このワークスペースの `addons/meg_blender_tools` フォルダ自体を削除します。使わないときはチェックを外して無効化するだけにしてください。

1. Blender で **Edit → Preferences → File Paths → Script Directories** の `+` を押す。
2. `L:\vrchat\script\BlenderScripts` を指定する（このワークスペース。`addons` の一段上）。
3. 設定を保存し、**Blender を再起動** する。
4. **Edit → Preferences → Add-ons** を開く（Get Extensions ではない）。
5. 右上の検索に `meg` と入れる。無ければ右上メニューから **Refresh Local** を実行する。
6. **meg Blender Tools** のチェックをオンにする。
7. 3D ビューで `N` を押し、サイドバー右端に **meg** タブが出ることを確認する。

**方法 A: ユーザーの `scripts/addons` へジャンクション**

PowerShell（管理者不要）:

```powershell
$blenderAddons = "$env:APPDATA\Blender Foundation\Blender\4.5\scripts\addons"
New-Item -ItemType Directory -Force -Path $blenderAddons | Out-Null
New-Item -ItemType Junction -Path "$blenderAddons\meg_blender_tools" -Target "L:\vrchat\script\BlenderScripts\addons\meg_blender_tools"
```

Blender のバージョンが 4.5 でない場合は、パスの `4.5` を自分の版に合わせてください。

コードを直したあとは Blender を再起動するか、**F3 → Reload Scripts**（Interface の Developer Extras をオン）で読み直します。

一覧に出ないときは、**Window → Toggle System Console** で読み込みエラーを確認してください。Blender 4.2 以降では `blender_manifest.toml` があると拡張機能扱いになり、Script Directories からは見つかりません（このリポジトリでは開発用に置いていません）。

## 使い方

1. 3D ビューで `N` を押し、サイドバーを開く。
2. **meg** タブで、使いたいツールのチェックを入れる。
3. 対応するタブ（**VPT** / **Weight** / **Texture** / **Armature** / **FBX**）がサイドバーに現れる。
4. チェックを外すとそのタブは消える。**meg** タブ自体は消えない。

同じ切替は **Edit → Preferences → Add-ons → meg Blender Tools** からもできます。

### Vertex Position Transfer（VPT）

VPT タブには機能が 2 つあります。混ぜて使わないでください。

**2メッシュ：同じ位置**

1. メッシュを 2 つ選択し、編集モードに入る。
2. 各メッシュで合わせたい頂点を同じ数だけ選択する。
3. アクティブを動かしたい側（B）にする。非アクティブが基準（A）。
4. **同じ位置に揃える**。

**同一メッシュ：軸対称**

1. メッシュを 1 つだけ編集モードにする。
2. 軸の両側で、対にしたい頂点を同じ数だけ選択する。
3. 対称軸（X / Y / Z）と基準側（正側 / 負側）を選ぶ。
4. **軸対称に揃える**。基準側は動かず、反対側が鏡映位置へ移動する。

左右対称なら軸は **X** です。ワールド座標オンならワールド原点の平面、オフならオブジェクト原点の平面が鏡映の基準です。

### Weight Transfer（Weight）

各転送先で Weight Paint にして Transfer Weights を繰り返す手間を省きます。中身は Blender 標準の Transfer Mesh Data（Vertex Group）と同じです。

1. オブジェクトモードで、**転送元メッシュを最初にクリック**する。
2. **転送先メッシュを Shift 選択**する（2 つ以上可）。
3. **Weight** タブで転送元 / 転送先を確認し、**Weight を転送**。

実行オプションは次で固定です。

- Data Type: Vertex Group(s)
- Create Data: オン
- Vertex Mapping: Nearest Face Interpolated
- Auto Transform: オフ / Object Transform: オン
- Only Neighbor Geometry: オフ / Ray Radius: 5 m
- Source Layers Selection: All Layers
- Destination Layers Matching: By Name
- Mix Mode: Replace / Mix Factor: 1.0

### Texture（Texture）

Texture タブには機能が 2 つあります。

**UDIM パス具体化**

`<UDIM>` を含むテクスチャパスを、同じフォルダの実ファイルへ差し替えます。ファイルのコピーやリネームはしません。

1. **Texture** タブ → **UDIM パス具体化** で対象のプレビューを確認する。
2. **UDIM パスを具体化する**。

採用順は **1001 → 唯一の候補 → 最小番号** です。元が `//` 相対なら相対のまま残します。`TILED` は Single Image に切り替えます。パック済みや実ファイルが無いものはスキップします。

**フォルダ一括置き換え**

テクスチャの参照フォルダを、指定したフォルダへ一括で差し替えます。実ファイルがあれば先フォルダへコピーします（同名があればコピーせずパスだけ更新）。

1. **対象** を選ぶ（すべてのオブジェクト / 選択オブジェクト）。
2. **置き換え先フォルダ** を指定する。
3. **フォルダを置き換える**。

選択オブジェクトは、そのマテリアルが参照する Image だけを対象にします。同じ Image を他オブジェクトと共有している場合、パス変更はそちらにも影響します。

### Armature Modifier（Armature）

選択オブジェクトの Armature モディファイアが参照する Object を、指定した Armature に一括設定します。モディファイアの適用（確定）はしません。

1. **Armature** 欄で付け替え先を指定する。
2. 必要なら **モディファイアが無ければ追加** をオンにする。
3. 対象オブジェクトを 1 つ以上選択する。
4. **設定**。

Armature モディファイアが 2 つ以上ある、持てないタイプである、追加オフで 0 個、などの問題があれば何も変更せず停止します。

### FBX for VRChat（FBX）

VRChat / Unity 向けの固定オプションで FBX を読み書きします。エクスポート設定は Blender の FBX 書き出しで次を選んだ状態と同じです。

- Path Mode: Auto / Batch Mode: Off
- Object Types: Empty, Armature, Mesh, Other（Camera / Lamp は出さない）
- Scale 1.00 / Apply Scalings: FBX All / Forward: -Z / Up: Y
- Apply Unit: オフ / Use Space Transform: オン / Apply Transform: オフ
- Smoothing: Normals Only / Apply Modifiers: オン
- Primary Bone Axis: Y / Secondary: X / Armature FBXNode: Null
- Add Leaf Bones: オフ / アニメーション: オフ

1. **FBX** タブでファイル名を指定する。
2. エクスポート範囲を選ぶ。**Selected Objects に制限** / **Visible Objects に制限**（どちらもオフなら All）。既定は Visible のみオン。
3. 今のシェイプキー値を形状だけ残したいときは **現在の BlendShape を形状に焼く** をオンにする（キーは出さない。シーンの元データは変えない）。
4. **インポート** または **エクスポート**。
5. エクスポート先が既にあるときは上書き確認が出る。
6. 必要なら **Apply All Transform**（選択オブジェクトに位置・回転・スケールを適用）。

### Humanoid → Style3D

1. 変換したい Armature を選択する。
2. **Style3D** タブ → **Humanoid → Style3D に変換**。
3. 詳細ログは **Window → Toggle System Console**。

## 開発時の実行

Blender 外では、各モジュールの自己テストだけが走ります。

```powershell
python addons/meg_blender_tools/VPT/vertex_position_transfer.py
python addons/meg_blender_tools/Weight/weight_transfer.py
python addons/meg_blender_tools/Texture/udim_path_resolve.py
python addons/meg_blender_tools/Armature/armature_modifier.py
python addons/meg_blender_tools/FBX/fbx_for_vrchat.py
```

VS Code / Cursor では `.vscode/launch.json` の構成を使えます。

- **Hungarian 自己テスト**
- **WeightTransfer 自己テスト**
- **UDIM パス自己テスト**
- **ArmatureModifier 自己テスト**
- **FBX for VRChat 自己テスト**
- **Blender でアドオンを読み込み**（環境変数 `BLENDER_EXE` が必要）

```powershell
$env:BLENDER_EXE = "C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
```

外部 pip パッケージは不要です。NumPy は Blender 同梱分、または通常の Python 環境のものを使います。

## 必要環境

- Blender 4.0 以降（開発確認は 4.5）
