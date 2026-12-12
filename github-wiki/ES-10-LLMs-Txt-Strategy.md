> [English](10-LLMs-Txt-Strategy) · [简体中文](ZH-10-LLMs-Txt-Strategy) · [繁體中文](TW-10-LLMs-Txt-Strategy) · [日本語](JA-10-LLMs-Txt-Strategy) · [한국어](KO-10-LLMs-Txt-Strategy) · [हिन्दी](HI-10-LLMs-Txt-Strategy) · **Español** · [Português](PT-10-LLMs-Txt-Strategy) · [Français](FR-10-LLMs-Txt-Strategy) · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

> Esta página describe una versión anterior de `llms.txt` (37–48 líneas). Ahora tiene 66 líneas, y se añadieron `llms-full.txt` y `python -m real_time_manim`; mandan la versión inglesa [English](10-LLMs-Txt-Strategy) y el árbol de código.

# 10 La estrategia de llms.txt

`llms.txt` tiene 37 líneas y 3 KB. La prueba contra la que se escribe es simple: **un agente que lea solo este archivo ya debe escribir un código distinto del que no leyó nada.** Esta página lo desmenuza línea por línea, para ver exactamente qué experiencia entrega.

## El resumen, cláusula por cláusula

El blockquote es una frase con seis hechos adentro. Cada cláusula está porque sin ella un agente la escribió mal.

| Cláusula de `llms.txt` | Lo que el agente hace al leerla | Qué evita |
| --- | --- | --- |
| "drives ManimCE's own Mobject/Animation model" | reutiliza las formas, animaciones y colores de ManimCE en vez de buscar equivalentes propios de RTM | inventarse una API, o asumir que RTM es un fork con vocabulario propio |
| "live 1920x1080@60 window" | deja de pedir resolución o tasa de fotogramas | escribir `MLWindow(960, 540)` y sorprenderse con `[rtm] forcing 1920x1080` |
| "1.9–2.8x faster MP4 recording" | trata la grabación como camino normal y cita un rango, no una promesa | decir "10× más rápido", o esquivar el grabador porque suena caro |
| "O(1) frame seeking" | recurre a `FrameServer` cuando necesita un fotograma, en vez de renderizar la película | renderizar 300 fotogramas para mirar el 240 |
| "MathTex via an in-process Typst backend" | escribe `MathTex` sin instalar LaTeX, y sabe que `Tex` es el que todavía lo pide | negarse a escribir fórmulas en una máquina sin TeX Live |
| "A Python library (no manim CLI); import `real_time_manim`, never `import manim` first" | llama `fast_record_scene(...)` desde un script; importa RTM antes que nada | invocar `manim` en la shell, o partir la identidad de clases importando `manim` primero |

Las dos frases siguientes son enrutamiento, no hechos: cuál de los tres documentos abrir después, la regla de precedencia (**árbol de código > `RTM-Wiki/zh_CN/` > traducciones**), y dónde va un bug (un issue con un `Scene` mínimo ejecutable; un error del wiki es un PR, no un issue).

## Lo que el agente retiene

Tras leerlo una vez, sin abrir una sola página del manual, ya se comporta así:

1. **Orden de import** — `import real_time_manim` primero; `import manim` antes reemplaza en silencio la copia incluida.
2. **No hay CLI** — las entradas son funciones: `fast_record_scene`, `record_scene`, `FrameServer`, `FramePreview`, `MLWindow`, `Timeline`.
3. **La forma de la escena** — `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`; las dos últimas son obligatorias, `atexit` es solo un respaldo.
4. **Salida fija** en 1920×1080 @ 60 fps; pedir otra cosa se corrige con un aviso impreso.
5. **Dos grabadores con dos contratos** — `fast_record_scene` es oculto y exacto por fotograma; `record_scene` muestra la ventana y muestrea el reloj real.
6. **Las fotos son baratas** — `FrameServer.save_frame(t, path)` renderiza un instante en ~10 ms; `FramePreview` es para scrubbing, no para exportar.
7. **Matemática sin LaTeX** — `MathTex` va por la vía Typst incluida; `Tex` sigue necesitando una instalación de TeX.
8. **ffmpeg es obligatorio** para video, y no viene incluido.
9. **Una ventana por proceso** — el paralelismo es `jobs=N` (procesos), no hilos.
10. **Dónde mirar después** — `RTM-Wiki/agent/README.md` para restricciones y mapa de archivos, luego un archivo de dominio, y por último el código.

Los puntos 1–9 son las trampas que de otro modo se aprenden leyendo un traceback de 200 líneas; el 10 es por qué el archivo es un índice y no un manual.

## Las veinte líneas

Cada línea es `- [Título](ruta): frase nominal`. La frase nominal es un **menú de lo que hay adentro**, no una oración — alcanza para decidir si conviene gastar un fetch.

