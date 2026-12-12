> [English](10-LLMs-Txt-Strategy) · [简体中文](ZH-10-LLMs-Txt-Strategy) · [繁體中文](TW-10-LLMs-Txt-Strategy) · [日本語](JA-10-LLMs-Txt-Strategy) · **한국어** · [हिन्दी](HI-10-LLMs-Txt-Strategy) · [Español](ES-10-LLMs-Txt-Strategy) · [Português](PT-10-LLMs-Txt-Strategy) · [Français](FR-10-LLMs-Txt-Strategy) · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

> 이 문서는 `llms.txt`의 이전 버전(37~48줄)을 설명합니다. 현재는 66줄이며 `llms-full.txt`와 `python -m real_time_manim` 진입점이 추가되었습니다. 영어판 [English](10-LLMs-Txt-Strategy)과 소스 트리가 기준입니다.

# 10 llms.txt 전략

`llms.txt`는 37줄, 3 KB. 이 파일을 쓸 때 견준 기준은 단순합니다: **이 파일만 읽은 agent는 아무것도 안 읽은 agent와 다른 코드를 써야 한다.** 이 장은 파일을 한 줄씩 쪼개서, 어떤 경험을 미리 넘겨주는지 짚어 봅니다.

## 요약 절을 절마다

blockquote은 한 문장, 안에 사실 여섯 개. 각 절이 들어 있는 이유는, 그게 없을 때 agent가 실제로 잘못 썼기 때문입니다.

| `llms.txt`의 절 | 읽은 agent의 동작 | 막아 주는 것 |
| --- | --- | --- |
| "drives ManimCE's own Mobject/Animation model" | RTM 전용 등가물을 찾지 않고 ManimCE의 도형·애니메이션·색을 그대로 재사용 | API를 발명하거나, RTM을 별도 어휘의 fork로 착각 |
| "live 1920x1080@60 window" | 해상도나 프레임 레이트를 지정하지 않게 됨 | `MLWindow(960, 540)`를 쓰고 `[rtm] forcing 1920x1080`에 막힘 |
| "1.9–2.8x faster MP4 recording" | 녹화를 정상 경로로 취급, 약속이 아닌 구간으로 인용 | "10배 빠르다"고 주장하거나, 비싸 보입니다며 레코더를 피함 |
| "O(1) frame seeking" | 프레임 한 장이 필요하면 영화를 렌더하지 않고 `FrameServer`를 집음 | 240번 프레임을 보려고 300 프레임을 렌더 |
| "MathTex via an in-process Typst backend" | LaTeX 설치 없이 `MathTex`를 쓰고, 필요한 쪽은 `Tex`임을 알림 | TeX Live 없는 기계에서 수식을 아예 안 씀 |
| "A Python library (no manim CLI); import `real_time_manim`, never `import manim` first" | 스크립트에서 `fast_record_scene(...)`를 호출하고 RTM을 먼저 import | `manim`을 셸로 뛰우거나, `manim`을 먼저 import해 클래스 동일성을 쪼갬 |

뒤의 두 문장은 사실이 아니라 라우팅입니다: 세 문서 중 다음에 무엇을 열지, 우선순위 규칙(**소스 트리 > `RTM-Wiki/zh_CN/` > 번역**), 버그 보고서의 위치(실행 가능한 최소 `Scene`을 곁들인 issue; wiki 오류는 issue가 아니라 PR).

## agent가 읽어 가는 것

파일 한 번 읽고, 매뉴얼 페이지를 열기도 전에 이렇게 동작합니다:

1. **import 순서** — `import real_time_manim`이 먼저. `import manim`이 먼저면 동봉 사본이 몰래 교체됩니다.
2. **CLI 없음** — 진입점은 함수: `fast_record_scene`, `record_scene`, `FrameServer`, `FramePreview`, `MLWindow`, `Timeline`.
3. **씬의 골격** — `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`; 마지막 둘은 필수, `atexit`은 안전망일 뿐.
4. **출력 고정** — 1920×1080 @ 60 fps. 다른 값을 지정하면 고지되고 시정됩니다.
5. **레코더 둘, 계약도 둘** — `fast_record_scene`은 숨김에 프레임 정확, `record_scene`은 창을 띄우고 실제 시간을 샘플링.
6. **스틸은 싸다** — `FrameServer.save_frame(t, path)`는 1순간을 약 10 ms에 렌더. `FramePreview`는 스크럽용이지 내보내기용이 아닙니다.
7. **LaTeX 없는 수식** — `MathTex`는 동봉 Typst 경로. `Tex`에는 여전히 TeX가 필요.
8. **ffmpeg 필수** — 영상에 필요하고, 동봉되지는 않습니다.
9. **프로세스당 창 하나** — 병렬은 `jobs=N`(프로세스)이지 스레드가 아닙니다.
10. **다음에 볼 곳** — 제약과 파일 맵은 `RTM-Wiki/agent/README.md`, 그다음 도메인 파일 하나, 마지막에 코드.

1~9는 "안 읽으면 200줄짜리 오류 출력으로 학습당하는" 함정, 10은 이 파일이 매뉴얼이 아니라 색인인 이유.

## 스물 줄

줄마다 `- [Title](path): 명사구`입니다. 명사구는 ** 안에 무엇이 있는지 메뉴**이지 문장이 아닙니다. fetch 한 번 쓸 가치인지 판단할 정도면 충분합니다.

| # | 섹션 | 항목 | 가리키는 곳 | agent가 얻는 것 |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | 에이전트 wiki(여기서 시작) | `RTM-Wiki/agent/README.md` | 사실·하드 제약·진입점·파일 맵·읽기 순서 |
| 2 | Documentation | 런타임 | `RTM-Wiki/agent/runtime.md` | 설치, `MLWindow`, 레코더, `Timeline` |
| 3 | Documentation | 씬과 카메라 | `RTM-Wiki/agent/scene-camera.md` | 씬 생명 주기, `play`/`wait`, 카메라, config |
| 4 | Documentation | 레시피와 패턴 | `RTM-Wiki/agent/patterns.md` | 실행 가능한 `construct()` 골격 |
| 5 | Documentation | 스타일 사양 | `RTM-Wiki/agent/style.md` | 실측한 3b1b 값과 그 뒤의 편집 가능한 표 |
| 6 | Documentation | 함정과 오류 카탈로그 | `RTM-Wiki/agent/gotchas.md` | 오류 → 원인 → 해결 |
| 7 | Documentation | 인간 매뉴얼(zh_CN) | `RTM-Wiki/zh_CN/README.md` | 144페이지. 사실의 원천 |
| 8 | Documentation | 인간 매뉴얼(en_US) | `RTM-Wiki/en_US/README.md` | 같은 매뉴얼의 영어판 |
| 9 | Documentation | 소스 레벨 해설 | 이 GitHub wiki | 10장 내부 구조 투어 |
| 10 | Getting Started | 설치 | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip, MoltenVK, ffmpeg, Typst extra |
| 11 | Getting Started | 빠른 시작 | `…/02-Quickstart.md` | 첫 씬, 라이브 창, 첫 MP4 |
| 12 | Getting Started | 녹화 방법 | `…/03-Recording-Methods.md` | fast 대 live, `FrameServer`, `FramePreview` |
| 13 | Getting Started | ManimCE 사용자 안내 | `…/04-ManimCE-Users-Guide.md` | 기존 manim 코드 이식 |
| 14 | Getting Started | ManimGL 사용자 안내 | `…/05-ManimGL-Users-Guide.md` | ManimGL에서 이전 |
| 15 | Building Videos | 빠른 시작 | `…/02-Quickstart.md` | 표준 골격, 한 번 더 |
| 16 | Building Videos | 레시피와 패턴 | `RTM-Wiki/agent/patterns.md` | 골격, 한 번 더 |
| 17 | Building Videos | 씬과 카메라 | `RTM-Wiki/agent/scene-camera.md` | play 문법, sections, 서브캡션 |
| 18 | Building Videos | MP4 녹화 | `RTM-Wiki/agent/runtime.md` | 실행 모드와 레코더 API |
| 19 | Reporting Issues | issue 템플릿 | `.github/ISSUE_TEMPLATE/` | 다섯 개. 고르고 끝까지 채움 |
| 20 | Reporting Issues | agent용 issue 지침 | `AGENTS.md` | 최소 재현, 환경 정보, `gh` 명령 |

