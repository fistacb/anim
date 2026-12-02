# BGM作成（台本 → 曲）セットアップ

2026-10-21 作成。実装のみ。動作確認（実際の生成・キャッシュ・時間）はまだしていない。

## 入れたもの
| もの | 場所 | 版・大きさ |
|---|---|---|
| MinGit | `D:\claude\tools\git` | 2.56.0.windows.2（SHA256 照合済み）。PATH には入れていない（使うときだけ `$env:PATH` に `D:\claude\tools\git\cmd`） |
| audio-studio-mcp | `D:\claude\tools\audio-studio-mcp` | commit 4937c4d（v0.2.1）。上流 stable-audio-3 は `vendor\` |
| その .venv | 同 `\.venv` | Python 3.11（uv）、torch 2.7.1+cu126、約 4.8 GB。CUDA で RTX 2070 SUPER が見える |
| uv の Python / キャッシュ | `D:\claude\tools\uv-python`、`D:\claude\work\uv-cache` | |
| 重み stable-audio-3-medium | `D:\claude\work\hf-home` | **未取得**（HF の利用規約に未同意で 403） |

ffmpeg は既存（WinGet）。smoke_test.py は動かしていない。

### 重みを入れる（規約同意のあと）
1. HF に `fister` でログインした状態で https://huggingface.co/stabilityai/stable-audio-3-medium の規約に同意（chiro が行う。トークンはチャットに出さない）
2. 次を実行（約 10 GB 取得）:
```
$env:PATH="D:\claude\tools\git\cmd;$env:PATH"; $env:HF_HOME='D:\claude\work\hf-home'
$env:UV_PYTHON_INSTALL_DIR='D:\claude\tools\uv-python'; $env:UV_CACHE_DIR='D:\claude\work\uv-cache'; $env:UV_PYTHON_PREFERENCE='only-managed'
cd D:\claude\tools\audio-studio-mcp; powershell -ExecutionPolicy Bypass -File install.ps1 -Model medium
```

### 副作用（消していない）
- 1回目のインストールで uv が `C:\Users\chiro\AppData\Roaming\uv\python\` に壊れた途中のフォルダを残した（不要なら chiro が削除）
- `uv python install` が `C:\Users\chiro\.local\bin\python3.11.exe`（shim）を置いた

## 台本の書き方
```
BGM：作る（曲調=ローファイ、雰囲気=明るい・ゆったり、楽器=ピアノ・ギター、テンポ=85、シード=0）
```
- 1つめの行 → BGM語 `gen1`、2つめ → `gen2`、3つめ → `gen3`。structure.py の LLM がほかの曲と同じく場面に割り当てる。「BGMはそのまま」「小さめ」「切り替え」も今までどおり
- 語は `tools\bgm_vocab.json`（曲調24・雰囲気24・楽器26）。表にない語は警告して捨てる。英字だけの語は素通し。歌の語は捨てる
- 英語: `TrackType: Music, VocalType: Instrumental, {曲調} track with {主楽器}, … and {楽器} for a {雰囲気} mood. BPM: N.`（本文45語まで）

## しくみ
- `tools\bgm_gen.py`: 語→英語→生成。生成は audio-studio-mcp の .venv python を `gpu-run.ps1 -Name bgm-gen -MinFreeVramMB 6000` 経由で起動し、`SA3TorchBackend(model="medium")._generate` を直接呼ぶ（MCPは使わない）。steps=8、cfg=1.0、ピーク −1 dBFS で頭打ち、24bit WAV
- キャッシュ `sounds\bgm_gen\<key16>.wav` ＋ `.wav.json`（語・英語・シード・長さ・モデル・作成時刻＝出所）。キー = sha256(並べ替えた語, テンポ, シード, model, steps, cfg, 英語)。長さはキーに入れない。足りる長さなら再利用（終わりは sound_mix のフェード）、短ければ必要な長さ＋2秒で作り直して置き換え。最大 380 秒（それより長い動画はループ）
- `sound_mix.mix` が gen 語の曲を `bgm_gen.ensure` で解決してから、今までどおりミックス
- `script2video.py`: 台本の行を読み、語を beats.json の `sound.gen` と `runs\NAME\bgm_gen.json` に保存（direct.py や `--resound` で台本がなくても同じ曲）。`--no-cache` で作り直し。`--plan-only` で英語の指示文が見える
- 単体: `python tools\bgm_gen.py "曲調=ローファイ、雰囲気=明るい" --prompt-only` ／ `--script 台本.txt` ／ `--sec 60`

## 変えたファイル（元は `*.bak_20261020`）
sound_vocab.py（gen1–3, GEN_BGM）、sound_mix.py（made_bgm）、script2video.py（読み取り・check_plan・sound_spec・--no-cache）、story_schema.py（予備の語一覧）、structure.py（LLMへの音の規則に1文追加）、vocab_doc.py（BGM作成の節。台本の書き方.md を再生成）

## まだ確かめていないこと
実際の生成、生成時間とVRAM（8GBで medium が入るか）、キャッシュの再利用と作り直し、ミックスの音量、LLM が gen1 を正しく選ぶか、英語の出来、生成曲の終わり方。
