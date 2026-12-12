# Options d’enregistrement et de fenêtre de RTM

RTM n’a pas de ligne de commande `manim` et ne lit pas le `config` de manim : **l’enregistrement** est assuré par les deux fonctions de `real_time_manim.record` (`fast_record_scene` hors ligne à pleine vitesse / `record_scene` en direct et visible), **la fenêtre et l’image** sont déterminées par `MLWindow(w, h, hidden)`, et **la fréquence d’images** ne prend en charge que 60. Cette page couvre les paramètres propres à RTM, avec un clip pour chacun.

## Paramètres

### `fast_record_scene(...)` (enregistrement hors ligne rapide)

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| Paramètre | Type | Défaut | Description |
| --- | --- | --- | --- |
| `scene` | classe `Scene` / instance / callable sans argument | —(requis) | la scène à exécuter. **Peut recevoir** : une classe de scène (le plus courant), une instance de scène, toute fonction sans argument (voir l’exemple) |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | le **chemin de fichier** du `.mp4` de sortie (et non un modèle de répertoire) ; les sous-répertoires sont créés automatiquement ; lorsqu’une scène ouvre plusieurs fenêtres, les fenêtres suivantes reçoivent le suffixe `_partN` |
| `fps` | `int` | `60` | fréquence d’images de sortie. **Ne peut recevoir que 60** : toute autre valeur affiche `[rtm] forcing 60 fps` puis effectue quand même le rendu à 60 (voir l’exemple) |
| `hidden` | `bool` | `True` | **Peut recevoir** `True` (la fenêtre ne s’affiche jamais, hors ligne à pleine vitesse) / `False` (afficher une fenêtre pendant le rendu) |
| `count_only` | `bool` | `False` | mode sonde : compter uniquement les images, sans capture, sans rendu GPU, sans écriture de fichiers |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` exporte un **répertoire BMP** par plage d’images (`out_path` devient un répertoire), au lieu d’un seul MP4 |
| `overwrite` | `bool` | `True` | si `False`, un fichier cible déjà existant lève `FileExistsError` |
| `cleanup` | `bool` | `True` | supprimer la sortie transitoire de cette exécution après l’enregistrement ; les caches partagés `media/Tex` / `media/texts` sont conservés. `False` conserve aussi la sortie transitoire de cette exécution |
| `verbose` | `bool` | `True` | indique s’il faut afficher la ligne de progression de chaque fenêtre |
| `jobs` | `int \| "auto" \| None` | `None` (`RTM_JOBS` change la valeur par défaut) | processus worker, voir « Enregistrements parallèles » |

**Retourne** : `dict` — `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}` ; `files` est la sortie qui existe réellement sur le disque (vide lorsque `count_only`).

**Enregistrements parallèles** (`jobs=N`) exécutent la scène dans plusieurs processus. Chaque worker doit encore reconstruire les mobjects (les scènes manim ne sont pas picklables), mais les données pures coûteuses peuvent être préparées une seule fois : placez-les dans un `@classmethod prepare()` et lisez-les avec `prepared()`. Le parent les calcule une fois et chaque worker charge le pickle.

Pour éviter de passer `jobs=` à chaque appel, définissez la variable d'environnement : `export RTM_JOBS=auto` (ou `RTM_JOBS=4`), et tous les `fast_record_scene` de ce shell la suivent. Un argument explicite l'emporte, y compris `jobs=1` pour forcer une passe unique même si la variable est définie ; une valeur illisible est ignorée au lieu de faire échouer le rendu.

Une passe unique n'utilise qu'un cœur Python plus l'encodeur (~3 cœurs sur une machine à 16 cœurs), donc **le découpage est le seul levier qui utilise plus de cœurs**. Mesuré sur une scène de 1080 images : 14,0 s / 3,4 cœurs en une passe, 8,9 s / 8,5 cœurs avec `RTM_JOBS=auto`.

> Un clip `jobs=N` rend **les mêmes images** qu'une passe unique (`jobs=None`) — vérifié image par image sur 240 et 1080, scènes à updater comprises —, mais les deux `.mp4` ne sont pas identiques octet pour octet : chaque worker encode son segment et les morceaux sont assemblés avec `-c copy`, donc chaque segment démarre sur un IDR et x264 reconstruit ces images un peu différemment. Pour juger si le *moteur de rendu* est d'accord, encodez sans perte (`crf=0`, où la reconstruction est l'entrée) et comparez les images ; les commandes sont dans `tests/README.md`. Les scènes qui dépendent des effets de `finish()` de chaque animation doivent rester en `jobs=None`.

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # numpy/dicts/lists uniquement

    def construct(self):
        data = prepared()                      # None en dehors d’un enregistrement
        world = shared_prepare("world-v3", build_world)   # aussi une seule fois
```

