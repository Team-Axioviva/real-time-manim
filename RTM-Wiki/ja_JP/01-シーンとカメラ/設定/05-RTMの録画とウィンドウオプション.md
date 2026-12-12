# RTMの録画とウィンドウオプション

RTMには`manim`コマンドラインはなく、manimの`config`も読み取りません。**録画**は`real_time_manim.record`内の2つの関数（オフラインでフルスピードの`fast_record_scene` / ライブで可視の`record_scene`）によって行われ、**ウィンドウとフレーム**は`MLWindow(w, h, hidden)`で決まり、**フレームレート**は60のみサポートされます。このページではRTM自身の主要パラメータを、それぞれのクリップとともに説明します。

## パラメータ

### `fast_record_scene(...)`（オフライン高速録画）

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| 引数 | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `scene` | `Scene` クラス / インスタンス / 引数なし呼び出し可能オブジェクト | —（必須） | 実行するシーン。**指定可能**: シーンクラス（最も一般的）、シーンインスタンス、引数を取らない任意の関数（サンプル参照） |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | 出力`.mp4`の**ファイルパス**（ディレクトリテンプレートではない）。サブディレクトリは自動的に作成される。1つのシーンが複数のウィンドウを開く場合、後続のウィンドウには`_partN`が付加される |
| `fps` | `int` | `60` | 出力フレームレート。**60のみ指定可能**: それ以外は`[rtm] forcing 60 fps`と表示され、その後も60でレンダリングされる（サンプル参照） |
| `hidden` | `bool` | `True` | `True`（ウィンドウは表示されず、オフラインでフルスピード） / `False`（レンダリング中にウィンドウを表示）を指定可能 |
| `count_only` | `bool` | `False` | プローブモード：フレーム数のみカウントし、キャプチャ、GPUレンダリング、ファイル出力は行わない |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)`を指定すると、フレーム範囲で**BMPディレクトリ**を出力する（`out_path`はディレクトリになる）。単一MP4の代わり |
| `overwrite` | `bool` | `True` | `False`の場合、対象ファイルが既に存在すると`FileExistsError`を送出 |
| `cleanup` | `bool` | `True` | 録画後にこの実行の一時出力を削除する。共有の`media/Tex` / `media/texts`キャッシュは残る。`False`にするとこの実行の一時出力も保持する |
| `verbose` | `bool` | `True` | 各ウィンドウの進捗行を表示するかどうか |
| `jobs` | `int \| "auto" \| None` | `None`（`RTM_JOBS` で既定値を変更可） | 並列録画のワーカープロセス数（下の「並列録画」参照） |

**戻り値**: `dict` — `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`。`files`は実際にディスク上に存在する出力（`count_only`のときは空）。

**並列録画**（`jobs=N`）はシーンを複数プロセスで実行します。各ワーカーは依然としてモブジェクトを再構築する必要があります（manimシーンはpickle化できません）が、高価な純データは一度だけ準備できます：`@classmethod prepare()`に置き、`prepared()`で読み取ります。親がそれを一度計算し、各ワーカーがpickleをロードします。

毎回 `jobs=` を渡さずに済ませるには、環境変数を設定します：`export RTM_JOBS=auto`（または `RTM_JOBS=4`）。以降そのシェル内の `fast_record_scene` はすべてこれに従います。明示的な引数が優先され、変数が設定されていても `jobs=1` で単一パスを強制できます。解釈できない値は無視され、レンダリングは失敗しません。

単一パスは Python 1 コア＋エンコーダ（16 コア機で約 3 コア）しか使わないため、**マルチコアを使えるのは並列化だけ**です。1080 フレームのシーンで実測：単一パス 14.0 s / 3.4 コア、`RTM_JOBS=auto` で 8.9 s / 8.5 コア。

> `jobs=N` が描画する**フレーム**は単一パス（`jobs=None`）と一致します（240・1080 フレーム、updater 付きのシーンで検証済み）。ただし 2 つの `.mp4` はバイト単位では一致しません。各ワーカーが自分のセグメントを個別にエンコードし、`-c copy` で連結するため、各セグメントは IDR から始まり、x264 の再構成がわずかに異なります。レンダラーが一致しているか判断するには、可逆エンコード（`crf=0`、再構成が入力そのもの）で比較してください（コマンドは `tests/README.md`）。各アニメーションの `finish()` 副作用に依存するシーンは引き続き `jobs=None` を推奨します。

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # numpy/dicts/listsのみ

    def construct(self):
        data = prepared()                      # 録画外ではNone
        world = shared_prepare("world-v3", build_world)   # これも一度だけ
```

