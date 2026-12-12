# Opciones de grabación y ventana de RTM

RTM no tiene línea de comandos de `manim` y no lee el `config` de manim: **la grabación** se realiza mediante las dos funciones de `real_time_manim.record` (`fast_record_scene` sin ventana y a toda velocidad / `record_scene` en vivo y visible), **la ventana y el fotograma** se determinan con `MLWindow(w, h, hidden)`, y **la frecuencia de fotogramas** solo admite 60. Esta página cubre los parámetros propios y principales de RTM, con un clip para cada uno.

## Parámetros

### `fast_record_scene(...)` (grabación rápida sin ventana)

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| Parámetro | Tipo | Por defecto | Descripción |
| --- | --- | --- | --- |
| `scene` | clase `Scene` / instancia / invocable sin argumentos | —(requerido) | la escena a ejecutar. **Se puede indicar**: una clase de escena (lo más común), una instancia de escena, cualquier función que no reciba argumentos (véase el ejemplo) |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | la **ruta del archivo** del `.mp4` de salida (no una plantilla de directorio); los subdirectorios se crean automáticamente; cuando una escena abre varias ventanas, las ventanas posteriores reciben `_partN` añadido |
| `fps` | `int` | `60` | frecuencia de fotogramas de salida. **Solo se puede indicar 60**: cualquier otro valor imprime `[rtm] forcing 60 fps` y luego renderiza a 60 de todos modos (véase el ejemplo) |
| `hidden` | `bool` | `True` | **Se puede indicar** `True` (la ventana nunca aparece, sin ventana y a toda velocidad) / `False` (mostrar una ventana mientras se renderiza) |
| `count_only` | `bool` | `False` | modo de sondeo: solo cuenta fotogramas, sin captura, sin renderizado por GPU y sin escribir archivos |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` exporta un **directorio BMP** por rango de fotogramas (`out_path` pasa a ser un directorio), en lugar de un único MP4 |
| `overwrite` | `bool` | `True` | cuando es `False`, un archivo de destino que ya existe lanza `FileExistsError` |
| `cleanup` | `bool` | `True` | elimina la salida transitoria de esta ejecución después de grabar; las cachés compartidas `media/Tex` / `media/texts` se conservan. `False` también conserva la salida transitoria de esta ejecución |
| `verbose` | `bool` | `True` | si se imprime la línea de progreso de cada ventana |
| `jobs` | `int \| "auto" \| None` | `None` (`RTM_JOBS` cambia el valor por defecto) | procesos worker, ver «Grabaciones en paralelo» |

**Devuelve**: `dict` — `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`; `files` es la salida que existe realmente en disco (vacía cuando `count_only`).

**Grabaciones en paralelo** (`jobs=N`) ejecutan la escena en varios procesos. Cada worker sigue teniendo que reconstruir los mobjects (las escenas de manim no se pueden serializar con pickle), pero los datos puros costosos se pueden preparar una vez: colóquelos en un `@classmethod prepare()` y léalos con `prepared()`. El proceso padre los calcula una vez y cada worker carga el pickle.

Para no pasar `jobs=` en cada llamada, define la variable de entorno: `export RTM_JOBS=auto` (o `RTM_JOBS=4`), y todos los `fast_record_scene` de ese shell la seguirán. Un argumento explícito tiene prioridad, incluido `jobs=1` para forzar una sola pasada aunque la variable esté definida; un valor ilegible se ignora en lugar de hacer fallar el render.

Una sola pasada usa un núcleo de Python más el codificador (~3 núcleos en una máquina de 16), así que **repartir es el único interruptor que usa más núcleos**. Medido en una escena de 1080 fotogramas: 14,0 s / 3,4 núcleos en una pasada, 8,9 s / 8,5 núcleos con `RTM_JOBS=auto`.

> Un clip con `jobs=N` renderiza **los mismos fotogramas** que una sola pasada (`jobs=None`) —verificado fotograma a fotograma con 240 y 1080, incluidas escenas con updater—, pero los dos `.mp4` no son idénticos byte a byte: cada worker codifica su segmento y las piezas se unen con `-c copy`, así que cada segmento empieza en un IDR y x264 reconstruye esos fotogramas de forma ligeramente distinta. Para juzgar si coincide el *renderizador*, codifica sin pérdidas (`crf=0`, donde la reconstrucción es la entrada) y compara fotogramas; los comandos están en `tests/README.md`. Las escenas que dependen de los efectos de `finish()` de cada animación deberían seguir usando `jobs=None`.

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # solo numpy/dicts/listas

    def construct(self):
        data = prepared()                      # None fuera de una grabación
        world = shared_prepare("world-v3", build_world)   # también una vez
```

