# Opções de Gravação e Janela do RTM

O RTM não tem linha de comando `manim` e não lê o `config` do manim: a **gravação** é feita pelas duas funções em `real_time_manim.record` (`fast_record_scene` offline em velocidade máxima / `record_scene` ao vivo e visível), a **janela e o quadro** são determinados por `MLWindow(w, h, hidden)`, e a **taxa de quadros** só suporta 60. Esta página cobre os parâmetros centrais do próprio RTM, com um clipe para cada um.

## Parâmetros

### `fast_record_scene(...)` (gravação rápida offline)

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| Parâmetro | Tipo | Padrão | Descrição |
| --- | --- | --- | --- |
| `scene` | classe `Scene` / instância / callable sem argumentos | — (obrigatório) | a cena a executar. **Pode preencher**: uma classe de cena (mais comum), uma instância de cena, qualquer função que não receba argumentos (ver exemplo) |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | o **caminho do arquivo** do `.mp4` de saída (não um template de diretório); subdiretórios são criados automaticamente; quando uma cena abre várias janelas, as janelas posteriores recebem `_partN` anexado |
| `fps` | `int` | `60` | taxa de quadros de saída. **Só pode preencher 60**: qualquer outro valor imprime `[rtm] forcing 60 fps` e então renderiza a 60 mesmo assim (ver exemplo) |
| `hidden` | `bool` | `True` | **Pode preencher** `True` (a janela nunca aparece, offline em velocidade máxima) / `False` (abre uma janela durante a renderização) |
| `count_only` | `bool` | `False` | modo de sondagem: apenas conta quadros, sem captura, sem renderização na GPU, sem arquivos gravados |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` exporta um **diretório BMP** por intervalo de quadros (`out_path` se torna um diretório), em vez de um único MP4 |
| `overwrite` | `bool` | `True` | quando `False`, um arquivo de destino que já existe gera `FileExistsError` |
| `cleanup` | `bool` | `True` | remove a saída transitória desta execução após a gravação; os caches compartilhados `media/Tex` / `media/texts` sobrevivem. `False` mantém também a saída transitória desta execução |
| `verbose` | `bool` | `True` | se deve imprimir a linha de progresso de cada janela |
| `jobs` | `int \| "auto" \| None` | `None` (`RTM_JOBS` muda o padrão) | processos worker, ver "Gravações paralelas" |

**Retorna**: `dict` — `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`; `files` é a saída que realmente existe no disco (vazio quando `count_only`).

**Gravações paralelas** (`jobs=N`) executam a cena em vários processos. Cada worker ainda precisa reconstruir os mobjects (cenas manim não são picklable), mas dados puros caros podem ser preparados uma vez: coloque-os em um `@classmethod prepare()` e leia com `prepared()`. O processo pai calcula uma vez e cada worker carrega o pickle.

Para não passar `jobs=` em cada chamada, defina a variável de ambiente: `export RTM_JOBS=auto` (ou `RTM_JOBS=4`), e todo `fast_record_scene` daquele shell passa a segui-la. Um argumento explícito tem prioridade, incluindo `jobs=1` para forçar uma passada com a variável definida; um valor ilegível é ignorado em vez de falhar.

Uma passada usa um núcleo de Python mais o codificador (~3 núcleos numa máquina de 16), então **dividir é o único interruptor que usa mais núcleos**. Medido numa cena de 1080 quadros: 14,0 s / 3,4 núcleos numa passada, 8,9 s / 8,5 núcleos com `RTM_JOBS=auto`.

> Um clipe com `jobs=N` renderiza **os mesmos quadros** que uma passada (`jobs=None`) — verificado quadro a quadro com 240 e 1080, incluindo cenas com updater —, mas os dois `.mp4` não são idênticos byte a byte: cada worker codifica o seu segmento e as partes são unidas com `-c copy`, então cada segmento começa num IDR e o x264 reconstrói esses quadros de forma ligeiramente diferente. Para julgar se o *renderizador* concorda, codifique sem perdas (`crf=0`, onde a reconstrução é a entrada) e compare quadros; os comandos estão em `tests/README.md`. Cenas que dependem dos efeitos de `finish()` de cada animação devem continuar com `jobs=None`.

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # apenas numpy/dicts/lists

    def construct(self):
        data = prepared()                      # None fora de uma gravação
        world = shared_prepare("world-v3", build_world)   # também uma vez
```