`prepared()`はシーンが直接実行される（レコーダーがない）場合は`None`を返すので、シーンがスタンドアロンでも動作する必要がある場合はフォールバックを用意してください。`shared_prepare(key, builder, version=...)`は、クラスメソッドへの再構築が不便な場合のための小規模なクロスプロセスキャッシュです。ビルダーの入力が変わったら`version`を上げてください。

#### サンプル: `scene`（クラス / インスタンス / 引数なし呼び出し可能オブジェクト）

同じシーンを3つの異なる渡し方で3回録画します：クラスを渡す（RTMが自らインスタンスを構築し`setup()`+`construct()`を実行）、インスタンスを渡す、引数を取らない関数を渡す。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   # 渡し方: クラス / インスタンス / 引数なし呼び出し可能オブジェクト

    def construct(self):
        win = MLWindow(960, 540)   # RTMウィンドウを作成
        win.scene = self   # "self"という名前のmanimウィンドウを"win"という名前のRTMウィンドウにバインド
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   # 画面上に現在の渡し方を表示
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # 青い正方形
        self.add(label)   # ラベルをシーンに追加
        win.play(Create(sq), run_time=0.8)   # 正方形を描画
        win.play(sq.animate.scale(1.2), run_time=0.6)   # 正方形を拡大
        win.play(Wait(0.5))   # 0.5秒待機
        win.close()   # RTMウィンドウを閉じる


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   # 同じシーン、インスタンス形式に変更


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   # 同じシーン、引数なし呼び出し可能オブジェクト形式に変更


def run_callable():
    SceneFormCallable().construct()   # 引数なし呼び出し可能オブジェクト形式: 引数を取らない関数で、シーンを最後まで実行する


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   # クラス: 最も一般的な形式
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   # インスタンス: 自分で構築して渡す
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   # 引数なし呼び出し可能オブジェクト: フロー全体を自分で書く
```

このコードの動作：3つのサブクラスはラベルを`scene = class` / `scene = instance` / `scene = callable`に変更するだけで、シーンの内容はまったく同じです。その後3つの`fast_record_scene`呼び出しで**クラス、インスタンス、引数なし呼び出し可能オブジェクト**の3形式で録画し、生成された3つのクリップが動画の3つのパネルに対応します。

クラスを渡すとRTMがインスタンスを構築し`setup()`+`construct()`を実行します。インスタンスを渡すと与えたものを実行します。関数を渡すと単に呼び出し、その内容はすべて関数次第です（サンプルでは`SceneFormCallable().construct()`です）。

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-scene_forms.mp4" controls width="560"></video>

> 注意: 引数なし呼び出し可能オブジェクトを渡す場合、RTMは`setup()`を呼び出しません。シーンが`setup()`に依存する場合（例えば`MovingCameraScene`のフレーミングボックスは`setup()`で構築されます）、クラスかインスタンスを渡すか、関数内で自分で呼び出してください。日常的にはクラスを渡すだけで十分です。

#### サンプル: `out_path`（出力パス）

`out_path`は単に「ファイルの置き場所」です：ファイルパスを直接指定し、存在しないサブディレクトリは自動的に作成され、`media_dir`のディレクトリテンプレート設定は通りません。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # RTMウィンドウを作成
        win.scene = self   # "self"という名前のmanimウィンドウを"win"という名前のRTMウィンドウにバインド
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   # 出力パスを画面に表示
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # 青い正方形
        self.add(label)   # ラベルをシーンに追加
        win.play(Create(sq), run_time=0.8)   # 正方形を描画
        win.play(sq.animate.scale(1.2), run_time=0.6)   # 正方形を拡大
        win.play(Wait(0.5))   # 0.5秒待機
        win.close()   # RTMウィンドウを閉じる


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   # out_pathはファイルパスを直接指定し、サブディレクトリは自動的に作成される
```

このコードの動作：シーン内容は前のサンプルと同じですが、呼び出しに`out_path="clips/demo.mp4"`を指定しています。出力は`clips/`サブディレクトリ内の`demo.mp4`に直接保存され、`clips/`が存在しなければ自動的に作成されます。

ページに埋め込まれた動画はこのファイルそのものです（命名規則に従い最終的に`../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4`として公開）。

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4" controls width="560"></video>

