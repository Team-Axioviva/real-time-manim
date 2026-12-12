# ManimCE 命令行速查（RTM 不支持）

RTM **沒有命令行**：不裝 `manim` CLI 那套旗標，畫幅由 `MLWindow(w, h)` 決定、輸出由 `fast_record_scene` / `record_scene` 的 `out_path` / `fps` 決定。

本頁是全 wiki 唯一放 ManimCE 內容的地方，把 `manim [選項] 文件名.py [場景名 ...]` 的旗標逐條速查，並給 RTM 的等價做法——所有旗標對 RTM 一律（不存在）。

## 參數

### 渲染主參數（RTM 無 CLI）

| 參數 | 類型 | 默認值 | 説明 |
| --- | --- | --- | --- |
| `-ql` | 檔位 | — | 低畫質 854×480 @ 15 FPS。RTM 等價：沒有——固定 1920×1080@60 |
| `-qm` | 檔位 | — | 中畫質 1280×720 @ 30 FPS。RTM 等價：同上 |
| `-qh` | 檔位 | 默認 | 高畫質 1920×1080 @ 60 FPS。RTM 的固定輸出就是這一檔 |
| `-qp` | 檔位 | — | 生產畫質 2560×1440 @ 60 FPS。RTM 等價：同上 |
| `-qk` | 檔位 | — | 4K 3840×2160 @ 60 FPS。RTM 等價：同上 |
| `-r, --resolution W,H` | `W,H` | 取自 `manim.cfg` | 自定義分辨率（`W;H`、`W,H`、`W-H` 均可）。RTM 等價：`MLWindow(w, h)`，只能 1920×1080 |
| `--fps, --frame_rate F` | `float` | `60` | 自定義幀率。RTM 等價：`fast_record_scene(fps=...)`，只能 60 |
| `--format [png\|gif\|mp4\|webm\|mov]` | 枚舉 | `mp4` | 輸出格式（`png`=只出圖）。RTM：只出 mp4；逐幀出圖用 `segment=(...)` |
| `-o, --output_file 名稱` | `str` | 自動命名 | 指定輸出文件名。RTM 等價：`out_path="my_video.mp4"` |
| `--media_dir 路徑` | 路徑 | `./media` | 視頻/LaTeX 等所有產物的根目錄。RTM 等價：`out_path` 直接給文件路徑 |
| `-s, --save_last_frame` | 標誌 | 關 | 只渲染並保存最後一幀 PNG（不產視頻）。RTM 等價：`segment=(n, n+1)` 導 BMP |
| `-n, --from_animation_number start[;end]` | `int` | `0` | 從第 `start` 個 `play` 開始渲染；分隔符 `;` `,` `-` 都行（shell 裏 `;` 要加引號，寫 `3;7` 或 `3-7`）。RTM：自己註釋/刪掉前面的 `win.play(...)` |
| `-a, --write_all` | 標誌 | 關 | 渲染腳本里的全部場景。RTM：自己在腳本里逐個調用 |
| `--save_sections` | 標誌 | 關 | 按 `next_section` 另存每段視頻。RTM：拆成多個場景分別錄 |
| `--renderer [cairo\|opengl]` | 枚舉 | `cairo` | 選擇渲染器。RTM：自己的 Vulkan 渲染器，沒得選 |
| `--disable_caching` | 標誌 | 關 | 關閉片段緩存。RTM：本來就沒有緩存 |
| `--flush_cache` | 標誌 | 關 | 刪除所有已緩存的片段。RTM：同上 |
| `--seed N` | `int` | 未設 | 隨機種子。RTM 等價：`Scene` 構造參數 `random_seed=...` |
| `-t, --transparent` | 標誌 | 關 | 透明背景（輸出 `.mov`/`.webm`）。RTM：輸出永遠不透明 |
| `-g, --save_pngs` | 標誌 | 關 | 逐幀存 PNG（**已棄用**，用 `--format png`）。RTM：`segment=(...)` 導 BMP |
| `-i, --save_as_gif` | 標誌 | 關 | 存 GIF（**已棄用**，用 `--format gif`）。RTM：不出 GIF |
| `--dry_run` | 標誌 | 關 | 只跑流程不寫文件、不開窗口。RTM 等價：`count_only=True`（只數幀） |

### 全局 / 輸出 / 易用性旗標與子命令（RTM 無 CLI）