| # | Sección | Entrada | Destino | Lo que el agente obtiene |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | Wiki para agentes (empezar acá) | `RTM-Wiki/agent/README.md` | hechos, restricciones duras, entradas, mapa de archivos, orden de lectura |
| 2 | Documentation | Runtime | `RTM-Wiki/agent/runtime.md` | instalación, `MLWindow`, grabadores, `Timeline` |
| 3 | Documentation | Escenas y cámaras | `RTM-Wiki/agent/scene-camera.md` | ciclo de vida, `play`/`wait`, cámaras, config |
| 4 | Documentation | Recetas y patrones | `RTM-Wiki/agent/patterns.md` | esqueletos `construct()` ejecutables |
| 5 | Documentation | Especificación de estilo | `RTM-Wiki/agent/style.md` | valores 3b1b medidos y la tabla editable detrás |
| 6 | Documentation | Trampas y catálogo de errores | `RTM-Wiki/agent/gotchas.md` | error → causa → arreglo |
| 7 | Documentation | Manual humano (zh_CN) | `RTM-Wiki/zh_CN/README.md` | 144 páginas; la fuente de verdad |
| 8 | Documentation | Manual humano (en_US) | `RTM-Wiki/en_US/README.md` | el mismo manual en inglés |
| 9 | Documentation | Recorrido a nivel de código | este GitHub wiki | la gira de internals en 10 capítulos |
| 10 | Getting Started | Instalación | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip, MoltenVK, ffmpeg, el extra Typst |
| 11 | Getting Started | Inicio rápido | `…/02-Quickstart.md` | primera escena, ventana en vivo, primer MP4 |
| 12 | Getting Started | Métodos de grabación | `…/03-Recording-Methods.md` | fast vs live, `FrameServer`, `FramePreview` |
| 13 | Getting Started | Guía para usuarios de ManimCE | `…/04-ManimCE-Users-Guide.md` | portar código manim existente |
| 14 | Getting Started | Guía para usuarios de ManimGL | `…/05-ManimGL-Users-Guide.md` | migrar desde ManimGL |
| 15 | Building Videos | Inicio rápido | `…/02-Quickstart.md` | la forma canónica, otra vez |
| 16 | Building Videos | Recetas y patrones | `RTM-Wiki/agent/patterns.md` | los esqueletos, otra vez |
| 17 | Building Videos | Escenas y cámaras | `RTM-Wiki/agent/scene-camera.md` | gramática de play, sections, subcaptions |
| 18 | Building Videos | Grabar a MP4 | `RTM-Wiki/agent/runtime.md` | modos de ejecución y APIs de grabación |
| 19 | Reporting Issues | Plantillas de issue | `.github/ISSUE_TEMPLATE/` | cinco plantillas; elija la correcta y llénala entera |
| 20 | Reporting Issues | Guía del agente para issues | `AGENTS.md` | reproducción mínima, entorno, comando `gh` |

Dos repeticiones deliberadas: `Quickstart`, `patterns` y `scene-camera` aparecen tanto bajo "Getting Started"/"Documentation" como bajo "Building Videos". El archivo se lee emparejando la tarea, no de arriba a abajo, así que un mismo destino puede figurar bajo la tarea que responde.

## El estilo con que está escrito

- **Primero la trampa, después la función.** La única cláusula escrita como prohibición es la que corrompe el comportamiento en silencio: *"never `import manim` first"*.
- **Números en lugar de adjetivos.** `1.9–2.8x`, `1920x1080@60`, `O(1)` — un rango, no "velocidad tremenda".
- **Frase nominal tras los dos puntos.** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` es un menú; las oraciones viven en el manual.
- **Imperativos para acciones.** "Start with the agent-facing condensed reference", "pick the right one and fill it fully".
- **Cada línea termina en un destino.** Ninguna entrada describe algo que el lector no pueda abrir en un fetch.
- **Un solo texto.** La documentación para agentes es solo en inglés, así que hay exactamente una frase que mantener verdadera.

## Lo que deliberadamente no está

- **Firmas de API y tablas de parámetros** — viven en `RTM-Wiki/agent/*.md`; duplicarlas crearía una segunda fuente de verdad que se desvanece.
- **Resúmenes página por página del manual de 144** — eso es el índice del propio manual.
- **Changelog, benchmarks, marketing** — nada de eso cambia el código que escribe un agente.
- **Traducciones** — un solo texto que mantener.

## Mantener el resumen sincronizado

No hay generador ni chequeo de CI. Cada ruta del archivo resuelve (un link roto es peor que no tener índice, porque el agente recae en adivinar), pero una **frase** puede quedar vieja: cuando llegó el backend de Linux, el resumen seguía diciendo "Windows 10+/macOS" hasta que alguien lo leyó y lo corrigió. Esa es la única regla de mantenimiento que importa: **si la matriz de plataformas, las entradas o las restricciones duras cambian, el resumen cambia en el mismo commit.**

Agregar una página es una línea; renombrar una página es editar esa misma línea en el mismo commit. Nada más en el archivo tiene que moverse.

## Límites

- Es un índice, no una especificación: si `llms.txt` y `real_time_manim/` discrepan, el código tiene razón.
- Asume que el modelo sigue los enlaces; un modelo que no puede hacer fetch recibe solo el resumen — por eso el resumen lleva los seis hechos que se rompen primero.
- Los nombres de sección calzan con la forma de este repositorio (un paquete, un manual, una referencia condensada); otro proyecto debería copiar la idea, no los encabezados.

> La referencia condensada a la que enruta se describe en [02 Modelo de ejecución](ES-02-Runtime-Model); los contratos de grabación que nombra están en [06 Grabación y paralelismo](ES-06-Recording).