`prepared()` retorna `None` quando a cena é executada diretamente (sem gravador), então mantenha um fallback se a cena também precisar rodar sozinha. `shared_prepare(key, builder, version=...)` é um pequeno cache entre processos para casos em que reestruturar em um classmethod é inconveniente; incremente `version` quando as entradas do builder mudarem.

#### Exemplo: `scene` (classe / instância / callable sem argumentos)

A mesma cena gravada três vezes com três estilos de passagem diferentes: passe a classe (o RTM constrói uma instância por conta própria e executa `setup()`+`construct()`), passe uma instância, passe uma função que não recebe argumentos.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   # estilo de passagem: classe / instância / callable sem argumentos

    def construct(self):
        win = MLWindow(960, 540)   # cria uma janela RTM
        win.scene = self   # vincula a janela manim chamada "self" à janela RTM chamada "win"
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   # mostra o estilo de passagem atual na tela
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # quadrado azul
        self.add(label)   # coloca o rótulo na cena
        win.play(Create(sq), run_time=0.8)   # desenha o quadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # aumenta o quadrado
        win.play(Wait(0.5))   # espera 0,5s
        win.close()   # fecha a janela RTM


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   # mesma cena, alterada para a forma de instância


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   # mesma cena, alterada para a forma de callable sem argumentos


def run_callable():
    SceneFormCallable().construct()   # forma de callable sem argumentos: uma função que não recebe argumentos, executa a cena até o fim


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   # classe: a forma mais comum
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   # instância: construa você mesmo e passe
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   # callable sem argumentos: todo o fluxo é escrito por você
```

O que este código faz: as três subclasses apenas trocam o rótulo para `scene = class` / `scene = instance` / `scene = callable`, e o conteúdo da cena é exatamente o mesmo; então três chamadas `fast_record_scene` a gravam nas três formas **classe, instância, callable sem argumentos**, e os três clipes produzidos correspondem aos três painéis do vídeo.

Quando você passa uma classe, o RTM constrói uma instância para você e executa `setup()`+`construct()`; quando você passa uma instância, ele executa a que você forneceu; quando você passa uma função, ele apenas a chama, e o que ela executa depende inteiramente dela (no exemplo é `SceneFormCallable().construct()`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-scene_forms.mp4" controls width="560"></video>

> Nota: quando você passa um callable sem argumentos, o RTM **não** chama `setup()` por você — se sua cena depende de `setup()` (por exemplo, a caixa de enquadramento do `MovingCameraScene` é construída em `setup()`), passe uma classe/instância ou chame-o você mesmo na função. Para o uso cotidiano, basta passar a classe.

#### Exemplo: `out_path` (caminho de saída)

`out_path` é simplesmente "onde o arquivo cai": dê o caminho do arquivo diretamente, subdiretórios inexistentes são criados automaticamente, e ele não passa pelo conjunto de templates de diretório `media_dir`.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # cria uma janela RTM
        win.scene = self   # vincula a janela manim chamada "self" à janela RTM chamada "win"
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   # mostra o caminho de saída na tela
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # quadrado azul
        self.add(label)   # coloca o rótulo na cena
        win.play(Create(sq), run_time=0.8)   # desenha o quadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # aumenta o quadrado
        win.play(Wait(0.5))   # espera 0,5s
        win.close()   # fecha a janela RTM


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   # out_path fornece o caminho do arquivo diretamente, subdiretórios são criados automaticamente
```

O que este código faz: o conteúdo da cena é o mesmo do exemplo anterior, exceto que a chamada tem `out_path="clips/demo.mp4"` — a saída cai diretamente em `demo.mp4` sob o subdiretório `clips/`, e `clips/` é criado automaticamente se não existir.