| 參數 | 類型 | 默認值 | 説明 |
| --- | --- | --- | --- |
| `-c, --config_file 路徑` | 路徑 | 無 | 指定配置文件（**注意**：背景色沒有 `-c` 旗標）。RTM：不讀配置文件 |
| `-v, --verbosity` | 枚舉 | `INFO` | 日誌級別 `DEBUG/INFO/WARNING/ERROR/CRITICAL`。RTM 等價：`verbose=...` |
| `--progress_bar` | 枚舉 | `display` | 進度條 `display` / `leave`（渲染後保留）/ `none`（不顯示）。RTM：只打一行 `[FastRecord] Saved: ...` |
| `-p, --preview` | 標誌 | 關 | 渲染完用播放器打開（OpenGL 為實時預覽窗口）。RTM 等價：`hidden=False` 或 `record_scene` |
| `-f, --show_in_file_browser` | 標誌 | 關 | 在文件管理器裏顯示輸出文件 |
| `--custom_folders` | 標誌 | 關 | 使用配置文件 `[custom_folders]` 的目錄結構 |
| `--log_dir 路徑` | 路徑 | — | 日誌目錄。RTM：不寫日誌文件 |
| `--log_to_file` | 標誌 | 關 | 把日誌寫文件。RTM：同上 |
| `--tex_template 路徑` | 路徑 | 默認模板 | 自定義 LaTeX 模板。RTM 側入口是 `config.tex_template` / `config.tex_template_file`（**實際生效**，2026-10-17 實測，見 [03-路徑與窗口](03-路徑與窗口.md)），只是沒有命令行旗標 |
| `--notify_outdated_version / --silent` | 標誌 | 開 | 是否提示新版本 |
| `--no_latex_cleanup` | 標誌 | 關 | 保留 LaTeX 中間文件。RTM 錄製時不會刪 `media/Tex`；要清掉用 `clear_tex_cache()` |
| `--enable_gui` | 標誌 | 關 | OpenGL GUI 面板 |
| `--gui_location x,y` | `x,y` | `0,0` | GUI 面板位置 |
| `--fullscreen` | 標誌 | 關 | 窗口全屏 |
| `--force_window` | 標誌 | 關 | 強制開窗口。RTM 等價：`hidden=False` |
| `--enable_wireframe` | 標誌 | 關 | OpenGL 線框調試 |
| `--jupyter` | 標誌 | 關 | Jupyter magic 用（不立即渲染） |
| `--preview_command 命令` | `str` | 無 | 自定義預覽命令 |

其它子命令（全部不支持）：**`manim cfg`** 管理 `manim.cfg`（`write`/`show`/`export -d 目錄`）；**`manim init`** 腳手架（`project`/`scene`）；**`manim plugins -l`** 列出插件；**`manim checkhealth`** 安裝體檢。

> 提醒：這張表在 RTM 裏不是「填了不生效」，而是**根本沒有這些入口**——`manim` 命令**只有另外安裝了 ManimCE 的環境**才有（RTM 本身不提供：`real_time_manim/manim/` 刪掉了 `cli/` 與 `__main__.py`，`pyproject.toml` 也沒有 console script）。
>
> 只裝 RTM 時裝不出 `manim` 命令；另裝 ManimCE 後它照樣能跑，只是渲出來的是 CE 畫面。想用 RTM 渲，就寫 Python 腳本調 `fast_record_scene` / `record_scene`。兩邊的畫面對比可以看 `../../../zh_CN/01-场景与相机/配置/assets/README.md`。

### manim 命令 ↔ RTM 調用

下面兩條樣例把最常用的對照畫了出來。命令行照抄可用：

```bash
# ManimCE：命令行渲染
manim -qh -o my_video --fps 60 scene.py Hello
```

```python
# RTM：函數調用（同樣的效果）
from real_time_manim.record import fast_record_scene
fast_record_scene(Hello, out_path="my_video.mp4", fps=60)
```

#### 樣例：畫質檔位 `-q`

