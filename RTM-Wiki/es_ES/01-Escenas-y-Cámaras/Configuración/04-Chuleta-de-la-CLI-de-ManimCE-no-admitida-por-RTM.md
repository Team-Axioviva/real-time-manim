# Chuleta de la CLI de ManimCE (no admitida por RTM)

RTM **no tiene línea de comandos**: no instala las opciones de la CLI de `manim`; el fotograma lo determina `MLWindow(w, h)` y la salida, `out_path` / `fps` de `fast_record_scene` / `record_scene`.

Esta página es el único lugar de toda la wiki que contiene contenido de ManimCE; recorre una por una las opciones de `manim [options] file.py [scene names ...]` y ofrece el equivalente de RTM — para RTM todas las opciones son, sin excepción, inexistentes.

## Parámetros

### Parámetros principales de renderizado (RTM no tiene CLI)

| Parámetro | Tipo | Por defecto | Descripción |
| --- | --- | --- | --- |
| `-ql` | nivel | — | calidad baja 854×480 @ 15 FPS. Equivalente en RTM: ninguno — fijo a 1920×1080@60 |
| `-qm` | nivel | — | calidad media 1280×720 @ 30 FPS. Equivalente en RTM: igual que arriba |
| `-qh` | nivel | predeterminado | calidad alta 1920×1080 @ 60 FPS. La salida fija de RTM es exactamente este nivel |
| `-qp` | nivel | — | calidad de producción 2560×1440 @ 60 FPS. Equivalente en RTM: igual que arriba |
| `-qk` | nivel | — | 4K 3840×2160 @ 60 FPS. Equivalente en RTM: igual que arriba |
| `-r, --resolution W,H` | `W,H` | desde `manim.cfg` | resolución personalizada (`W;H`, `W,H`, `W-H` funcionan todas). Equivalente en RTM: `MLWindow(w, h)`, solo 1920×1080 |
| `--fps, --frame_rate F` | `float` | `60` | tasa de fotogramas personalizada. Equivalente en RTM: `fast_record_scene(fps=...)`, solo 60 |
| `--format [png\|gif\|mp4\|webm\|mov]` | enum | `mp4` | formato de salida (`png` = solo imágenes). RTM: solo mp4; para imágenes fotograma a fotograma use `segment=(...)` |
| `-o, --output_file name` | `str` | nombre automático | especifique el nombre del archivo de salida. Equivalente en RTM: `out_path="my_video.mp4"` |
| `--media_dir path` | ruta | `./media` | directorio raíz para todos los productos, como vídeo/LaTeX. Equivalente en RTM: `out_path` da directamente la ruta del archivo |
| `-s, --save_last_frame` | indicador | off | renderice y guarde solo el último fotograma como PNG (sin vídeo). Equivalente en RTM: `segment=(n, n+1)` exporta BMP |
| `-n, --from_animation_number start[;end]` | `int` | `0` | empiece a renderizar desde el `play` número `start`; los separadores `;`, `,` y `-` funcionan todos (en el shell `;` necesita comillas; escriba `3;7` o `3-7`). RTM: comente o elimine usted mismo los `win.play(...)` anteriores |
| `-a, --write_all` | indicador | off | renderice todas las escenas del script. RTM: llámelas una por una usted mismo en el script |
| `--save_sections` | indicador | off | guarde cada sección como un vídeo separado mediante `next_section`. RTM: divídalas en varias escenas y regístrelas por separado |
| `--renderer [cairo\|opengl]` | enum | `cairo` | elija el renderizador. RTM: su propio renderizador Vulkan, sin elección |
| `--disable_caching` | indicador | off | desactive la caché parcial. RTM: no hay caché desde el principio |
| `--flush_cache` | indicador | off | elimine todas las películas parciales en caché. RTM: igual que arriba |
| `--seed N` | `int` | sin definir | semilla aleatoria. Equivalente en RTM: el parámetro del constructor de `Scene` `random_seed=...` |
| `-t, --transparent` | indicador | off | fondo transparente (salida `.mov`/`.webm`). RTM: la salida siempre es opaca |
| `-g, --save_pngs` | indicador | off | guarde PNG fotograma a fotograma (**obsoleto**, use `--format png`). RTM: `segment=(...)` exporta BMP |
| `-i, --save_as_gif` | indicador | off | guarde GIF (**obsoleto**, use `--format gif`). RTM: sin salida GIF |
| `--dry_run` | indicador | off | ejecute el pipeline sin escribir archivos ni abrir una ventana. Equivalente en RTM: `count_only=True` (solo cuenta fotogramas) |

### Opciones globales / de salida / de usabilidad y subcomandos (RTM no tiene CLI)

