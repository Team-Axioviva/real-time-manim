# ManimCE CLI 치트 시트 (RTM에서는 지원하지 않음)

RTM에는 **명령줄이 없습니다**: `manim` CLI의 플래그를 설치하지 않으며, 프레임은 `MLWindow(w, h)`로, 출력은 `fast_record_scene` / `record_scene`의 `out_path` / `fps`로 결정됩니다.

이 페이지는 위키 전체에서 ManimCE 내용을 담고 있는 유일한 곳입니다. `manim [options] file.py [scene names ...]`의 플래그를 항목별로 살펴보고 RTM의 대응 방법을 제시합니다 — RTM에서는 모든 플래그가 일괄적으로 (존재하지 않습니다).

## 매개변수

### 주요 렌더링 매개변수 (RTM에는 CLI가 없음)

| 매개변수 | 타입 | 기본값 | 설명 |
| --- | --- | --- | --- |
| `-ql` | tier | — | 저화질 854×480 @ 15 FPS. RTM 대응: 없음 — 1920×1080@60으로 고정 |
| `-qm` | tier | — | 중간 화질 1280×720 @ 30 FPS. RTM 대응: 위와 동일 |
| `-qh` | tier | default | 고화질 1920×1080 @ 60 FPS. RTM의 고정 출력이 정확히 이 등급 |
| `-qp` | tier | — | 프로덕션 화질 2560×1440 @ 60 FPS. RTM 대응: 위와 동일 |
| `-qk` | tier | — | 4K 3840×2160 @ 60 FPS. RTM 대응: 위와 동일 |
| `-r, --resolution W,H` | `W,H` | `manim.cfg`에서 가져옴 | 사용자 지정 해상도 (`W;H`, `W,H`, `W-H` 모두 동작). RTM 대응: `MLWindow(w, h)`, 1920×1080만 가능 |
| `--fps, --frame_rate F` | `float` | `60` | 사용자 지정 프레임 레이트. RTM 대응: `fast_record_scene(fps=...)`, 60만 가능 |
| `--format [png\|gif\|mp4\|webm\|mov]` | enum | `mp4` | 출력 형식 (`png` = 이미지만). RTM: mp4만 가능하며, 프레임별 이미지는 `segment=(...)` 사용 |
| `-o, --output_file name` | `str` | 자동 명명 | 출력 파일 이름 지정. RTM 대응: `out_path="my_video.mp4"` |
| `--media_dir path` | path | `./media` | 비디오/LaTeX 등 모든 산출물의 루트 디렉터리. RTM 대응: `out_path`가 파일 경로를 직접 지정 |
| `-s, --save_last_frame` | flag | off | 마지막 프레임만 PNG로 렌더링 및 저장 (비디오 없음). RTM 대응: `segment=(n, n+1)`로 BMP 내보내기 |
| `-n, --from_animation_number start[;end]` | `int` | `0` | `start`번째 `play`부터 렌더링 시작. 구분자 `;` `,` `-` 모두 동작 (셸에서는 `;`에 따옴표가 필요하므로 `3;7` 또는 `3-7`로 작성). RTM: 앞의 `win.play(...)`를 직접 주석 처리하거나 삭제 |
| `-a, --write_all` | flag | off | 스크립트의 모든 씬을 렌더링. RTM: 스크립트에서 직접 하나씩 호출 |
| `--save_sections` | flag | off | `next_section`을 통해 각 섹션을 별도 비디오로 저장. RTM: 여러 씬으로 나누어 각각 녹화 |
| `--renderer [cairo\|opengl]` | enum | `cairo` | 렌더러 선택. RTM: 자체 Vulkan 렌더러, 선택 불가 |
| `--disable_caching` | flag | off | 부분 캐시 비활성화. RTM: 애초에 캐시가 없음 |
| `--flush_cache` | flag | off | 캐시된 모든 부분 영상 삭제. RTM: 위와 동일 |
| `--seed N` | `int` | 설정 안 함 | 난수 시드. RTM 대응: `Scene` 생성자 매개변수 `random_seed=...` |
| `-t, --transparent` | flag | off | 투명 배경 (출력 `.mov`/`.webm`). RTM: 출력은 항상 불투명 |
| `-g, --save_pngs` | flag | off | 프레임별 PNG 저장 (**권장하지 않음**, `--format png` 사용). RTM: `segment=(...)`로 BMP 내보내기 |
| `-i, --save_as_gif` | flag | off | GIF 저장 (**권장하지 않음**, `--format gif` 사용). RTM: GIF 출력 없음 |
| `--dry_run` | flag | off | 파일을 쓰거나 창을 열지 않고 파이프라인 실행. RTM 대응: `count_only=True` (프레임 수만 계산) |

