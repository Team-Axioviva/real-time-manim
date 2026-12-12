> [English](10-LLMs-Txt-Strategy) · [简体中文](ZH-10-LLMs-Txt-Strategy) · [繁體中文](TW-10-LLMs-Txt-Strategy) · **日本語** · [한국어](KO-10-LLMs-Txt-Strategy) · [हिन्दी](HI-10-LLMs-Txt-Strategy) · [Español](ES-10-LLMs-Txt-Strategy) · [Português](PT-10-LLMs-Txt-Strategy) · [Français](FR-10-LLMs-Txt-Strategy) · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

> このページは `llms.txt` の古い版（37〜48 行）を説明しています。現在は 66 行で、`llms-full.txt` と `python -m real_time_manim` の入口が加わりました。英語版 [English](10-LLMs-Txt-Strategy) とソースツリーが正です。

# 10 llms.txt の戦略

`llms.txt` は 37 行、3 KB。書きながら対照している検証基準は単純です：**このファイルだけ読んだ agent は、何も読んでいない agent とは違うコードを書く。** このページはそのファイルを 1 行ずつ分解して、どんな経験を先に手渡しているかを見ていきます。

## サマリー節を節ごとに

blockquote は 1 文、中に 6 つの事実。それぞれの節が入っている理由は、それが無い時に agent が書き間違えたからです。

| `llms.txt` 中の節 | 読んだ agent の動作 | 何を防いでいるか |
| --- | --- | --- |
| "drives ManimCE's own Mobject/Animation model" | RTM 専用の等価物を探さず、ManimCE の図形・アニメーション・色をそのまま流用する | API を発明する、または RTM を別語彙の fork と思い込む |
| "live 1920x1080@60 window" | 解像度やフレームレートを指定しなくなる | `MLWindow(960, 540)` と書いて `[rtm] forcing 1920x1080` で返される |
| "1.9–2.8x faster MP4 recording" | 録画を正常経路として扱い、約束ではなくレンジで引用する | 「10 倍速い」と言い張る、または高そうだからレコーダーを避ける |
| "O(1) frame seeking" | 1 フレーム欲しさに映画を丸ごと描かない。`FrameServer` を手に取る | 240 フレーム目を見るために 300 フレーム描画する |
| "MathTex via an in-process Typst backend" | LaTeX なしで `MathTex` を書き、`Tex` だけが要ることを知っている | TeX Live の無いマシンで数式を一切書かない |
| "A Python library (no manim CLI); import `real_time_manim`, never `import manim` first" | スクリプトから `fast_record_scene(...)` を呼ぶ。最初に RTM を import する | `manim` をシェルで叩く、または先に `manim` を import してクラス同一性を分裂させる |

その後ろの 2 文は事実ではなくルーティングです：3 つのドキュメントのうち次どれを開くか、優先順位（**ソースツリー > `RTM-Wiki/zh_CN/` > 翻訳**）、バグ報告の置き場所（最小の実行可能 `Scene` 付き issue、wiki の誤りは issue ではなく PR）。

## agent が持ち出すもの

読んで 1 回、マニュアルの 1 ページも開く前に、次の振る舞いを持つようになっています：

1. **import 順** — `import real_time_manim` が先。先に `import manim` すると同梱コピーが黙って置き換わります。
2. **CLI は無い** — エントリポイントは関数：`fast_record_scene`、`record_scene`、`FrameServer`、`FramePreview`、`MLWindow`、`Timeline`。
3. **シーンの形** — `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`。後者が必須で、`atexit` はフォールバックにすぎません。
4. **出力固定** — 1920×1080 @ 60 fps。他の値を頼むと表示付きで修正されます。
5. **レコーダーは 2 つ、契約も 2 通** — `fast_record_scene` は非表示でフレーム正確。`record_scene` はウィンドウ表示で実時間サンプリング。
6. **スチールは安い** — `FrameServer.save_frame(t, path)` は約 10 ms で 1 瞬を描く。`FramePreview` はスクラブ用で書き出し用ではありません。
7. **LaTeX 無し数式** — `MathTex` は同梱 Typst 経路。`Tex` には TeX 導入が要ります。
8. **ffmpeg 必須** — 動画には必要で、同梱はしていません。
9. **プロセスに 1 ウィンドウ** — 並列は `jobs=N`（プロセス）で、スレッドではありません。
10. **次はどこを見るか** — 制約とファイルマップは `RTM-Wiki/agent/README.md`、それから 1 つのドメインファイル、最後にコード。

1〜9 は「読まないと 200 行のエラー出力で学ぶ」kind の落とし穴、10 はこのファイルがマニュアルでなく索引である理由です。

## 20 行

各行は `- [Title](path): 名詞句`。名詞句は**中に何があるかのメニュー**で、文ではありません。1 回の fetch を費やす価値があるか判定できれば十分です。