五個檔位和 RTM 的固定檔位上屏對照：ManimCE 可以在 854×480@15 到 4K@60 之間挑，RTM 只有 1920×1080@60 一檔。

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class QualityTiersDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #創建一個 RTM 窗口
        win.scene = self   #將名為 “self” 的 manim 窗口，綁定給名為 “win” 的 RTM 窗口
        rows = VGroup(
            Text("-ql    854x480 @ 15", font_size=32, color=GREY_B),
            Text("-qm    1280x720 @ 30", font_size=32, color=GREY_B),
            Text("-qh    1920x1080 @ 60", font_size=32, color=YELLOW),
            Text("-qp    2560x1440 @ 60", font_size=32, color=GREY_B),
            Text("-qk    3840x2160 @ 60", font_size=32, color=GREY_B),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)   #五檔畫質從上到下排好
        note = Text("RTM: no tiers - size and fps are explicit", font_size=34,
                    color=ORANGE).to_edge(DOWN, buff=0.7)   #RTM 只有這一檔
        self.add(rows)   #把五檔畫質放進場景
        win.play(FadeIn(rows, shift=UP * 0.2), run_time=0.8)   #五檔畫質淡入
        win.play(Write(note), run_time=0.7)   #寫出 RTM 的固定檔位
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 窗口
```

這段代碼在做什麼：把 `-ql` 到 `-qk` 五個畫質檔位（分辨率 @ 幀率）排成一列淡入上屏，`-qh` 高亮標黃——它就是 RTM 的固定輸出檔；最後在畫面底部寫出「RTM = 1920x1080 @ 60 only」。

看這條視頻記住一件事就夠了：**RTM 不分檔**，傳什麼尺寸/幀率都會被強制糾正成 1080p60（強制提示的實拍見 [05-RTM的錄製與窗口參數](05-RTM的錄製與窗口參數.md) 的 `MLWindow` 樣例）。

<video src="../../../zh_CN/01-场景与相机/配置/assets/RTM output/04-ManimCE命令行速查-quality_tiers.mp4" controls width="560"></video>

> 提醒：`-q` 檔位和 `--fps` 在 RTM 裏沒有任何入口；你在 `MLWindow(w, h)` 或 `fast_record_scene(fps=...)` 裏填的值只起到「觸發一行強制提示」的作用。想要低清預覽快點出片，只能渲完用 ffmpeg 縮。

#### 樣例：命令行 ↔ RTM 調用

一條 ManimCE 命令和它的 RTM 等價調用上下對照：出的片子一樣，入口一個是命令行、一個是函數。

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CliEquivDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   #創建一個 RTM 窗口
        win.scene = self   #將名為 “self” 的 manim 窗口，綁定給名為 “win” 的 RTM 窗口
        cli = Text("manim -qh -o my_video --fps 60 scene.py Hello",
                   font_size=30, color=ORANGE).shift(UP * 1.2)   #ManimCE 的命令行
        same = Text("same output", font_size=26, color=GREY_B)   #兩行中間的説明
        call = Text("fast_record_scene(Hello, out_path='my_video.mp4', fps=60)",
                    font_size=30, color=GREEN).shift(DOWN * 1.2)   #RTM 的函數調用
        self.add(cli, same, call)   #把三行文字放進場景
        win.play(FadeIn(cli, shift=UP * 0.2), run_time=0.6)   #先上命令行
        win.play(FadeIn(same), run_time=0.4)   #再上中間的説明
        win.play(FadeIn(call, shift=DOWN * 0.2), run_time=0.6)   #最後上 RTM 調用
        win.play(Wait(0.5))   #進行 0.5s 的等待
        win.close()   #關閉 RTM 窗口
```

這段代碼在做什麼：三行文字依次淡入——上面是 ManimCE 的完整命令 `manim -qh -o my_video --fps 60 scene.py Hello`，中間一行 "same output" 説明兩者出片相同，下面是 RTM 的等價調用 `fast_record_scene(Hello, out_path='my_video.mp4', fps=60)`。

記憶點：命令行裏的 `-o 名稱` 對應 `out_path`、`--fps` 對應 `fps`、文件名/場景名的位置參數對應函數的第一個參數。

<video src="../../../zh_CN/01-场景与相机/配置/assets/RTM output/04-ManimCE命令行速查-cli_equiv.mp4" controls width="560"></video>

> 提醒：`fast_record_scene` 的第二參數直接就是**文件路徑**（帶 `.mp4`），不是命令行那種「不帶擴展名的名字」；場景參數可以是類、實例或無參可調用（見 [05-RTM的錄製與窗口參數](05-RTM的錄製與窗口參數.md) 的 `scene` 樣例）。

**總結**：ManimCE 的命令行旗標在 RTM 裏全部不存在；畫質固定 1080p60、輸出由 `out_path`/`fps` 兩個參數給、想看效果用 `hidden=False` 或 `record_scene`。

真要跑 ManimCE 的命令行（比如只為出低清草稿），先另裝 ManimCE（`pip install "real-time-manim[test]"` 或 `pip install manim`），之後 `manim` 命令照常用——只是那不是 RTM 的畫面。

兩條樣例兩引擎逐像素一致（120 幀 / 2.00s、126 幀 / 2.10s）。

---

相關：[01-畫質與輸出](01-畫質與輸出.md) ｜ [03-路徑與窗口](03-路徑與窗口.md) ｜ [05-RTM 的錄製與窗口參數](05-RTM的錄製與窗口參數.md)