> 注意:
>
> - `out_path`を渡さない場合、デフォルトで`~/Downloads/output.mp4`に書き込まれ、うっかりデスクトップのダウンロードフォルダをいっぱいにしがちです。毎回明示的にパスを指定することをお勧めします。
> - マルチウィンドウシーンでは2番目のウィンドウは`xxx_part2.mp4`と書かれます。自分で付けたファイル名と衝突しないようにしてください。

#### サンプル: `fps`（フレームレート、60のみ）

同じシーンが`fps=30`と`fps=60`を要求してそれぞれ1つのクリップを録画します：30の要求は強制的に60に修正されヒントが表示され、2つのクリップのフレーム数と長さはまったく同じです。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   # 要求フレームレート: 60に変更すると強制修正は発生しない

    def construct(self):
        win = MLWindow(960, 540)   # RTMウィンドウを作成
        win.scene = self   # "self"という名前のmanimウィンドウを"win"という名前のRTMウィンドウにバインド
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   # 要求フレームレートを画面に表示
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # 青い正方形
        self.add(label)   # ラベルをシーンに追加
        win.play(Create(sq), run_time=0.8)   # 正方形を描画
        win.play(sq.animate.scale(1.2), run_time=0.6)   # 正方形を拡大
        win.play(Wait(0.5))   # 0.5秒待機
        win.close()   # RTMウィンドウを閉じる


class FpsDemo60(FpsDemo):
    FPS = 60   # 同じシーン、60fpsを要求


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   # fps=30: "[rtm] forcing 60 fps"と表示され、その後もレンダリングされる
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   # fps=60: ヒントは表示されない
```

このコードの動作：2つのクリップの唯一の違いは呼び出しの`fps=30` / `fps=60`です（シーンはラベルに数値を表示するだけです）。

`fps=30`の実行はコンソールに`[rtm] forcing 60 fps: RTM supports high quality only (asked for 30)`と表示し、その後も60fpsでクリップを生成します。したがって動画内では2つのクリップはそれぞれ114フレーム / 1.90秒で、フレームごとに完全に一致し、ラベルのテキストだけが異なります。

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-fps-60.mp4" controls width="560"></video>

> 注意: 30fpsのクリップが欲しい場合は、まず60fpsでレンダリングし、その後`ffmpeg -i in.mp4 -r 30 out.mp4`で変換してください。`fps=30`を直接指定してもヒントが1行表示されるだけです。`MLWindow`の`w`/`h`も同様で、1920×1080以外の要求は強制修正されます（次のセクションに実映像があります）。

#### サンプル: `count_only` / `segment` / `overwrite` / `cleanup` / `verbose`（クリップなし）

これら5つのパラメータは「録画するか、どこに録画するか、上書きするか、一時ディレクトリを保持するか、出力するか」を変更します。画面内容はまったく同じです（動画が生成されないこともあります）。そのためコードと計測された出力のみを示し、動画はありません。以下のプローブはデモスクリプトにあります。`python 05-RTM-Record-and-Window-Options.py probes`を実行して再現してください：

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   # count_only: フレーム数のみカウントし、キャプチャやファイルなし
    print("count_only return value: ", result)   # out_pathは通常どおり返されるが、ファイルはディスクに存在しない
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   # segment: フレーム範囲でBMPディレクトリを出力、MP4ではない
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   # cleanup=False: この実行の一時出力を保持
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   # overwrite=False: 対象が既に存在するとエラー
    except FileExistsError as exc:
        print("overwrite=False error: ", exc)   # FileExistsError: target already exists
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   # verbose=False: 進捗行を表示しない
```

計測された出力（順に）：

| 引数 | 計測された動作 |
| --- | --- |
| `count_only=True` | `[FastRecord] Count: 114 frames`と表示し、ファイルは書き込まれない。戻り値の`files`は空のリスト |
| `segment=(0, 30)` | `[FastRecord] BMP mode (0, 30)`と`[FastRecord] BMP: 30 frames in ...`を表示。ディレクトリには`frame_000000.bmp`〜`frame_000029.bmp`が含まれる |
| `cleanup=False` | この実行の一時出力がその場に残る（デフォルトではそれのみ削除され、共有キャッシュは常に残る） |
| `overwrite=False` | 対象が既に存在すると`FileExistsError: target already exists: ... (pass overwrite=True to replace it)`を送出 |
| `verbose=False` | `[record] window #1 -> ...` / `[FastRecord] ...`のような進捗行を表示しない |

