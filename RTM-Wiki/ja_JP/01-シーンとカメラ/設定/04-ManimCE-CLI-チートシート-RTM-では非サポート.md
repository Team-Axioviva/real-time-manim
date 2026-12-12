# ManimCE CLI チートシート（RTM では非サポート）

RTM **にはコマンドラインがありません**。`manim` CLI のフラグはインストールされず、フレームは `MLWindow(w, h)` によって決まり、出力は `fast_record_scene` / `record_scene` の `out_path` / `fps` によって決まります。

このページは wiki 全体で唯一 ManimCE の内容を含む場所です。`manim [options] file.py [scene names ...]` のフラグを1つずつ取り上げ、RTM の等価物を示しますが、RTM ではすべて一律に（存在しません）。

## 引数

### 主要なレンダリング引数（RTM には CLI がありません）

| 引数 | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `-ql` | tier | — | 低品質 854×480 @ 15 FPS。RTM では同等機能なし — 1920×1080@60 に固定 |
| `-qm` | tier | — | 中品質 1280×720 @ 30 FPS。RTM では同上 |
| `-qh` | tier | default | 高品質 1920×1080 @ 60 FPS。RTM の固定出力はまさにこの tier です |
| `-qp` | tier | — | プロダクション品質 2560×1440 @ 60 FPS。RTM では同上 |
| `-qk` | tier | — | 4K 3840×2160 @ 60 FPS。RTM では同上 |
| `-r, --resolution W,H` | `W,H` | `manim.cfg` から | カスタム解像度（`W;H`, `W,H`, `W-H` すべて可）。RTM では同等機能 `MLWindow(w, h)`、ただし 1920×1080 のみ |
| `--fps, --frame_rate F` | `float` | `60` | カスタムフレームレート。RTM では同等機能 `fast_record_scene(fps=...)`、ただし 60 のみ |
| `--format [png\|gif\|mp4\|webm\|mov]` | enum | `mp4` | 出力形式（`png` = 画像のみ）。RTM では mp4 のみ。フレームごとの画像は `segment=(...)` を使用 |
| `-o, --output_file name` | `str` | 自動命名 | 出力ファイル名を指定。RTM では同等機能 `out_path="my_video.mp4"` |
| `--media_dir path` | path | `./media` | 動画/LaTeX などすべての成果物のルートディレクトリ。RTM では同等機能 `out_path` が直接ファイルパスを与える |
| `-s, --save_last_frame` | flag | off | 最終フレームのみを PNG として保存（動画なし）。RTM では同等機能 `segment=(n, n+1)` が BMP を出力 |
| `-n, --from_animation_number start[;end]` | `int` | `0` | `start` 番目の `play` からレンダリング開始。区切り文字 `;` `,` `-` すべて可（シェルでは `;` をクォートする必要がある、`3;7` または `3-7` と書く）。RTM では自分で前の `win.play(...)` をコメントアウト/削除 |
| `-a, --write_all` | flag | off | スクリプト内の全シーンをレンダリング。RTM ではスクリプト内で自分で1つずつ呼び出す |
| `--save_sections` | flag | off | `next_section` 経由で各セクションを個別動画として保存。RTM では複数のシーンに分割して個別に録画 |
| `--renderer [cairo\|opengl]` | enum | `cairo` | レンダラーを選択。RTM では独自の Vulkan レンダラーで選択不可 |
| `--disable_caching` | flag | off | 部分キャッシュを無効化。RTM ではそもそもキャッシュがない |
| `--flush_cache` | flag | off | キャッシュ済み部分動画をすべて削除。RTM では同上 |
| `--seed N` | `int` | 未設定 | 乱数シード。RTM では同等機能 `Scene` コンストラクタ引数 `random_seed=...` |
| `-t, --transparent` | flag | off | 透過背景（出力 `.mov`/`.webm`）。RTM では出力は常に不透明 |
| `-g, --save_pngs` | flag | off | フレームごとに PNG を保存（**非推奨**、`--format png` を使用）。RTM では `segment=(...)` が BMP を出力 |
| `-i, --save_as_gif` | flag | off | GIF を保存（**非推奨**、`--format gif` を使用）。RTM では GIF 出力なし |
| `--dry_run` | flag | off | ファイル書き込みやウィンドウ表示なしでパイプラインを実行。RTM では同等機能 `count_only=True`（フレーム数のみカウント） |

### グローバル / 出力 / ユーザビリティフラグとサブコマンド（RTM には CLI がありません）