O vídeo incorporado na página é este próprio arquivo (finalmente publicado, seguindo a convenção de nomes, como `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4" controls width="560"></video>

> Nota:
>
> - Quando `out_path` não é passado, ele grava em `~/Downloads/output.mp4` por padrão, e é fácil encher acidentalmente o diretório de downloads da área de trabalho — é melhor fornecer um caminho explícito sempre.
> - Em uma cena com várias janelas, a segunda janela grava `xxx_part2.mp4`; não deixe que isso colida com um nome de arquivo que você mesmo forneceu.

#### Exemplo: `fps` (taxa de quadros, apenas 60)

A mesma cena solicita `fps=30` e `fps=60` e grava um clipe para cada: uma solicitação de 30 é forçadamente corrigida para 60 e uma dica é impressa, e a contagem de quadros e a duração dos dois clipes são exatamente iguais.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   # taxa de quadros solicitada: mude para 60 e a correção forçada não é acionada

    def construct(self):
        win = MLWindow(960, 540)   # cria uma janela RTM
        win.scene = self   # vincula a janela manim chamada "self" à janela RTM chamada "win"
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   # mostra a taxa de quadros solicitada na tela
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # quadrado azul
        self.add(label)   # coloca o rótulo na cena
        win.play(Create(sq), run_time=0.8)   # desenha o quadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # aumenta o quadrado
        win.play(Wait(0.5))   # espera 0,5s
        win.close()   # fecha a janela RTM


class FpsDemo60(FpsDemo):
    FPS = 60   # mesma cena, solicita 60 fps


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   # fps=30: imprime "[rtm] forcing 60 fps" e então renderiza mesmo assim
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   # fps=60: não aciona a dica
```

O que este código faz: a única diferença entre os dois clipes é `fps=30` / `fps=60` na chamada (a cena apenas imprime o número no rótulo).

A execução com `fps=30` imprime `[rtm] forcing 60 fps: RTM supports high quality only (asked for 30)` no console, e ainda assim produz o clipe a 60fps — então no vídeo os dois clipes têm 114 quadros / 1,90s cada, alinhados quadro a quadro, diferindo apenas no texto do rótulo.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-fps-60.mp4" controls width="560"></video>

> Nota: se você quer um clipe a 30fps, renderize primeiro a 60fps e depois converta com `ffmpeg -i in.mp4 -r 30 out.mp4` — preencher `fps=30` diretamente só rende uma linha de dica. O mesmo vale para `w`/`h` de `MLWindow`: qualquer solicitação diferente de 1920×1080 é forçadamente corrigida (a próxima seção tem filmagem real).

#### Exemplo: `count_only` / `segment` / `overwrite` / `cleanup` / `verbose` (sem clipe)

Esses cinco parâmetros mudam "se grava, onde grava, se sobrescreve, se mantém o diretório temporário, se fala"; o conteúdo da imagem é exatamente o mesmo (pode nem produzir um vídeo), então são fornecidos apenas o código e a saída medida, sem vídeo. A sondagem abaixo está no script de demonstração; execute `python 05-RTM-Record-and-Window-Options.py probes` para reproduzi-la:

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   # count_only: apenas conta quadros, sem captura e sem arquivo
    print("count_only return value: ", result)   # out_path é retornado como de costume, mas o arquivo não está no disco
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   # segment: exporta um diretório BMP por intervalo de quadros, não um MP4
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   # cleanup=False: mantém a saída transitória desta execução
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   # overwrite=False: erro se o destino já existir
    except FileExistsError as exc:
        print("overwrite=False error: ", exc)   # FileExistsError: o destino já existe
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   # verbose=False: não imprime linhas de progresso
```

Saída medida (em ordem):

| Parâmetro | Comportamento medido |
| --- | --- |
| `count_only=True` | imprime `[FastRecord] Count: 114 frames`, não grava arquivos; o `files` do valor de retorno é uma lista vazia |
| `segment=(0, 30)` | imprime `[FastRecord] BMP mode (0, 30)` e `[FastRecord] BMP: 30 frames in ...`; o diretório contém `frame_000000.bmp` ~ `frame_000029.bmp` |
| `cleanup=False` | a saída transitória desta execução permanece no lugar (por padrão apenas ela é removida; caches compartilhados sempre sobrevivem) |
| `overwrite=False` | quando o destino já existe, gera `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` |
| `verbose=False` | não imprime linhas de progresso como `[record] window #1 -> ...` / `[FastRecord] ...` |

> Nota:
>
> - `segment` exporta uma **sequência BMP** (não comprimida, ocupa muito espaço em disco); use-a para se conectar a uma cadeia de ferramentas quadro a quadro; se você só quer saber "quantos quadros esta animação tem", use `count_only=True`, que é o mais rápido.
> - A proteção de `overwrite=False` só verifica se o arquivo existe, não compara conteúdo — é bem adequada para evitar sobrescritas em scripts em lote.

### `record_scene(...)` (gravação ao vivo com janela visível)

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| Parâmetro | Tipo | Padrão | Descrição |
| --- | --- | --- | --- |
| `scene` | classe `Scene` / instância / callable sem argumentos | — (obrigatório) | a cena a executar, as três formas são as mesmas de `fast_record_scene` |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | o caminho do arquivo `.mp4` de saída, igual ao acima |
| `fps` | `int` | `60` | taxa de quadros de captura (uma thread em segundo plano captura a janela nessa taxa); da mesma forma, só 60 é suportado |
| `overwrite` | `bool` | `True` | igual a `fast_record_scene` |
| `cleanup` | `bool` | `True` | igual a `fast_record_scene` |
| `verbose` | `bool` | `True` | igual a `fast_record_scene` |

A única diferença em relação a `fast_record_scene` é uma coisa: **a janela precisa estar visível**; a animação toca em tempo real e uma thread em segundo plano captura a tela enquanto assiste (por baixo dos panos é `win.start_record(...)` ... `win.stop_record()`). Serve para situações em que você renderiza enquanto mostra para alguém; para produção de clipes em lote, `fast_record_scene` é muito mais rápido.

#### Exemplo: `record_scene`

A mesma animação passa pela gravação ao vivo: uma janela visível aparece, ela toca até o fim pelo relógio de parede, e uma thread em segundo plano captura a tela e compõe um mp4.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # cria uma janela RTM
        win.scene = self   # vincula a janela manim chamada "self" à janela RTM chamada "win"
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   # gravação ao vivo: a janela fica visível
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # quadrado azul
        self.add(label)   # coloca o rótulo na cena
        win.play(Create(sq), run_time=0.8)   # desenha o quadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # aumenta o quadrado
        win.play(Wait(0.5))   # espera 0,5s
        win.close()   # fecha a janela RTM


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   # gravação ao vivo com janela visível: abre uma janela, executa em tempo real
```

O que este código faz: o conteúdo da cena é o mesmo de antes (o rótulo é trocado para `record_scene = live window`), mas a gravação passa por `record_scene` — você verá a janela realmente aparecer e tocar a animação até o fim, o console imprime `[Record] Recording to ... at 60 fps`, e ao final ele reporta `Captured N frames in X.Xs (... fps), encoding ...`.

A temporização do vídeo de saída corresponde à reprodução real.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-record_scene.mp4" controls width="560"></video>

> Nota: a **contagem de quadros da gravação ao vivo não tem garantia de alinhamento com a renderização offline** — ela segue o relógio de parede (incluindo o tempo de inicialização/finalização da janela), e a velocidade de captura também é limitada pelo desempenho da máquina (nesta máquina, medida em cerca de 6,5 quadros/segundo de captura; o clipe é reorganizado para 60fps pela duração real, então a imagem fica um pouco tremida mas o ritmo está correto: 130 quadros / 2,17s, em comparação com os 114 quadros / 1,90s offline).
>
> Para saída reproduzível em nível de quadro, use `fast_record_scene`.

### `MLWindow(w, h, hidden)` (janela e quadro)

```python
def __init__(self, w=None, h=None, hidden=None, *, fps=None, device=None):
```

| Parâmetro | Tipo | Padrão | Descrição |
| --- | --- | --- | --- |
| `w` | `int` | `1920` | largura da janela/framebuffer = a "resolução" do RTM. **Só pode preencher 1920**: passar qualquer outro valor imprime `[rtm] forcing 1920x1080` e então força a correção |
| `h` | `int` | `1080` | altura da janela/framebuffer, igual ao acima |
| `hidden` | `bool \| None` | `None` → segue o atributo de classe `_hidden_default` | **Pode preencher** `True` (constrói como janela oculta) / `False` / `None` (segue o padrão). Normalmente não é passado diretamente: `fast_record_scene(hidden=...)` já o definiu para você |

**Especificações impostas**: o quadro só suporta `1920×1080` (`MLWindow.SUPPORTED_WIDTH/HEIGHT`), e a taxa de quadros só suporta `60` (`SUPPORTED_FPS`). Passar outros valores não gera erro; em vez disso, eles são forçadamente corrigidos e uma dica é impressa — então `MLWindow(960, 540)` imprimir `[rtm] forcing 1920x1080` é **normal** e não precisa ser alterado.

Depois que a janela é criada, `win.scene = self` vincula a cena manim a ela, `win.play(...)` conduz a reprodução, e `win.close()` finaliza (quando **envolvido pelo auxiliar de gravação**, ele também encerra a codificação no caminho: `record._AutoRecord` executa `_finish_fast_record()` / `stop_record()` antes do `MLWindow.close()` real, veja a seção `enable_fast_record` nesta página).

#### Exemplo: `w` / `h` / `hidden` (um grupo de parâmetros fortemente relacionados)

Os dois clipes solicitam cada um um conjunto diferente de parâmetros de janela (960×540 oculta / 3840×2160 visível), e a imagem de saída é idêntica quadro a quadro — a solicitação de tamanho é forçadamente corrigida, e a visibilidade só afeta se uma janela aparece na área de trabalho.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)"   # parâmetros da janela: tamanho + se está oculta
    W, H = 960, 540   # tamanho da janela: qualquer outro valor é forçadamente corrigido para 1920x1080

    def construct(self):
        win = MLWindow(self.W, self.H)   # cria uma janela RTM: "w" / "h" são exatamente estes dois parâmetros
        win.scene = self   # vincula a janela manim chamada "self" à janela RTM chamada "win"
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   # mostra este conjunto de parâmetros de janela na tela
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # quadrado azul
        self.add(label)   # coloca o rótulo na cena
        win.play(Create(sq), run_time=0.8)   # desenha o quadrado
        win.play(sq.animate.scale(1.2), run_time=0.6)   # aumenta o quadrado
        win.play(Wait(0.5))   # espera 0,5s
        win.close()   # fecha a janela RTM


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   # solicita 4K + janela visível: ainda é forçadamente corrigido para 1920x1080
    W, H = 1080, 1080   # tamanho 4K: usado apenas para acionar a dica de correção forçada


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   # hidden=True: a janela nunca aparece
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   # hidden=False: abre uma janela durante a renderização
```

O que este código faz: `MLWindowDemo` imprime a solicitação `MLWindow(960, 540)` no rótulo, e `MLWindowBig` solicita `MLWindow(3840, 2160)`; as duas gravações usam `hidden=True` (sem popup) uma vez e `hidden=False` (abre) uma vez.

O console imprime uma dica de correção forçada em cada; no vídeo os dois clipes são completamente iguais exceto pelo texto do rótulo: uma solicitação de 540p recebe 1080p, uma solicitação de 4K ainda recebe 1080p, e se uma janela aparece não afeta a imagem.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-540.mp4" controls width="560"></video>

> Nota:
>
> - Pare de tentar ajustar a resolução — o RTM tem apenas a única saída 1920×1080@60 (codificada no código-fonte como `SUPPORTED_WIDTH/HEIGHT/FPS`, a razão é que janelas pequenas escondem bugs relacionados à resolução). Se você quer baixa resolução, reduza com ffmpeg após a renderização.
> - Com `hidden=False` a janela rouba o foco, e fecha automaticamente após a gravação.

### `MLWindow.set_post(...)` (bloom / tonemap)

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

Ativa o passe de pós-processamento nativo para esta janela. Tudo é opcional; um parâmetro que você omitir mantém seu valor atual.

| Parâmetro | Tipo | Padrão | Descrição |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` pula a cópia e todos os passes de pós-processamento; a imagem então é exatamente o caminho sem pós-processamento |
| `bloom` | `float` | `0.6` | quanto de realce desfocado é adicionado (`0` desativa o brilho) |
| `threshold` | `float` | `0.82` | luma acima do qual um pixel alimenta o passe de brilho |
| `knee` | `float` | `0.12` | largura do soft-knee em torno de `threshold` |
| `exposure` | `float` | `1.0` | multiplicador antes da curva de tom |
| `radius` | `float` | `1.6` | raio do desfoque em texels de meia resolução |
| `tonemap` | `str` | `"none"` | `"none"`, `"aces"` ou `"reinhard"` |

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

- O passe é executado após a cena ser resolvida e antes da leitura de volta/apresentação, então `win.screenshot(...)`, `fast_record_scene` e `record_scene` todos o incluem.
- `set_post(bloom=0, tonemap="none")` é idêntico em pixels a deixar o pós-processamento desligado.
- `tonemap="aces"` é um grade real (branco 255 se torna ~204 e os tons médios sobem). Compense com `exposure` quando usá-lo em uma cena já clara; `"none"` mantém a imagem base intacta e apenas adiciona o brilho.
- O custo é uma cópia em resolução cheia mais passes em resolução de um quarto; medido em 1080p, fica dentro do ruído do tempo de quadro.
- Sem código: `RTM_POST=1` (ou `RTM_POST=aces`) o ativa para todas as janelas; `RTM_POST_BLOOM`, `RTM_POST_THRESHOLD`, `RTM_POST_KNEE`, `RTM_POST_EXPOSURE`, `RTM_POST_RADIUS` e `RTM_POST_TONEMAP` substituem os valores.

### `MLWindow.enable_fast_record(...)` (o ponto de entrada de gravação de baixo nível)

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True, count_only=False):
```

| Parâmetro | Tipo | Padrão | Descrição |
| --- | --- | --- | --- |
| `path` | `str` | — (obrigatório) | o caminho de saída MP4 (modo pipe), ou o diretório de quadros BMP no modo `segment` |
| `fps` | `int` | `60` | taxa de quadros; qualquer coisa diferente de 60 é forçada para `SUPPORTED_FPS` e uma dica é impressa |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → modo de diretório BMP |
| `hidden` | `bool` | `True` | oculta a janela (no win32 `ShowWindow(SW_HIDE)`) |
| `count_only` | `bool` | `False` | apenas conta quadros: sem captura, sem renderização na GPU |

Dentro de `fast_record_scene`, isto é exatamente o que é chamado após criar um `MLWindow`; **a finalização da codificação é feita pelo `close` envolvido pelo `record._AutoRecord` instalado por `fast_record_scene` / `record_scene`, que primeiro chama `_finish_fast_record()` (ou `stop_record()`), e então executa o `MLWindow.close()` real** (`record.py:181-186`, `window/recording.py:217-221`).

Para o uso cotidiano, `fast_record_scene` basta; use esta camada apenas quando precisar controlar a janela diretamente. A contraparte de baixo nível da gravação ao vivo é `win.start_record(path, fps=60)` ... `win.stop_record()` (este par é o que `record_scene` usa).

Esta seção não tem clipe: cada um de seus parâmetros compartilha o nome e o significado de `fast_record_scene`, e o efeito na tela está nos exemplos correspondentes acima.

> Nota: usar esta camada diretamente significa que você é responsável pela finalização — o `MLWindow.close()` em si **não faz a finalização da codificação da gravação**, e **chamar `enable_fast_record(...)` + `win.close()` manualmente não finaliza**; você deve chamar o interno `win._finish_fast_record()` (API interna, não necessária em cenas normais). Se você esquecer (passando por `fast_record_scene`, isso significa esquecer `win.close()`), o pipe do ffmpeg não é fechado, e o vídeo fica incompleto / não existe.
>
> Além disso, os nomes de arquivo BMP gravados no modo `segment` começam em `frame_000000.bmp`; ordene-os conforme necessário.

**Resumo**: três coisas produzem um clipe — passe a cena para `fast_record_scene` (ou `record_scene` se quiser uma janela visível), dê o arquivo para `out_path`, e reconheça o quadro como o 1920×1080 do `MLWindow`; a taxa de quadros é apenas 60, e todo outro hábito de `config`/linha de comando deve ser abandonado.

A cor de fundo é a única chave de config conectada, veja [01-Qualidade-e-Saída](01-Qualidade-e-Saída.md).

Status dos clipes: `scene_forms` 342 quadros / 5,70s, `out_path` 114 quadros / 1,90s, `fps` 228 quadros / 3,80s, `mlwindow` 228 quadros / 3,80s alinhados quadro a quadro; `record_scene` 130 quadros / 2,17s.

---

Veja também: [01-Qualidade-e-Saída](01-Qualidade-e-Saída.md) | [03-Caminhos-e-Janelas](03-Caminhos-e-Janelas.md) | [04-Folha-de-consulta-da-CLI-do-ManimCE-não-suportada-pelo-RTM](04-Folha-de-consulta-da-CLI-do-ManimCE-não-suportada-pelo-RTM.md)