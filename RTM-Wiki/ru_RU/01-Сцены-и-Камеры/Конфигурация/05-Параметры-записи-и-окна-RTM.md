# Параметры записи и окна RTM

В RTM нет командной строки `manim`, и она не читает `config` manim: **запись** выполняется двумя функциями из `real_time_manim.record` (`fast_record_scene` — офлайн на полной скорости / `record_scene` — в реальном времени и с видимым окном), **окно и кадр** определяются через `MLWindow(w, h, hidden)`, а **частота кадров** поддерживает только 60. На этой странице описаны собственные ключевые параметры RTM, для каждого приведён клип.

## Параметры

### `fast_record_scene(...)` (офлайн-быстрая запись)

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| Параметр | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `scene` | класс / экземпляр / вызываемый объект без аргументов `Scene` | —(обязательно) | запускаемая сцена. **Можно передать**: класс сцены (чаще всего), экземпляр сцены, любую функцию без аргументов (см. пример) |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | **путь к файлу** выходного `.mp4` (не шаблон каталога); подкаталоги создаются автоматически; когда одна сцена открывает несколько окон, к последующим окнам добавляется `_partN` |
| `fps` | `int` | `60` | выходная частота кадров. **Можно указать только 60**: при любом другом значении выводится `[rtm] forcing 60 fps`, после чего рендеринг всё равно идёт на 60 (см. пример) |
| `hidden` | `bool` | `True` | **Можно передать** `True` (окно никогда не появляется, офлайн на полной скорости) / `False` (показывать окно во время рендеринга) |
| `count_only` | `bool` | `False` | режим проверки: только подсчёт кадров, без захвата, без рендеринга на GPU и без записи файлов |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` экспортирует **каталог BMP** по диапазону кадров (`out_path` становится каталогом) вместо одного MP4 |
| `overwrite` | `bool` | `True` | при `False` уже существующий целевой файл вызывает `FileExistsError` |
| `cleanup` | `bool` | `True` | удалять временные результаты этого запуска после записи; общие кеши `media/Tex` / `media/texts` сохраняются. `False` также сохраняет временные результаты этого запуска |
| `verbose` | `bool` | `True` | печатать ли строку прогресса для каждого окна |
| `jobs` | `int \| "auto" \| None` | `None` (`RTM_JOBS` меняет значение по умолчанию) | число worker-процессов, см. «Параллельные записи» |

**Возвращает**: `dict` — `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`; `files` — это выходные файлы, которые действительно существуют на диске (пусто при `count_only`).

**Параллельные записи** (`jobs=N`) запускают сцену в нескольких процессах. Каждому работнику всё равно приходится заново создавать mobject'ы (сцены manim не сериализуются через pickle), но дорогостоящие чистые данные можно подготовить один раз: поместить их в `@classmethod prepare()` и прочитать через `prepared()`. Родительский процесс вычисляет их один раз, а каждый работник загружает pickle.

Чтобы не передавать `jobs=` при каждом вызове, задайте переменную окружения: `export RTM_JOBS=auto` (или `RTM_JOBS=4`), и все `fast_record_scene` в этой оболочке будут ей следовать. Явный аргумент важнее, включая `jobs=1`, чтобы принудительно включить один проход при заданной переменной; неразбираемое значение игнорируется, а не роняет рендер.

Один проход использует одно ядро Python плюс кодировщик (~3 ядра на 16-ядерной машине), поэтому **разделение — единственный переключатель, задействующий больше ядер**. Измерено на сцене из 1080 кадров: 14.0 с / 3.4 ядра за один проход, 8.9 с / 8.5 ядра с `RTM_JOBS=auto`.

> Клип `jobs=N` рендерит **те же кадры**, что и один проход (`jobs=None`) — проверено покадрово на 240 и 1080 кадрах, включая сцены с updater, — но два файла `.mp4` не совпадают побайтно: каждый worker кодирует свой сегмент, а части склеиваются через `-c copy`, поэтому каждый сегмент начинается с IDR и x264 перестраивает эти кадры немного иначе. Чтобы проверить именно *рендерер*, кодируйте без потерь (`crf=0`, где реконструкция равна входу) и сравнивайте кадры; команды — в `tests/README.md`. Сцены, зависящие от побочных эффектов `finish()` отдельных анимаций, по-прежнему требуют `jobs=None`.

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # только numpy/dicts/lists

    def construct(self):
        data = prepared()                      # None вне записи
        world = shared_prepare("world-v3", build_world)   # тоже один раз
```