> 注意:
>
> - `segment`は**BMPシーケンス**（非圧縮、ディスク容量を大きく消費）を出力します。フレーム単位のツールチェーンに接続する場合に使用してください。単に「このアニメーションが何フレームか」を知りたい場合は`count_only=True`が最速です。
> - `overwrite=False`の保護はファイルの存在のみを確認し、内容は比較しません。バッチスクリプトでの上書き防止に適しています。

### `record_scene(...)`（ライブ可視ウィンドウ録画）

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| 引数 | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `scene` | `Scene` クラス / インスタンス / 引数なし呼び出し可能オブジェクト | —（必須） | 実行するシーン。3つの形式は`fast_record_scene`と同じ |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | 出力`.mp4`ファイルパス、上記と同じ |
| `fps` | `int` | `60` | キャプチャフレームレート（バックグラウンドスレッドがこのレートでウィンドウを取得）。同様に60のみサポート |
| `overwrite` | `bool` | `True` | `fast_record_scene`と同じ |
| `cleanup` | `bool` | `True` | `fast_record_scene`と同じ |
| `verbose` | `bool` | `True` | `fast_record_scene`と同じ |

`fast_record_scene`との唯一の違いは1点です：**ウィンドウが可視である必要がある**こと。アニメーションはリアルタイムで再生され、バックグラウンドスレッドが画面を取得しながら見ます（内部では`win.start_record(...)` ... `win.stop_record()`）。人に見せながらレンダリングする場合に適しています。バッチクリップ生成には`fast_record_scene`の方がはるかに高速です。

#### サンプル: `record_scene`

同じアニメーションをライブ録画で行います：可視ウィンドウがポップアップし、壁時計の時間で最後まで再生され、バックグラウンドスレッドが画面をキャプチャしてmp4を合成します。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # RTMウィンドウを作成
        win.scene = self   # "self"という名前のmanimウィンドウを"win"という名前のRTMウィンドウにバインド
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   # ライブ録画: ウィンドウが可視
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # 青い正方形
        self.add(label)   # ラベルをシーンに追加
        win.play(Create(sq), run_time=0.8)   # 正方形を描画
        win.play(sq.animate.scale(1.2), run_time=0.6)   # 正方形を拡大
        win.play(Wait(0.5))   # 0.5秒待機
        win.close()   # RTMウィンドウを閉じる


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   # ライブ可視ウィンドウ録画: ウィンドウをポップアップし、リアルタイムで実行
```

このコードの動作：シーン内容は以前と同じです（ラベルは`record_scene = live window`に変更）。しかし録画は`record_scene`を経由します。ウィンドウが実際にポップアップしてアニメーションを最後まで再生するのが見え、コンソールには`[Record] Recording to ... at 60 fps`と表示され、最後に`Captured N frames in X.Xs (... fps), encoding ...`と報告されます。

出力動画のタイミングは実際の再生に一致します。

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-record_scene.mp4" controls width="560"></video>

> 注意: ライブ録画の**フレーム数はオフラインレンダリングと一致する保証はありません**。壁時計に従い（ウィンドウの起動・終了時間を含む）、キャプチャ速度もマシン性能に制限されます（このマシンでは約6.5フレーム/秒のキャプチャが計測されました。クリップは実際の長さに合わせて60fpsに再配置されるため、映像はややカクつきますがリズムは正しいです：130フレーム / 2.17秒、オフラインの114フレーム / 1.90秒と比較）。
>
> フレーム単位で再現可能な出力が必要な場合は`fast_record_scene`を使用してください。

### `MLWindow(w, h, hidden)`（ウィンドウとフレーム）

```python
def __init__(self, w=None, h=None, hidden=None, *, fps=None, device=None):
```

| 引数 | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `w` | `int` | `1920` | ウィンドウ/フレームバッファの幅 = RTMの「解像度」。**1920のみ指定可能**: それ以外を渡すと`[rtm] forcing 1920x1080`と表示され強制修正される |
| `h` | `int` | `1080` | ウィンドウ/フレームバッファの高さ、上記と同じ |
| `hidden` | `bool \| None` | `None` → クラス属性`_hidden_default`に従う | **指定可能**: `True`（非表示ウィンドウとして構築） / `False` / `None`（デフォルトに従う）。通常は直接渡さない: `fast_record_scene(hidden=...)`が既に設定している |

**強制仕様**: フレームは`1920×1080`のみサポート（`MLWindow.SUPPORTED_WIDTH/HEIGHT`）、フレームレートは`60`のみサポート（`SUPPORTED_FPS`）。他の値を渡してもエラーにはならず、強制修正されてヒントが表示されます。したがって`MLWindow(960, 540)`が`[rtm] forcing 1920x1080`と表示するのは**正常**であり、変更の必要はありません。

ウィンドウ作成後、`win.scene = self`でmanimシーンをバインドし、`win.play(...)`で再生を駆動し、`win.close()`で終了します（**録画ヘルパーでラップされている場合**、途中でエンコードも終了します：`record._AutoRecord`は実際の`MLWindow.close()`の前に`_finish_fast_record()` / `stop_record()`を実行します。このページの`enable_fast_record`セクションを参照）。

#### サンプル: `w` / `h` / `hidden`（強く関連するパラメータ群）

2つのクリップはそれぞれ異なるウィンドウパラメータセット（960×540 非表示 / 3840×2160 可視）を要求し、出力画像はフレームごとに完全に同一です。サイズ要求は強制修正され、可視性はデスクトップ上にウィンドウがポップアップするかどうかにのみ影響します。

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)"   # ウィンドウパラメータ: サイズ + 非表示かどうか
    W, H = 960, 540   # ウィンドウサイズ: 他の値は1920x1080に強制修正される

    def construct(self):
        win = MLWindow(self.W, self.H)   # RTMウィンドウを作成: "w" / "h"はまさにこの2つのパラメータ
        win.scene = self   # "self"という名前のmanimウィンドウを"win"という名前のRTMウィンドウにバインド
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   # このウィンドウパラメータセットを画面に表示
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # 青い正方形
        self.add(label)   # ラベルをシーンに追加
        win.play(Create(sq), run_time=0.8)   # 正方形を描画
        win.play(sq.animate.scale(1.2), run_time=0.6)   # 正方形を拡大
        win.play(Wait(0.5))   # 0.5秒待機
        win.close()   # RTMウィンドウを閉じる


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   # 4K + 可視ウィンドウを要求: それでも1920x1080に強制修正される
    W, H = 1080, 1080   # 4Kサイズ: 強制修正ヒントをトリガーするためだけに使用


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   # hidden=True: ウィンドウは表示されない
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   # hidden=False: レンダリング中にウィンドウを表示
```

