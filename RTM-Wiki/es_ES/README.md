# RTM-Wiki (manual en español)

> **Esta traducción va una revisión por detrás.** Para lo nuevo (el formato de salida: 1920×1080@60 por defecto, configurable hasta 320–7680 px / 1–240 fps) manda la versión inglesa [en_US](../en_US/README.md) y el árbol de código.

Una instantánea del manual en español para Real-Time-Manim (RTM): **123 páginas**, 9 capítulos, **351** clips de ejemplo.

Cada API tiene su propia sección, cada una con un vídeo de ejemplo; las tablas de parámetros detallan «qué puede pasar / qué no debería / por qué no tiene efecto».

## Estructura

```
RTM-Wiki/
└─ es_ES/
   ├─ README.md          ← este archivo (visión general)
   ├─ 00-Introducción/           6 páginas   instalación, inicio rápido, métodos de grabación, guías de usuario de ManimCE/ManimGL, LLM y agentes
   ├─ 01-Escenas-y-Cámaras/       17 páginas   ciclo de vida de la escena, play, escenas especiales, cámaras, config
   ├─ 02-Mobject/                 16 páginas   construcción y contenedores, posicionamiento, medición, transformaciones, estilo, copia, updaters
   ├─ 03-Animaciones/               32 páginas   creación/eliminación, desvanecimientos, transformaciones, énfasis, crecimiento, movimiento/rotación, composición, texto y números
   ├─ 04-Formas-y-Texto/          23 páginas   geometría, líneas y flechas, polígonos, anotaciones, booleanos, estilos, Text/LaTeX/Typst/matrices/tablas/imágenes
   ├─ 05-Coordenadas-y-gráficas/    14 páginas   recta numérica, Axes, conversión, cuadrículas, curvas, áreas, polar, BarChart, marcas
   ├─ 06-Tridimensional/         5 páginas   primitivas 3D, superficies, poliedros, utilidades
   ├─ 07-Grafos-y-campos-vectoriales/  4 páginas   Graph/DiGraph, campos vectoriales, líneas de corriente
   └─ 08-Utilidades/                 6 páginas   colores, rate functions, constantes de dirección, utilidades de vectores y geometría
```

Dentro de un capítulo:

```
<chapter>/README.md             el índice del capítulo (lista de páginas + el clip de ejemplo y el punto de entrada del código fuente de cada página)
<chapter>/<page>.md             la página (título + introducción + una sección por función: firma / tabla de parámetros / código de ejemplo / vídeo / notas)
../en_US/<chapter>/assets/RTM output    los clips de ejemplo del capítulo (los mp4 incrustados en las páginas)
<chapter>/assets/RTM code/      los scripts de demostración que producen esos clips (los bloques de código de la página coinciden palabra por palabra)
```

## Cómo leerlo

1. Empiece por el `README.md` del capítulo y luego abra las páginas que necesite;
2. Cada página tiene una forma fija: **una sección por función (o grupo de parámetros)**, que contiene una firma, una tabla de parámetros, código de ejemplo completo, un vídeo de ejemplo y notas opcionales;
3. En las tablas de parámetros: **puede rellenar** = valores utilizables; **no rellenar** = la clave sí actúa, déjala en paz; **no cableado/a** = RTM no lee esa clave (la descripción indica la alternativa);
4. El vídeo solo demuestra el efecto del parámetro; la tabla de parámetros y el texto «Qué hace este código» son la referencia.

## Cómo producir los ejemplos

Los scripts de ejemplo dependen solo de RTM (`fast_record_scene` renderiza offline, sin ventana):

```powershell
# una página: renderiza todos los ejemplos de la página y los concatena en el vídeo de la página (escrito en ../en_US/<chapter>/assets/RTM output)
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py"

# renderizar un solo ejemplo
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py" decimal
```

- La salida está fijada en **1920×1080@60** (un script que escriba `MLWindow(960, 540)` se corrige e imprime un aviso; eso es lo esperado);
- Para ejecutar un script se necesita `PYTHONPATH` apuntando a la raíz del repositorio real-time-manim (o ejecutarlo desde dentro de ese repositorio);
- El `<video>` de cada página está en `../en_US/<chapter>/assets/RTM output`, con el nombre `<page>-<sample>.mp4`.

## Cachés (tres capas, se vacían de forma distinta)

| caché | dónde | qué guarda | cómo vaciar |
| --- | --- | --- | --- |
| fórmulas LaTeX / Typst | `media/Tex` (+ `tex_cache/`) | recompilar matemáticas | `clear_tex_cache()` (`dry_run=True` para previsualizar) |
| texto → SVG (Pango) | `media/texts/<hash>.svg` | volver a ejecutar el layout de Pango, ~2 ms por cadena | `clear_media()` |
| SVG analizado → mobjects | memoria del proceso (`SVG_HASH_TO_MOB_MAP`) | análisis con `svgelements` + un VMobject por glifo, 4–20 ms por cadena | fin del proceso; `Text(use_svg_cache=False)` lo desactiva por objeto |

```python
from real_time_manim import (
    restore_tex_cache, save_tex_cache, clear_tex_cache, clear_media,
)

restore_tex_cache("tex_cache")   # antes: devuelve los SVG de fórmulas guardados a media/Tex
save_tex_cache("tex_cache")      # después: conserva las fórmulas recién compiladas
clear_tex_cache()                # borra media/Tex y tex_cache/ (dry_run=True para previsualizar)
clear_media()                    # borra todo el árbol media/, incluido media/texts
```

- **`clear_tex_cache()` no toca `media/texts`**; los SVG de texto necesitan `clear_media()`.
- `fast_record_scene(..., cleanup=True)` es el valor por defecto y elimina solo la salida transitoria de esta ejecución
  (vídeos, imágenes, películas parciales, secciones, registros); las cachés compartidas `media/Tex` y `media/texts`
  sobreviven y se reutilizan en el siguiente renderizado. Pase `cleanup=False` para conservar también la salida transitoria de esta ejecución.
- El hash de texto cubre el contenido **y** el estilo (fuente, tamaño, color, `t2c`, interlineado, ligaduras), por lo que una copia roja y una azul son archivos distintos.
- La capa en memoria está limitada por FIFO a 256 entradas y solo almacena a partir de la **segunda** construcción de una cadena; las etiquetas repetidas se construyen ~2,5× más rápido, mientras que cada nuevo valor de `DecimalNumber` no se ve afectado.