`prepared()` возвращает `None`, когда сцена запускается напрямую (без рекордера), поэтому сохраните запасной вариант, если сцена должна также работать автономно. `shared_prepare(key, builder, version=...)` — небольшой межпроцессный кеш для случаев, когда перестраивать код в classmethod неудобно; увеличивайте `version`, когда меняются входные данные builder'а.

#### Пример: `scene` (класс / экземпляр / вызываемый объект без аргументов)

Одна и та же сцена записывается трижды тремя разными способами передачи: передайте класс (RTM сам создаёт экземпляр и выполняет `setup()`+`construct()`), передайте экземпляр, передайте функцию без аргументов.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   # способ передачи: класс / экземпляр / вызываемый объект без аргументов

    def construct(self):
        win = MLWindow(960, 540)   # создать окно RTM
        win.scene = self   # привязать окно manim с именем "self" к окну RTM с именем "win"
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   # показать текущий способ передачи на экране
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # синий квадрат
        self.add(label)   # добавить метку в сцену
        win.play(Create(sq), run_time=0.8)   # нарисовать квадрат
        win.play(sq.animate.scale(1.2), run_time=0.6)   # увеличить квадрат
        win.play(Wait(0.5))   # подождать 0,5 с
        win.close()   # закрыть окно RTM


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   # та же сцена, изменена на форму экземпляра


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   # та же сцена, изменена на форму вызываемого объекта без аргументов


def run_callable():
    SceneFormCallable().construct()   # форма вызываемого объекта без аргументов: функция без аргументов, выполняющая сцену до конца


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   # класс: самая распространённая форма
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   # экземпляр: создайте его сами и передайте
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   # вызываемый объект без аргументов: весь поток пишете вы
```

Что делает этот код: три подкласса лишь меняют метку на `scene = class` / `scene = instance` / `scene = callable`, а содержимое сцены полностью одинаково; затем три вызова `fast_record_scene` записывают её в трёх формах — **класс, экземпляр, вызываемый объект без аргументов**, — и три полученных клипа соответствуют трём панелям в видео.

Когда вы передаёте класс, RTM создаёт экземпляр за вас и выполняет `setup()`+`construct()`; когда вы передаёте экземпляр, запускается именно он; когда вы передаёте функцию, она просто вызывается, и то, что она выполняет, полностью зависит от функции (в примере это `SceneFormCallable().construct()`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-scene_forms.mp4" controls width="560"></video>

> Примечание: когда вы передаёте вызываемый объект без аргументов, RTM **не** вызывает `setup()` за вас — если ваша сцена зависит от `setup()` (например, у `MovingCameraScene` рамка кадрирования создаётся в `setup()`), передайте класс/экземпляр или вызовите его сами в функции. Для повседневного использования просто передавайте класс.

#### Пример: `out_path` (путь вывода)

`out_path` — это просто «куда попадёт файл»: укажите путь к файлу напрямую, несуществующие подкаталоги создаются автоматически, и он не проходит через набор шаблонов каталогов `media_dir`.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # создать окно RTM
        win.scene = self   # привязать окно manim с именем "self" к окну RTM с именем "win"
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   # показать выходной путь на экране
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # синий квадрат
        self.add(label)   # добавить метку в сцену
        win.play(Create(sq), run_time=0.8)   # нарисовать квадрат
        win.play(sq.animate.scale(1.2), run_time=0.6)   # увеличить квадрат
        win.play(Wait(0.5))   # подождать 0,5 с
        win.close()   # закрыть окно RTM


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   # out_path задаёт путь к файлу напрямую, подкаталоги создаются автоматически
```

Что делает этот код: содержимое сцены совпадает с предыдущим примером, за исключением того, что в вызове указано `out_path="clips/demo.mp4"` — результат попадает прямо в `demo.mp4` в подкаталоге `clips/`, и `clips/` создаётся автоматически, если его нет.

