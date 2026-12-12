# RTM-Wiki（繁體中文手冊）

> **此譯本落後一個修訂。** 輸出格式（預設 1920×1080@60，可設 320–7680 px / 1–240 fps）等新內容以簡體 [zh_CN](../zh_CN/README.md) 與原始碼為準。

Real-Time-Manim（RTM）的繁體中文使用手冊快照：**123 頁**、9 個章節、**351 條**樣例成片。

每個 API 一節，每節配一條樣例視頻；參數表裏寫清"能填什麼 / 不建議填什麼 / 不生效的原因"。

## 目錄結構

```
RTM-Wiki/
└─ zh_HK/
   ├─ README.md          ← 本文件（總覽）
   ├─ 00-新手入門/         6 頁   下載與安裝、快速開始、三種錄製方法、ManimCE/ManimGL 用户指南、使用 LLM 與 Agent
   ├─ 01-場景與相機/      17 頁   場景生命週期、播放、專用場景、相機、config
   ├─ 02-Mobject通用/     16 頁   構造與容器、擺放、測量、變形、樣式、複製、更新器
   ├─ 03-動畫/             32 頁   創建擦除、淡入淡出、變換、強調、生長、移動旋轉、編排、文字數字
   ├─ 04-圖形與文本/       23 頁   幾何、線箭頭、多邊形、標註、布爾、樣式、Text/LaTeX/Typst/矩陣/表格/圖片
   ├─ 05-座標系與圖表/     14 頁   數軸、Axes、換算、網格、曲線、面積、極座標、BarChart、刻度
   ├─ 06-三維/              5 頁   三維基本體、表面、多面體、工具函數
   ├─ 07-圖論與向量場/      4 頁   Graph/DiGraph、向量場、流線
   └─ 08-工具/              6 頁   顏色、速率函數、方向常量、向量與幾何工具
```

每章內：

```
<章>/README.md             該章索引（頁面列表 + 每頁樣例視頻與源碼入口）
<章>/<頁>.md               正文（標題 + 導語 + 每函數一節：簽名 / 參數表 / 樣例代碼 / 視頻 / 提醒）
../zh_CN/<章>/assets/RTM output    該章樣例成片（頁面裏嵌的就是這些 mp4）
<章>/assets/RTM code/      生成這些成片的 demo 腳本（頁面代碼塊與它逐字一致）
```

## 怎麼讀

1. 先看對應章的 `README.md`，按需點進具體頁面；
2. 頁面結構固定：**一個函數（或一組參數）一節**，節內有簽名、參數表、完整樣例代碼、樣例視頻、可選提醒；
3. 參數表裏：`能填` = 可用取值；`不建議` = 能填但別填；`不接線 / 未接線` = RTM 不會讀它（替代寫法在説明裏）；
4. 視頻只為演示參數效果，判讀以參數表和"這段代碼在做什麼"的文字為準。

## 怎麼跑出樣例

樣例腳本只依賴 RTM 本身（`fast_record_scene` 離線渲染，無需窗口）：

```powershell
# 單頁：渲染該頁全部樣例並拼成頁面裏的視頻（輸出到 ../zh_CN/<章>/assets/RTM output）
python "...\RTM-Wiki\zh_CN\04-图形与文本\assets\RTM code\12-数字与变量.py"

# 只渲染其中一條
python "...\RTM-Wiki\zh_CN\04-图形与文本\assets\RTM code\12-数字与变量.py"
```

- 輸出固定 **1920×1080@60**（腳本里寫 `MLWindow(960, 540)` 會被糾正並打印一行提示，屬正常）；
- 跑腳本需要 `PYTHONPATH` 指向 real-time-manim 倉庫根目錄（或直接在該倉庫裏運行）；
- 每頁的 `<video>` 都在 `../zh_CN/<章>/assets/RTM output` 下，文件名形如 `<頁名>-<樣例名>.mp4`。

## 緩存（三層，清理方式各不相同）

| 緩存 | 位置 | 省掉什麼 | 怎麼清 |
| --- | --- | --- | --- |
| LaTeX / Typst 公式 | `media/Tex`（+ `tex_cache/`） | 重新編譯公式 | `clear_tex_cache()`（`dry_run=True` 只預覽） |
| 文本 → SVG（Pango） | `media/texts/<hash>.svg` | 重新排版，約 2 ms/條 | `clear_media()` |
| 解析後的 SVG → mobject | 進程內存 `SVG_HASH_TO_MOB_MAP` | `svgelements` 解析 + 每個字形建一個 VMobject，4–20 ms/條 | 進程結束自動釋放；單個 `Text(use_svg_cache=False)` 可退出 |

```python
from real_time_manim import (
    restore_tex_cache, save_tex_cache, clear_tex_cache, clear_media,
)

restore_tex_cache("tex_cache")   # 渲染前：把保存的公式 SVG 放回 media/Tex
save_tex_cache("tex_cache")      # 渲染後：把新編譯的公式存起來
clear_tex_cache()                # 清 media/Tex 與 tex_cache/（dry_run=True 預覽）
clear_media()                    # 清整個 media/，包括 media/texts
```

- **`clear_tex_cache()` 不碰 `media/texts`**：文本 SVG 要用 `clear_media()`。
- `fast_record_scene(..., cleanup=True)` 是默認值，只刪本次運行的臨時輸出（videos、images、
  partial movies、sections、logs）；共享的 `media/Tex` 和 `media/texts` 緩存會保留，並在下次
  渲染複用。要連本次臨時輸出也保留，傳 `cleanup=False`。
- 文本文件的 hash 含內容與樣式（字體、字號、顏色、`t2c`、行距、連字），紅字和藍字是兩個文件。
- 內存緩存為 FIFO、上限 256 條，且從同一字符串的**第二次**構建才開始寫入；重複標籤構造約快 2.5 倍，`DecimalNumber` 的每個新值都不會被拖慢。

