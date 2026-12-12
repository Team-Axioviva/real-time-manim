> [English](09-Performance) · [简体中文](ZH-09-Performance) · [繁體中文](TW-09-Performance) · [日本語](JA-09-Performance) · [한국어](KO-09-Performance) · [हिन्दी](HI-09-Performance) · **Español** · [Português](PT-09-Performance) · [Français](FR-09-Performance) · [Deutsch](DE-09-Performance) · [Русский](RU-09-Performance)

> La tabla de rendimiento de esta página es la versión antigua de 2 columnas. La tabla principal actual tiene 4 (RTM por defecto / CE por defecto / RTM óptimo / CE óptimo); mandan la versión inglesa [English](09-Performance) y el árbol de código.

# 09 Rendimiento por tipo de escena

RTM no es N× más rápido de manera uniforme. Una escena de 9.800 caras de superficie y una de 10 etiquetas presionan partes distintas del stack, y la diferencia contra ManimCE depende de cuál parte domina. Esta página mide una carga representativa por tipo de escena en la misma máquina.

## RTM vs. ManimCE

| Tipo de escena | Carga (4 s @ 1080p60) | ManimCE 0.21 | RTM 2.0.12 | Aceleración |
| --- | --- | ---: | ---: | ---: |
| Primitivas vectoriales | 120 cuadrados girando + 2 etiquetas | 10.1 s · 42 ms/f | 6.6 s · 27 ms/f | **1.5×** |
| Vectorial densa | 800 círculos girando | 44.3 s · 184 ms/f | 32.7 s · 136 ms/f | **1.4×** |
| Texto | 10 etiquetas con updaters | 6.9 s · 29 ms/f | 5.6 s · 23 ms/f | **1.2×** |
| Fondo estático | 1.200 cuadrados + 8 etiquetas, un girador | 4.8 s · 20 ms/f | 3.4 s · 14 ms/f | **1.4×** |
| Imagen | estática 1600×900, crecimiento lento | 44.9 s · 187 ms/f | 3.3 s · 14 ms/f | **14×** |
| Imagen + scrim | imagen + scrim alpha 480×270 | 83.4 s · 347 ms/f | 2.6 s · 11 ms/f | **32×** |
| Superficie densa — painter | 9.800 caras, 60 fotogramas | 4.5 s/fotograma | 3.2 s/fotograma | **1.4×** |
| Superficie densa — mesh | las mismas caras por `MeshBatch` | 4.5 s/fotograma | 2.5 ms/fotograma | **~1.800×** |

Las seis primeras filas son grabaciones completas de 240 fotogramas (mediana de 3 corridas). Las dos últimas son costo de render por fotograma sobre un clip de 60: CE a 1080p60, RTM a través de `FrameServer`.

## Cómo leer la tabla

- **Las imágenes son la mayor ganancia 2D.** Una textura se sube una vez y la GPU la escala; la ruta Cairo de ManimCE re-dibuja y re-escala la imagen en CPU cada fotograma mientras crece. El scrim alpha es gratis después de su primera subida, así que sumar una capa a pantalla completa casi no cuesta.
- **El 3D denso depende de la ruta, no del motor.** En 9.800 caras la ruta painter de RTM solo le gana ~1.4× a CE, porque ambas rellenan polígonos en CPU. El salto lo da `MeshBatch` / `MeshMobject`, que entrega esa geometría al buffer de profundidad de la GPU — esa es la fila de ~1.800×. Para miles de caras, use la ruta de mallas.
- **Vectoriales, estáticas y de texto están limitadas por CPU en ambos lados**, de ahí la brecha de 1.2–1.5×. La capa estática vuelve casi gratis el re-dibujo de RTM, pero cairo ya es rápido cuando nada se mueve; los fotogramas de texto están dominados por la rasterización en ambos motores, y el caché de texto ayuda a la construcción, no al rasterizado por fotograma.
- **Un solo número para "RTM es más rápido" engaña.** El 1.9–2.8× del README es un rango para escenas mixtas de 15 segundos; las cargas acá son uniformes, así las filas 2D simples caen a 1.2–1.5× mientras las de imagen y mallas quedan muy arriba.

## Antes / después de las optimizaciones

Estas son las mejoras internas que produjeron los números de arriba (de los registros de optimización; no todas re-medidas hoy):

| Optimización | Carga | Antes | Después |
| --- | --- | ---: | ---: |
| horneado de la capa estática | 1.200 formas estáticas + un girador | 160 ms/fotograma de re-dibujo | un quad por fotograma |
| caché de texturas de imagen | 8 imágenes invisibles 1600×900 | 82 ms/fotograma (67 ms de imagen) | base ~15 ms/fotograma |
| reconstrucción repetida de `Text` | etiqueta de 50 caracteres, segunda construcción | 36 ms | 18 ms |
| construcción indexada de batch | 18.432 quads, vista invariable | 13.4 ms | 0.04 ms (caché) |
| `MeshMobject` iluminado | torno de 9.800 caras orbitando | 3.4–4.2 s/fotograma | 38–41 ms/fotograma |
| horneado de malla | 9.800 caras | 0.50 s | 0.137 s |

Las dos primeras filas son costos por fotograma y escalan con la duración del clip. `Text` y la construcción indexada son costos de una vez; la fila del `MeshMobject` iluminado es por fotograma; el horneado de la malla ocurre una sola vez.

## Método

- **Máquina**: Intel Core Ultra 7 356H (16C), GPU integrada Intel Arc, 31.4 GB RAM, Windows 11 26200, Python 3.12.4.
- **Versiones**: `real-time-manim` 2.0.12, ManimCE 0.21.0 (Cairo), el mismo árbol de código.
- **Cargas**: 1920×1080 @ 60 fps, 240 fotogramas (4.0 s), un proceso; el caché de ManimCE desactivado (`disable_caching`), RTM corre con sus cachés normales en proceso. Ambos lados usan las mismas formas, fuentes, colores y updaters; solo el renderizador cambia.
- **Grabación**: RTM con `fast_record_scene` (ventana oculta, lectura por fotograma → pipe a ffmpeg); ManimCE con `Scene.render` (Cairo → PyAV). Ambos codifican H.264 a la misma resolución y tasa.
- **Corridas**: tres pasadas por carga; la tabla reporta la mediana. En esta laptop las cargas livianas pueden moverse 2–3× cuando hay otras cosas corriendo, así que tome una fila como indicativa, no exacta.
- **Superficies**: los tiempos de painter y `MeshBatch` de RTM salen de `FrameServer.render_frame` (sin codificar, mediana de 3); los 4.5 s/fotograma de CE son un render único completo de 60 fotogramas. Perjudica levemente a RTM (su número no incluye codificación) y así queda la comparación conservadora.

## Advertencias

- Los resultados dependen de la carga. Geometría más densa, más transparencia o más texto se mueven por los mismos ejes pero no a los mismos números.
- Los dos renderizadores no producen imágenes idénticas byte a byte (antialiasing, MSAA y rasterizado de texto difieren), así que esto es una comparación de throughput, no un pixel-diff.
- Los relojes de laptop y el ancho de banda de la GPU integrada varían con la temperatura; vuelva a correr el banco sobre la máquina objetivo antes de citar un número.
- `jobs=N` no está en esta tabla: canjea arranque de procesos y overhead de codificación por fotogramas paralelos, ayuda en escenas largas, no en clips de 4 segundos.

> Las capas de caché detrás de estos números están en [08 Caché, rendimiento y límites](ES-08-Caching-and-Limits).