### 전역 / 출력 / 편의 플래그 및 하위 명령 (RTM에는 CLI가 없음)

| 매개변수 | 타입 | 기본값 | 설명 |
| --- | --- | --- | --- |
| `-c, --config_file path` | path | 없음 | config 파일 지정 (**참고**: 배경색용 `-c` 플래그는 없음). RTM: config 파일을 읽지 않음 |
| `-v, --verbosity` | enum | `INFO` | 로그 레벨 `DEBUG/INFO/WARNING/ERROR/CRITICAL`. RTM 대응: `verbose=...` |
| `--progress_bar` | enum | `display` | 진행 표시줄 `display` / `leave` (렌더링 후 유지) / `none` (표시 안 함). RTM: 한 줄만 출력, `[FastRecord] Saved: ...` |
| `-p, --preview` | flag | off | 렌더링 후 플레이어로 열기 (OpenGL은 실시간 미리보기 창). RTM 대응: `hidden=False` 또는 `record_scene` |
| `-f, --show_in_file_browser` | flag | off | 파일 관리자에서 출력 파일 표시 |
| `--custom_folders` | flag | off | config 파일의 `[custom_folders]`에 따른 디렉터리 구조 사용 |
| `--log_dir path` | path | — | 로그 디렉터리. RTM: 로그 파일을 작성하지 않음 |
| `--log_to_file` | flag | off | 로그를 파일에 기록. RTM: 위와 동일 |
| `--tex_template path` | path | 기본 템플릿 | 사용자 지정 LaTeX 템플릿. RTM 쪽 진입점은 `config.tex_template` / `config.tex_template_file` (**실제로 동작함**, 2026-10-17 측정, [03-경로와-창](03-경로와-창.md) 참조), 다만 명령줄 플래그는 없음 |
| `--notify_outdated_version / --silent` | flag | on | 새 버전 알림 여부 |
| `--no_latex_cleanup` | flag | off | LaTeX 중간 파일 유지. RTM은 녹화 중 `media/Tex`를 삭제하지 않으므로 `clear_tex_cache()`로 비워야 함 |
| `--enable_gui` | flag | off | OpenGL GUI 패널 |
| `--gui_location x,y` | `x,y` | `0,0` | GUI 패널 위치 |
| `--fullscreen` | flag | off | 창 전체 화면 |
| `--force_window` | flag | off | 창 강제 열기. RTM 대응: `hidden=False` |
| `--enable_wireframe` | flag | off | OpenGL 와이어프레임 디버그 |
| `--jupyter` | flag | off | Jupyter 매직용 (즉시 렌더링하지 않음) |
| `--preview_command command` | `str` | 없음 | 사용자 지정 미리보기 명령 |

그 밖의 하위 명령 (모두 미지원): **`manim cfg`**는 `manim.cfg`를 관리하고 (`write`/`show`/`export -d directory`), **`manim init`**은 프로젝트 뼈대를 생성하며 (`project`/`scene`), **`manim plugins -l`**은 플러그인을 나열하고, **`manim checkhealth`**는 설치 상태를 점검합니다.

