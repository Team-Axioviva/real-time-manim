# Шпаргалка по CLI ManimCE (не поддерживается в RTM)

В RTM **нет командной строки**: она не реализует флаги CLI `manim`; кадр определяется через `MLWindow(w, h)`, а вывод — через `out_path` / `fps` в `fast_record_scene` / `record_scene`.

Эта страница — единственное место во всём вики, где есть содержимое ManimCE; она по пунктам разбирает флаги `manim [options] file.py [scene names ...]` и даёт эквивалент в RTM — для RTM все флаги единообразно (не существуют).

## Параметры

### Основные параметры рендеринга (в RTM нет CLI)

| Параметр | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `-ql` | tier | — | низкое качество 854×480 @ 15 FPS. Эквивалент в RTM: нет — фиксировано 1920×1080@60 |
| `-qm` | tier | — | среднее качество 1280×720 @ 30 FPS. Эквивалент в RTM: то же, что выше |
| `-qh` | tier | по умолчанию | высокое качество 1920×1080 @ 60 FPS. Фиксированный вывод RTM — ровно этот уровень |
| `-qp` | tier | — | производственное качество 2560×1440 @ 60 FPS. Эквивалент в RTM: то же, что выше |
| `-qk` | tier | — | 4K 3840×2160 @ 60 FPS. Эквивалент в RTM: то же, что выше |
| `-r, --resolution W,H` | `W,H` | из `manim.cfg` | пользовательское разрешение (`W;H`, `W,H`, `W-H` — все работают). Эквивалент в RTM: `MLWindow(w, h)`, только 1920×1080 |
| `--fps, --frame_rate F` | `float` | `60` | пользовательская частота кадров. Эквивалент в RTM: `fast_record_scene(fps=...)`, только 60 |
| `--format [png\|gif\|mp4\|webm\|mov]` | enum | `mp4` | формат вывода (`png` = только изображения). RTM: только mp4; для покадровых изображений используйте `segment=(...)` |
| `-o, --output_file name` | `str` | автоимя | задать имя выходного файла. Эквивалент в RTM: `out_path="my_video.mp4"` |
| `--media_dir path` | path | `./media` | корневой каталог для всех продуктов, таких как видео/LaTeX. Эквивалент в RTM: `out_path` задаёт путь к файлу напрямую |
| `-s, --save_last_frame` | flag | off | отрендерить и сохранить только последний кадр как PNG (без видео). Эквивалент в RTM: `segment=(n, n+1)` экспортирует BMP |
| `-n, --from_animation_number start[;end]` | `int` | `0` | начинать рендеринг с `start`-го `play`; разделители `;` `,` `-` — все работают (в оболочке `;` нужно брать в кавычки, пишите `3;7` или `3-7`). RTM: закомментируйте / удалите предшествующий `win.play(...)` самостоятельно |
| `-a, --write_all` | flag | off | отрендерить каждую сцену в скрипте. RTM: вызывайте их по одной в скрипте самостоятельно |
| `--save_sections` | flag | off | сохранить каждую секцию как отдельное видео через `next_section`. RTM: разделите на несколько сцен и запишите их по отдельности |
| `--renderer [cairo\|opengl]` | enum | `cairo` | выбрать рендерер. RTM: собственный рендерер Vulkan, выбора нет |
| `--disable_caching` | flag | off | отключить частичный кеш. RTM: кеша изначально нет |
| `--flush_cache` | flag | off | удалить все закешированные частичные видео. RTM: то же, что выше |
| `--seed N` | `int` | не задано | случайное зерно. Эквивалент в RTM: параметр конструктора `Scene` `random_seed=...` |
| `-t, --transparent` | flag | off | прозрачный фон (вывод `.mov`/`.webm`). RTM: вывод всегда непрозрачный |
| `-g, --save_pngs` | flag | off | сохранять PNG покадрово (**устарело**, используйте `--format png`). RTM: `segment=(...)` экспортирует BMP |
| `-i, --save_as_gif` | flag | off | сохранить GIF (**устарело**, используйте `--format gif`). RTM: вывод GIF отсутствует |
| `--dry_run` | flag | off | прогнать конвейер без записи файлов и открытия окна. Эквивалент в RTM: `count_only=True` (только подсчёт кадров) |

### Глобальные флаги / флаги вывода / удобства и подкоманды (в RTM нет CLI)

