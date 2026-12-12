> [English](10-LLMs-Txt-Strategy) · [简体中文](ZH-10-LLMs-Txt-Strategy) · [繁體中文](TW-10-LLMs-Txt-Strategy) · [日本語](JA-10-LLMs-Txt-Strategy) · [한국어](KO-10-LLMs-Txt-Strategy) · [हिन्दी](HI-10-LLMs-Txt-Strategy) · [Español](ES-10-LLMs-Txt-Strategy) · **Português** · [Français](FR-10-LLMs-Txt-Strategy) · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

> Esta página descreve uma versão anterior do `llms.txt` (37–48 linhas). Agora são 66 linhas, e foram acrescentados `llms-full.txt` e `python -m real_time_manim`; valem a versão inglesa [English](10-LLMs-Txt-Strategy) e a árvore de código.

# 10 A estratégia do llms.txt

O `llms.txt` tem 37 linhas e 3 KB. O teste pelo qual ele é escrito é simples: **um agente que lê só este arquivo já deve escrever um código diferente do que não leu nada.** Esta página desmonta o arquivo linha a linha, para você ver exatamente que experiência ele entrega.

## O resumo, cláusula a cláusula

O blockquote é uma frase com seis fatos. Cada cláusula está ali porque sem ela algum agente errou.

| Cláusula no `llms.txt` | O que o agente passa a fazer | O que ela evita |
| --- | --- | --- |
| "drives ManimCE's own Mobject/Animation model" | reutiliza formas, animações e cores do ManimCE em vez de procurar equivalentes do RTM | inventar API, ou achar que o RTM é um fork com vocabulário próprio |
| "live 1920x1080@60 window" | para de pedir resolução ou taxa de quadros | escrever `MLWindow(960, 540)` e se surpreender com `[rtm] forcing 1920x1080` |
| "1.9–2.8x faster MP4 recording" | trata a gravação como caminho normal e cita faixa, não promessa | afirmar "10× mais rápido", ou evitar o gravador porque parece caro |
| "O(1) frame seeking" | pega o `FrameServer` quando precisa de um quadro, em vez de renderizar o filme | renderizar 300 quadros para olhar o quadro 240 |
| "MathTex via an in-process Typst backend" | escreve `MathTex` sem instalar LaTeX e sabe que `Tex` é o que ainda pede | recusar fórmulas numa máquina sem TeX Live |
| "A Python library (no manim CLI); import `real_time_manim`, never `import manim` first" | chama `fast_record_scene(...)` dum script; importa RTM antes de tudo | chamar `manim` na shell, ou partir a identidade das classes importando `manim` primeiro |

As duas frases seguintes são roteamento, não fato: qual dos três documentos abrir em seguida, a regra de precedência (**árvore de código > `RTM-Wiki/zh_CN/` > traduções**) e para onde vai o bug (issue com `Scene` mínimo executável; erro de wiki se conserta por PR, não por issue).

## O que o agente leva

Depois de uma leitura, sem abrir página nenhuma do manual, ele já se comporta assim:

1. **Ordem de import** — `import real_time_manim` primeiro; `import manim` antes troca em silêncio a cópia embutida.
2. **Sem CLI** — os pontos de entrada são funções: `fast_record_scene`, `record_scene`, `FrameServer`, `FramePreview`, `MLWindow`, `Timeline`.
3. **A forma da cena** — `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`; as duas últimas são obrigatórias, `atexit` é só uma rede.
4. **Saída fixa** em 1920×1080 @ 60 fps; pedir outra coisa é corrigido com aviso impresso.
5. **Dois gravadores, dois contratos** — `fast_record_scene` é oculta e exata por quadro; `record_scene` mostra a janela e amostra o relógio real.
6. **Stills são baratos** — `FrameServer.save_frame(t, path)` renderiza um instante em ~10 ms; `FramePreview` serve para scrubbing, não para exportar.
7. **Matemática sem LaTeX** — `MathTex` vai pela via Typst embutida; `Tex` ainda pede instalação TeX.
8. **ffmpeg é obrigatório** para vídeo, e não vem no pacote.
9. **Uma janela por processo** — paralelismo é `jobs=N` (processos), não threads.
10. **Para onde olhar depois** — `RTM-Wiki/agent/README.md` para restrições e mapa de arquivos, depois um arquivo de domínio, depois o código.

Os pontos 1–9 são as armadilhas que, sem leitura, se aprendem por um traceback de 200 linhas; o ponto 10 é por que o arquivo é índice, não manual.

## As vinte linhas

Cada linha é `- [Título](caminho): frase nominal`. A frase nominal é um **menu do que tem dentro**, não uma frase — o suficiente para decidir se vale gastar um fetch.

