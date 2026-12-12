# RTM-Wiki（日本語マニュアル）

> **この翻訳は 1 リビジョン遅れています。** 出力フォーマット（既定 1920×1080@60、320–7680 px / 1–240 fps まで設定可）などの新しい記述は英語版 [en_US](../en_US/README.md) とソースツリーが正です。

Real-Time-Manim (RTM) の日本語マニュアルスナップショット: **123 ページ**、9 章、**351** 個のサンプルクリップ。

各 API は独自のセクションを持ち、それぞれにサンプル動画があります。引数表には「渡してよいもの / 渡すべきでないもの / 効果がない理由」が明記されています。

## レイアウト

```
RTM-Wiki/
└─ ja_JP/
   ├─ README.md          ← このファイル（概要）
   ├─ 00-はじめに/           6 ページ   インストール、クイックスタート、録画方法、ManimCE/ManimGL ユーザーガイド、LLM とエージェント
   ├─ 01-シーンとカメラ/       17 ページ   シーンのライフサイクル、play、特殊シーン、カメラ、config
   ├─ 02-Mobject/                 16 ページ   構築とコンテナ、配置、測定、トランスフォーム、スタイル、コピー、アップデータ
   ├─ 03-アニメーション/               32 ページ   作成/削除、フェード、トランスフォーム、強調、成長、移動/回転、合成、テキストと数値
   ├─ 04-図形とテキスト/          23 ページ   ジオメトリ、線と矢印、多角形、注釈、ブール演算、スタイル、Text/LaTeX/Typst/行列/表/画像
   ├─ 05-座標系とグラフ/    14 ページ   数直線、Axes、変換、グリッド、曲線、面積、極座標、BarChart、目盛り
   ├─ 06-三次元/         5 ページ   3D プリミティブ、曲面、多面体、ユーティリティ
   ├─ 07-グラフとベクトル場/  4 ページ   Graph/DiGraph、ベクトル場、流線
   └─ 08-ユーティリティ/                 6 ページ   色、速度関数、方向定数、ベクトル/ジオメトリユーティリティ
```

章の内部:

```
<chapter>/README.md             章のインデックス（ページ一覧 + 各ページのサンプルクリップとソースのエントリポイント）
<chapter>/<page>.md             ページ（タイトル + 導入 + 関数ごとに 1 セクション: シグネチャ / 引数表 / サンプルコード / 動画 / 注意）
../en_US/<chapter>/assets/RTM output    章のサンプルクリップ（ページに埋め込まれた mp4）
<chapter>/assets/RTM code/      これらのクリップを生成するデモスクリプト（ページのコードブロックは一字一句一致）
```

## 読み方

1. 章の `README.md` から始め、必要なページに進みます。
2. 各ページは固定の形です: **関数（または引数グループ）ごとに 1 セクション**で、シグネチャ、引数表、完全なサンプルコード、サンプル動画、任意の注意が含まれます。
3. 引数表では: **入力できます** = 使える値; **入力しないでください** = 効くが設定すると壊れる; **配線されていません** = RTM はそのキーを読み取らない（説明に代替の書き方が示されている）。
4. 動画はその引数の効果を示すだけです。引数表と「このコードの動作」の説明が基準です。

## サンプルの生成方法

サンプルスクリプトは RTM 自体にのみ依存します（`fast_record_scene` はオフラインでレンダリングし、ウィンドウは不要です）。

```powershell
# 1 ページ: ページ上のすべてのサンプルをレンダリングし、ページ動画に連結（../en_US/<chapter>/assets/RTM output に出力）
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py"

# 単一のサンプルをレンダリング
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py" decimal
```

- 出力は **1920×1080@60** に固定されます（`MLWindow(960, 540)` を書いたスクリプトは修正され、通知が表示されます。これは想定どおりです）。
- スクリプトの実行には、`PYTHONPATH` が real-time-manim リポジトリのルートを指している必要があります（またはそのリポジトリ内から実行します）。
- 各ページの `<video>` は `../en_US/<chapter>/assets/RTM output` の下にあり、名前は `<page>-<sample>.mp4` です。

## キャッシュ（3 層、クリア方法が異なる）

| キャッシュ | 場所 | 保存内容 | クリア方法 |
| --- | --- | --- | --- |
| LaTeX / Typst 数式 | `media/Tex`（+ `tex_cache/`） | 数式の再コンパイル | `clear_tex_cache()`（`dry_run=True` でプレビュー） |
| テキスト → SVG（Pango） | `media/texts/<hash>.svg` | Pango レイアウトの再実行、文字列ごとに約 2 ms | `clear_media()` |
| パース済み SVG → mobject | プロセスメモリ（`SVG_HASH_TO_MOB_MAP`） | `svgelements` のパース + グリフごとに 1 つの VMobject、文字列ごとに 4～20 ms | プロセス終了時まで。オブジェクトごとに `Text(use_svg_cache=False)` で無効化 |

```python
from real_time_manim import (
    restore_tex_cache, save_tex_cache, clear_tex_cache, clear_media,
)

restore_tex_cache("tex_cache")   # 前: 保存した数式 SVG を media/Tex に戻す
save_tex_cache("tex_cache")      # 後: 新しくコンパイルした数式を保持する
clear_tex_cache()                # media/Tex と tex_cache/ を消去（dry_run=True でプレビュー）
clear_media()                    # media/texts を含む media/ ツリー全体を消去
```

- **`clear_tex_cache()` は `media/texts` には触れません**。テキスト SVG には `clear_media()` が必要です。
- `fast_record_scene(..., cleanup=True)` が既定で、その実行の一時出力（動画、画像、部分ムービー、セクション、ログ）だけを削除します。共有 `media/Tex` と `media/texts` キャッシュは残り、次回のレンダリングで再利用されます。この実行の一時出力も保持するには `cleanup=False` を渡します。
- テキストハッシュは内容**と**スタイル（フォント、サイズ、色、`t2c`、行間、合字）を対象とするため、赤いコピーと青いコピーは別ファイルになります。
- メモリ内レイヤーは FIFO で 256 エントリに制限され、文字列の **2 回目** のビルドからのみ保存します。同じラベルを繰り返すと約 2.5 倍速く構築され、新しい `DecimalNumber` 値には影響しません。