| Параметр | Тип | По умолчанию | Описание |
| --- | --- | --- | --- |
| `-c, --config_file path` | path | нет | задать файл config (**примечание**: флага `-c` для цвета фона нет). RTM: не читает файлы config |
| `-v, --verbosity` | enum | `INFO` | уровень логирования `DEBUG/INFO/WARNING/ERROR/CRITICAL`. Эквивалент в RTM: `verbose=...` |
| `--progress_bar` | enum | `display` | прогресс-бар `display` / `leave` (оставить после рендеринга) / `none` (не показывать). RTM: печатает только одну строку `[FastRecord] Saved: ...` |
| `-p, --preview` | flag | off | открыть плеером после рендеринга (OpenGL — это окно живого предпросмотра). Эквивалент в RTM: `hidden=False` или `record_scene` |
| `-f, --show_in_file_browser` | flag | off | показать выходной файл в файловом менеджере |
| `--custom_folders` | flag | off | использовать структуру каталогов из `[custom_folders]` файла config |
| `--log_dir path` | path | — | каталог логов. RTM: не пишет файлы логов |
| `--log_to_file` | flag | off | писать логи в файл. RTM: то же, что выше |
| `--tex_template path` | path | шаблон по умолчанию | пользовательский шаблон LaTeX. Точка входа на стороне RTM — `config.tex_template` / `config.tex_template_file` (**действительно работает**, проверено 2026-10-17, см. [03-Пути-и-окна](03-Пути-и-окна.md)), только флага командной строки нет |
| `--notify_outdated_version / --silent` | flag | on | уведомлять ли о новой версии |
| `--no_latex_cleanup` | flag | off | сохранять промежуточные файлы LaTeX. RTM не удаляет `media/Tex` во время записи; используйте `clear_tex_cache()`, чтобы очистить его |
| `--enable_gui` | flag | off | панель GUI OpenGL |
| `--gui_location x,y` | `x,y` | `0,0` | положение панели GUI |
| `--fullscreen` | flag | off | полноэкранное окно |
| `--force_window` | flag | off | принудительно открыть окно. Эквивалент в RTM: `hidden=False` |
| `--enable_wireframe` | flag | off | отладка каркаса OpenGL |
| `--jupyter` | flag | off | для Jupyter-магии (не рендерит сразу) |
| `--preview_command command` | `str` | нет | пользовательская команда предпросмотра |

Остальные подкоманды (все не поддерживаются): **`manim cfg`** управляет `manim.cfg` (`write`/`show`/`export -d directory`); **`manim init`** создаёт заготовки (`project`/`scene`); **`manim plugins -l`** выводит список плагинов; **`manim checkhealth`** — проверка работоспособности установки.

> Примечание: в RTM эта таблица не «заполнена, но неэффективна» — скорее, **этих точек входа попросту не существует** — команда `manim` **доступна только в окружении, где ManimCE установлен отдельно** (сам RTM её не предоставляет: в `real_time_manim/manim/` удалены `cli/` и `__main__.py`, а в `pyproject.toml` нет ни console script).
>
> Имея только RTM, вы не получите команду `manim`; после отдельной установки ManimCE она всё равно будет работать, только рендерить она будет картинку CE. Чтобы рендерить через RTM, напишите скрипт на Python, который вызывает `fast_record_scene` / `record_scene`. Сравнение картинок обеих сторон см. в `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/README.md`.

### Команда manim <-> вызов RTM

Два примера ниже показывают наиболее часто используемые соответствия. Командные строки можно копировать и вставлять:

```bash
# ManimCE: рендеринг из командной строки
manim -qh -o my_video --fps 60 scene.py Hello
```

```python
# RTM: вызов функции (тот же эффект)
from real_time_manim.record import fast_record_scene
fast_record_scene(Hello, out_path="my_video.mp4", fps=60)
```

#### Пример: уровни качества `-q`

Пять уровней и фиксированный уровень RTM рядом на экране: ManimCE может выбирать от 854×480@15 до 4K@60, тогда как в RTM есть единственный уровень 1920×1080@60.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class QualityTiersDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # создать окно RTM
        win.scene = self   # привязать окно manim с именем "self" к окну RTM с именем "win"
        rows = VGroup(
            Text("-ql    854x480 @ 15", font_size=32, color=GREY_B),
            Text("-qm    1280x720 @ 30", font_size=32, color=GREY_B),
            Text("-qh    1920x1080 @ 60", font_size=32, color=YELLOW),
            Text("-qp    2560x1440 @ 60", font_size=32, color=GREY_B),
            Text("-qk    3840x2160 @ 60", font_size=32, color=GREY_B),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)   # разложить пять уровней качества сверху вниз
        note = Text("RTM: no tiers - size and fps are explicit", font_size=34,
                    color=ORANGE).to_edge(DOWN, buff=0.7)   # в RTM есть только этот один уровень
        self.add(rows)   # поместить пять уровней качества в сцену
        win.play(FadeIn(rows, shift=UP * 0.2), run_time=0.8)   # плавно проявить пять уровней качества
        win.play(Write(note), run_time=0.7)   # написать фиксированный уровень RTM
        win.play(Wait(0.5))   # подождать 0.5 с
        win.close()   # закрыть окно RTM