의도된 중복 두 곳: `Quickstart`, `patterns`, `scene-camera`가 "Getting Started"/"Documentation"과 "Building Videos"에 모두 실립니다. 이 파일은 위에서 아래로 읽는 게 아니라 작업으로 매칭해서 열기 때문에, 같은 대상이 답이 되는 작업 아래 여러 번 나와도 됩니다.

## 글쓰기 스타일

- **함정을 먼저, 기능을 나중.** 금지형으로 쓴 절은 하나뿐, 조용히 동작을 망치는 *"never `import manim` first"*입니다.
- **형용사 대신 숫자.** `1.9–2.8x`, `1920x1080@60`, `O(1)` — 구간이지 "엄청 빠름"이 아닙니다.
- **콜론 뒤는 명사구.** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview`는 메뉴. 문장을 쓰는 곳은 매뉴얼 쪽입니다.
- **동작은 명령형.** "Start with the agent-facing condensed reference", "pick the right one and fill it fully".
- **줄마다 열 수 있는 도착지.** 리더가 fetch 한 번으로 열 수 없는 것을 설명하는 항목은 없습니다.
- **표현은 하나.** agent 대상 텍스트는 영어뿐이라, 참으로 유지할 문장이 딱 하나입니다.

## 의도적으로 넣지 않은 것

- **API 시그니처와 매개변수 표** — `RTM-Wiki/agent/*.md`의 몫. 여기 복제하면 흔들리는 사실 원천이 하나 더 생깁니다.
- **144페이지의 쪽별 요약** — 매뉴얼 자체의 목차 일.
- **변경 내역, 벤치마크, 홍보** — agent가 쓰는 코드를 하나도 바꾸지 못하는 것들.
- **번역** — 유지할 표현을 하나로 줄이기 위해.

## 망가지는 방식: 드리프트, 끊어짐이 아니라

생성기도 CI 점검도 없습니다. 파일의 모든 경로는 해석 가능해야 하고(죽은 링크는 색인보다 나쁩니다, agent가 추측으로 후퇴하니까), 그러나 **문장**은 낡습니다. Linux 백엔드가 들어섰을 때 요약은 한동안 "Windows 10+/macOS"라고 적혀 있었다가, 누가 읽고 고칠 때까지 그대로 있었습니다. 유지보수 규칙은 하나만 중요합니다 — 플랫폼 표, 진입점, 하드 제약이 바뀌면 **요약은 같은 커밋에서** 같이 바뀝니다.

페이지 추가는 줄 추가 하나. 이름 바꾸기는 그 한 줄을 같은 커밋에서 편집. 파일의 다른 부분은 건드릴 일이 없습니다.

## 한계

- 사양서가 아니라 색인. `llms.txt`와 `real_time_manim/`가 다르면 코드가 맞습니다.
- 모델이 링크를 따라간다고 가정합니다. 파일을 가져올 수 없는 모델에게는 요약만 전달되고, 그래서 가장 먼저 망하는 사실 여섯 개를 요약에 실었습니다.
- 섹션 이름은 이 저장소 모양(패키지 하나, 매뉴얼 하나, 압축 리퍼런스 하나)에 맞췄습니다. 다른 프로젝트가 복사할 것은 제목이 아니라 아이디어입니다.

> 라우팅이 닿는 압축 리퍼런스는 [02 실행 모델](KO-02-Runtime-Model), 이름이 나온 녹화 계약의 내용은 [06 녹화와 병렬](KO-06-Recording)에.
