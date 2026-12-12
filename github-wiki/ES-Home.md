> [English](Home) · [简体中文](ZH-Home) · [繁體中文](TW-Home) · [日本語](JA-Home) · [한국어](KO-Home) · [हिन्दी](HI-Home) · **Español** · [Português](PT-Home) · [Français](FR-Home) · [Deutsch](DE-Home) · [Русский](RU-Home)

> Esta página es una traducción; mandan la versión inglesa [English](Home) y el árbol de código.

# Cómo funciona RTM

RTM (`real-time-manim`) es un **backend de renderizado en tiempo real para ManimCE acelerado por Vulkan**, no un fork de Manim. Conserva el modelo de datos `Mobject` / `Animation` de ManimCE y reemplaza solo la capa que lleva la escena a la pantalla.

La ruta principal:

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline (global, con búsqueda)
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  cámara / fondo / orden de dibujo / malla
   ▼
lista de comandos nativos (AddRect / AddPolygon / AddImageQuad / AddMesh...)
   │  Render_DrawScene → buffers de vértices
   ▼
render pass de Vulkan
   │  mallas → painter → imágenes → post
   ▼
swapchain → present / lectura de vuelta → ffmpeg / PNG
```

## Capítulos

| Capítulo | De qué trata |
| --- | --- |
| [01 Visión general y arquitectura](ES-01-Overview) | RTM frente a ManimCE, componentes, modos de ejecución, mapa de código |
| [02 Modelo de ejecución](ES-02-Runtime-Model) | ciclo de vida de `Scene`, `MLWindow`, `play()`, modo de programación |
| [03 Timeline y direccionamiento de fotogramas](ES-03-Timeline) | `Timeline`, `begin/evaluate/finalize`, acceso O(1) a cualquier fotograma |
| [04 Cola de dibujo y orden](ES-04-Paint-Pipeline) | orden de dibujo de CE, `z_index`, profundidad 3D, capa estática, lista de comandos |
| [05 La capa nativa de Vulkan](ES-05-Native-Layer) | swapchain, MSAA, pipelines nativos, profundidad, post, lectura de vuelta |
| [06 Grabación y paralelismo](ES-06-Recording) | fast record, `FrameServer`, pipe de ffmpeg, `jobs=N`, `prepare()` |
| [07 Mallas y 3D](ES-07-Mesh-And-3D) | `MeshBatch`, `MeshMobject`, mallas indexadas, iluminación, profundidad del painter |
| [08 Caché, rendimiento y límites](ES-08-Caching-and-Limits) | capas de caché, modelo de rendimiento, restricciones duras, diagnóstico |
| [09 Rendimiento por tipo de escena](ES-09-Performance) | aceleraciones medidas por carga, antes/después de las optimizaciones, método |
| [10 La estrategia de llms.txt](ES-10-LLMs-Txt-Strategy) | el único archivo escrito para un modelo: estructura, reglas, mantenimiento y por qué no es un segundo manual |

## Datos clave

- **El modelo de datos es ManimCE**: RTM llama a `setup()` / `construct()` / `tear_down()` y nunca dirige `Scene.render()`.
- **La salida está fijada en 1920×1080@60**, con una `MLWindow` por proceso.
- **Las escenas son direccionables**: `FrameServer` ejecuta `construct()` una vez y luego `render_frame(t)` es O(1).
- **La grabación comparte la ruta de renderizado**: `fast_record_scene` simplemente pasa los píxeles leídos a ffmpeg.
- **El código es la documentación**: cada capítulo termina con los archivos que importan; ante la duda, lea el código.

> Instalación: `pip install -U real-time-manim`. En macOS además `brew install molten-vk`; para grabar hace falta `ffmpeg`.