| 引数 | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `-c, --config_file path` | path | なし | 設定ファイルを指定（**注意**：背景色用の `-c` フラグは存在しません）。RTM では設定ファイルを読み込まない |
| `-v, --verbosity` | enum | `INFO` | ログレベル `DEBUG/INFO/WARNING/ERROR/CRITICAL`。RTM では同等機能 `verbose=...` |
| `--progress_bar` | enum | `display` | プログレスバー `display` / `leave`（レンダリング後に残す）/ `none`（表示しない）。RTM では1行だけ出力、`[FastRecord] Saved: ...` |
| `-p, --preview` | flag | off | レンダリング後にプレイヤーで開く（OpenGL はライブプレビューウィンドウ）。RTM では同等機能 `hidden=False` または `record_scene` |
| `-f, --show_in_file_browser` | flag | off | 出力ファイルをファイルマネージャーで表示 |
| `--custom_folders` | flag | off | 設定ファイルの `[custom_folders]` のディレクトリ構造を使用 |
| `--log_dir path` | path | — | ログディレクトリ。RTM ではログファイルを書き込まない |
| `--log_to_file` | flag | off | ログをファイルに書き込む。RTM では同上 |
| `--tex_template path` | path | 既定テンプレート | カスタム LaTeX テンプレート。RTM 側の入口は `config.tex_template` / `config.tex_template_file`（**実際に効果あり**、2026-10-17 測定、[03-パスとウィンドウ](03-パスとウィンドウ.md) 参照）、ただしコマンドラインフラグはない |
| `--notify_outdated_version / --silent` | flag | on | 新バージョン通知をするかどうか |
| `--no_latex_cleanup` | flag | off | LaTeX 中間ファイルを保持。RTM は録画中に `media/Tex` を削除しない。消すには `clear_tex_cache()` を使用 |
| `--enable_gui` | flag | off | OpenGL GUI パネル |
| `--gui_location x,y` | `x,y` | `0,0` | GUI パネル位置 |
| `--fullscreen` | flag | off | ウィンドウ全画面表示 |
| `--force_window` | flag | off | ウィンドウを強制表示。RTM では同等機能 `hidden=False` |
| `--enable_wireframe` | flag | off | OpenGL ワイヤーフレームデバッグ |
| `--jupyter` | flag | off | Jupyter マジック用（即時レンダリングしない） |
| `--preview_command command` | `str` | なし | カスタムプレビューコマンド |

その他のサブコマンド（すべて非サポート）：**`manim cfg`** は `manim.cfg` を管理（`write`/`show`/`export -d directory`）。**`manim init`** はスキャフォールディング（`project`/`scene`）。**`manim plugins -l`** はプラグイン一覧。**`manim checkhealth`** はインストール健全性チェック。

> 注意: RTM ではこの表は「記入されているが無効」というわけではなく、**これらの入口そのものが存在しません**。`manim` コマンドは **ManimCE を別途インストールした環境でのみ利用可能**です（RTM 自体は提供しません：`real_time_manim/manim/` には `cli/` と `__main__.py` がなく、`pyproject.toml` にもコンソールスクリプトがありません）。
>
> RTM のみをインストールした状態では `manim` コマンドを生成できません。ManimCE を別途インストールすれば動作しますが、レンダリングされるのは CE の映像です。RTM でレンダリングするには、`fast_record_scene` / `record_scene` を呼び出す Python スクリプトを書いてください。両者の画像比較は `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/README.md` を参照。

### manim コマンド <-> RTM 呼び出し

以下の2つのサンプルは最もよく使われる対応関係を示しています。コマンドラインはそのままコピー＆ペーストできます：

```bash
# ManimCE: コマンドラインによるレンダリング
manim -qh -o my_video --fps 60 scene.py Hello
```

```python
# RTM: 関数呼び出し（同等の効果）
from real_time_manim.record import fast_record_scene
fast_record_scene(Hello, out_path="my_video.mp4", fps=60)
```

#### サンプル：品質 tier `-q`

5つの tier と RTM の固定 tier を画面上に並べます：ManimCE は 854×480@15 から 4K@60 まで選べますが、RTM は唯一の 1920×1080@60 のみです。

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class QualityTiersDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # RTM ウィンドウを作成
        win.scene = self   # "self" という manim ウィンドウを "win" という RTM ウィンドウにバインド
        rows = VGroup(
            Text("-ql    854x480 @ 15", font_size=32, color=GREY_B),
            Text("-qm    1280x720 @ 30", font_size=32, color=GREY_B),
            Text("-qh    1920x1080 @ 60", font_size=32, color=YELLOW),
            Text("-qp    2560x1440 @ 60", font_size=32, color=GREY_B),
            Text("-qk    3840x2160 @ 60", font_size=32, color=GREY_B),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)   # 5つの品質 tier を上から下へ配置
        note = Text("RTM: no tiers - size and fps are explicit", font_size=34,
                    color=ORANGE).to_edge(DOWN, buff=0.7)   # RTM にはこの tier しかない
        self.add(rows)   # 5つの品質 tier をシーンに追加
        win.play(FadeIn(rows, shift=UP * 0.2), run_time=0.8)   # 5つの品質 tier をフェードイン
        win.play(Write(note), run_time=0.7)   # RTM の固定 tier を書き出す
        win.play(Wait(0.5))   # 0.5秒待つ
        win.close()   # RTM ウィンドウを閉じる
