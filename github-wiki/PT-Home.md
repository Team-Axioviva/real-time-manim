> [English](Home) · [简体中文](ZH-Home) · [繁體中文](TW-Home) · [日本語](JA-Home) · [한국어](KO-Home) · [हिन्दी](HI-Home) · [Español](ES-Home) · **Português** · [Français](FR-Home) · [Deutsch](DE-Home) · [Русский](RU-Home)

> Esta página é uma tradução; valem a versão inglesa [English](Home) e a árvore de código.

# Como o RTM funciona

O RTM (`real-time-manim`) é um **backend de renderização em tempo real acelerado por Vulkan para o ManimCE**, não um fork do Manim. Ele mantém o modelo de dados `Mobject` / `Animation` do próprio ManimCE e substitui apenas a camada que leva a cena à tela.

O caminho principal:

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline (global, com busca por posição)
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  câmera / fundo / ordem de desenho / malha
   ▼
lista de comandos nativa (AddRect / AddPolygon / AddImageQuad / AddMesh...)
   │  Render_DrawScene → buffers de vértices
   ▼
render pass do Vulkan
   │  malha → painter → imagens → post
   ▼
swapchain → present / leitura de volta → ffmpeg / PNG
```

## Capítulos

| Capítulo | Do que trata |
| --- | --- |
| [01 Visão geral e arquitetura](PT-01-Overview) | RTM vs. ManimCE, componentes, modos de execução, mapa do código |
| [02 Modelo de execução](PT-02-Runtime-Model) | ciclo de vida da `Scene`, `MLWindow`, `play()`, modo de agendamento |
| [03 Timeline e endereçamento de quadros](PT-03-Timeline) | `Timeline`, `begin/evaluate/finalize`, acesso O(1) a qualquer quadro |
| [04 Fila de desenho e ordem](PT-04-Paint-Pipeline) | ordem de desenho do CE, `z_index`, profundidade 3D, camada estática, lista de comandos |
| [05 A camada nativa de Vulkan](PT-05-Native-Layer) | swapchain, MSAA, pipelines nativos, profundidade, post, leitura de volta |
| [06 Gravação e paralelismo](PT-06-Recording) | fast record, `FrameServer`, pipe do ffmpeg, `jobs=N`, `prepare()` |
| [07 Malhas e 3D](PT-07-Mesh-And-3D) | `MeshBatch`, `MeshMobject`, malhas indexadas, iluminação, profundidade do painter |
| [08 Caches, desempenho e limites](PT-08-Caching-and-Limits) | camadas de cache, modelo de desempenho, restrições duras, diagnóstico |
| [09 Desempenho por tipo de cena](PT-09-Performance) | acelerações medidas por carga, antes/depois das otimizações, método |
| [10 A estratégia do llms.txt](PT-10-LLMs-Txt-Strategy) | o único arquivo escrito para o modelo: estrutura, regras, manutenção e por que ele não é um segundo manual |

## Fatos-chave

- **O modelo de dados é o ManimCE**: o RTM chama `setup()` / `construct()` / `tear_down()` e nunca dirige o `Scene.render()`.
- **Saída fixa em 1920×1080@60**, um `MLWindow` por processo.
- **As cenas são endereçáveis**: o `FrameServer` roda `construct()` uma vez e depois `render_frame(t)` é O(1).
- **A gravação compartilha o caminho de render**: `fast_record_scene` apenas entrega os pixels lidos ao ffmpeg.
- **O código é a documentação**: cada capítulo termina nos arquivos que importam; na dúvida, leia o código.

> Instalação: `pip install -U real-time-manim`. No macOS também `brew install molten-vk`; para gravar é preciso `ffmpeg`.