| Parámetro | Tipo | Por defecto | Descripción |
| --- | --- | --- | --- |
| `-c, --config_file path` | ruta | ninguno | especifique un archivo de configuración (**nota**: no hay ninguna opción `-c` para el color de fondo). RTM: no lee archivos de configuración |
| `-v, --verbosity` | enum | `INFO` | nivel de registro `DEBUG/INFO/WARNING/ERROR/CRITICAL`. Equivalente en RTM: `verbose=...` |
| `--progress_bar` | enum | `display` | barra de progreso `display` / `leave` (se mantiene tras el renderizado) / `none` (no se muestra). RTM: solo imprime una línea, `[FastRecord] Saved: ...` |
| `-p, --preview` | indicador | off | abra con un reproductor después del renderizado (OpenGL es una ventana de vista previa en vivo). Equivalente en RTM: `hidden=False` o `record_scene` |
| `-f, --show_in_file_browser` | indicador | off | muestre el archivo de salida en el gestor de archivos |
| `--custom_folders` | indicador | off | use la estructura de directorios de `[custom_folders]` del archivo de configuración |
| `--log_dir path` | ruta | — | directorio de registros. RTM: no escribe archivos de registro |
| `--log_to_file` | indicador | off | escriba los registros en un archivo. RTM: igual que arriba |
| `--tex_template path` | ruta | plantilla predeterminada | plantilla LaTeX personalizada. El punto de entrada del lado de RTM es `config.tex_template` / `config.tex_template_file` (**sí surte efecto**, medido el 2026-10-17, véase [03-Rutas-y-ventanas](03-Rutas-y-ventanas.md)); solo que no hay opción de línea de comandos |
| `--notify_outdated_version / --silent` | indicador | on | si se notifica sobre una nueva versión |
| `--no_latex_cleanup` | indicador | off | conserve los archivos intermedios de LaTeX. RTM no elimina `media/Tex` durante la grabación; use `clear_tex_cache()` para borrarlo |
| `--enable_gui` | indicador | off | panel de GUI de OpenGL |
| `--gui_location x,y` | `x,y` | `0,0` | posición del panel de GUI |
| `--fullscreen` | indicador | off | ventana en pantalla completa |
| `--force_window` | indicador | off | fuerce la apertura de una ventana. Equivalente en RTM: `hidden=False` |
| `--enable_wireframe` | indicador | off | depuración de estructura alámbrica de OpenGL |
| `--jupyter` | indicador | off | para el comando mágico de Jupyter (no renderiza de inmediato) |
| `--preview_command command` | `str` | ninguno | comando de vista previa personalizado |

Otros subcomandos (todos no admitidos): **`manim cfg`** gestiona `manim.cfg` (`write`/`show`/`export -d directory`); **`manim init`** genera el andamiaje (`project`/`scene`); **`manim plugins -l`** lista los plugins; **`manim checkhealth`** comprueba el estado de la instalación.

> Nota: en RTM esta tabla no está "rellenada pero es ineficaz" — más bien, **estos puntos de entrada simplemente no existen** — el comando `manim` **solo está disponible en un entorno donde ManimCE esté instalado por separado** (RTM no lo proporciona: en `real_time_manim/manim/` se han eliminado `cli/` y `__main__.py`, y `pyproject.toml` tampoco tiene script de consola).
>
> Con solo RTM instalado no puede producir el comando `manim`; tras instalar ManimCE por separado, este seguirá funcionando, salvo que lo que se renderiza es la imagen de CE. Para renderizar con RTM, escriba un script de Python que llame a `fast_record_scene` / `record_scene`. Para una comparación de imágenes de ambos lados, véase `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/README.md`.

### Comando de manim <-> llamada a RTM

Los dos ejemplos siguientes muestran las correspondencias más utilizadas. Las líneas de comandos se pueden copiar y pegar:

```bash
# ManimCE: renderizado por línea de comandos
manim -qh -o my_video --fps 60 scene.py Hello
```

```python
# RTM: llamada a función (mismo efecto)
from real_time_manim.record import fast_record_scene
fast_record_scene(Hello, out_path="my_video.mp4", fps=60)
```

#### Ejemplo: niveles de calidad `-q`

Cinco niveles y el nivel fijo de RTM uno al lado del otro en pantalla: ManimCE puede elegir desde 854×480@15 hasta 4K@60, mientras que RTM solo tiene el único nivel 1920×1080@60.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class QualityTiersDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # crea una ventana de RTM
        win.scene = self   # vincula la ventana de manim llamada "self" con la ventana de RTM llamada "win"
        rows = VGroup(
            Text("-ql    854x480 @ 15", font_size=32, color=GREY_B),
            Text("-qm    1280x720 @ 30", font_size=32, color=GREY_B),
            Text("-qh    1920x1080 @ 60", font_size=32, color=YELLOW),
            Text("-qp    2560x1440 @ 60", font_size=32, color=GREY_B),
            Text("-qk    3840x2160 @ 60", font_size=32, color=GREY_B),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)   # coloca los cinco niveles de calidad de arriba abajo
        note = Text("RTM: no tiers - size and fps are explicit", font_size=34,
                    color=ORANGE).to_edge(DOWN, buff=0.7)   # RTM solo tiene este único nivel
        self.add(rows)   # añade los cinco niveles de calidad a la escena
        win.play(FadeIn(rows, shift=UP * 0.2), run_time=0.8)   # funde la entrada de los cinco niveles de calidad
        win.play(Write(note), run_time=0.7)   # escribe el nivel fijo de RTM
        win.play(Wait(0.5))   # espera 0,5 s
        win.close()   # cierra la ventana de RTM