このコードの動作：`MLWindowDemo`はラベルに`MLWindow(960, 540)`要求を表示し、`MLWindowBig`は`MLWindow(3840, 2160)`を要求します。2つの録画はそれぞれ`hidden=True`（ポップアップなし）と`hidden=False`（ポップアップあり）を使用します。

コンソールにはそれぞれ1回強制修正ヒントが表示されます。動画内では2つのクリップはラベルのテキスト以外は完全に同じです。540pの要求は1080pになり、4Kの要求も1080pになり、ウィンドウがポップアップするかどうかは画像に影響しません。

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-540.mp4" controls width="560"></video>

> 注意:
>
> - 解像度を調整しようとするのはやめてください。RTMは単一の1920×1080@60出力のみです（ソースに`SUPPORTED_WIDTH/HEIGHT/FPS`としてハードコードされており、小さなウィンドウでは解像度関連のバグが隠れるためです）。低解像度が欲しい場合は、レンダリング後にffmpegでダウンスケールしてください。
> - `hidden=False`ではウィンドウがフォーカスを奪い、録画後に自動的に閉じます。

### `MLWindow.set_post(...)`（ブルーム / トーンマップ）

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

このウィンドウのネイティブポストパスを有効にします。すべて任意であり、省略したパラメータは現在の値を維持します。

| 引数 | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False`にするとコピーとすべてのポストパスをスキップし、画像はポストなし経路とまったく同じになる |
| `bloom` | `float` | `0.6` | ぼかしたハイライトをどれだけ加えるか（`0`でグロー無効） |
| `threshold` | `float` | `0.82` | ピクセルが明るいパスに供給される輝度のしきい値 |
| `knee` | `float` | `0.12` | `threshold`周辺のソフトニー幅 |
| `exposure` | `float` | `1.0` | トーンカーブ前の乗数 |
| `radius` | `float` | `1.6` | 半解像度テクセルでのぼかし半径 |
| `tonemap` | `str` | `"none"` | `"none"`、`"aces"`、`"reinhard"`のいずれか |

```python
class BloomDemo(Scene):
    def construct(self):
        win = MLWindow()
        win.scene = self
        win.set_post(bloom=0.9, threshold=0.65, tonemap="aces")
        self.add(Circle(radius=1.2, color=WHITE, fill_opacity=1, stroke_width=0))
        win.play(Wait(1.0))
        win.close()
