> [English](Home) · [简体中文](ZH-Home) · [繁體中文](TW-Home) · [日本語](JA-Home) · [한국어](KO-Home) · [हिन्दी](HI-Home) · [Español](ES-Home) · [Português](PT-Home) · [Français](FR-Home) · [Deutsch](DE-Home) · **Русский**

> Эта страница — перевод; верны английская версия [English](Home) и дерево исходников.

# Как устроен RTM

RTM (`real-time-manim`) — это **ускоренный Vulkan рендер-бэкенд реального времени для ManimCE**, а не форк Manim. Он сохраняет модель данных `Mobject` / `Animation` самого ManimCE и заменяет только тот слой, который выводит сцену на экран.

Основной путь:

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline (глобальная, адресуемая)
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  камера / фон / порядок отрисовки / mesh
   ▼
список нативных команд (AddRect / AddPolygon / AddImageQuad / AddMesh...)
   │  Render_DrawScene → вершинные буферы
   ▼
render pass Vulkan
   │  mesh → painter → изображения → пост
   ▼
swapchain → present / обратное чтение → ffmpeg / PNG
```

## Главы

| Глава | О чём |
| --- | --- |
| [01 Обзор и архитектура](RU-01-Overview) | RTM и ManimCE, компоненты, режимы исполнения, карта кода |
| [02 Модель исполнения](RU-02-Runtime-Model) | жизненный цикл `Scene`, `MLWindow`, `play()`, режим планирования |
| [03 Timeline и адресация кадров](RU-03-Timeline) | `Timeline`, `begin/evaluate/finalize`, доступ к любому кадру за O(1) |
| [04 Очередь отрисовки и порядок](RU-04-Paint-Pipeline) | порядок отрисовки CE, `z_index`, 3D-глубина, статический слой, список команд |
| [05 Нативный слой Vulkan](RU-05-Native-Layer) | swapchain, MSAA, нативные конвейеры, глубина, пост, обратное чтение |
| [06 Запись и параллелизм](RU-06-Recording) | fast record, `FrameServer`, pipe ffmpeg, `jobs=N`, `prepare()` |
| [07 Mesh-поверхности и 3D](RU-07-Mesh-And-3D) | `MeshBatch`, `MeshMobject`, индексные mesh, освещение, глубина painter |
| [08 Кеши, производительность и ограничения](RU-08-Caching-and-Limits) | уровни кеширования, модель производительности, жёсткие ограничения, диагностика |
| [09 Производительность по типам сцен](RU-09-Performance) | измеренное ускорение по нагрузкам, до/после оптимизаций, методика |
| [10 Стратегия llms.txt](RU-10-LLMs-Txt-Strategy) | единственный файл, написанный для модели: состав, правила, сопровождение и почему это не второй мануал |

## Ключевые факты

- **Модель данных — ManimCE**: RTM вызывает `setup()` / `construct()` / `tear_down()` и никогда не запускает `Scene.render()`.
- **Вывод зафиксирован: 1920×1080@60**, одно `MLWindow` на процесс.
- **Сцены адресуются напрямую**: `FrameServer` выполняет `construct()` один раз, дальше `render_frame(t)` — O(1).
- **Запись идёт по тому же пути рендера**: `fast_record_scene` просто подаёт прочитанные пиксели в ffmpeg.
- **Код — это документация**: каждая глава заканчивается списком нужных файлов; сомневаетесь — читайте код.

> Установка: `pip install -U real-time-manim`. В macOS дополнительно `brew install molten-vk`; для записи нужен `ffmpeg`.