`prepared()` devuelve `None` cuando la escena se ejecuta directamente (sin grabador), así que mantenga una alternativa si la escena también debe ejecutarse de forma independiente. `shared_prepare(key, builder, version=...)` es una pequeña caché entre procesos para casos en los que reestructurar en un classmethod resulta incómodo; aumente `version` cuando cambien las entradas del builder.

#### Ejemplo: `scene` (clase / instancia / invocable sin argumentos)

La misma escena grabada tres veces con tres estilos de paso diferentes: pase la clase (RTM construye una instancia por sí mismo y ejecuta `setup()`+`construct()`), pase una instancia, pase una función que no reciba argumentos.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   # estilo de paso: clase / instancia / invocable sin argumentos

    def construct(self):
        win = MLWindow(960, 540)   # crear una ventana RTM
        win.scene = self   # enlazar la ventana de manim llamada "self" con la ventana RTM llamada "win"
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   # mostrar el estilo de paso actual en pantalla
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # cuadrado azul
        self.add(label)   # añadir la etiqueta a la escena
        win.play(Create(sq), run_time=0.8)   # dibujar el cuadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # escalar el cuadrado
        win.play(Wait(0.5))   # esperar 0.5 s
        win.close()   # cerrar la ventana RTM


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   # misma escena, cambiada a la forma de instancia


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   # misma escena, cambiada a la forma de invocable sin argumentos


def run_callable():
    SceneFormCallable().construct()   # forma de invocable sin argumentos: una función que no recibe argumentos, ejecuta la escena hasta el final


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   # clase: la forma más común
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   # instancia: créela usted mismo y pásela
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   # invocable sin argumentos: usted escribe todo el flujo
```

Qué hace este código: las tres subclases solo cambian la etiqueta a `scene = class` / `scene = instance` / `scene = callable`, y el contenido de la escena es exactamente el mismo; después, tres llamadas a `fast_record_scene` la graban en las tres formas **clase, instancia, invocable sin argumentos**, y los tres clips producidos corresponden a los tres paneles del video.

Cuando pasa una clase, RTM construye una instancia por usted y ejecuta `setup()`+`construct()`; cuando pasa una instancia, ejecuta la que usted da; cuando pasa una función, simplemente la llama, y lo que ejecute depende por completo de la función (en el ejemplo es `SceneFormCallable().construct()`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-scene_forms.mp4" controls width="560"></video>

> Nota: cuando pasa un invocable sin argumentos, RTM **no** llama a `setup()` por usted — si su escena depende de `setup()` (por ejemplo, el cuadro de encuadre de `MovingCameraScene` se construye en `setup()`), pase una clase/instancia o llámelo usted mismo en la función. Para el uso diario, basta con pasar la clase.

#### Ejemplo: `out_path` (ruta de salida)

`out_path` es simplemente «dónde queda el archivo»: indique la ruta del archivo directamente, los subdirectorios inexistentes se crean automáticamente y no pasa por la plantilla de directorios de `media_dir`.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # crear una ventana RTM
        win.scene = self   # enlazar la ventana de manim llamada "self" con la ventana RTM llamada "win"
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   # mostrar la ruta de salida en pantalla
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # cuadrado azul
        self.add(label)   # añadir la etiqueta a la escena
        win.play(Create(sq), run_time=0.8)   # dibujar el cuadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # escalar el cuadrado
        win.play(Wait(0.5))   # esperar 0.5 s
        win.close()   # cerrar la ventana RTM


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   # out_path da la ruta del archivo directamente, los subdirectorios se crean automáticamente
```

Qué hace este código: el contenido de la escena es el mismo que el del ejemplo anterior, salvo que la llamada tiene `out_path="clips/demo.mp4"` — la salida queda directamente en `demo.mp4` dentro del subdirectorio `clips/`, y `clips/` se crea automáticamente si no existe.