```

注意:

- パスはシーン解決後、読み出し/提示前に実行されるため、`win.screenshot(...)`、`fast_record_scene`、`record_scene`すべてに含まれます。
- `set_post(bloom=0, tonemap="none")`はポストをオフにした場合とピクセル単位で同一です。
- `tonemap="aces"`は実際のグレードです（白255が約204になり、中間調が持ち上がります）。既に明るいシーンで使用する場合は`exposure`で補正してください。`"none"`はベース画像を変更せず、グローのみ追加します。
- コストはフル解像度コピー1回とクォーター解像度パスで、1080pで計測したところフレーム時間のノイズ内に収まります。
- コードなしでも：`RTM_POST=1`（または`RTM_POST=aces`）で全ウィンドウに有効化。`RTM_POST_BLOOM`、`RTM_POST_THRESHOLD`、`RTM_POST_KNEE`、`RTM_POST_EXPOSURE`、`RTM_POST_RADIUS`、`RTM_POST_TONEMAP`で値を上書きできます。

### `MLWindow.enable_fast_record(...)`（低レベル録画エントリポイント）

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True, count_only=False):
```

| 引数 | 型 | 既定値 | 説明 |
| --- | --- | --- | --- |
| `path` | `str` | —（必須） | MP4出力パス（パイプモード）、または`segment`モードではBMPフレームディレクトリ |
| `fps` | `int` | `60` | フレームレート。60以外は`SUPPORTED_FPS`に強制されヒントが表示される |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → BMPディレクトリモード |
| `hidden` | `bool` | `True` | ウィンドウを隠す（win32では`ShowWindow(SW_HIDE)`） |
| `count_only` | `bool` | `False` | フレーム数のみカウント: キャプチャもGPUレンダリングもしない |

`fast_record_scene`内部では、`MLWindow`作成後にまさにこれが呼ばれます。**エンコードの終了処理は、`fast_record_scene` / `record_scene`がインストールする`record._AutoRecord`によってラップされた`close`が行います。それはまず`_finish_fast_record()`（または`stop_record()`）を呼び、その後実際の`MLWindow.close()`を実行します**（`record.py:181-186`, `window/recording.py:217-221`）。

日常的には`fast_record_scene`で十分です。この層はウィンドウを直接制御する必要がある場合にのみ使用してください。ライブ録画の低レベル版は`win.start_record(path, fps=60)` ... `win.stop_record()`です（このペアは`record_scene`が使用します）。

このセクションにはクリップはありません。各パラメータは`fast_record_scene`と名前と意味を共有しており、画面上の効果は上記の対応するサンプルにあります。

> 注意: この層を直接使用する場合、終了処理は自分で行う必要があります。`MLWindow.close()`自体は**録画エンコードの終了処理を行いません**。**`enable_fast_record(...)` + `win.close()`を手動で呼んでも終了しません**。内部の`win._finish_fast_record()`（内部API、通常のシーンでは不要）を呼ぶ必要があります。忘れると（`fast_record_scene`経由の場合、`win.close()`を忘れることになります）ffmpegパイプが閉じられず、動画が不完全または存在しません。
>
> また、`segment`モードで書き込まれるBMPファイル名は`frame_000000.bmp`から始まります。必要に応じてソートしてください。

**まとめ**：クリップを生成するには3つのこと—シーンを`fast_record_scene`に渡す（可視ウィンドウが欲しい場合は`record_scene`）、ファイルを`out_path`に指定する、フレームは`MLWindow`の1920×1080と認識する。フレームレートは60のみで、他の`config`/コマンドライン習慣はすべて捨てる必要があります。

背景色は唯一配線されているconfigキーです。[01-品質と出力](01-品質と出力.md)を参照してください。

クリップ状況：`scene_forms` 342フレーム / 5.70秒、`out_path` 114フレーム / 1.90秒、`fps` 228フレーム / 3.80秒、`mlwindow` 228フレーム / 3.80秒フレーム単位で一致、`record_scene` 130フレーム / 2.17秒。

---

関連: [01-品質と出力](01-品質と出力.md) | [03-パスとウィンドウ](03-パスとウィンドウ.md) | [04-ManimCE-CLI-チートシート-RTM-では非サポート](04-ManimCE-CLI-チートシート-RTM-では非サポート.md)