```

このコードの動作：5つの品質 tier（`-ql` から `-qk`、解像度 @ フレームレート）を縦に並べてフェードインし、`-qh` を黄色でハイライトします。これが RTM の固定出力 tier です。最後に画面下部に「RTM = 1920x1080 @ 60 only」と書き出します。

この動画から覚えるべきことはひとつだけです：**RTM には tier がありません**。渡したサイズ/フレームレートはすべて 1080p60 に強制されます（強制ヒントの実際の映像は [05-RTMの録画とウィンドウオプション](05-RTMの録画とウィンドウオプション.md) の `MLWindow` サンプルを参照）。

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-quality_tiers.mp4" controls width="560"></video>

> 注意: `-q` tier と `--fps` は RTM には一切の入口がありません。`MLWindow(w, h)` や `fast_record_scene(fps=...)` に値を入れるのは「強制ヒントを1行出す」ためだけです。より速くレンダリングされる低解像度プレビューが欲しい場合の唯一の選択肢は、レンダリング後に ffmpeg でダウンスケールすることです。

#### サンプル：コマンドライン <-> RTM 呼び出し

ManimCE のコマンドと同等の RTM 呼び出しを上下に並べます：生成されるクリップは同じで、入口がコマンドラインか関数かだけが違います。

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CliEquivDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # RTM ウィンドウを作成
        win.scene = self   # "self" という manim ウィンドウを "win" という RTM ウィンドウにバインド
        cli = Text("manim -qh -o my_video --fps 60 scene.py Hello",
                   font_size=30, color=ORANGE).shift(UP * 1.2)   # ManimCE のコマンドライン
        same = Text("same output", font_size=26, color=GREY_B)   # 2行の間の注記
        call = Text("fast_record_scene(Hello, out_path='my_video.mp4', fps=60)",
                    font_size=30, color=GREEN).shift(DOWN * 1.2)   # RTM の関数呼び出し
        self.add(cli, same, call)   # 3行のテキストをシーンに追加
        win.play(FadeIn(cli, shift=UP * 0.2), run_time=0.6)   # まずコマンドライン
        win.play(FadeIn(same), run_time=0.4)   # 次に中央の注記
        win.play(FadeIn(call, shift=DOWN * 0.2), run_time=0.6)   # 最後に RTM 呼び出し
        win.play(Wait(0.5))   # 0.5秒待つ
        win.close()   # RTM ウィンドウを閉じる
```

このコードの動作：3行のテキストが順にフェードインします。上は ManimCE の完全なコマンド `manim -qh -o my_video --fps 60 scene.py Hello`、中央の「same output」は2つが同じクリップを生成することを示し、下は RTM の同等呼び出し `fast_record_scene(Hello, out_path='my_video.mp4', fps=60)` です。

覚え方：コマンドラインの `-o name` は `out_path` に、`--fps` は `fps` に、位置引数のファイル名/シーン名は関数の第一引数に対応します。

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-cli_equiv.mp4" controls width="560"></video>

> 注意: `fast_record_scene` の第2引数は直接的に **ファイルパス**（`.mp4` 付き）であり、コマンドラインの「拡張子なしの名前」ではありません。シーン引数にはクラス、インスタンス、または引数なしの callable を渡せます（`scene` サンプルは [05-RTMの録画とウィンドウオプション](05-RTMの録画とウィンドウオプション.md) を参照）。

**まとめ**：ManimCE のコマンドラインフラグは RTM には一切存在しません。品質は 1080p60 に固定され、出力は `out_path`/`fps` の2つの引数で与えられ、効果を確認するには `hidden=False` または `record_scene` を使います。

本当に ManimCE のコマンドラインを実行したい場合（たとえば低解像度のドラフトを得るため）、先に ManimCE を別途インストールしてください（`pip install "real-time-manim[test]"` または `pip install manim`）。その後は `manim` コマンドが通常どおり動作しますが、それは RTM の映像ではありません。

2つのサンプルは両エンジンでピクセル単位で完全に同一です（120フレーム / 2.00秒、126フレーム / 2.10秒）。

---

関連: [01-品質と出力](01-品質と出力.md) | [03-パスとウィンドウ](03-パスとウィンドウ.md) | [05-RTMの録画とウィンドウオプション](05-RTMの録画とウィンドウオプション.md)