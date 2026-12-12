# RTM-Wiki (한국어 매뉴얼)

> **이 번역은 한 리비전 뒤처져 있습니다.** 출력 형식(기본 1920×1080@60, 320–7680 px / 1–240 fps 설정 가능) 같은 최신 내용은 영어판 [en_US](../en_US/README.md)과 소스 트리가 기준입니다.

Real-Time-Manim (RTM)의 한국어 매뉴얼 스냅샷: **123페이지**, 9개 챕터, **351**개의 예제 클립.

모든 API는 각각의 섹션을 가지며, 각 섹션에는 예제 비디오가 있습니다. 매개변수 표에는 "전달할 수 있는 값 / 전달하지 말아야 할 값 / 효과가 없는 이유"가 명시되어 있습니다.

## 레이아웃

```
RTM-Wiki/
└─ ko_KR/
   ├─ README.md          ← 이 파일 (개요)
   ├─ 00-시작하기/           6페이지   설치, 빠른 시작, 녹화 방법, ManimCE/ManimGL 사용자 가이드, LLM 및 에이전트
   ├─ 01-씬과-카메라/       17페이지   씬 수명 주기, play, 특수 씬, 카메라, config
   ├─ 02-Mobject/                 16페이지   생성 및 컨테이너, 위치 지정, 측정, 변환, 스타일, 복사, 업데이터
   ├─ 03-애니메이션/               32페이지   생성/제거, 페이드, 변환, 강조, 성장, 이동/회전, 합성, 텍스트와 숫자
   ├─ 04-도형과-텍스트/          23페이지   기하, 선과 화살표, 다각형, 주석, 부울, 스타일, Text/LaTeX/Typst/행렬/표/이미지
   ├─ 05-좌표와-그래프/    14페이지   수직선, Axes, 변환, 그리드, 곡선, 영역, 극좌표, BarChart, 눈금
   ├─ 06-3차원/         5페이지   3D 기본체, 곡면, 다면체, 유틸리티
   ├─ 07-그래프와-벡터장/  4페이지   Graph/DiGraph, 벡터장, 유선
   └─ 08-유틸리티/                 6페이지   색상, rate function, 방향 상수, 벡터 및 기하 유틸리티
```

챕터 내부:

```
<chapter>/README.md             챕터 인덱스 (페이지 목록 + 각 페이지의 예제 클립 및 소스 진입점)
<chapter>/<page>.md             페이지 (제목 + 소개 + 함수별 섹션: 시그니처 / 매개변수 표 / 예제 코드 / 비디오 / 참고 사항)
../en_US/<chapter>/assets/RTM output    챕터의 예제 클립 (페이지에 포함된 mp4 파일)
<chapter>/assets/RTM code/      해당 클립을 생성하는 데모 스크립트 (페이지의 코드 블록과 단어 하나까지 일치)
```

## 읽는 방법

1. 챕터의 `README.md`부터 시작한 다음 필요한 페이지로 들어가세요;
2. 모든 페이지는 고정된 형식을 가집니다: **함수(또는 매개변수 그룹)당 하나의 섹션**으로, 시그니처, 매개변수 표, 완전한 예제 코드, 예제 비디오와 선택적 참고 사항을 포함합니다;
3. 매개변수 표에서: **채울 수 있음** = 사용 가능한 값; **채우지 마세요** = 동작하지만 설정하면 망가짐; **연결되지 않음** = RTM이 그 키를 읽지 않음(대안은 설명에 적힘);
4. 비디오는 매개변수의 효과만 보여줍니다. 매개변수 표와 "이 코드가 하는 일" 문장이 기준입니다.

## 예제 생성 방법

예제 스크립트는 RTM 자체에만 의존합니다 (`fast_record_scene`은 오프라인으로 렌더링하며 창이 필요하지 않습니다):

```powershell
# 한 페이지: 페이지의 모든 예제를 렌더링하고 페이지 비디오로 연결합니다 (../en_US/<chapter>/assets/RTM output에 기록됨)
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py"

# 단일 예제 렌더링
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py" decimal
```

- 출력은 **1920×1080@60**으로 고정되어 있습니다 (`MLWindow(960, 540)`을 작성하는 스크립트는 수정되고 알림이 인쇄됩니다. 이는 예상된 동작입니다);
- 스크립트를 실행하려면 `PYTHONPATH`가 real-time-manim 저장소 루트를 가리켜야 합니다 (또는 해당 저장소 내부에서 실행해야 합니다);
- 모든 페이지의 `<video>`는 `../en_US/<chapter>/assets/RTM output` 아래에 있으며, 이름은 `<page>-<sample>.mp4`입니다.

## 캐시 (세 개의 계층, 다르게 정리됨)

| 캐시 | 위치 | 저장하는 것 | 정리 방법 |
| --- | --- | --- | --- |
| LaTeX / Typst 수식 | `media/Tex` (+ `tex_cache/`) | 수식 재컴파일 | `clear_tex_cache()` (미리 보려면 `dry_run=True`) |
| 텍스트 → SVG (Pango) | `media/texts/<hash>.svg` | Pango 레이아웃 재실행, 문자열당 약 2ms | `clear_media()` |
| 파싱된 SVG → mobjects | 프로세스 메모리 (`SVG_HASH_TO_MOB_MAP`) | `svgelements` 파싱 + 글리프당 하나의 VMobject, 문자열당 4–20ms | 프로세스 종료; `Text(use_svg_cache=False)`로 객체별로 비활성화 |

```python
from real_time_manim import (
    restore_tex_cache, save_tex_cache, clear_tex_cache, clear_media,
)

restore_tex_cache("tex_cache")   # 이전: 저장된 수식 SVG를 media/Tex로 다시 넣음
save_tex_cache("tex_cache")      # 이후: 새로 컴파일된 수식을 유지
clear_tex_cache()                # media/Tex 및 tex_cache/ 삭제 (미리 보려면 dry_run=True)
clear_media()                    # media/texts를 포함한 전체 media/ 트리 삭제
```

- **`clear_tex_cache()`는 `media/texts`를 건드리지 않습니다** — 텍스트 SVG는 `clear_media()`가 필요합니다.
- `fast_record_scene(..., cleanup=True)`가 기본값이며 이번 실행의 임시 출력(비디오, 이미지, 부분 무비, 섹션, 로그)만 제거합니다. 공유 `media/Tex` 및 `media/texts` 캐시는 유지되어 다음 렌더링에서 재사용됩니다. 이번 실행의 임시 출력도 유지하려면 `cleanup=False`를 전달하세요.
- 텍스트 해시는 내용 **및** 스타일(글꼴, 크기, 색상, `t2c`, 줄 간격, 합자)을 포함하므로 빨간색과 파란색 사본은 서로 다른 파일입니다.
- 메모리 내 계층은 FIFO로 최대 256개 항목을 보관하며 문자열의 **두 번째** 빌드부터만 저장합니다. 반복되는 레이블은 약 2.5배 빠르게 생성되지만, 새로운 `DecimalNumber` 값은 영향을 받지 않습니다.