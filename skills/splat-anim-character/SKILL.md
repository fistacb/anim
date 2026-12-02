---
name: splat-anim-character
description: "ガウススプラット（3DGS の .ply、Blender 5.3 の GAUSSIAN_SPLAT 点群）のキャラを、動画システム D:\\claude\\anim\\tools の Mini_rig キャラとして組み立てて撮るスキル。見えない代理メッシュ（自動ウェイト）に GN で追従させ、口は GN の値（母音の表）、目線は骨 eye_L / eye_R。既存の MV（BVH・shots.json）からクリップを作り、gpu-run で撮り、音と歌詞を重ねて、前の版と並べて確かめる。「スプラットのキャラを動画に出して」「3DGS のキャラを踊らせて」「splat を Mini_rig に乗せて」「スプラット版で MV を撮って」「スプラットの口パク・目線」「splat のキャラを組み直して」が話題になったら使う。メッシュのキャラは anim-character-modeling / pixal3d-anim-character、顔のシェイプキーは gen-face-rig。"
---

# スプラットキャラの組み立てと撮影（splat-anim-character）

設定の作例：`examples\ichigo_splat.json`（いちご、strawberry_girl v1 で通した値。2026-11-25）。
実績の作業フォルダ：`D:\claude\anim\runs\splat_cake_mv`（`result.md` に経過、`out\normal_vowel_v2\` に 1080p の 16 秒）。
回答と報告は日本語で書く。

## 考え方
- スプラットそのものは骨で動かせない（点群にアーマチュアは効かない）。点群から**見えない代理メッシュ** `splat_proxy` を作って自動ウェイトで骨に付け、GN `splat_bind` で各点を代理メッシュの最寄りの面に追従させる（位置は面の移動、向きは面の法線の回転）。
- 代理メッシュはカメラに映らず、影だけ落とす（床の影はこれ）。
- 口はシェイプキーではなく、GN の Value ノード `mouth_sx`（横の倍率）/ `mouth_sz`（縦の開き）。`key_mouth.py` が shots.json の `face.mouth` からキーを打つ。
- 目は点を本体から切り離して `splat_eye_L` / `splat_eye_R` にし、骨 `eye_L` / `eye_R`（head の子）に親子付けする。目線は `eye_L` を回す（`eye_R` は写すだけ）。
- 動画システムの道具（`D:\claude\anim\tools`）は**書き換えない**。足りないところはこのスキルの包み（`shoot_wrap.py` など）で足す。
- 骨の名前と骨組みは既存の Mini_rig キャラ（`src_blend`）からそのまま借りる。リターゲットと撮影の道具がその名前を前提にしているため。

## 用意するもの
| もの | 例 | メモ |
|---|---|---|
| スプラット `master.ply` | `src\master.ply` | 3DGS の ply。正面 -Y、キャラの左 +X、Z 上、単位 m（身長 約 1） |
| 骨の位置 `rig_skeleton.json` | `src\rig_skeleton.json` | 腕（upper_arm/forearm/hand の _L/_R）と目（eye_L/eye_R の head = 眼球の中心、limits_deg）を使う |
| Mini_rig の土台 blend | `ichigo_anim_target.blend` | 骨の名前・小物（cup）・シーン。同じフォルダの `character.json` を引き継ぐ |
| MV の出力 | `D:\claude\anim\runs\cake_mv2\` | `clip01.bvh`、`clip01_nod.json`、`clip01_bow.json`、`clip01_shots.json`、音入りの `cake_mv2.mp4`、歌詞 `text01_letters.ass` |

- いちごの素材は `D:\3dgs-doll-poc\packages\strawberry_girl\v1`（読み取り専用。`src\` へ**コピー**して使う）。ライセンスはオーナー確認済み（2026-11-25）。別の素材を使うときは、その素材のライセンスをオーナーに確かめてから。
- 置き場は作業フォルダ（例 `D:\claude\anim\runs\<名前>`）の下に `src\ target\ clip\ shots\ out\`。

## 手順
Blender：`D:\claude\tools\blender-5.3\blender-5.3.0-windows-x64\blender.exe`（以下 `$BL`）。スクリプトは `C:\Users\chiro\.claude\skills\splat-anim-character\scripts\`（以下 `$SK`）。

### 1. 設定を書く
`examples\ichigo_splat.json` を作業フォルダにコピーして直す。新しいキャラで決める値：
- `scale`（ply → rig の倍率。いちごは 42 で身長 約 41）、`z_offset`（足の裏の Z。3）。変換は `T(p) = (-x·S, -y·S, z·S + z_offset)`（Z 軸まわり 180°）。
- `bones`：体・脚・髪・スカートの骨の head / tail（スプラットの座標）。左だけ書けば右は x を反転して `mirror_x_shift` を足す（スプラットの中心が x=0 から少しずれているため。いちごは −0.008）。腕は `arms_from_skeleton` で rig_skeleton.json から取る。
- `mouth`：口の中心と、口の中の点（赤みが強く暗い点）と唇の範囲。値は ply の点の色と位置を見て決める。
- `eyes`：眼球の点の番号の範囲（strawberry_girl は ply の末尾に眼球を足してある：L 62547..67088、R 67089..71630）と半径 0.026。ない素材なら `"eyes"` を消す（目の骨は作らない）。
- `keep`：土台から残す小物（cup / cup_handle）。`character`：名前、輪郭線を付けないもの、顔の大きさ（face_rules のカメラ用）。

### 2. 組み立て（build_target）
```
$BL -b --python $SK\build_target.py -- <作業>\cfg.json > <作業>\target\build.log 2>&1
```
20 秒ほど。`target\target.blend` と `target\character.json` ができる。ログで見るところ：
- `REMOVE`：消した古いメッシュ。`KEEP`：残した小物（手の骨の子のままか）。
- `MOUTH inner N lip pts M`：口の点の数（いちごは中が数百、唇が数千）。0 なら `mouth` の範囲がずれている。
- `PROXY ... unweighted verts`：ウェイトのない頂点。多いと置いていかれる点が出る。
- `V2 bind: fixed`、`EYES {...}`：目の点の数（L/R 4542 ずつ）と、目のまわりで髪のウェイトを外した頂点の数。

### 3. クリップを作る（make_clip、CPU だけ）
```
powershell -NoProfile -ExecutionPolicy Bypass -File $SK\make_clip.ps1 -Work <作業> -Mv D:\claude\anim\runs\cake_mv2 -Clip clip01 -Mouth vowel
```
中で順に：
1. `set_gn.py off`：`target_nogn.blend`（リターゲットはメッシュの外形を読むので、点群の GN を切っておく）。
2. `tools\retarget_kimodo.py`：BVH をリターゲット（`target\character.json` の ARM_FIX などが効く）→ `clip\clip01_raw.blend`。
3. `tools\sway_bake.py`：髪とスカートの揺れ → `clip01_sway.blend`。
4. `key_mouth.py`：MV の `clip01_shots.json` の `face.mouth` から口のキー（母音の表、2 フレームのクロス、face_rules と同じフレームの決め方）→ `clip01_vowel.blend`。GN はここで入れ直す。
- `-Mouth openclose` にすると母音を区別せず開け閉めだけ。
- 母音の表（mouth_sx, mouth_sz）：a (1, 1)、i (1.3, 0.45)、u (0.65, 0.6)、e (1.15, 0.6)、o (0.75, 0.85)、閉じ (1, 0.15)。

### 4. 撮影用の shots.json
```
python $SK\make_shots.py D:\claude\anim\runs\cake_mv2\clip01_shots.json <作業>\target\character.json <作業>\shots\normal.json normal
```
`normal`：style を外す（トゥーンなし、スプラットそのままの見た目）。`anime` にするとトゥーンと輪郭線が付く。どちらも character を新しいキャラの toon だけにする（古い face_parts のシェイプキー指定が残ると失敗する）。

### 5. 撮る前の確認（静止画）
```
$BL -b <作業>\clip\clip01_vowel.blend --python $SK\face_stills.py -- <作業>\out\check 120,200,300
```
- `rest_gaze_*.png`：目線（正面・左右 20°・上 12°・下 15°・左 40°）。左 40° は制限で 20° で止まるのが正しい。`log.json` の L と R が同じ角度か。
- `f120.png` など：撮影カメラで 1920x1080。顔の破れ、ぼけ、置いていかれた点を見る。
- ここで直すなら設定を直して手順 2 から。

### 6. 撮る（gpu-run 経由）
```
powershell -NoProfile -ExecutionPolicy Bypass -File $SK\run_shoot.ps1 -Work <作業> -Name normal_vowel -Clip clip\clip01_vowel.blend -Shots shots\normal.json -MaxF 480 -Res 1920x1080
```
- 必ず `D:\claude\tools\gpu-run.ps1` を通す（空きを待ってから描く）。他の人のプロセス（ComfyUI など）は止めない。
- 既定のしきい値は VRAM 5000 MB / RAM 4000 MB。ComfyUI が VRAM を持ったままで進まないときは `-MinFree 3300 -MinRam 1500` で撮れた（ピーク +2.9 GB ほど）。
- 実績：1080p、480 フレーム（16 秒）、EEVEE 32 サンプルで描画 237 秒、全体 約 8 分、VRAM 4.6 → 7.5 GB。
- `-MaxF 0` で全編（cake_mv2 は 4860 フレーム、描画だけで 約 40 分の見込み。1080p の数字から割り算しただけ）。**全編はオーナーの言葉があるときだけ**。
- 出力：`out\<Name>\shot_0001-0480.mp4`（音なし）、`result.json`、`vram.csv`、`blender.log`。

### 7. 音と歌詞を重ねる
```
cd <作業>\out\<Name>
ffmpeg -i shot_0001-0480.mp4 -i D:/claude/anim/runs/cake_mv2/cake_mv2.mp4 -filter_complex "[0:v]ass='D\:/claude/anim/runs/cake_mv2/text01_letters.ass':fontsdir='D\:/claude/anim/fonts'[v]" -map "[v]" -map 1:a -t 16 -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k <Name>.mp4
```
`-t` は撮った長さ（秒）。ass のパスは `D\:/` と書く（ffmpeg のフィルタの書き方）。

### 8. 比べて確かめる
```
python $SK\compare_frames.py <前>.mp4 "前の版" <今>\shot_0001-0480.mp4 "今の版" <今>\compare.png 120:820,250,1120,550 200:812,400,1112,700 300:800,320,1100,620
```
- 枠は 1920x1080 の顔の位置（いちご・cake_mv2 の値）。踊りで顔が動くので、手順 5 の `f<N>.png` で枠に顔が入っているか先に確かめる。
- 見るところ：顔の破れ・ぼけ、口の形が母音どおりか、目線が左右でそろっているか、手を上げたところ、床の影。
- 見せるものは Google ドライブ `G:\マイドライブ\動画の付箋\見るだけ\<作業名>\` にコピー（同じ名前は上書きせず `_v2` などを付ける）。

## つまずいたところ
- **面の法線で回すと破れる**：最初の版は代理メッシュの「面（角）の法線」を最寄りで取っていたので、休みの姿勢でも面ごとに余計な回転が入り、顔が裂けてにじんだ。休みの位置に戻した直後に**点の法線 `rest_n`** を保存し、それを取るように直した（`splat_lib.fix_bind`）。修正前のクリップは `patch_clip_v2.py` で直せる：`$BL -b clip\X.blend --python $SK\patch_clip_v2.py -- cfg.json clip\X_v2.blend`。
- **目線がそろわない**：眼球の点が本体と一緒に髪の骨のウェイトを拾って、左右で別々に動いていた。目の点を切り離して骨に付け、目のまわりの代理メッシュから髪のウェイトを外した（`add_eyes`）。
- **目の骨の軸**：ロールをワールドの Z 上にそろえてあるので、`eye_L` のローカル X = 上下（+ が上）、Z = 左右（+ がキャラの左）。制限は X −15..12、Z ±20、Y は固定。`eye_R` は LOCAL 同士の COPY_ROTATION。
- **REST では回転が効かない**：`pose_position = REST` はポーズを無視するので、目線の試しはアクションを外してポーズを 0 にしてから回す（`face_stills.py` はそうしている）。
- **リターゲットは GN を切って**：`target_nogn.blend` を使う（make_clip がやる）。撮るクリップは GN を入れ直したもの（key_mouth がやる）。
- **PowerShell 5.1 の Set-Content / Get-Content で日本語の UTF-8 が化ける**：日本語を含むファイルは Edit ツールか Python（`encoding="utf-8"`）で書く。
- **スプラットそのものの限界**：手を大きく上げたところのぼけ、髪の裏と靴の下の青い点は、素材（ply）に入っている。組み立てでは直らない。

## スクリプト一覧（`scripts\`）
| ファイル | 使い方 | すること |
|---|---|---|
| `build_target.py` | `$BL -b --python build_target.py -- cfg.json` | 組み立て一式 → `target.blend`、`character.json` |
| `splat_lib.py` | build_target / patch から import | `fix_bind`（点の法線）、`add_eyes`（目の骨と目の点） |
| `set_gn.py` | `-- on|off OUT.blend` | splat_bind の GN の入り切り |
| `make_clip.ps1` | `-Work -Mv -Clip [-Mouth]` | GN 切り → リターゲット → 揺れ → 口のキー |
| `key_mouth.py` | `-- SHOTS.json vowel|openclose OUT.blend` | 口のキー（LINEAR）、GN 入り |
| `make_shots.py` | `MV_SHOTS CHARACTER OUT [normal|anime]` | 撮影用 shots.json |
| `face_stills.py` | `-- OUT_DIR [フレーム] [CAMS.json]` | 目線と姿勢の静止画、`log.json` |
| `shoot_wrap.py` | run_shoot が使う | apply_shots.py をそのまま走らせ、解像度・フレーム数・サンプル数を環境変数で |
| `run_shoot.ps1` | `-Work -Name -Clip -Shots [-MaxF -Res -MinFree -MinRam]` | gpu-run で撮影、VRAM 記録、`result.json` |
| `patch_clip_v2.py` | `-- cfg.json OUT.blend` | 修正前のクリップに法線の直しと目の骨を足す |
| `compare_frames.py` | `OLD "名" NEW "名" OUT.png f:x0,y0,x1,y1 ...` | 2 本の動画を全体＋顔の切り抜きで並べる |

検証：汎用化した `build_target.py` を作例の設定で走らせ、元のスクリプト（`splat_cake_mv\work\build_target.py`、v2）とログの数値（消したもの・口の点・代理メッシュ・目）と骨の位置が同じになることを確かめた（2026-11-25）。