```

Qué hace este código: coloca los cinco niveles de calidad de `-ql` a `-qk` (resolución @ tasa de fotogramas) en una columna y los hace aparecer con fundido en pantalla, con `-qh` resaltado en amarillo — es el nivel de salida fijo de RTM; por último, escribe "RTM = 1920x1080 @ 60 only" en la parte inferior de la imagen.

Basta con recordar una cosa de este vídeo: **RTM no tiene niveles**; cualquier tamaño/tasa de fotogramas que pase se corrige a la fuerza a 1080p60 (para ver metraje real del aviso forzado, véase el ejemplo de `MLWindow` en [05-Opciones-de-grabación-y-ventana-de-RTM](05-Opciones-de-grabación-y-ventana-de-RTM.md)).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-quality_tiers.mp4" controls width="560"></video>

> Nota: los niveles `-q` y `--fps` no tienen ningún punto de entrada en RTM; los valores que introduzca en `MLWindow(w, h)` o `fast_record_scene(fps=...)` solo sirven para "activar una línea de aviso forzado". Si quiere una vista previa de baja resolución que se renderice más rápido, su única opción es reducir la escala con ffmpeg después del renderizado.

#### Ejemplo: línea de comandos <-> llamada a RTM

Un comando de ManimCE y su llamada equivalente en RTM, enfrentados arriba y abajo: el clip producido es el mismo; solo que un punto de entrada es la línea de comandos y el otro es una función.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CliEquivDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # crea una ventana de RTM
        win.scene = self   # vincula la ventana de manim llamada "self" con la ventana de RTM llamada "win"
        cli = Text("manim -qh -o my_video --fps 60 scene.py Hello",
                   font_size=30, color=ORANGE).shift(UP * 1.2)   # la línea de comandos de ManimCE
        same = Text("same output", font_size=26, color=GREY_B)   # la nota entre las dos líneas
        call = Text("fast_record_scene(Hello, out_path='my_video.mp4', fps=60)",
                    font_size=30, color=GREEN).shift(DOWN * 1.2)   # la llamada a la función de RTM
        self.add(cli, same, call)   # añade las tres líneas de texto a la escena
        win.play(FadeIn(cli, shift=UP * 0.2), run_time=0.6)   # primero, la línea de comandos
        win.play(FadeIn(same), run_time=0.4)   # después, la nota central
        win.play(FadeIn(call, shift=DOWN * 0.2), run_time=0.6)   # por último, la llamada de RTM
        win.play(Wait(0.5))   # espera 0,5 s
        win.close()   # cierra la ventana de RTM
```

Qué hace este código: tres líneas de texto aparecen con fundido por turnos — arriba está el comando completo de ManimCE `manim -qh -o my_video --fps 60 scene.py Hello`, la línea central "same output" indica que ambos producen el mismo clip, y abajo está la llamada equivalente en RTM `fast_record_scene(Hello, out_path='my_video.mp4', fps=60)`.

Regla mnemotécnica: `-o name` en la línea de comandos corresponde a `out_path`, `--fps` corresponde a `fps`, y los argumentos posicionales de nombre de archivo/nombre de escena corresponden al primer argumento de la función.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-cli_equiv.mp4" controls width="560"></video>

> Nota: el segundo argumento de `fast_record_scene` es directamente una **ruta de archivo** (con `.mp4`), no el "nombre sin extensión" de la línea de comandos; el argumento de escena puede ser una clase, una instancia o un invocable sin argumentos (véase el ejemplo de `scene` en [05-Opciones-de-grabación-y-ventana-de-RTM](05-Opciones-de-grabación-y-ventana-de-RTM.md)).

**Resumen**: las opciones de línea de comandos de ManimCE no existen en absoluto en RTM; la calidad está fija a 1080p60, la salida la dan los dos argumentos `out_path`/`fps`, y para ver el efecto use `hidden=False` o `record_scene`.

Si de verdad quiere ejecutar la línea de comandos de ManimCE (por ejemplo, solo para obtener un borrador de baja resolución), instale primero ManimCE por separado (`pip install "real-time-manim[test]"` o `pip install manim`); después de eso, el comando `manim` funciona como de costumbre, salvo que esa no es la imagen de RTM.

Los dos ejemplos son idénticos píxel por píxel en ambos motores (120 fotogramas / 2.00s, 126 fotogramas / 2.10s).

---

Véase también: [01-Calidad-y-salida](01-Calidad-y-salida.md) | [03-Rutas-y-ventanas](03-Rutas-y-ventanas.md) | [05-Opciones-de-grabación-y-ventana-de-RTM](05-Opciones-de-grabación-y-ventana-de-RTM.md)