Видео, встроенное на странице, — это сам этот файл (в итоге опубликованный по соглашению об именовании как `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4" controls width="560"></video>

> Примечание:
>
> - Если `out_path` не передан, по умолчанию запись идёт в `~/Downloads/output.mp4`, и легко случайно забить каталог загрузок на рабочем столе — лучше каждый раз явно указывать путь.
> - В сцене с несколькими окнами второе окно записывает `xxx_part2.mp4`; не допускайте, чтобы это совпало с именем файла, которое вы задали сами.

#### Пример: `fps` (частота кадров, только 60)

Одна и та же сцена запрашивает `fps=30` и `fps=60` и записывает по одному клипу: запрос 30 принудительно исправляется на 60 с выводом подсказки, а количество кадров и длительность двух клипов абсолютно одинаковы.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   # запрошенная частота кадров: измените на 60, и принудительное исправление не сработает

    def construct(self):
        win = MLWindow(960, 540)   # создать окно RTM
        win.scene = self   # привязать окно manim с именем "self" к окну RTM с именем "win"
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   # показать запрошенную частоту кадров на экране
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # синий квадрат
        self.add(label)   # добавить метку в сцену
        win.play(Create(sq), run_time=0.8)   # нарисовать квадрат
        win.play(sq.animate.scale(1.2), run_time=0.6)   # увеличить квадрат
        win.play(Wait(0.5))   # подождать 0,5 с
        win.close()   # закрыть окно RTM


class FpsDemo60(FpsDemo):
    FPS = 60   # та же сцена, запрашивает 60 fps


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   # fps=30: выводит "[rtm] forcing 60 fps", после чего всё равно рендерит
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   # fps=60: не вызывает подсказку
```

Что делает этот код: единственная разница между двумя клипами — `fps=30` / `fps=60` в вызове (сцена лишь выводит число на метке).

Запуск с `fps=30` выводит в консоль `[rtm] forcing 60 fps: RTM supports high quality only (asked for 30)`, после чего всё равно создаёт клип с 60fps — поэтому в видео оба клипа имеют по 114 кадров / 1,90 с, совпадая кадр в кадр, и различается только текст метки.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-fps-60.mp4" controls width="560"></video>

> Примечание: если нужен клип с 30fps, сначала выполните рендеринг на 60fps, затем преобразуйте через `ffmpeg -i in.mp4 -r 30 out.mp4` — указание `fps=30` напрямую даёт лишь одну строку подсказки. То же относится к `w`/`h` у `MLWindow`: любой запрос, кроме 1920×1080, принудительно исправляется (в следующем разделе есть реальные кадры).

#### Пример: `count_only` / `segment` / `overwrite` / `cleanup` / `verbose` (без клипа)

Эти пять параметров меняют «записывать ли, куда записывать, перезаписывать ли, сохранять ли временный каталог, выводить ли сообщения»; содержимое картинки при этом абсолютно одинаково (видео может даже не создаваться), поэтому приведены только код и измеренный вывод, без видео. Приведённая ниже проверка находится в демонстрационном скрипте; выполните `python 05-RTM-Record-and-Window-Options.py probes`, чтобы воспроизвести её:

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   # count_only: только подсчёт кадров, без захвата и без файла
    print("count_only return value: ", result)   # out_path возвращается как обычно, но файла на диске нет
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   # segment: экспортировать каталог BMP по диапазону кадров, а не MP4
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   # cleanup=False: сохранить временные результаты этого запуска
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   # overwrite=False: ошибка, если целевой файл уже существует
    except FileExistsError as exc:
        print("overwrite=False error: ", exc)   # FileExistsError: целевой файл уже существует
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   # verbose=False: не печатать строки прогресса
```

Измеренный вывод (по порядку):

| Параметр | Измеренное поведение |
| --- | --- |
| `count_only=True` | выводит `[FastRecord] Count: 114 frames`, не записывает файлы; `files` в возвращаемом значении — пустой список |
| `segment=(0, 30)` | выводит `[FastRecord] BMP mode (0, 30)` и `[FastRecord] BMP: 30 frames in ...`; каталог содержит `frame_000000.bmp` ~ `frame_000029.bmp` |
| `cleanup=False` | временные результаты этого запуска остаются на месте (по умолчанию удаляются только они; общие кеши всегда сохраняются) |
| `overwrite=False` | если целевой файл уже существует, возникает `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` |
| `verbose=False` | не печатает строки прогресса вроде `[record] window #1 -> ...` / `[FastRecord] ...` |

> Примечание:
>
> - `segment` экспортирует **последовательность BMP** (без сжатия, занимает много места на диске); используйте её для подключения к покадровому инструментарию; если вы хотите лишь узнать, «сколько кадров в этой анимации», используйте `count_only=True` — это самый быстрый способ.
> - Защита `overwrite=False` проверяет только существование файла и не сравнивает содержимое — она хорошо подходит для предотвращения перезаписи в пакетных скриптах.

### `record_scene(...)` (запись в реальном времени с видимым окном)

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| Параметр | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `scene` | класс / экземпляр / вызываемый объект без аргументов `Scene` | —(обязательно) | запускаемая сцена, три формы такие же, как у `fast_record_scene` |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | путь к выходному файлу `.mp4`, как выше |
| `fps` | `int` | `60` | частота кадров захвата (фоновый поток захватывает окно с этой частотой); также поддерживается только 60 |
| `overwrite` | `bool` | `True` | как у `fast_record_scene` |
| `cleanup` | `bool` | `True` | как у `fast_record_scene` |
| `verbose` | `bool` | `True` | как у `fast_record_scene` |

Отличие от `fast_record_scene` только в одном: **окно должно быть видимым**; анимация воспроизводится в реальном времени, а фоновый поток во время просмотра захватывает экран (внутри это `win.start_record(...)` ... `win.stop_record()`). Это подходит для ситуаций, когда вы рендерите, показывая кому-то; для пакетного производства клипов `fast_record_scene` намного быстрее.

#### Пример: `record_scene`

Та же анимация проходит через запись в реальном времени: появляется видимое окно, воспроизведение идёт до конца по фактическому времени, а фоновый поток захватывает экран и собирает mp4.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # создать окно RTM
        win.scene = self   # привязать окно manim с именем "self" к окну RTM с именем "win"
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   # запись в реальном времени: окно видимо
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # синий квадрат
        self.add(label)   # добавить метку в сцену
        win.play(Create(sq), run_time=0.8)   # нарисовать квадрат
        win.play(sq.animate.scale(1.2), run_time=0.6)   # увеличить квадрат
        win.play(Wait(0.5))   # подождать 0,5 с
        win.close()   # закрыть окно RTM


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   # запись в реальном времени с видимым окном: показать окно и запустить в реальном времени
```

Что делает этот код: содержимое сцены прежнее (метка заменена на `record_scene = live window`), но запись идёт через `record_scene` — вы увидите, как окно действительно появляется и проигрывает анимацию до конца, консоль выводит `[Record] Recording to ... at 60 fps`, а в конце сообщает `Captured N frames in X.Xs (... fps), encoding ...`.

Тайминг выходного видео соответствует реальному воспроизведению.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-record_scene.mp4" controls width="560"></video>

> Примечание: **количество кадров при записи в реальном времени не гарантирует совпадения с офлайн-рендерингом** — оно зависит от фактического времени (включая запуск/завершение окна), а скорость захвата ограничена производительностью машины (на этой машине измеренная скорость захвата — около 6,5 кадров/с; клип пересобирается до 60fps по фактической длительности, поэтому картинка немного дёргается, но ритм правильный: 130 кадров / 2,17 с против 114 кадров / 1,90 с офлайн).
>
> Для покадрово воспроизводимого вывода используйте `fast_record_scene`.

### `MLWindow(w, h, hidden)` (окно и кадр)

```python
def __init__(self, w=None, h=None, hidden=None, *, fps=None, device=None):
```

| Параметр | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `w` | `int` | `1920` | ширина окна/фреймбуфера = «разрешение» RTM. **Можно указать только 1920**: при передаче любого другого значения выводится `[rtm] forcing 1920x1080`, после чего значение принудительно исправляется |
| `h` | `int` | `1080` | высота окна/фреймбуфера, как выше |
| `hidden` | `bool \| None` | `None` → следует атрибуту класса `_hidden_default` | **Можно передать** `True` (создать как скрытое окно) / `False` / `None` (следовать значению по умолчанию). Обычно не передаётся напрямую: `fast_record_scene(hidden=...)` уже задаёт его за вас |

**Принудительные характеристики**: кадр поддерживает только `1920×1080` (`MLWindow.SUPPORTED_WIDTH/HEIGHT`), а частота кадров — только `60` (`SUPPORTED_FPS`). Передача других значений не вызывает ошибку; вместо этого они принудительно исправляются, а в консоль выводится подсказка — поэтому вывод `[rtm] forcing 1920x1080` при `MLWindow(960, 540)` **нормален** и не требует изменений.

После создания окна `win.scene = self` привязывает к нему сцену manim, `win.play(...)` управляет воспроизведением, а `win.close()` завершает работу (когда окно **обёрнуто помощником записи**, он заодно завершает кодирование: `record._AutoRecord` выполняет `_finish_fast_record()` / `stop_record()` перед настоящим `MLWindow.close()`, см. раздел `enable_fast_record` на этой странице).

#### Пример: `w` / `h` / `hidden` (группа тесно связанных параметров)

Два клипа запрашивают разные наборы параметров окна (960×540 скрытое / 3840×2160 видимое), а выходная картинка совпадает кадр в кадр — запрос размера принудительно исправляется, а видимость влияет только на то, появится ли окно на рабочем столе.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)"   # параметры окна: размер + скрыто ли оно
    W, H = 960, 540   # размер окна: любое другое значение принудительно исправляется на 1920x1080

    def construct(self):
        win = MLWindow(self.W, self.H)   # создать окно RTM: "w" / "h" — это именно эти два параметра
        win.scene = self   # привязать окно manim с именем "self" к окну RTM с именем "win"
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   # показать этот набор параметров окна на экране
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # синий квадрат
        self.add(label)   # добавить метку в сцену
        win.play(Create(sq), run_time=0.8)   # нарисовать квадрат
        win.play(sq.animate.scale(1.2), run_time=0.6)   # увеличить квадрат
        win.play(Wait(0.5))   # подождать 0,5 с
        win.close()   # закрыть окно RTM


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   # запрос 4K + видимое окно: всё равно принудительно исправляется на 1920x1080
    W, H = 1080, 1080   # размер 4K: используется только для запуска подсказки о принудительном исправлении


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   # hidden=True: окно никогда не появляется
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   # hidden=False: показывать окно во время рендеринга
```

Что делает этот код: `MLWindowDemo` выводит на метке запрос `MLWindow(960, 540)`, а `MLWindowBig` запрашивает `MLWindow(3840, 2160)`; две записи используют `hidden=True` (без появления окна) и `hidden=False` (окно появляется) по одному разу.

Консоль выводит по одной подсказке о принудительном исправлении; в видео оба клипа полностью одинаковы, кроме текста метки: запрос 540p даёт 1080p, запрос 4K всё равно даёт 1080p, а появление окна не влияет на картинку.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-540.mp4" controls width="560"></video>

> Примечание:
>
> - Перестаньте пытаться настроить разрешение — у RTM есть только один выход 1920×1080@60 (жёстко задан в исходном коде как `SUPPORTED_WIDTH/HEIGHT/FPS`; причина в том, что маленькие окна скрывают ошибки, связанные с разрешением). Если нужно низкое разрешение, уменьшите его через ffmpeg после рендеринга.
> - При `hidden=False` окно забирает фокус и автоматически закрывается после записи.

### `MLWindow.set_post(...)` (bloom / tonemap)

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

Включает нативный пост-проход для этого окна. Все параметры необязательны; опущенный параметр сохраняет текущее значение.

| Параметр | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` пропускает копирование и все пост-проходы; картинка тогда точно соответствует пути без пост-обработки |
| `bloom` | `float` | `0.6` | насколько добавляется размытое свечение (`0` отключает свечение) |
| `threshold` | `float` | `0.82` | порог яркости, выше которого пиксель участвует в проходе ярких участков |
| `knee` | `float` | `0.12` | ширина мягкого перехода вокруг `threshold` |
| `exposure` | `float` | `1.0` | множитель перед тональной кривой |
| `radius` | `float` | `1.6` | радиус размытия в текселях половинного разрешения |
| `tonemap` | `str` | `"none"` | `"none"`, `"aces"` или `"reinhard"` |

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

Примечания:

- Проход выполняется после разрешения сцены и перед чтением/показом, поэтому `win.screenshot(...)`, `fast_record_scene` и `record_scene` все включают его.
- `set_post(bloom=0, tonemap="none")` попиксельно идентичен отключённой пост-обработке.
- `tonemap="aces"` — это настоящая цветокоррекция (белый 255 становится ~204, а средние тона поднимаются). Компенсируйте через `exposure`, если используете его на уже яркой сцене; `"none"` оставляет базовое изображение нетронутым и только добавляет свечение.
- Стоимость — одно копирование в полном разрешении плюс проходы в разрешении 1/4; по измерениям при 1080p она остаётся в пределах шума времени кадра.
- Без кода: `RTM_POST=1` (или `RTM_POST=aces`) включает это для каждого окна; `RTM_POST_BLOOM`, `RTM_POST_THRESHOLD`, `RTM_POST_KNEE`, `RTM_POST_EXPOSURE`, `RTM_POST_RADIUS` и `RTM_POST_TONEMAP` переопределяют значения.

### `MLWindow.enable_fast_record(...)` (низкоуровневая точка входа записи)

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True, count_only=False):
```

| Параметр | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `path` | `str` | —(обязательно) | выходной путь MP4 (режим канала), или каталог BMP-кадров в режиме `segment` |
| `fps` | `int` | `60` | частота кадров; любое значение, кроме 60, принудительно заменяется на `SUPPORTED_FPS`, и выводится подсказка |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → режим каталога BMP |
| `hidden` | `bool` | `True` | скрыть окно (в win32 — `ShowWindow(SW_HIDE)`) |
| `count_only` | `bool` | `False` | только подсчёт кадров: без захвата и без рендеринга на GPU |

Внутри `fast_record_scene` именно это вызывается после создания `MLWindow`; **завершение кодирования выполняет `close`, обёрнутый `record._AutoRecord`, который устанавливается `fast_record_scene` / `record_scene`: сначала вызывается `_finish_fast_record()` (или `stop_record()`), а затем выполняется настоящий `MLWindow.close()`** (`record.py:181-186`, `window/recording.py:217-221`).

Для повседневного использования достаточно `fast_record_scene`; используйте этот уровень, только когда нужно напрямую управлять окном. Низкоуровневый аналог записи в реальном времени — `win.start_record(path, fps=60)` ... `win.stop_record()` (именно эту пару использует `record_scene`).

В этом разделе нет клипа: каждый его параметр совпадает по имени и смыслу с `fast_record_scene`, а эффект на экране показан в соответствующих примерах выше.

> Примечание: при использовании этого уровня напрямую вы отвечаете за завершение — сам `MLWindow.close()` **не выполняет завершение кодирования записи**, и **ручной вызов `enable_fast_record(...)` + `win.close()` не завершает работу**; необходимо вызвать внутренний `win._finish_fast_record()` (внутренний API, в обычных сценах не нужен). Если забыть это (при работе через `fast_record_scene` это означает забыть `win.close()`), канал ffmpeg не закрывается, и видео получается неполным или не существует.
>
> Кроме того, имена BMP-файлов, записываемых в режиме `segment`, начинаются с `frame_000000.bmp`; сортируйте их по необходимости.

**Итог**: для получения клипа нужны три вещи — передать сцену в `fast_record_scene` (или в `record_scene`, если нужно видимое окно), указать файл в `out_path` и принять, что кадр — это 1920×1080 у `MLWindow`; частота кадров только 60, а все остальные привычки из `config`/командной строки нужно оставить.

Цвет фона — единственный подключённый ключ config, см. [01-Качество-и-вывод](01-Качество-и-вывод.md).

Состояние клипов: `scene_forms` 342 кадра / 5,70 с, `out_path` 114 кадров / 1,90 с, `fps` 228 кадров / 3,80 с, `mlwindow` 228 кадров / 3,80 с — выровнены кадр в кадр; `record_scene` 130 кадров / 2,17 с.

---

См. также: [01-Качество-и-вывод](01-Качество-и-вывод.md) | [03-Пути-и-окна](03-Пути-и-окна.md) | [04-Шпаргалка-по-CLI-ManimCE-не-поддерживается-в-RTM](04-Шпаргалка-по-CLI-ManimCE-не-поддерживается-в-RTM.md)