| # | Seção | Entrada | Destino | O que o agente ganha |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | Wiki do agente (comece aqui) | `RTM-Wiki/agent/README.md` | fatos, restrições duras, entradas, mapa de arquivos, ordem de leitura |
| 2 | Documentation | Runtime | `RTM-Wiki/agent/runtime.md` | instalação, `MLWindow`, gravadores, `Timeline` |
| 3 | Documentation | Cenas e câmeras | `RTM-Wiki/agent/scene-camera.md` | ciclo de vida da cena, `play`/`wait`, câmeras, config |
| 4 | Documentation | Receitas e padrões | `RTM-Wiki/agent/patterns.md` | esqueletos `construct()` prontos para rodar |
| 5 | Documentation | Especificação de estilo | `RTM-Wiki/agent/style.md` | valores 3b1b medidos e a tabela editável por trás |
| 6 | Documentation | Armadilhas e catálogo de erros | `RTM-Wiki/agent/gotchas.md` | erro → causa → conserto |
| 7 | Documentation | Manual humano (zh_CN) | `RTM-Wiki/zh_CN/README.md` | 144 páginas; a fonte da verdade |
| 8 | Documentation | Manual humano (en_US) | `RTM-Wiki/en_US/README.md` | o mesmo manual em inglês |
| 9 | Documentation | Percurso nível código | este GitHub wiki | a turnê de internals em 10 capítulos |
| 10 | Getting Started | Instalação | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip, MoltenVK, ffmpeg, o extra Typst |
| 11 | Getting Started | Início rápido | `…/02-Quickstart.md` | primeira cena, janela ao vivo, primeiro MP4 |
| 12 | Getting Started | Métodos de gravação | `…/03-Recording-Methods.md` | fast vs live, `FrameServer`, `FramePreview` |
| 13 | Getting Started | Guia do usuário ManimCE | `…/04-ManimCE-Users-Guide.md` | portar código manim existente |
| 14 | Getting Started | Guia do usuário ManimGL | `…/05-ManimGL-Users-Guide.md` | migrar do ManimGL |
| 15 | Building Videos | Início rápido | `…/02-Quickstart.md` | a forma canônica, de novo |
| 16 | Building Videos | Receitas e padrões | `RTM-Wiki/agent/patterns.md` | os esqueletos, de novo |
| 17 | Building Videos | Cenas e câmeras | `RTM-Wiki/agent/scene-camera.md` | gramática do play, sections, subcaptions |
| 18 | Building Videos | Gravar em MP4 | `RTM-Wiki/agent/runtime.md` | modos de execução e APIs de gravação |
| 19 | Reporting Issues | Modelos de issue | `.github/ISSUE_TEMPLATE/` | cinco modelos; escolha o certo e preencha inteiro |
| 20 | Reporting Issues | Orientação de issue pro agente | `AGENTS.md` | reprodução mínima, ambiente, comando `gh` |

Duas repetições deliberadas: `Quickstart`, `patterns` e `scene-camera` aparecem tanto em "Getting Started"/"Documentation" quanto em "Building Videos". O arquivo é lido casando a tarefa, não de cima para baixo, então o mesmo destino pode figurar sob a tarefa que ele responde.

## O estilo com que é escrito

- **Armadilha primeiro, função depois.** A única cláusula escrita como proibição é a que corrompe o comportamento em silêncio: *"never `import manim` first"*.
- **Números em vez de adjetivos.** `1.9–2.8x`, `1920x1080@60`, `O(1)` — uma faixa, não "absurdamente rápido".
- **Frase nominal depois dos dois-pontos.** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` é um menu; frases feitas moram no manual.
- **Imperativo para ações.** "Start with the agent-facing condensed reference", "pick the right one and fill it fully".
- **Cada linha aterrissa num destino.** Nenhuma entrada descreve algo que o leitor não possa abrir num único fetch.
- **Um texto só.** A documentação de agente é só em inglês, então há exatamente uma frase a manter verdadeira.

## O que deliberadamente não está

- **Assinaturas de API e tabelas de parâmetros** — moram em `RTM-Wiki/agent/*.md`; duplicá-las aqui criaria uma segunda fonte de verdade que desanda.
- **Resumos página a página do manual de 144** — isso é o índice de conteúdo do próprio manual.
- **Changelog, benchmarks, marketing** — nada disso muda o código que um agente escreve.
- **Traduções** — um texto só para manter.

## Mantendo o resumo em dia com o código

Não há gerador nem checagem de CI. Todo caminho do arquivo precisa resolver (link morto é pior que índice nenhum, porque o agente recai em chute), mas uma **frase** pode envelhecer: quando o backend Linux chegou, o resumo ainda dizia "Windows 10+/macOS" até alguém ler e corrigir. A regra de manutenção que vale é uma só — **mudaram a matriz de plataformas, as entradas ou as restrições duras, o resumo muda no mesmo commit.**

Adicionar página é uma linha a mais; renomear página é editar exatamente essa linha no mesmo commit. O resto do arquivo não se move.

## Limites

- É índice, não especificação: se `llms.txt` e `real_time_manim/` discordam, o código tem razão.
- Assume que o modelo segue links; um modelo que não consegue buscar recebe só o resumo — por isso ele carrega os seis fatos que quebram primeiro.
- Os nomes de seção caem no formato deste repositório (um pacote, um manual, uma referência condensada); outro projeto deve copiar a ideia, não os títulos.

> A referência condensada para onde isso roteia se detalha em [02 Modelo de execução](PT-02-Runtime-Model); os contratos de gravação que ele nomeia estão em [06 Gravação e paralelismo](PT-06-Recording).