El video incrustado en la página es este mismo archivo (finalmente publicado, según la convención de nombres, como `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4" controls width="560"></video>

> Nota:
>
> - Cuando no se pasa `out_path`, se escribe por defecto en `~/Downloads/output.mp4`, y es fácil llenar por accidente el directorio de descargas del escritorio — es mejor indicar una ruta explícita cada vez.
> - En una escena con varias ventanas, la segunda ventana escribe `xxx_part2.mp4`; no deje que choque con un nombre de archivo que haya puesto usted.

#### Ejemplo: `fps` (frecuencia de fotogramas, solo 60)

La misma escena solicita `fps=30` y `fps=60` y graba un clip con cada una: una solicitud de 30 se corrige forzosamente a 60 y se imprime un aviso, y los recuentos de fotogramas y las duraciones de ambos clips son exactamente iguales.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   # frecuencia de fotogramas solicitada: cámbiela a 60 y no se activa la corrección forzada

    def construct(self):
        win = MLWindow(960, 540)   # crear una ventana RTM
        win.scene = self   # enlazar la ventana de manim llamada "self" con la ventana RTM llamada "win"
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   # mostrar la frecuencia de fotogramas solicitada en pantalla
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # cuadrado azul
        self.add(label)   # añadir la etiqueta a la escena
        win.play(Create(sq), run_time=0.8)   # dibujar el cuadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # escalar el cuadrado
        win.play(Wait(0.5))   # esperar 0.5 s
        win.close()   # cerrar la ventana RTM


class FpsDemo60(FpsDemo):
    FPS = 60   # misma escena, solicita 60 fps


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   # fps=30: imprime "[rtm] forcing 60 fps" y luego renderiza igualmente
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   # fps=60: no activa el aviso
```

Qué hace este código: la única diferencia entre los dos clips es `fps=30` / `fps=60` en la llamada (la escena solo imprime el número en la etiqueta).

La ejecución con `fps=30` imprime `[rtm] forcing 60 fps: RTM supports high quality only (asked for 30)` en la consola y luego produce igualmente el clip a 60 fps — así que en el video los dos clips son de 114 fotogramas / 1,90 s cada uno, alineados fotograma a fotograma, con solo el texto de la etiqueta diferente.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-fps-60.mp4" controls width="560"></video>

> Nota: si quiere un clip a 30 fps, renderice primero a 60 fps y luego convierta con `ffmpeg -i in.mp4 -r 30 out.mp4` — indicar `fps=30` directamente solo le da una línea de aviso. Lo mismo se aplica a `w`/`h` de `MLWindow`: cualquier solicitud distinta de 1920×1080 se corrige forzosamente (la siguiente sección incluye metraje real).

#### Ejemplo: `count_only` / `segment` / `overwrite` / `cleanup` / `verbose` (sin clip)

Estos cinco parámetros cambian «si se graba, dónde se graba, si se sobrescribe, si se conserva el directorio temporal y si se habla»; el contenido de la imagen es exactamente el mismo (puede que ni siquiera produzca un video), así que solo se dan el código y la salida medida, sin video. El sondeo siguiente está en el script de demostración; ejecute `python 05-RTM-Record-and-Window-Options.py probes` para reproducirlo:

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   # count_only: solo contar fotogramas, sin captura ni archivo
    print("count_only return value: ", result)   # out_path se devuelve como de costumbre, pero el archivo no está en disco
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   # segment: exporta un directorio BMP por rango de fotogramas, no un MP4
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   # cleanup=False: conserva la salida transitoria de esta ejecución
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   # overwrite=False: error si el destino ya existe
    except FileExistsError as exc:
        print("overwrite=False error: ", exc)   # FileExistsError: el destino ya existe
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   # verbose=False: no imprimir líneas de progreso
```

Salida medida (en orden):

| Parámetro | Comportamiento medido |
| --- | --- |
| `count_only=True` | imprime `[FastRecord] Count: 114 frames`, no escribe archivos; `files` del valor devuelto es una lista vacía |
| `segment=(0, 30)` | imprime `[FastRecord] BMP mode (0, 30)` y `[FastRecord] BMP: 30 frames in ...`; el directorio contiene `frame_000000.bmp` ~ `frame_000029.bmp` |
| `cleanup=False` | la salida transitoria de esta ejecución permanece en el sitio (por defecto solo se elimina eso; las cachés compartidas siempre se conservan) |
| `overwrite=False` | cuando el destino ya existe, lanza `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` |
| `verbose=False` | no imprime líneas de progreso como `[record] window #1 -> ...` / `[FastRecord] ...` |

> Nota:
>
> - `segment` exporta una **secuencia BMP** (sin comprimir, ocupa mucho espacio en disco); úselo para conectar con una cadena de herramientas fotograma a fotograma; si solo quiere saber «cuántos fotogramas tiene esta animación», use `count_only=True`, que es lo más rápido.
> - La protección de `overwrite=False` solo mira si el archivo existe, no compara el contenido — es muy adecuada para evitar sobrescrituras en scripts por lotes.

### `record_scene(...)` (grabación en vivo con ventana visible)

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| Parámetro | Tipo | Por defecto | Descripción |
| --- | --- | --- | --- |
| `scene` | clase `Scene` / instancia / invocable sin argumentos | —(requerido) | la escena a ejecutar; las tres formas son las mismas que en `fast_record_scene` |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | la ruta del archivo `.mp4` de salida, igual que antes |
| `fps` | `int` | `60` | frecuencia de fotogramas de captura (un hilo en segundo plano captura la ventana a esta frecuencia); asimismo, solo se admite 60 |
| `overwrite` | `bool` | `True` | igual que `fast_record_scene` |
| `cleanup` | `bool` | `True` | igual que `fast_record_scene` |
| `verbose` | `bool` | `True` | igual que `fast_record_scene` |

La única diferencia con `fast_record_scene` es una cosa: **la ventana debe ser visible**; la animación se reproduce en tiempo real y un hilo en segundo plano captura la pantalla mientras se observa (internamente es `win.start_record(...)` ... `win.stop_record()`). Se adapta a situaciones en las que renderiza mientras se lo muestra a alguien; para producir clips por lotes, `fast_record_scene` es mucho más rápido.

#### Ejemplo: `record_scene`

La misma animación pasa por grabación en vivo: aparece una ventana visible, se reproduce hasta el final según el reloj real y un hilo en segundo plano captura la pantalla y compone un mp4.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # crear una ventana RTM
        win.scene = self   # enlazar la ventana de manim llamada "self" con la ventana RTM llamada "win"
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   # grabación en vivo: la ventana es visible
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # cuadrado azul
        self.add(label)   # añadir la etiqueta a la escena
        win.play(Create(sq), run_time=0.8)   # dibujar el cuadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # escalar el cuadrado
        win.play(Wait(0.5))   # esperar 0.5 s
        win.close()   # cerrar la ventana RTM


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   # grabación en vivo con ventana visible: aparece una ventana, se ejecuta en tiempo real
```

Qué hace este código: el contenido de la escena es el mismo que antes (la etiqueta cambia a `record_scene = live window`), pero la grabación pasa por `record_scene` — verá que la ventana aparece de verdad y reproduce la animación hasta el final, la consola imprime `[Record] Recording to ... at 60 fps`, y al final informa `Captured N frames in X.Xs (... fps), encoding ...`.

La sincronización del video de salida coincide con la reproducción real.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-record_scene.mp4" controls width="560"></video>

> Nota: el **número de fotogramas de la grabación en vivo no está garantizado que se alinee con el renderizado sin ventana** — va por reloj real (incluidos los tiempos de arranque y finalización de la ventana), y la velocidad de captura también está limitada por el rendimiento de la máquina (en esta máquina, medido en unas 6,5 capturas por segundo; el clip se reordena a 60 fps según la duración real, así que la imagen se ve un poco entrecortada pero el ritmo es correcto: 130 fotogramas / 2,17 s, frente a los 114 fotogramas / 1,90 s sin ventana).
>
> Para una salida reproducible a nivel de fotograma, use `fast_record_scene`.

### `MLWindow(w, h, hidden)` (ventana y fotograma)

```python
def __init__(self, w=None, h=None, hidden=None, *, fps=None, device=None):
```

| Parámetro | Tipo | Por defecto | Descripción |
| --- | --- | --- | --- |
| `w` | `int` | `1920` | ancho de ventana/framebuffer = la «resolución» de RTM. **Solo se puede indicar 1920**: pasar cualquier otro valor imprime `[rtm] forcing 1920x1080` y luego corrige forzosamente |
| `h` | `int` | `1080` | alto de ventana/framebuffer, igual que antes |
| `hidden` | `bool \| None` | `None` → sigue el atributo de clase `_hidden_default` | **Se puede indicar** `True` (construir como ventana oculta) / `False` / `None` (seguir el valor por defecto). Normalmente no se pasa directamente: `fast_record_scene(hidden=...)` ya lo ha establecido por usted |

**Especificaciones impuestas**: el fotograma solo admite `1920×1080` (`MLWindow.SUPPORTED_WIDTH/HEIGHT`), y la frecuencia de fotogramas solo admite `60` (`SUPPORTED_FPS`). Pasar otros valores no lanza un error; en su lugar se corrigen forzosamente y se imprime un aviso — así que `MLWindow(960, 540)` imprimiendo `[rtm] forcing 1920x1080` es **normal** y no necesita cambios.

Después de crear la ventana, `win.scene = self` vincula la escena de manim a ella, `win.play(...)` impulsa la reproducción y `win.close()` finaliza (cuando está **envuelto por el helper de grabación**, también termina la codificación por el camino: `record._AutoRecord` ejecuta `_finish_fast_record()` / `stop_record()` antes del `MLWindow.close()` real; véase la sección `enable_fast_record` de esta página).

#### Ejemplo: `w` / `h` / `hidden` (un grupo de parámetros fuertemente relacionados)

Los dos clips solicitan cada uno un conjunto diferente de parámetros de ventana (960×540 oculta / 3840×2160 visible), y la imagen de salida es idéntica fotograma a fotograma — la solicitud de tamaño se corrige forzosamente, y la visibilidad solo afecta a si aparece una ventana en el escritorio.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)"   # parámetros de ventana: tamaño + si está oculta
    W, H = 960, 540   # tamaño de ventana: cualquier otro valor se corrige forzosamente a 1920x1080

    def construct(self):
        win = MLWindow(self.W, self.H)   # crear una ventana RTM: "w" / "h" son exactamente estos dos parámetros
        win.scene = self   # enlazar la ventana de manim llamada "self" con la ventana RTM llamada "win"
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   # mostrar este conjunto de parámetros de ventana en pantalla
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # cuadrado azul
        self.add(label)   # añadir la etiqueta a la escena
        win.play(Create(sq), run_time=0.8)   # dibujar el cuadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # escalar el cuadrado
        win.play(Wait(0.5))   # esperar 0.5 s
        win.close()   # cerrar la ventana RTM


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   # solicitar 4K + ventana visible: aun así se corrige forzosamente a 1920x1080
    W, H = 1080, 1080   # tamaño 4K: solo se usa para activar el aviso de corrección forzada


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   # hidden=True: la ventana nunca aparece
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   # hidden=False: mostrar una ventana mientras se renderiza
```

Qué hace este código: `MLWindowDemo` imprime la solicitud `MLWindow(960, 540)` en la etiqueta, y `MLWindowBig` solicita `MLWindow(3840, 2160)`; las dos grabaciones usan `hidden=True` (sin ventana) una vez y `hidden=False` (con ventana) otra.

La consola imprime un aviso de corrección forzada en cada caso; en el video los dos clips son completamente iguales salvo por el texto de la etiqueta: una solicitud de 540p obtiene 1080p, una solicitud de 4K sigue obteniendo 1080p, y que aparezca o no una ventana no afecta a la imagen.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-540.mp4" controls width="560"></video>

> Nota:
>
> - Deje de intentar ajustar la resolución — RTM solo tiene la única salida 1920×1080@60 (codificada de forma fija en el código fuente como `SUPPORTED_WIDTH/HEIGHT/FPS`, la razón es que las ventanas pequeñas ocultan errores relacionados con la resolución). Si quiere baja resolución, reduzca la escala con ffmpeg después de renderizar.
> - Con `hidden=False` la ventana roba el foco y se cierra automáticamente después de grabar.

### `MLWindow.set_post(...)` (bloom / tonemap)

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

Activa el pase de posprocesado nativo para esta ventana. Todo es opcional; un
parámetro que omita conserva su valor actual.

| Parámetro | Tipo | Por defecto | Descripción |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` omite la copia y todos los pases de posprocesado; la imagen es entonces exactamente la ruta sin posprocesado |
| `bloom` | `float` | `0.6` | cuánto resaltado desenfocado se añade (`0` desactiva el brillo) |
| `threshold` | `float` | `0.82` | luminancia por encima de la cual un píxel alimenta el pase de brillo |
| `knee` | `float` | `0.12` | anchura de rodilla suave alrededor de `threshold` |
| `exposure` | `float` | `1.0` | multiplicador antes de la curva tonal |
| `radius` | `float` | `1.6` | radio de desenfoque en texels de media resolución |
| `tonemap` | `str` | `"none"` | `"none"`, `"aces"` o `"reinhard"` |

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

Notas:

- El pase se ejecuta después de resolver la escena y antes de la lectura de vuelta/presentación, así que `win.screenshot(...)`, `fast_record_scene` y `record_scene` lo incluyen.
- `set_post(bloom=0, tonemap="none")` es idéntico píxel a píxel a dejar el posprocesado desactivado.
- `tonemap="aces"` es un etalonaje real (el blanco 255 pasa a ~204 y los medios tonos se elevan). Compense con `exposure` cuando lo use en una escena ya brillante; `"none"` mantiene la imagen base intacta y solo añade el resplandor.
- El coste es una copia a resolución completa más pases a un cuarto de resolución; medido a 1080p, queda dentro del ruido del tiempo de fotograma.
- Sin código: `RTM_POST=1` (o `RTM_POST=aces`) lo activa para todas las ventanas; `RTM_POST_BLOOM`, `RTM_POST_THRESHOLD`, `RTM_POST_KNEE`, `RTM_POST_EXPOSURE`, `RTM_POST_RADIUS` y `RTM_POST_TONEMAP` sobrescriben los valores.

### `MLWindow.enable_fast_record(...)` (punto de entrada de grabación de bajo nivel)

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True, count_only=False):
```

| Parámetro | Tipo | Por defecto | Descripción |
| --- | --- | --- | --- |
| `path` | `str` | —(requerido) | la ruta de salida MP4 (modo tubería), o el directorio de fotogramas BMP en modo `segment` |
| `fps` | `int` | `60` | frecuencia de fotogramas; cualquier cosa distinta de 60 se fuerza a `SUPPORTED_FPS` y se imprime un aviso |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → modo directorio BMP |
| `hidden` | `bool` | `True` | oculta la ventana (en win32 `ShowWindow(SW_HIDE)`) |
| `count_only` | `bool` | `False` | solo cuenta fotogramas: sin captura, sin renderizado por GPU |

Dentro de `fast_record_scene` esto es exactamente lo que se llama después de crear un `MLWindow`; **la finalización de la codificación la hace el `close` envuelto por el `record._AutoRecord` instalado por `fast_record_scene` / `record_scene`, que primero llama a `_finish_fast_record()` (o `stop_record()`) y después ejecuta el `MLWindow.close()` real** (`record.py:181-186`, `window/recording.py:217-221`).

Para el uso diario, `fast_record_scene` es suficiente; use esta capa solo cuando necesite controlar la ventana directamente. La contraparte de bajo nivel de la grabación en vivo es `win.start_record(path, fps=60)` ... `win.stop_record()` (este par es el que usa `record_scene`).

Esta sección no tiene clip: cada uno de sus parámetros comparte el nombre y el significado de `fast_record_scene`, y el efecto en pantalla está en los ejemplos correspondientes de arriba.

> Nota: usar esta capa directamente significa que usted es responsable de la finalización — `MLWindow.close()` en sí **no hace ninguna finalización de codificación de grabación**, y **llamar a `enable_fast_record(...)` + `win.close()` a mano no finaliza**; debe llamar al interno `win._finish_fast_record()` (API interna, no necesaria en escenas normales). Si lo olvida (si pasa por `fast_record_scene`, eso significa olvidar `win.close()`), la tubería de ffmpeg no se cierra y el video queda incompleto / no existe.
>
> Además, los nombres de archivo BMP escritos en modo `segment` empiezan en `frame_000000.bmp`; ordénelos según sea necesario.

**Resumen**: tres cosas producen un clip — pase la escena a `fast_record_scene` (o a `record_scene` si quiere una ventana visible), dé el archivo a `out_path` y reconozca el fotograma como el 1920×1080 de `MLWindow`; la frecuencia de fotogramas solo es 60, y todo otro hábito de `config`/línea de comandos debe abandonarse.

El color de fondo es la única clave de config conectada; véase [01-Calidad-y-salida](01-Calidad-y-salida.md).

Estado de los clips: `scene_forms` 342 fotogramas / 5,70 s, `out_path` 114 fotogramas / 1,90 s, `fps` 228 fotogramas / 3,80 s, `mlwindow` 228 fotogramas / 3,80 s alineados fotograma a fotograma; `record_scene` 130 fotogramas / 2,17 s.

---

Véase también: [01-Calidad-y-salida](01-Calidad-y-salida.md) | [03-Rutas-y-ventanas](03-Rutas-y-ventanas.md) | [04-Chuleta-de-la-CLI-de-ManimCE-no-admitida-por-RTM](04-Chuleta-de-la-CLI-de-ManimCE-no-admitida-por-RTM.md)