> 참고: RTM에서 이 표는 "채워졌지만 효과가 없는" 것이 아니라, **이러한 진입점 자체가 존재하지 않습니다** — `manim` 명령은 **ManimCE가 별도로 설치된 환경에서만** 사용할 수 있습니다 (RTM 자체는 제공하지 않습니다: `real_time_manim/manim/`에서 `cli/`와 `__main__.py`가 제거되었고, `pyproject.toml`에도 콘솔 스크립트가 없습니다).
>
> RTM만 설치한 상태에서는 `manim` 명령을 만들 수 없으며, ManimCE를 별도로 설치한 후에는 여전히 실행되지만 렌더링되는 것은 CE 화면입니다. RTM으로 렌더링하려면 `fast_record_scene` / `record_scene`을 호출하는 Python 스크립트를 작성하세요. 양쪽 화면 비교는 `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/README.md`를 참조하세요.

### manim 명령 <-> RTM 호출

아래 두 예제는 가장 자주 사용되는 대응 관계를 보여줍니다. 명령줄은 복사하여 붙여넣을 수 있습니다:

```bash
# ManimCE: 명령줄 렌더링
manim -qh -o my_video --fps 60 scene.py Hello
```

```python
# RTM: 함수 호출 (동일한 효과)
from real_time_manim.record import fast_record_scene
fast_record_scene(Hello, out_path="my_video.mp4", fps=60)
```

#### 예제: 화질 등급 `-q`

다섯 개 등급과 RTM의 고정 등급을 나란히 화면에 표시합니다: ManimCE는 854×480@15부터 4K@60까지 선택할 수 있지만, RTM은 단일 1920×1080@60 등급만 있습니다.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class QualityTiersDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # RTM 창 생성
        win.scene = self   # "self"라는 이름의 manim 창을 "win"이라는 RTM 창에 바인딩
        rows = VGroup(
            Text("-ql    854x480 @ 15", font_size=32, color=GREY_B),
            Text("-qm    1280x720 @ 30", font_size=32, color=GREY_B),
            Text("-qh    1920x1080 @ 60", font_size=32, color=YELLOW),
            Text("-qp    2560x1440 @ 60", font_size=32, color=GREY_B),
            Text("-qk    3840x2160 @ 60", font_size=32, color=GREY_B),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)   # 다섯 개 화질 등급을 위에서 아래로 배치
        note = Text("RTM: no tiers - size and fps are explicit", font_size=34,
                    color=ORANGE).to_edge(DOWN, buff=0.7)   # RTM은 이 한 등급만 존재
        self.add(rows)   # 다섯 개 화질 등급을 씬에 추가
        win.play(FadeIn(rows, shift=UP * 0.2), run_time=0.8)   # 다섯 개 화질 등급을 페이드 인
        win.play(Write(note), run_time=0.7)   # RTM의 고정 등급을 작성
        win.play(Wait(0.5))   # 0.5초 대기
        win.close()   # RTM 창 닫기