```

Что делает этот код: он раскладывает пять уровней качества `-ql`…`-qk` (разрешение @ частота кадров) в столбец и плавно проявляет их на экране, причём `-qh` выделен жёлтым — это фиксированный уровень вывода RTM; в конце внизу картинки пишется «RTM = 1920x1080 @ 60 only».

Из этого видео достаточно запомнить одно: **в RTM нет уровней**; какой бы размер/частоту кадров вы ни передали, они принудительно исправляются на 1080p60 (реальную запись принудительной подсказки см. в примере с `MLWindow` в [05-Параметры-записи-и-окна-RTM](05-Параметры-записи-и-окна-RTM.md)).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-quality_tiers.mp4" controls width="560"></video>

> Примечание: у уровней `-q` и `--fps` в RTM вообще нет точки входа; значения, которые вы вписываете в `MLWindow(w, h)` или `fast_record_scene(fps=...)`, служат лишь для того, чтобы «вызвать одну строку принудительной подсказки». Если нужен низкоразрешённый предпросмотр, который рендерится быстрее, единственный вариант — уменьшить масштаб через ffmpeg после рендеринга.

#### Пример: командная строка <-> вызов RTM

Команда ManimCE и её эквивалентный вызов в RTM рядом, сверху и снизу: получаемый клип одинаковый, только одна точка входа — командная строка, а другая — функция.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CliEquivDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # создать окно RTM
        win.scene = self   # привязать окно manim с именем "self" к окну RTM с именем "win"
        cli = Text("manim -qh -o my_video --fps 60 scene.py Hello",
                   font_size=30, color=ORANGE).shift(UP * 1.2)   # командная строка ManimCE
        same = Text("same output", font_size=26, color=GREY_B)   # пометка между двумя строками
        call = Text("fast_record_scene(Hello, out_path='my_video.mp4', fps=60)",
                    font_size=30, color=GREEN).shift(DOWN * 1.2)   # вызов функции RTM
        self.add(cli, same, call)   # поместить три строки текста в сцену
        win.play(FadeIn(cli, shift=UP * 0.2), run_time=0.6)   # сначала командная строка
        win.play(FadeIn(same), run_time=0.4)   # затем пометка посередине
        win.play(FadeIn(call, shift=DOWN * 0.2), run_time=0.6)   # наконец, вызов RTM
        win.play(Wait(0.5))   # подождать 0.5 с
        win.close()   # закрыть окно RTM
```

Что делает этот код: три строки текста проявляются по очереди — сверху полная команда ManimCE `manim -qh -o my_video --fps 60 scene.py Hello`, средняя строка «same output» говорит, что обе дают одинаковый клип, а внизу эквивалентный вызов RTM `fast_record_scene(Hello, out_path='my_video.mp4', fps=60)`.

Мнемоника: `-o name` в командной строке соответствует `out_path`, `--fps` соответствует `fps`, а позиционные аргументы имени файла/сцены соответствуют первому аргументу функции.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-cli_equiv.mp4" controls width="560"></video>

> Примечание: второй аргумент `fast_record_scene` — это непосредственно **путь к файлу** (с `.mp4`), а не «имя без расширения», как в командной строке; аргумент сцены может быть классом, экземпляром или вызываемым объектом без аргументов (см. пример с `scene` в [05-Параметры-записи-и-окна-RTM](05-Параметры-записи-и-окна-RTM.md)).

**Итог**: флаги командной строки ManimCE в RTM полностью отсутствуют; качество фиксировано на 1080p60, вывод задаётся двумя аргументами `out_path`/`fps`, а чтобы увидеть результат, используйте `hidden=False` или `record_scene`.

Если вам действительно нужна командная строка ManimCE (скажем, просто чтобы получить черновик низкого разрешения), сначала установите ManimCE отдельно (`pip install "real-time-manim[test]"` или `pip install manim`); после этого команда `manim` работает как обычно — только это уже не картинка RTM.

Оба примера попиксельно совпадают на обоих движках (120 кадров / 2.00 с, 126 кадров / 2.10 с).

---

См. также: [01-Качество-и-вывод](01-Качество-и-вывод.md) | [03-Пути-и-окна](03-Пути-и-окна.md) | [05-Параметры-записи-и-окна-RTM](05-Параметры-записи-и-окна-RTM.md)