> [English](Home) · [简体中文](ZH-Home) · [繁體中文](TW-Home) · [日本語](JA-Home) · **한국어** · [हिन्दी](HI-Home) · [Español](ES-Home) · [Português](PT-Home) · [Français](FR-Home) · [Deutsch](DE-Home) · [Русский](RU-Home)

> 이 페이지는 번역본입니다. 영어판 [English](Home)과 소스 트리가 기준입니다.

# RTM 동작 원리

RTM(`real-time-manim`)은 **ManimCE를 위한 Vulkan 가속 실시간 렌더링 백엔드**이며, Manim 포크가 아닙니다. ManimCE의 `Mobject` / `Animation` 데이터 모델은 그대로 두고, "화를 화면에 그리는" 레이어만 교체합니다.

전체 흐름은 한 줄입니다:

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline(전역, 시크 가능)
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  카메라 / 배경 / 그리기 순서 / 메시
   ▼
네이티브 명령 리스트(AddRect / AddPolygon / AddImageQuad / AddMesh...)
   │  Render_DrawScene → 정점 버퍼
   ▼
Vulkan 렌더 패스
   │  메시 → painter → 이미지 → 포스트
   ▼
스왑체인 → present / 읽어오기 → ffmpeg / PNG
```

## 각 장

| 장 | 다룰 내용 |
| --- | --- |
| [01 개요와 구조](KO-01-Overview) | RTM과 ManimCE의 역할 분담, 컴포넌트, 실행 모드, 코드 맵 |
| [02 실행 모델](KO-02-Runtime-Model) | `Scene` 생명 주기, `MLWindow`, `play()`, 스케줄 모드 |
| [03 타임라인과 프레임 주소 지정](KO-03-Timeline) | `Timeline`, `begin/evaluate/finalize`, 임의 프레임 O(1) 접근 |
| [04 그리기 큐와 순서](KO-04-Paint-Pipeline) | CE의 그리기 순서, `z_index`, 3D 깊이, 정적 레이어, 명령 리스트 |
| [05 네이티브 Vulkan 계층](KO-05-Native-Layer) | 스왑체인, MSAA, 네이티브 파이프라인, 깊이, 포스트 처리, 읽어오기 |
| [06 녹화와 병렬](KO-06-Recording) | fast record, `FrameServer`, ffmpeg 파이프, `jobs=N`, `prepare()` |
| [07 메시와 3D](KO-07-Mesh-And-3D) | `MeshBatch`, `MeshMobject`, 인덱스 메시, 조명, painter 깊이 |
| [08 캐시·성능·한계](KO-08-Caching-and-Limits) | 캐시 계층, 성능 모델, 하드 제약, 진단 |
| [09 씬 유형별 성능](KO-09-Performance) | 워크로드별로 측정한 RTM과 CE의 배속, 최적화 전후, 측정 방법 |
| [10 llms.txt 전략](KO-10-LLMs-Txt-Strategy) | 모델을 위해 쓴 유일한 파일: 구조, 규칙, 유지보수, 그리고 두 번째 매뉴얼이 아닌 이유 |

## 알아 둘 사실

- **데이터 모델은 ManimCE**: RTM은 `setup()` / `construct()` / `tear_down()`만 호출하고, `Scene.render()`는 결코 구동하지 않습니다.
- **출력은 1920×1080@60 고정**, 창은 프로세스당 하나.
- **씬은 주소 지정 가능**: `FrameServer`는 `construct()`를 한 번만 실행하고, 이후 `render_frame(t)`는 O(1).
- **녹화는 그림 경로 공유**: `fast_record_scene`은 읽어온 픽셀을 ffmpeg에 흘려주는 것뿐입니다.
- **코드가 문서**: 각 장의 끝에 핵심 파일을 적어 둡니다. 의심스러우면 코드를 읽으세요.

> 설치: `pip install -U real-time-manim`. macOS는 `brew install molten-vk`도 필요하고, 녹화에는 `ffmpeg`가 필요합니다.