`prepared()` renvoie `None` lorsque la scène est exécutée directement (sans enregistreur), donc gardez un repli si la scène doit aussi fonctionner seule. `shared_prepare(key, builder, version=...)` est un petit cache inter-processus pour les cas où restructurer en classmethod est peu pratique ; incrémentez `version` lorsque les entrées du builder changent.

#### Exemple : `scene` (classe / instance / callable sans argument)

La même scène enregistrée trois fois avec trois styles de passage différents : passer la classe (RTM construit lui-même une instance et exécute `setup()`+`construct()`), passer une instance, passer une fonction sans argument.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   # style de passage : classe / instance / callable sans argument

    def construct(self):
        win = MLWindow(960, 540)   # créer une fenêtre RTM
        win.scene = self   # lier la fenêtre manim nommée "self" à la fenêtre RTM nommée "win"
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   # afficher le style de passage courant à l’écran
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # carré bleu
        self.add(label)   # placer l’étiquette dans la scène
        win.play(Create(sq), run_time=0.8)   # dessiner le carré
        win.play(sq.animate.scale(1.2), run_time=0.6)   # agrandir le carré
        win.play(Wait(0.5))   # attendre 0,5 s
        win.close()   # fermer la fenêtre RTM


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   # même scène, passée sous la forme instance


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   # même scène, passée sous la forme callable sans argument


def run_callable():
    SceneFormCallable().construct()   # forme callable sans argument : une fonction sans argument exécute la scène jusqu’au bout


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   # classe : la forme la plus courante
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   # instance : la construire soi-même et la passer
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   # callable sans argument : tout le flux est écrit par vous
```

Ce que fait ce code : les trois sous-classes échangent seulement l’étiquette contre `scene = class` / `scene = instance` / `scene = callable`, et le contenu de la scène est exactement le même ; ensuite trois appels à `fast_record_scene` l’enregistrent sous les trois formes **classe, instance, callable sans argument**, et les trois clips produits correspondent aux trois panneaux de la vidéo.

Lorsque vous passez une classe, RTM construit une instance pour vous et exécute `setup()`+`construct()` ; lorsque vous passez une instance, il exécute celle que vous fournissez ; lorsque vous passez une fonction, il l’appelle simplement, et ce qu’elle exécute dépend entièrement d’elle (dans l’exemple, c’est `SceneFormCallable().construct()`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-scene_forms.mp4" controls width="560"></video>

> Remarque : lorsque vous passez un callable sans argument, RTM **n’appelle pas** `setup()` pour vous — si votre scène dépend de `setup()` (par exemple la boîte de cadrage de `MovingCameraScene` est construite dans `setup()`), passez une classe/instance ou appelez-la vous-même dans la fonction. Pour un usage courant, passez simplement la classe.

#### Exemple : `out_path` (chemin de sortie)

`out_path` est simplement « où le fichier atterrit » : donnez directement le chemin du fichier, les sous-répertoires inexistants sont créés automatiquement, et il ne passe pas par l’ensemble de modèles de répertoires `media_dir`.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # créer une fenêtre RTM
        win.scene = self   # lier la fenêtre manim nommée "self" à la fenêtre RTM nommée "win"
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   # afficher le chemin de sortie à l’écran
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # carré bleu
        self.add(label)   # placer l’étiquette dans la scène
        win.play(Create(sq), run_time=0.8)   # dessiner le carré
        win.play(sq.animate.scale(1.2), run_time=0.6)   # agrandir le carré
        win.play(Wait(0.5))   # attendre 0,5 s
        win.close()   # fermer la fenêtre RTM


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   # out_path donne directement le chemin du fichier, les sous-répertoires sont créés automatiquement
```