| # | 節 | エントリ | 指先 | agent の得るもの |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | エージェント wiki（ここから） | `RTM-Wiki/agent/README.md` | 事実・ハード制約・エントリポイント・ファイルマップ・読み順 |
| 2 | Documentation | 実行モデル | `RTM-Wiki/agent/runtime.md` | インストール、`MLWindow`、レコーダー、`Timeline` |
| 3 | Documentation | シーンとカメラ | `RTM-Wiki/agent/scene-camera.md` | シーンライフサイクル、`play`/`wait`、カメラ、config |
| 4 | Documentation | 定型集 | `RTM-Wiki/agent/patterns.md` | 動く `construct()` スケルトン |
| 5 | Documentation | スタイル仕様 | `RTM-Wiki/agent/style.md` | 実測の 3b1b 値と、その元の変数表 |
| 6 | Documentation | 落とし穴・エラー目録 | `RTM-Wiki/agent/gotchas.md` | エラー → 原因 → 対処 |
| 7 | Documentation | 人間用マニュアル（zh_CN） | `RTM-Wiki/zh_CN/README.md` | 144 ページ。事実の出どころ |
| 8 | Documentation | 人間用マニュアル（en_US） | `RTM-Wiki/en_US/README.md` | 同じマニュアルの英語版 |
| 9 | Documentation | ソースレベル解説 | この GitHub wiki | 10 章の内部構造ツアー |
| 10 | Getting Started | インストール | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip、MoltenVK、ffmpeg、Typst extra |
| 11 | Getting Started | クイックスタート | `…/02-Quickstart.md` | 最初のシーン、ライブウィンドウ、最初の MP4 |
| 12 | Getting Started | 録画方法 | `…/03-Recording-Methods.md` | fast と live の別、`FrameServer`、`FramePreview` |
| 13 | Getting Started | ManimCE ユーザー向け | `…/04-ManimCE-Users-Guide.md` | 既存 manim コードの移植 |
| 14 | Getting Started | ManimGL ユーザー向け | `…/05-ManimGL-Users-Guide.md` | ManimGL からの移植 |
| 15 | Building Videos | クイックスタート | `…/02-Quickstart.md` | 標準のシーン形、もう 1 回 |
| 16 | Building Videos | 定型集 | `RTM-Wiki/agent/patterns.md` | スケルトン、もう 1 回 |
| 17 | Building Videos | シーンとカメラ | `RTM-Wiki/agent/scene-camera.md` | play 文法、sections、サブキャプション |
| 18 | Building Videos | MP4 録画 | `RTM-Wiki/agent/runtime.md` | 実行モードとレコーダー API |
| 19 | Reporting Issues | issue テンプレート | `.github/ISSUE_TEMPLATE/` | 5 種。正しいものを選び、全部埋める |
| 20 | Reporting Issues | agent の issue ガイダンス | `AGENTS.md` | 最小再現、環境情報、`gh` コマンド |

意図的な重複が 2 か所：`Quickstart`、`patterns`、`scene-camera` は "Getting Started"/"Documentation" と "Building Videos" の両方に載っています。このファイルは上から読むのではなくタスクで当てるので、同じ指先が答えられるタスクの下に複数出るのは許します。

## 書かれ方のスタイル

- **穴を先に、機能を後に。** 禁止形で書かれている節は 1 つだけ、黙って挙動を壊すやつです：*"never `import manim` first"*。
- **形容詞でなく数字。** `1.9–2.8x`、`1920x1080@60`、`O(1)` — 範囲であって「爆速」ではありません。
- **コロンのあとは名詞句。** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` はメニュー。文を書くのはマニュアルの方です。
- **動作は命令形。** "Start with the agent-facing condensed reference"、"pick the right one and fill it fully"。
- **行は必ず開ける先に着地。** リーダーが 1 fetch で開けないものを説明する行はありません。
- **文言は 1 種だけ。** agent 向けテキストは英語のみ。だから正しく保つべき文は 1 つで済みます。

## 意図的に入れていないもの

- **API シグネチャとパラメータ表** — `RTM-Wiki/agent/*.md` の仕事。ここに複製すると、ズレる第 2 の出どころが増えます。
- **144 ページの各ページ要約** — マニュアル自身の目次の仕事。
- **変更履歴・ベンチ・宣伝** — agent の書くコードを 1 つも変えないもの。
- **翻訳** — 保つ文言が 1 種で済むように。

## 壊れ方は：ズレ、切断ではなく

ジェネレータも CI チェックもありません。ファイル中の全パスは解決できること（死リンクは索引なしより悪い。agent が推測に落ちる）。しかし**文**は陳腐化します：Linux バックエンドが入った時、サマリーは「Windows 10+/macOS」のままで、誰かが読んで直すまで置かれていました。保守ルールは 1 つだけ大事です — **プラットフォーム表・エントリポイント・ハード制約が変わったら、サマリーは同じコミットで変わる。**

ページ追加は 1 行の追加。リネームはその 1 行を同じコミットで編集する。ファイルの他は何も動きません。

## 限界

- これは索引で仕様書ではありません。`llms.txt` と `real_time_manim/` が食い違ったら、コードが正しい。
- モデルがリンクを追えることを前提にしています。取得できないモデルに渡るのはサマリーだけ。だから最初に壊れる 6 つの事実をサマリーに載せています。
- 節の見出しはこのリポジトリの形（1 パッケージ、1 マニュアル、1 凝縮リファレンス）に合っています。他のプロジェクトがコピーすべきは見出しでなく考え方です。

> ここが指す凝縮リファレンスの展開は [02 実行モデル](JA-02-Runtime-Model)、名を挙げた録画契約の中身は [06 録画と並列](JA-06-Recording) に。
