> [English](09-Performance) · [简体中文](ZH-09-Performance) · [繁體中文](TW-09-Performance) · [日本語](JA-09-Performance) · [한국어](KO-09-Performance) · [हिन्दी](HI-09-Performance) · [Español](ES-09-Performance) · **Português** · [Français](FR-09-Performance) · [Deutsch](DE-09-Performance) · [Русский](RU-09-Performance)

> A tabela de desempenho desta página é a versão antiga de 2 colunas. A tabela principal atual tem 4 (RTM padrão / CE padrão / RTM ideal / CE ideal); valem a versão inglesa [English](09-Performance) e a árvore de código.

# 09 Desempenho por tipo de cena

O RTM não é N× mais rápido de forma uniforme. Uma cena de 9.800 faces de superfície e uma cena de 10 rótulos pressionam partes completamente diferentes da pilha, e a distância para o ManimCE depende de qual parte domina. Esta página mede uma carga representativa por tipo de cena na mesma máquina.

## RTM vs. ManimCE

| Tipo de cena | Carga (4 s @ 1080p60) | ManimCE 0.21 | RTM 2.0.12 | Aceleração |
| --- | --- | ---: | ---: | ---: |
| Primitivas vetoriais | 120 quadrados girando + 2 rótulos | 10.1 s · 42 ms/q | 6.6 s · 27 ms/q | **1.5×** |
| Vetorial densa | 800 círculos girando | 44.3 s · 184 ms/q | 32.7 s · 136 ms/q | **1.4×** |
| Texto | 10 rótulos com updaters | 6.9 s · 29 ms/q | 5.6 s · 23 ms/q | **1.2×** |
| Fundo estático | 1.200 quadrados + 8 rótulos, um girador | 4.8 s · 20 ms/q | 3.4 s · 14 ms/q | **1.4×** |
| Imagem | 1600×900 parada, crescendo devagar | 44.9 s · 187 ms/q | 3.3 s · 14 ms/q | **14×** |
| Imagem + scrim | imagem + scrim alpha 480×270 | 83.4 s · 347 ms/q | 2.6 s · 11 ms/q | **32×** |
| Superfície densa — painter | 9.800 faces, 60 quadros | 4.5 s/quadro | 3.2 s/quadro | **1.4×** |
| Superfície densa — mesh | as mesmas faces via `MeshBatch` | 4.5 s/quadro | 2.5 ms/quadro | **~1.800×** |

As seis primeiras linhas são gravações completas de 240 quadros (mediana de 3 execuções). As duas últimas são custo de render por quadro num clipe de 60: CE em 1080p60 completo, RTM via `FrameServer`.

## Como ler a tabela

- **Entre cargas 2D, imagem é a maior vitória.** A textura sobe uma vez e a GPU escala; o caminho Cairo do ManimCE redesenha e reescala a imagem na CPU a cada quadro do crescimento. O scrim alpha fica de graça depois do primeiro upload, então somar mais uma camada de tela cheia quase não custa.
- **3D denso depende do caminho, não do motor.** Com 9.800 faces o caminho painter do RTM só ganha ~1,4× do CE, porque os dois enchem polígonos na CPU. O degrau vem do `MeshBatch` / `MeshMobject`, que entrega a mesma geometria ao buffer de profundidade da GPU — essa é a linha de ~1.800×. Para milhares de faces, use o caminho de malha.
- **Vetorial, estática e texto são limitadas por CPU dos dois lados**, por isso a distância fica em 1.2–1.5×. A camada estática deixa o redesenho do RTM quase de graça, mas o cairo já é rápido quando nada se move; quadros de texto são dominados pela rasterização nos dois motores, e o cache de texto ajuda a construção, não a rasterização por quadro.
- **Um número único para "RTM é mais rápido" engana.** O 1.9–2.8× do README é uma faixa para cenas mistas de 15 segundos; as cargas aqui são uniformes, então as linhas 2D simples pousam em 1.2–1.5×, enquanto imagem e malha ficam muito acima.

## Antes / depois das otimizações

Estas são as vitórias internas que produziram os números acima (dos registros de otimização; nem tudo remedido hoje):

| Otimização | Carga | Antes | Depois |
| --- | --- | ---: | ---: |
| assadura da camada estática | 1.200 formas paradas + um girador | 160 ms/quadro de redesenho | um quad por quadro |
| cache de textura de imagem | 8 imagens invisíveis 1600×900 | 82 ms/quadro (67 ms de imagem) | base ~15 ms/quadro |
| reconstrução de `Text` | rótulo de 50 caracteres, segunda construção | 36 ms | 18 ms |
| construção de batch indexado | 18.432 quads, view inalterada | 13.4 ms | 0.04 ms (cache) |
| `MeshMobject` iluminado | torno de 9.800 faces, girando | 3.4–4.2 s/quadro | 38–41 ms/quadro |
| assadura da malha | 9.800 faces | 0.50 s | 0.137 s |

As duas primeiras linhas são custo por quadro e escalam com o comprimento do clipe. `Text` e o batch indexado são custo de construção único; a linha do `MeshMobject` iluminado é por quadro; a assadura da malha acontece uma vez.

## Método

- **Máquina**: Intel Core Ultra 7 356H (16C), GPU integrada Intel Arc, 31.4 GB RAM, Windows 11 26200, Python 3.12.4.
- **Versões**: `real-time-manim` 2.0.12, ManimCE 0.21.0 (Cairo), a mesma árvore de código.
- **Cargas**: 1920×1080 @ 60 fps, 240 quadros (4.0 s), processo único; cache do ManimCE desligado (`disable_caching`), RTM com seus caches normais em processo. Os dois lados usam as mesmas formas, fontes, cores e updaters; só o renderizador muda.
- **Gravação**: RTM com `fast_record_scene` (janela oculta, leitura por quadro → ffmpeg); ManimCE com `Scene.render` (Cairo → PyAV). Os dois codificam H.264 na mesma resolução e taxa.
- **Execuções**: três passagens por carga; a tabela traz a mediana. Nesta laptop, cargas leves podem variar 2–3× com outros trabalhos rodando; trate uma linha como indicativa, não exata.
- **Superfícies**: os tempos do painter e do `MeshBatch` do RTM vêm de `FrameServer.render_frame` (sem codificação, mediana de 3); os 4.5 s/quadro do CE são um render completo único de 60 quadros. Isso prejudica um pouco o RTM (seu número não inclui codificação) e é a escolha conservadora.

## Ressalvas

- Resultados dependem da carga. Densidade geométrica, transparência ou volume de texto diferentes movem os números pelos mesmos eixos, mas não para os mesmos valores.
- Os dois renderizadores não produzem imagens byte-idênticas (antialiasing, MSAA e rasterização de texto diferem), então isto é comparação de vazão, não pixel-diff.
- Clocks de laptop e banda da GPU integrada oscilam com temperatura; remeça na máquina alvo antes de citar número.
- `jobs=N` não está nesta tabela: troca partida de processo e overhead de codificação por quadros paralelos, ajuda em cena longa, não em clipe de 4 segundos.

> As camadas de cache por trás destes números estão em [08 Caches, desempenho e limites](PT-08-Caching-and-Limits).