Ce que fait ce code : le contenu de la scène est le même que dans l’exemple précédent, sauf que l’appel contient `out_path="clips/demo.mp4"` — la sortie atterrit directement dans `demo.mp4` sous le sous-répertoire `clips/`, et `clips/` est créé automatiquement s’il n’existe pas.

La vidéo intégrée à la page est ce fichier lui-même (finalement publié selon la convention de nommage sous `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4" controls width="560"></video>

> Remarque :
>
> - Lorsque `out_path` n’est pas passé, l’écriture se fait par défaut dans `~/Downloads/output.mp4`, et il est facile de remplir accidentellement le répertoire des téléchargements du bureau — il vaut mieux donner explicitement un chemin à chaque fois.
> - Dans une scène à plusieurs fenêtres, la deuxième fenêtre écrit `xxx_part2.mp4` ; évitez qu’elle entre en conflit avec un nom de fichier que vous avez fourni.

#### Exemple : `fps` (fréquence d’images, uniquement 60)

La même scène demande `fps=30` et `fps=60` et enregistre un clip à chaque fois : une demande de 30 est corrigée de force en 60 et une indication est affichée, et les deux clips ont exactement le même nombre d’images et la même durée.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   # fréquence d’images demandée : passez-la à 60 et la correction forcée n’est pas déclenchée

    def construct(self):
        win = MLWindow(960, 540)   # créer une fenêtre RTM
        win.scene = self   # lier la fenêtre manim nommée "self" à la fenêtre RTM nommée "win"
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   # afficher la fréquence d’images demandée à l’écran
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # carré bleu
        self.add(label)   # placer l’étiquette dans la scène
        win.play(Create(sq), run_time=0.8)   # dessiner le carré
        win.play(sq.animate.scale(1.2), run_time=0.6)   # agrandir le carré
        win.play(Wait(0.5))   # attendre 0,5 s
        win.close()   # fermer la fenêtre RTM


class FpsDemo60(FpsDemo):
    FPS = 60   # même scène, demande 60 fps


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   # fps=30 : affiche "[rtm] forcing 60 fps" puis effectue quand même le rendu
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   # fps=60 : ne déclenche pas l’indication
```

Ce que fait ce code : la seule différence entre les deux clips est `fps=30` / `fps=60` dans l’appel (la scène affiche seulement le nombre sur l’étiquette).

L’exécution avec `fps=30` affiche `[rtm] forcing 60 fps: RTM supports high quality only (asked for 30)` dans la console, puis produit quand même le clip à 60 fps — ainsi, dans la vidéo, les deux clips font chacun 114 images / 1,90 s, alignés image par image, seul le texte de l’étiquette diffère.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-fps-60.mp4" controls width="560"></video>

> Remarque : si vous voulez un clip à 30 fps, effectuez d’abord le rendu à 60 fps, puis convertissez avec `ffmpeg -i in.mp4 -r 30 out.mp4` — saisir directement `fps=30` ne vous donne qu’une ligne d’indication. Il en va de même pour `w`/`h` de `MLWindow` : toute demande autre que 1920×1080 est corrigée de force (la section suivante contient des images réelles).

#### Exemple : `count_only` / `segment` / `overwrite` / `cleanup` / `verbose` (sans clip)

Ces cinq paramètres changent « s’il faut enregistrer, où enregistrer, s’il faut écraser, s’il faut conserver le répertoire temporaire, s’il faut parler » ; le contenu de l’image est exactement le même (il se peut même qu’aucune vidéo ne soit produite), donc seuls le code et la sortie mesurée sont donnés, sans vidéo. La sonde ci-dessous se trouve dans le script de démonstration ; exécutez `python 05-RTM-Record-and-Window-Options.py probes` pour la reproduire :

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   # count_only : compter uniquement les images, sans capture ni fichier
    print("count_only return value: ", result)   # out_path est renvoyé comme d’habitude, mais le fichier n’est pas sur le disque
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   # segment : exporter un répertoire BMP par plage d’images, pas un MP4
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   # cleanup=False : conserver la sortie transitoire de cette exécution
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   # overwrite=False : erreur si la cible existe déjà
    except FileExistsError as exc:
        print("overwrite=False error: ", exc)   # FileExistsError : la cible existe déjà
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   # verbose=False : ne pas afficher les lignes de progression
```

Sortie mesurée (dans l’ordre) :

| Paramètre | Comportement mesuré |
| --- | --- |
| `count_only=True` | affiche `[FastRecord] Count: 114 frames`, n’écrit aucun fichier ; `files` dans la valeur de retour est une liste vide |
| `segment=(0, 30)` | affiche `[FastRecord] BMP mode (0, 30)` et `[FastRecord] BMP: 30 frames in ...` ; le répertoire contient `frame_000000.bmp` ~ `frame_000029.bmp` |
| `cleanup=False` | la sortie transitoire de cette exécution reste sur place (par défaut, seule elle est supprimée ; les caches partagés survivent toujours) |
| `overwrite=False` | lorsque la cible existe déjà, lève `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` |
| `verbose=False` | n’affiche pas les lignes de progression comme `[record] window #1 -> ...` / `[FastRecord] ...` |

> Remarque :
>
> - `segment` exporte une **séquence BMP** (non compressée, consomme beaucoup d’espace disque) ; utilisez-la pour vous connecter à une chaîne d’outils image par image ; si vous voulez seulement savoir « combien d’images cette animation contient », utilisez `count_only=True`, qui est le plus rapide.
> - La protection de `overwrite=False` ne regarde que l’existence du fichier, elle ne compare pas le contenu — elle est bien adaptée pour éviter les écrasements dans les scripts par lots.

### `record_scene(...)` (enregistrement en direct avec fenêtre visible)

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| Paramètre | Type | Défaut | Description |
| --- | --- | --- | --- |
| `scene` | classe `Scene` / instance / callable sans argument | —(requis) | la scène à exécuter, les trois formes sont identiques à `fast_record_scene` |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | le chemin du fichier `.mp4` de sortie, identique à ci-dessus |
| `fps` | `int` | `60` | fréquence d’images de capture (un thread en arrière-plan capture la fenêtre à cette fréquence) ; de même, seule la valeur 60 est prise en charge |
| `overwrite` | `bool` | `True` | identique à `fast_record_scene` |
| `cleanup` | `bool` | `True` | identique à `fast_record_scene` |
| `verbose` | `bool` | `True` | identique à `fast_record_scene` |

La seule différence avec `fast_record_scene` est une chose : **la fenêtre doit être visible** ; l’animation est lue en temps réel et un thread en arrière-plan capture l’écran pendant qu’on regarde (sous le capot, c’est `win.start_record(...)` ... `win.stop_record()`). Cela convient aux situations où vous effectuez le rendu tout en le montrant à quelqu’un ; pour la production de clips par lots, `fast_record_scene` est bien plus rapide.

#### Exemple : `record_scene`

La même animation passe par l’enregistrement en direct : une fenêtre visible s’affiche, elle est lue jusqu’au bout selon l’horloge murale, et un thread en arrière-plan capture l’écran et compose un mp4.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # créer une fenêtre RTM
        win.scene = self   # lier la fenêtre manim nommée "self" à la fenêtre RTM nommée "win"
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   # enregistrement en direct : la fenêtre est visible
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # carré bleu
        self.add(label)   # placer l’étiquette dans la scène
        win.play(Create(sq), run_time=0.8)   # dessiner le carré
        win.play(sq.animate.scale(1.2), run_time=0.6)   # agrandir le carré
        win.play(Wait(0.5))   # attendre 0,5 s
        win.close()   # fermer la fenêtre RTM


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   # enregistrement en direct avec fenêtre visible : afficher une fenêtre, exécuter en temps réel
```

Ce que fait ce code : le contenu de la scène est le même qu’avant (l’étiquette est remplacée par `record_scene = live window`), mais l’enregistrement passe par `record_scene` — vous verrez la fenêtre s’afficher réellement et jouer l’animation jusqu’au bout, la console affiche `[Record] Recording to ... at 60 fps`, et à la fin elle rapporte `Captured N frames in X.Xs (... fps), encoding ...`.

La durée de la vidéo de sortie correspond à la lecture réelle.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-record_scene.mp4" controls width="560"></video>

> Remarque : le **nombre d’images de l’enregistrement en direct n’est pas garanti de s’aligner sur le rendu hors ligne** — il se base sur l’horloge murale (y compris le démarrage et la finalisation de la fenêtre), et la vitesse de capture est aussi limitée par les performances de la machine (sur cette machine, mesurée à environ 6,5 images/seconde de capture ; le clip est réarrangé à 60 fps selon la durée réelle, donc l’image est un peu saccadée mais le rythme est correct : 130 images / 2,17 s, contre 114 images / 1,90 s hors ligne).
>
> Pour une sortie reproductible au niveau de l’image, utilisez `fast_record_scene`.

### `MLWindow(w, h, hidden)` (fenêtre et image)

```python
def __init__(self, w=None, h=None, hidden=None, *, fps=None, device=None):
```

| Paramètre | Type | Défaut | Description |
| --- | --- | --- | --- |
| `w` | `int` | `1920` | largeur de fenêtre/framebuffer = la « résolution » de RTM. **Ne peut recevoir que 1920** : toute autre valeur affiche `[rtm] forcing 1920x1080` puis corrige de force |
| `h` | `int` | `1080` | hauteur de fenêtre/framebuffer, identique à ci-dessus |
| `hidden` | `bool \| None` | `None` → suit l’attribut de classe `_hidden_default` | **Peut recevoir** `True` (construire comme fenêtre cachée) / `False` / `None` (suivre le défaut). Généralement non passé directement : `fast_record_scene(hidden=...)` l’a déjà défini pour vous |

**Spécifications imposées** : l’image ne prend en charge que `1920×1080` (`MLWindow.SUPPORTED_WIDTH/HEIGHT`), et la fréquence d’images ne prend en charge que `60` (`SUPPORTED_FPS`). Passer d’autres valeurs ne lève pas d’erreur ; elles sont corrigées de force et une indication est affichée — ainsi, `MLWindow(960, 540)` qui affiche `[rtm] forcing 1920x1080` est **normal** et n’appelle aucun changement.

Après la création de la fenêtre, `win.scene = self` lie la scène manim à celle-ci, `win.play(...)` pilote la lecture, et `win.close()` effectue la finalisation (lorsque **la fenêtre est enveloppée par l’assistant d’enregistrement**, elle termine aussi l’encodage au passage : `record._AutoRecord` exécute `_finish_fast_record()` / `stop_record()` avant le vrai `MLWindow.close()`, voir la section `enable_fast_record` de cette page).

#### Exemple : `w` / `h` / `hidden` (un groupe de paramètres fortement liés)

Les deux clips demandent chacun un jeu différent de paramètres de fenêtre (960×540 cachée / 3840×2160 visible), et l’image de sortie est identique image par image — la demande de taille est corrigée de force, et la visibilité affecte seulement l’affichage ou non d’une fenêtre sur le bureau.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)"   # paramètres de fenêtre : taille + caractère caché
    W, H = 960, 540   # taille de fenêtre : toute autre valeur est corrigée de force en 1920x1080

    def construct(self):
        win = MLWindow(self.W, self.H)   # créer une fenêtre RTM : "w" / "h" sont exactement ces deux paramètres
        win.scene = self   # lier la fenêtre manim nommée "self" à la fenêtre RTM nommée "win"
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   # afficher ce jeu de paramètres de fenêtre à l’écran
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # carré bleu
        self.add(label)   # placer l’étiquette dans la scène
        win.play(Create(sq), run_time=0.8)   # dessiner le carré
        win.play(sq.animate.scale(1.2), run_time=0.6)   # agrandir le carré
        win.play(Wait(0.5))   # attendre 0,5 s
        win.close()   # fermer la fenêtre RTM


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   # demande 4K + fenêtre visible : toujours corrigée de force en 1920x1080
    W, H = 1080, 1080   # taille 4K : utilisée uniquement pour déclencher l’indication de correction forcée


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   # hidden=True : la fenêtre ne s’affiche jamais
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   # hidden=False : afficher une fenêtre pendant le rendu
```

Ce que fait ce code : `MLWindowDemo` affiche la demande `MLWindow(960, 540)` sur l’étiquette, et `MLWindowBig` demande `MLWindow(3840, 2160)` ; les deux enregistrements utilisent une fois `hidden=True` (aucune fenêtre) et une fois `hidden=False` (affichage d’une fenêtre).

La console affiche une indication de correction forcée à chaque fois ; dans la vidéo, les deux clips sont complètement identiques hormis le texte de l’étiquette : une demande de 540p obtient du 1080p, une demande de 4K obtient toujours du 1080p, et l’affichage ou non d’une fenêtre n’affecte pas l’image.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-540.mp4" controls width="560"></video>

> Remarque :
>
> - Cessez d’essayer de régler la résolution — RTM n’a qu’une seule sortie 1920×1080@60 (codée en dur dans la source sous `SUPPORTED_WIDTH/HEIGHT/FPS`, la raison étant que les petites fenêtres masquent les bogues liés à la résolution). Si vous voulez une basse résolution, réduisez l’échelle avec ffmpeg après le rendu.
> - Avec `hidden=False`, la fenêtre prend le focus, et elle se ferme automatiquement après l’enregistrement.

### `MLWindow.set_post(...)` (bloom / tonemap)

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

Active la passe de post-traitement native pour cette fenêtre. Tout est optionnel ; un paramètre omis conserve sa valeur actuelle.

| Paramètre | Type | Défaut | Description |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` saute la copie et toutes les passes de post-traitement ; l’image est alors exactement celle du chemin sans post-traitement |
| `bloom` | `float` | `0.6` | quantité de hautes lumières floues ajoutée (`0` désactive le halo) |
| `threshold` | `float` | `0.82` | luminance au-dessus de laquelle un pixel alimente la passe des hautes lumières |
| `knee` | `float` | `0.12` | largeur du genou doux autour de `threshold` |
| `exposure` | `float` | `1.0` | multiplicateur avant la courbe de tonalité |
| `radius` | `float` | `1.6` | rayon de flou en texels de demi-résolution |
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

Remarques :

- La passe s’exécute après la résolution de la scène et avant la lecture/affichage, donc `win.screenshot(...)`, `fast_record_scene` et `record_scene` l’incluent tous.
- `set_post(bloom=0, tonemap="none")` est identique au pixel près à la désactivation du post-traitement.
- `tonemap="aces"` est un véritable étalonnage (le blanc 255 devient ~204 et les tons moyens remontent). Compensez avec `exposure` lorsque vous l’utilisez sur une scène déjà lumineuse ; `"none"` laisse l’image de base intacte et ajoute seulement le halo.
- Le coût est une copie en pleine résolution plus des passes en quart de résolution ; mesuré en 1080p, il reste dans le bruit du temps par image.
- Sans code : `RTM_POST=1` (ou `RTM_POST=aces`) l’active pour chaque fenêtre ; `RTM_POST_BLOOM`, `RTM_POST_THRESHOLD`, `RTM_POST_KNEE`, `RTM_POST_EXPOSURE`, `RTM_POST_RADIUS` et `RTM_POST_TONEMAP` remplacent les valeurs.

### `MLWindow.enable_fast_record(...)` (le point d’entrée d’enregistrement de bas niveau)

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True, count_only=False):
```

| Paramètre | Type | Défaut | Description |
| --- | --- | --- | --- |
| `path` | `str` | —(requis) | le chemin de sortie MP4 (mode pipe), ou le répertoire d’images BMP en mode `segment` |
| `fps` | `int` | `60` | fréquence d’images ; toute valeur autre que 60 est forcée à `SUPPORTED_FPS` et une indication est affichée |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → mode répertoire BMP |
| `hidden` | `bool` | `True` | masquer la fenêtre (sous win32 `ShowWindow(SW_HIDE)`) |
| `count_only` | `bool` | `False` | compter uniquement les images : sans capture, sans rendu GPU |

Dans `fast_record_scene`, c’est exactement ce qui est appelé après la création d’un `MLWindow` ; **la finalisation de l’encodage est effectuée par le `close` enveloppé par le `record._AutoRecord` installé par `fast_record_scene` / `record_scene`, qui appelle d’abord `_finish_fast_record()` (ou `stop_record()`), puis exécute le vrai `MLWindow.close()`** (`record.py:181-186`, `window/recording.py:217-221`).

Pour un usage courant, `fast_record_scene` suffit ; n’utilisez cette couche que lorsque vous devez contrôler directement la fenêtre. L’équivalent bas niveau de l’enregistrement en direct est `win.start_record(path, fps=60)` ... `win.stop_record()` (c’est cette paire qu’utilise `record_scene`).

Cette section n’a pas de clip : chacun de ses paramètres partage le nom et la signification de `fast_record_scene`, et l’effet à l’écran se trouve dans les exemples correspondants ci-dessus.

> Remarque : utiliser directement cette couche signifie que vous êtes responsable de la finalisation — `MLWindow.close()` lui-même **n’effectue aucune finalisation d’encodage d’enregistrement**, et **appeler `enable_fast_record(...)` + `win.close()` à la main ne termine pas l’encodage** ; vous devez appeler le `win._finish_fast_record()` interne (API interne, non nécessaire dans les scènes normales). Si vous l’oubliez (en passant par `fast_record_scene`, cela signifie oublier `win.close()`), le pipe ffmpeg n’est pas fermé, et la vidéo est incomplète / n’existe pas.
>
> De plus, les noms de fichiers BMP écrits en mode `segment` commencent à `frame_000000.bmp` ; triez-les selon vos besoins.

**Résumé** : trois choses produisent un clip — passer la scène à `fast_record_scene` (ou `record_scene` si vous voulez une fenêtre visible), donner le fichier à `out_path`, et reconnaître l’image comme le 1920×1080 de `MLWindow` ; la fréquence d’images est uniquement de 60, et toute autre habitude de `config`/ligne de commande doit être abandonnée.

La couleur d’arrière-plan est la seule clé de `config` câblée, voir [01-Qualité-et-Sortie](01-Qualité-et-sortie.md).

État des clips : `scene_forms` 342 images / 5,70 s, `out_path` 114 images / 1,90 s, `fps` 228 images / 3,80 s, `mlwindow` 228 images / 3,80 s alignées image par image ; `record_scene` 130 images / 2,17 s.

---

Voir aussi : [01-Qualité-et-Sortie](01-Qualité-et-sortie.md) | [03-Chemins-et-Fenêtres](03-Chemins-et-fenêtres.md) | [04-Aide-mémoire-CLI-ManimCE](04-Aide-mémoire-de-la-CLI-ManimCE-non-pris-en-charge-par-RTM.md)