```

이 코드가 하는 일: 다섯 개 화질 등급 `-ql`부터 `-qk`(해상도 @ 프레임 레이트)까지를 한 열로 배치하고 화면에 페이드 인하며, `-qh`는 노란색으로 강조됩니다 — 이것이 RTM의 고정 출력 등급입니다. 마지막으로 화면 하단에 "RTM = 1920x1080 @ 60 only"를 작성합니다.

이 비디오에서 기억할 것은 하나면 충분합니다: **RTM에는 등급이 없습니다**; 어떤 크기/프레임 레이트를 전달하든 1080p60으로 강제 보정됩니다 (강제 안내의 실제 화면은 [05-RTM의-녹화-및-창-옵션](05-RTM의-녹화-및-창-옵션.md)의 `MLWindow` 예제를 참조하세요).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-quality_tiers.mp4" controls width="560"></video>

> 참고: `-q` 등급과 `--fps`는 RTM에서 진입점이 전혀 없습니다. `MLWindow(w, h)`나 `fast_record_scene(fps=...)`에 채우는 값은 "강제 안내 한 줄을 띄우는" 역할만 합니다. 더 빠르게 렌더링되는 저해상도 미리보기를 원한다면 유일한 방법은 렌더링 후 ffmpeg로 축소하는 것입니다.

#### 예제: 명령줄 <-> RTM 호출

ManimCE 명령과 그에 해당하는 RTM 호출을 위아래로 나란히 표시합니다: 만들어진 클립은 동일하며, 진입점만 하나는 명령줄이고 다른 하나는 함수입니다.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CliEquivDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # RTM 창 생성
        win.scene = self   # "self"라는 이름의 manim 창을 "win"이라는 RTM 창에 바인딩
        cli = Text("manim -qh -o my_video --fps 60 scene.py Hello",
                   font_size=30, color=ORANGE).shift(UP * 1.2)   # ManimCE 명령줄
        same = Text("same output", font_size=26, color=GREY_B)   # 두 줄 사이의 안내
        call = Text("fast_record_scene(Hello, out_path='my_video.mp4', fps=60)",
                    font_size=30, color=GREEN).shift(DOWN * 1.2)   # RTM 함수 호출
        self.add(cli, same, call)   # 세 줄의 텍스트를 씬에 추가
        win.play(FadeIn(cli, shift=UP * 0.2), run_time=0.6)   # 먼저 명령줄
        win.play(FadeIn(same), run_time=0.4)   # 다음으로 가운데 안내
        win.play(FadeIn(call, shift=DOWN * 0.2), run_time=0.6)   # 마지막으로 RTM 호출
        win.play(Wait(0.5))   # 0.5초 대기
        win.close()   # RTM 창 닫기
```

이 코드가 하는 일: 세 줄의 텍스트가 차례로 페이드 인됩니다 — 맨 위는 ManimCE의 전체 명령 `manim -qh -o my_video --fps 60 scene.py Hello`이고, 가운데 줄 "same output"은 둘이 같은 클립을 만든다는 뜻이며, 맨 아래는 RTM의 대응 호출 `fast_record_scene(Hello, out_path='my_video.mp4', fps=60)`입니다.

암기 요령: 명령줄의 `-o name`은 `out_path`에, `--fps`는 `fps`에 대응하며, 위치 인자인 파일 이름/씬 이름은 함수의 첫 번째 인자에 대응합니다.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-cli_equiv.mp4" controls width="560"></video>

> 참고: `fast_record_scene`의 두 번째 인자는 명령줄의 "확장자 없는 이름"이 아니라 **파일 경로** (`.mp4` 포함)입니다; 씬 인자는 클래스, 인스턴스, 또는 인자 없는 callable일 수 있습니다 ([05-RTM의-녹화-및-창-옵션](05-RTM의-녹화-및-창-옵션.md)의 `scene` 예제 참조).

**요약**: ManimCE의 명령줄 플래그는 RTM에 전혀 존재하지 않습니다. 화질은 1080p60으로 고정되고, 출력은 `out_path`/`fps` 두 인자로 지정되며, 효과를 보려면 `hidden=False` 또는 `record_scene`을 사용하세요.

정말로 ManimCE의 명령줄을 실행하고 싶다면 (가령 저해상도 초안을 얻기 위해서라면), 먼저 ManimCE를 별도로 설치하세요 (`pip install "real-time-manim[test]"` 또는 `pip install manim`). 그 후에는 `manim` 명령이 평소대로 동작합니다 — 다만 그것은 RTM의 화면이 아닙니다.

두 예제는 두 엔진에서 픽셀 단위로 동일합니다 (120 프레임 / 2.00초, 126 프레임 / 2.10초).

---

관련: [01-품질-및-출력](01-품질-및-출력.md) | [03-경로와-창](03-경로와-창.md) | [05-RTM의-녹화-및-창-옵션](05-RTM의-녹화-및-창-옵션.md)