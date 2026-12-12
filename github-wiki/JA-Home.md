> [English](Home) · [简体中文](ZH-Home) · [繁體中文](TW-Home) · **日本語** · [한국어](KO-Home) · [हिन्दी](HI-Home) · [Español](ES-Home) · [Português](PT-Home) · [Français](FR-Home) · [Deutsch](DE-Home) · [Русский](RU-Home)

> このページは翻訳です。英語版 [English](Home) とソースツリーが正です。

# RTM の仕組み

RTM（`real-time-manim`）は **ManimCE のための Vulkan 加速器によるリアルタイム描画バックエンド**であり、Manim のフォークではありません。ManimCE の `Mobject` / `Animation` データモデルをそのまま保ち、「シーンを画面へ描く」層だけを置き換えます。

処理フローは一本の線です：

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline（グローバルでシーク可能）
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  カメラ / 背景 / 描画順 / mesh
   ▼
ネイティブコマンドリスト（AddRect / AddPolygon / AddImageQuad / AddMesh...）
   │  Render_DrawScene → 頂点バッファー
   ▼
Vulkan レンダーパス
   │  mesh → painter → 画像 → ポスト
   ▼
スワップチェーン → present / 読み戻し → ffmpeg / PNG
```

## 各章

| 章 | 内容 |
| --- | --- |
| [01 概要とアーキテクチャ](JA-01-Overview) | RTM と ManimCE の役割分担、コンポーネント、実行モード、コードマップ |
| [02 実行モデル](JA-02-Runtime-Model) | `Scene` のライフサイクル、`MLWindow`、`play()`、スケジュールモード |
| [03 タイムラインとフレームアドレッシング](JA-03-Timeline) | `Timeline`、`begin/evaluate/finalize`、任意フレームの O(1) 取得 |
| [04 描画キューと順序](JA-04-Paint-Pipeline) | CE の描画順、`z_index`、3D 深度、静的レイヤー、コマンドリスト |
| [05 ネイティブ Vulkan 層](JA-05-Native-Layer) | スワップチェーン、MSAA、ネイティブパイプライン、深度、ポスト処理、読み戻し |
| [06 録画と並列](JA-06-Recording) | fast record、`FrameServer`、ffmpeg パイプ、`jobs=N`、`prepare()` |
| [07 メッシュと 3D](JA-07-Mesh-And-3D) | `MeshBatch`、`MeshMobject`、インデックス済みメッシュ、ライティング、painter の深度 |
| [08 キャッシュ・性能・制限](JA-08-Caching-and-Limits) | キャッシュの階層、性能モデル、ハードな制約、診断 |
| [09 シーンタイプ別の性能](JA-09-Performance) | ワークロード別に測った RTM と CE の加速比、最適化前後、測定手法 |
| [10 llms.txt の戦略](JA-10-LLMs-Txt-Strategy) | モデルのために書かれた唯一のファイル：構成、ルール、保守、そしてなぜ「第2のマニュアル」ではないのか |

## 知っておくべき事実

- **データモデルは ManimCE**：RTM は `setup()` / `construct()` / `tear_down()` を呼ぶだけで、`Scene.render()` は一切駆動しません。
- **出力は 1920×1080@60 に固定**、ウィンドウは 1 プロセスにつき 1 つ。
- **シーンはアドレス可能**：`FrameServer` は `construct()` を一度だけ実行し、以降の `render_frame(t)` は O(1)。
- **録画は描画と同じ経路**：`fast_record_scene` は読み戻しピクセルを ffmpeg に流すだけです。
- **ソースがドキュメント**：各章の末尾に関係ファイルを列挙しています。迷ったらコードを読んでください。

> インストール：`pip install -U real-time-manim`。macOS では追加で `brew install molten-vk`、録画には `ffmpeg` が必要です。
