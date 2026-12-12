# RTMs Aufzeichnungs- und Fensteroptionen

RTM hat keine `manim`-Kommandozeile und liest manims `config` nicht: **Die Aufzeichnung** erfolgt über die beiden Funktionen in `real_time_manim.record` (`fast_record_scene` offline mit voller Geschwindigkeit / `record_scene` live und sichtbar), **Fenster und Frame** werden durch `MLWindow(w, h, hidden)` bestimmt, und die **Framerate** unterstützt nur 60. Diese Seite behandelt RTMs eigene Kernparameter, mit einem Clip für jeden.

## Parameter

### `fast_record_scene(...)` (offline schnelle Aufzeichnung)

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| Parameter | Typ | Standardwert | Beschreibung |
| --- | --- | --- | --- |
| `scene` | `Scene`-Klasse / -Instanz / Callable ohne Argumente | —(erforderlich) | die auszuführende Szene. **Kann angegeben werden**: eine Szenenklasse (am häufigsten), eine Szeneninstanz, eine beliebige Funktion ohne Argumente (siehe Beispiel) |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | der **Dateipfad** der Ausgabe-`.mp4` (keine Verzeichnisvorlage); Unterverzeichnisse werden automatisch erstellt; wenn eine Szene mehrere Fenster öffnet, erhalten spätere Fenster `_partN` angehängt |
| `fps` | `int` | `60` | Ausgabe-Framerate. **Es kann nur 60 angegeben werden**: bei allem anderen wird `[rtm] forcing 60 fps` ausgegeben und anschließend trotzdem mit 60 gerendert (siehe Beispiel) |
| `hidden` | `bool` | `True` | **Kann angegeben werden**: `True` (das Fenster erscheint nie, offline mit voller Geschwindigkeit) / `False` (während des Renderns ein Fenster anzeigen) |
| `count_only` | `bool` | `False` | Prüfmodus: nur Frames zählen, keine Aufnahme, kein GPU-Rendering, keine Dateien geschrieben |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` exportiert ein **BMP-Verzeichnis** nach Framebereich (`out_path` wird zu einem Verzeichnis), statt einer einzelnen MP4 |
| `overwrite` | `bool` | `True` | bei `False` löst eine bereits vorhandene Zieldatei einen `FileExistsError` aus |
| `cleanup` | `bool` | `True` | entfernt die temporäre Ausgabe dieses Laufs nach der Aufzeichnung; gemeinsame Caches unter `media/Tex` / `media/texts` bleiben erhalten. `False` behält auch die temporäre Ausgabe dieses Laufs |
| `verbose` | `bool` | `True` | ob die Fortschrittszeile für jedes Fenster ausgegeben wird |
| `jobs` | `int \| "auto" \| None` | `None` (`RTM_JOBS` ändert den Standard) | Worker-Prozesse, siehe „Parallele Aufzeichnungen“ |

**Rückgabe**: `dict` — `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`; `files` ist die Ausgabe, die tatsächlich auf dem Datenträger existiert (leer bei `count_only`).

**Parallele Aufzeichnungen** (`jobs=N`) führen die Szene in mehreren Prozessen aus. Jeder Worker muss die Mobjects weiterhin neu aufbauen (manim-Szenen sind nicht pickelbar), aber teure reine Daten können einmal vorbereitet werden: in eine `@classmethod prepare()` legen und mit `prepared()` lesen. Der Parent berechnet sie einmal, und jeder Worker lädt das Pickle.

Um `jobs=` nicht bei jedem Aufruf zu setzen, die Umgebungsvariable setzen: `export RTM_JOBS=auto` (oder `RTM_JOBS=4`); dann folgt jeder `fast_record_scene` in dieser Shell. Ein explizites Argument hat Vorrang, auch `jobs=1`, um bei gesetzter Variable einen einzelnen Durchlauf zu erzwingen; ein unlesbarer Wert wird ignoriert statt den Render abzubrechen.

Ein einzelner Durchlauf nutzt einen Python-Kern plus den Encoder (~3 Kerne auf einem 16-Kern-Rechner), also ist **die Aufteilung der einzige Schalter, der mehr Kerne nutzt**. Gemessen an einer Szene mit 1080 Frames: 14,0 s / 3,4 Kerne in einem Durchlauf, 8,9 s / 8,5 Kerne mit `RTM_JOBS=auto`.

> Ein `jobs=N`-Clip rendert **dieselben Frames** wie ein einzelner Durchlauf (`jobs=None`) — Bild für Bild bei 240 und 1080 geprüft, Updater-Szenen eingeschlossen —, aber die beiden `.mp4` sind nicht byte-identisch: jeder Worker kodiert sein Segment, die Teile werden mit `-c copy` verbunden, also beginnt jedes Segment mit einem IDR und x264 rekonstruiert diese Frames etwas anders. Ob der *Renderer* übereinstimmt, prüft man verlustfrei (`crf=0`, dort ist die Rekonstruktion die Eingabe) und vergleicht Frames; die Befehle stehen in `tests/README.md`. Szenen, die auf `finish()`-Nebenwirkungen einzelner Animationen angewiesen sind, sollten weiterhin `jobs=None` nutzen.

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # nur numpy/dicts/lists

    def construct(self):
        data = prepared()                      # None außerhalb einer Aufzeichnung
        world = shared_prepare("world-v3", build_world)   # ebenfalls einmal
```

`prepared()` gibt `None` zurück, wenn die Szene direkt ausgeführt wird (kein Recorder), daher sollte ein Fallback beibehalten werden, wenn die Szene auch eigenständig laufen muss. `shared_prepare(key, builder, version=...)` ist ein kleiner prozessübergreifender Cache für Fälle, in denen die Umstrukturierung in eine Classmethod unpraktisch ist; erhöhen Sie `version`, wenn sich die Eingaben des Builders ändern.

#### Beispiel: `scene` (Klasse / Instanz / Callable ohne Argumente)

Dieselbe Szene wird dreimal mit drei verschiedenen Übergabestilen aufgezeichnet: die Klasse übergeben (RTM baut selbst eine Instanz und führt `setup()`+`construct()` aus), eine Instanz übergeben, eine Funktion ohne Argumente übergeben.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   # Übergabestil: Klasse / Instanz / Callable ohne Argumente

    def construct(self):
        win = MLWindow(960, 540)   # ein RTM-Fenster erstellen
        win.scene = self   # das manim-Fenster namens "self" an das RTM-Fenster namens "win" binden
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   # den aktuellen Übergabestil auf dem Bildschirm anzeigen
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blaues Quadrat
        self.add(label)   # das Label in die Szene einfügen
        win.play(Create(sq), run_time=0.8)   # das Quadrat zeichnen
        win.play(sq.animate.scale(1.2), run_time=0.6)   # das Quadrat vergrößern
        win.play(Wait(0.5))   # 0,5 s warten
        win.close()   # das RTM-Fenster schließen


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   # gleiche Szene, auf die Instanzform geändert


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   # gleiche Szene, auf die Callable-ohne-Argumente-Form geändert


def run_callable():
    SceneFormCallable().construct()   # Callable-ohne-Argumente-Form: eine Funktion ohne Argumente, die die Szene bis zum Ende ausführt


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   # Klasse: die häufigste Form
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   # Instanz: selbst erstellen und übergeben
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   # Callable ohne Argumente: der gesamte Ablauf wird von Ihnen geschrieben
```

Was dieser Code tut: Die drei Unterklassen tauschen nur das Label gegen `scene = class` / `scene = instance` / `scene = callable` aus, und der Szeneninhalt ist exakt derselbe; anschließend zeichnen drei `fast_record_scene`-Aufrufe ihn in den drei Formen **Klasse, Instanz, Callable ohne Argumente** auf, und die drei erzeugten Clips entsprechen den drei Panels im Video.

Wenn Sie eine Klasse übergeben, baut RTM eine Instanz für Sie und führt `setup()`+`construct()` aus; wenn Sie eine Instanz übergeben, führt es die von Ihnen angegebene aus; wenn Sie eine Funktion übergeben, ruft es sie einfach auf, und was sie ausführt, hängt vollständig von der Funktion ab (im Beispiel ist es `SceneFormCallable().construct()`).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-scene_forms.mp4" controls width="560"></video>

> Hinweis: Wenn Sie ein Callable ohne Argumente übergeben, ruft RTM `setup()` **nicht** für Sie auf — wenn Ihre Szene von `setup()` abhängt (zum Beispiel wird der Framing-Kasten von `MovingCameraScene` in `setup()` aufgebaut), übergeben Sie entweder eine Klasse/Instanz oder rufen es selbst in der Funktion auf. Für den Alltag übergeben Sie einfach die Klasse.

#### Beispiel: `out_path` (Ausgabepfad)

`out_path` ist einfach „wo die Datei landet“: den Dateipfad direkt angeben, nicht existierende Unterverzeichnisse werden automatisch erstellt, und es läuft nicht über das `media_dir`-Verzeichnisvorlagen-Set.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # ein RTM-Fenster erstellen
        win.scene = self   # das manim-Fenster namens "self" an das RTM-Fenster namens "win" binden
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   # den Ausgabepfad auf dem Bildschirm anzeigen
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blaues Quadrat
        self.add(label)   # das Label in die Szene einfügen
        win.play(Create(sq), run_time=0.8)   # das Quadrat zeichnen
        win.play(sq.animate.scale(1.2), run_time=0.6)   # das Quadrat vergrößern
        win.play(Wait(0.5))   # 0,5 s warten
        win.close()   # das RTM-Fenster schließen


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   # out_path gibt den Dateipfad direkt an, Unterverzeichnisse werden automatisch erstellt
```

Was dieser Code tut: Der Szeneninhalt ist derselbe wie im vorherigen Beispiel, nur enthält der Aufruf `out_path="clips/demo.mp4"` — die Ausgabe landet direkt in `demo.mp4` unter dem Unterverzeichnis `clips/`, und `clips/` wird automatisch erstellt, falls es nicht existiert.

Das in die Seite eingebettete Video ist diese Datei selbst (schließlich gemäß der Namenskonvention als `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4` veröffentlicht).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4" controls width="560"></video>

> Hinweis:
>
> - Wenn `out_path` nicht übergeben wird, schreibt es standardmäßig nach `~/Downloads/output.mp4`, und es ist leicht, versehentlich Ihr Desktop-Downloads-Verzeichnis zu füllen — besser jedes Mal explizit einen Pfad angeben.
> - In einer Multi-Window-Szene schreibt das zweite Fenster `xxx_part2.mp4`; lassen Sie es nicht mit einem von Ihnen vergebenen Dateinamen kollidieren.

#### Beispiel: `fps` (Framerate, nur 60)

Dieselbe Szene fordert `fps=30` und `fps=60` an und zeichnet jeweils einen Clip auf: Eine Anforderung von 30 wird erzwungen auf 60 korrigiert und ein Hinweis ausgegeben, und die Framezahlen und Dauern der beiden Clips sind exakt gleich.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   # angeforderte Framerate: auf 60 ändern, dann wird die erzwungene Korrektur nicht ausgelöst

    def construct(self):
        win = MLWindow(960, 540)   # ein RTM-Fenster erstellen
        win.scene = self   # das manim-Fenster namens "self" an das RTM-Fenster namens "win" binden
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   # die angeforderte Framerate auf dem Bildschirm anzeigen
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blaues Quadrat
        self.add(label)   # das Label in die Szene einfügen
        win.play(Create(sq), run_time=0.8)   # das Quadrat zeichnen
        win.play(sq.animate.scale(1.2), run_time=0.6)   # das Quadrat vergrößern
        win.play(Wait(0.5))   # 0,5 s warten
        win.close()   # das RTM-Fenster schließen


class FpsDemo60(FpsDemo):
    FPS = 60   # gleiche Szene, fordert 60 fps an


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   # fps=30: gibt "[rtm] forcing 60 fps" aus und rendert trotzdem
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   # fps=60: löst den Hinweis nicht aus
```

Was dieser Code tut: Der einzige Unterschied zwischen den beiden Clips ist `fps=30` / `fps=60` im Aufruf (die Szene gibt die Zahl nur auf dem Label aus).

Der `fps=30`-Lauf gibt `[rtm] forcing 60 fps: RTM supports high quality only (asked for 30)` auf der Konsole aus und erzeugt den Clip anschließend trotzdem mit 60 fps — daher sind die beiden Clips im Video jeweils 114 Frames / 1,90 s lang, Frame für Frame ausgerichtet, wobei sich nur der Labeltext unterscheidet.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-fps-60.mp4" controls width="560"></video>

> Hinweis: Wenn Sie einen Clip mit 30 fps möchten, rendern Sie zuerst mit 60 fps und konvertieren Sie dann mit `ffmpeg -i in.mp4 -r 30 out.mp4` — `fps=30` direkt anzugeben bringt Ihnen nur eine Zeile Hinweis. Dasselbe gilt für `w`/`h` von `MLWindow`: jede Anforderung außer 1920×1080 wird erzwungen korrigiert (der nächste Abschnitt enthält echte Aufnahmen).

#### Beispiel: `count_only` / `segment` / `overwrite` / `cleanup` / `verbose` (kein Clip)

Diese fünf Parameter ändern „ob aufgezeichnet wird, wohin aufgezeichnet wird, ob überschrieben wird, ob das temporäre Verzeichnis behalten wird, ob gesprochen wird“; der Bildinhalt ist exakt derselbe (es wird möglicherweise nicht einmal ein Video erzeugt), daher sind nur der Code und die gemessene Ausgabe angegeben, kein Video. Die folgende Prüfung ist im Demo-Skript enthalten; führen Sie `python 05-RTM-Record-and-Window-Options.py probes` aus, um sie zu reproduzieren:

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   # count_only: nur Frames zählen, keine Aufnahme und keine Datei
    print("count_only return value: ", result)   # out_path wird wie gewohnt zurückgegeben, aber die Datei ist nicht auf dem Datenträger
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   # segment: ein BMP-Verzeichnis nach Framebereich exportieren, keine MP4
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   # cleanup=False: die temporäre Ausgabe dieses Laufs behalten
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   # overwrite=False: Fehler, wenn das Ziel bereits existiert
    except FileExistsError as exc:
        print("overwrite=False error: ", exc)   # FileExistsError: Ziel existiert bereits
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   # verbose=False: keine Fortschrittszeilen ausgeben
```

Gemessene Ausgabe (in Reihenfolge):

| Parameter | Gemessenes Verhalten |
| --- | --- |
| `count_only=True` | gibt `[FastRecord] Count: 114 frames` aus, schreibt keine Dateien; `files` im Rückgabewert ist eine leere Liste |
| `segment=(0, 30)` | gibt `[FastRecord] BMP mode (0, 30)` und `[FastRecord] BMP: 30 frames in ...` aus; das Verzeichnis enthält `frame_000000.bmp` ~ `frame_000029.bmp` |
| `cleanup=False` | die temporäre Ausgabe dieses Laufs bleibt an Ort und Stelle (standardmäßig wird nur sie entfernt; gemeinsame Caches bleiben immer erhalten) |
| `overwrite=False` | wenn das Ziel bereits existiert, wird `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` ausgelöst |
| `verbose=False` | gibt keine Fortschrittszeilen wie `[record] window #1 -> ...` / `[FastRecord] ...` aus |

> Hinweis:
>
> - `segment` exportiert eine **BMP-Sequenz** (unkomprimiert, belegt viel Speicherplatz); verwenden Sie es, um an eine Frame-für-Frame-Toolchain anzuknüpfen; wenn Sie nur wissen möchten, „wie viele Frames diese Animation hat“, verwenden Sie `count_only=True`, das am schnellsten ist.
> - Der Schutz von `overwrite=False` prüft nur, ob die Datei existiert, er vergleicht keine Inhalte — er eignet sich gut, um Überschreibungen in Batch-Skripten zu verhindern.

### `record_scene(...)` (Live-Aufzeichnung mit sichtbarem Fenster)

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| Parameter | Typ | Standardwert | Beschreibung |
| --- | --- | --- | --- |
| `scene` | `Scene`-Klasse / -Instanz / Callable ohne Argumente | —(erforderlich) | die auszuführende Szene, die drei Formen sind dieselben wie bei `fast_record_scene` |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | der Ausgabepfad der `.mp4`-Datei, wie oben |
| `fps` | `int` | `60` | Aufnahme-Framerate (ein Hintergrund-Thread greift das Fenster mit dieser Rate ab); ebenfalls wird nur 60 unterstützt |
| `overwrite` | `bool` | `True` | wie bei `fast_record_scene` |
| `cleanup` | `bool` | `True` | wie bei `fast_record_scene` |
| `verbose` | `bool` | `True` | wie bei `fast_record_scene` |

Der einzige Unterschied zu `fast_record_scene` ist eine Sache: **Das Fenster muss sichtbar sein**; die Animation läuft in Echtzeit ab, und ein Hintergrund-Thread greift den Bildschirm ab, während er zusieht (unter der Haube ist es `win.start_record(...)` ... `win.stop_record()`). Es eignet sich für Situationen, in denen Sie rendern, während Sie jemandem etwas zeigen; für die Batch-Clip-Produktion ist `fast_record_scene` deutlich schneller.

#### Beispiel: `record_scene`

Dieselbe Animation wird live aufgezeichnet: Ein sichtbares Fenster erscheint, sie läuft nach Wanduhr bis zum Ende ab, und ein Hintergrund-Thread nimmt den Bildschirm auf und setzt eine MP4 zusammen.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # ein RTM-Fenster erstellen
        win.scene = self   # das manim-Fenster namens "self" an das RTM-Fenster namens "win" binden
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   # Live-Aufzeichnung: das Fenster ist sichtbar
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blaues Quadrat
        self.add(label)   # das Label in die Szene einfügen
        win.play(Create(sq), run_time=0.8)   # das Quadrat zeichnen
        win.play(sq.animate.scale(1.2), run_time=0.6)   # das Quadrat vergrößern
        win.play(Wait(0.5))   # 0,5 s warten
        win.close()   # das RTM-Fenster schließen


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   # Live-Aufzeichnung mit sichtbarem Fenster: ein Fenster anzeigen, nach Echtzeit ausführen
```

Was dieser Code tut: Der Szeneninhalt ist derselbe wie zuvor (das Label ist auf `record_scene = live window` geändert), aber die Aufzeichnung erfolgt über `record_scene` — Sie sehen, wie das Fenster wirklich erscheint und die Animation bis zum Ende abspielt, die Konsole gibt `[Record] Recording to ... at 60 fps` aus, und am Ende meldet sie `Captured N frames in X.Xs (... fps), encoding ...`.

Das Timing des Ausgabevideos entspricht der realen Wiedergabe.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-record_scene.mp4" controls width="560"></video>

> Hinweis: Die **Framezahl der Live-Aufzeichnung ist nicht garantiert mit dem Offline-Rendering ausgerichtet** — sie richtet sich nach der Wanduhr (einschließlich Start-/Abschlusszeit des Fensters), und die Aufnahmegeschwindigkeit ist auch durch die Maschinenleistung begrenzt (auf dieser Maschine gemessen etwa 6,5 Bilder/Sekunde Aufnahme; der Clip wird nach tatsächlicher Dauer auf 60 fps umgelegt, daher ist das Bild etwas ruckelig, aber der Rhythmus stimmt: 130 Frames / 2,17 s, verglichen mit den 114 Frames / 1,90 s offline).
>
> Für Frame-genaue reproduzierbare Ausgabe verwenden Sie `fast_record_scene`.

### `MLWindow(w, h, hidden)` (Fenster und Frame)

```python
def __init__(self, w=None, h=None, hidden=None, *, fps=None, device=None):
```

| Parameter | Typ | Standardwert | Beschreibung |
| --- | --- | --- | --- |
| `w` | `int` | `1920` | Fenster-/Framebuffer-Breite = RTMs „Auflösung“. **Es kann nur 1920 angegeben werden**: bei allem anderen wird `[rtm] forcing 1920x1080` ausgegeben und anschließend erzwungen korrigiert |
| `h` | `int` | `1080` | Fenster-/Framebuffer-Höhe, wie oben |
| `hidden` | `bool \| None` | `None` → folgt dem Klassenattribut `_hidden_default` | **Kann angegeben werden**: `True` (als verborgenes Fenster aufbauen) / `False` / `None` (dem Standard folgen). Wird normalerweise nicht direkt übergeben: `fast_record_scene(hidden=...)` hat es bereits für Sie gesetzt |

**Erzwungene Spezifikationen**: Der Frame unterstützt nur `1920×1080` (`MLWindow.SUPPORTED_WIDTH/HEIGHT`), und die Framerate unterstützt nur `60` (`SUPPORTED_FPS`). Andere Werte lösen keinen Fehler aus; stattdessen werden sie erzwungen korrigiert und ein Hinweis ausgegeben — dass `MLWindow(960, 540)` `[rtm] forcing 1920x1080` ausgibt, ist daher **normal** und erfordert keine Änderung.

Nachdem das Fenster erstellt wurde, bindet `win.scene = self` die manim-Szene daran, `win.play(...)` treibt die Wiedergabe an, und `win.close()` schließt ab (wenn **vom Aufzeichnungshelfer umschlossen**, beendet es unterwegs auch die Kodierung: `record._AutoRecord` führt `_finish_fast_record()` / `stop_record()` vor dem echten `MLWindow.close()` aus, siehe den Abschnitt `enable_fast_record` auf dieser Seite).

#### Beispiel: `w` / `h` / `hidden` (eine Gruppe stark verwandter Parameter)

Die beiden Clips fordern jeweils einen anderen Satz Fensterparameter an (960×540 verborgen / 3840×2160 sichtbar), und das Ausgabebild ist Frame für Frame identisch — die Größenanforderung wird erzwungen korrigiert, und die Sichtbarkeit beeinflusst nur, ob ein Fenster auf dem Desktop erscheint.

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)"   # Fensterparameter: Größe + ob verborgen
    W, H = 960, 540   # Fenstergröße: jeder andere Wert wird erzwungen auf 1920x1080 korrigiert

    def construct(self):
        win = MLWindow(self.W, self.H)   # ein RTM-Fenster erstellen: "w" / "h" sind genau diese beiden Parameter
        win.scene = self   # das manim-Fenster namens "self" an das RTM-Fenster namens "win" binden
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   # diesen Satz Fensterparameter auf dem Bildschirm anzeigen
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # blaues Quadrat
        self.add(label)   # das Label in die Szene einfügen
        win.play(Create(sq), run_time=0.8)   # das Quadrat zeichnen
        win.play(sq.animate.scale(1.2), run_time=0.6)   # das Quadrat vergrößern
        win.play(Wait(0.5))   # 0,5 s warten
        win.close()   # das RTM-Fenster schließen


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   # 4K + sichtbares Fenster anfordern: dennoch auf 1920x1080 erzwungen korrigiert
    W, H = 1080, 1080   # 4K-Größe: wird nur verwendet, um den Hinweis zur erzwungenen Korrektur auszulösen


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   # hidden=True: das Fenster erscheint nie
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   # hidden=False: während des Renderns ein Fenster anzeigen
```

Was dieser Code tut: `MLWindowDemo` gibt die Anforderung `MLWindow(960, 540)` auf dem Label aus, und `MLWindowBig` fordert `MLWindow(3840, 2160)` an; die beiden Aufzeichnungen verwenden einmal `hidden=True` (kein Popup) und einmal `hidden=False` (Popup).

Die Konsole gibt jeweils einen Hinweis zur erzwungenen Korrektur aus; im Video sind die beiden Clips bis auf den Labeltext vollkommen gleich: Eine Anforderung von 540p ergibt 1080p, eine Anforderung von 4K ergibt ebenfalls 1080p, und ob ein Fenster erscheint, beeinflusst das Bild nicht.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-540.mp4" controls width="560"></video>

> Hinweis:
>
> - Hören Sie auf, an der Auflösung zu drehen — RTM hat nur die eine Ausgabe 1920×1080@60 (im Quellcode hartkodiert als `SUPPORTED_WIDTH/HEIGHT/FPS`, der Grund ist, dass kleine Fenster auflösungsbezogene Fehler verbergen). Wenn Sie eine niedrige Auflösung möchten, skalieren Sie nach dem Rendern mit ffmpeg herunter.
> - Bei `hidden=False` stiehlt das Fenster den Fokus und schließt sich nach der Aufzeichnung automatisch.

### `MLWindow.set_post(...)` (Bloom / Tonemap)

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

Aktiviert den nativen Post-Pass für dieses Fenster. Alles ist optional; ein ausgelassener Parameter behält seinen aktuellen Wert.

| Parameter | Typ | Standardwert | Beschreibung |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` überspringt die Kopie und jeden Post-Pass; das Bild entspricht dann genau dem Pfad ohne Post |
| `bloom` | `float` | `0.6` | wie viel unscharfes Highlight hinzugefügt wird (`0` deaktiviert das Leuchten) |
| `threshold` | `float` | `0.82` | Luma, ab dem ein Pixel in den Bright-Pass eingeht |
| `knee` | `float` | `0.12` | Soft-Knee-Breite um `threshold` |
| `exposure` | `float` | `1.0` | Multiplikator vor der Tonkurve |
| `radius` | `float` | `1.6` | Unschärferadius in Texeln halber Auflösung |
| `tonemap` | `str` | `"none"` | `"none"`, `"aces"` oder `"reinhard"` |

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

Hinweise:

- Der Pass läuft, nachdem die Szene aufgelöst wurde und bevor Readback/Present erfolgt, daher enthalten `win.screenshot(...)`, `fast_record_scene` und `record_scene` ihn alle.
- `set_post(bloom=0, tonemap="none")` ist pixelidentisch damit, Post ausgeschaltet zu lassen.
- `tonemap="aces"` ist ein echtes Grading (Weiß 255 wird zu ~204, und Mitteltöne werden angehoben). Kompensieren Sie mit `exposure`, wenn Sie es auf eine bereits helle Szene anwenden; `"none"` lässt das Basisbild unangetastet und fügt nur das Leuchten hinzu.
- Die Kosten sind eine Kopie in voller Auflösung plus Durchläufe in Viertelauflösung; bei 1080p gemessen bleiben sie innerhalb des Frame-Zeit-Rauschens.
- Ohne Code: `RTM_POST=1` (oder `RTM_POST=aces`) aktiviert es für jedes Fenster; `RTM_POST_BLOOM`, `RTM_POST_THRESHOLD`, `RTM_POST_KNEE`, `RTM_POST_EXPOSURE`, `RTM_POST_RADIUS` und `RTM_POST_TONEMAP` überschreiben die Werte.

### `MLWindow.enable_fast_record(...)` (der Low-Level-Einstiegspunkt für die Aufzeichnung)

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True, count_only=False):
```

| Parameter | Typ | Standardwert | Beschreibung |
| --- | --- | --- | --- |
| `path` | `str` | —(erforderlich) | der MP4-Ausgabepfad (Pipe-Modus) oder das BMP-Frame-Verzeichnis im `segment`-Modus |
| `fps` | `int` | `60` | Framerate; alles außer 60 wird auf `SUPPORTED_FPS` erzwungen und ein Hinweis ausgegeben |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → BMP-Verzeichnismodus |
| `hidden` | `bool` | `True` | das Fenster ausblenden (unter win32 `ShowWindow(SW_HIDE)`) |
| `count_only` | `bool` | `False` | nur Frames zählen: keine Aufnahme, kein GPU-Rendering |

Innerhalb von `fast_record_scene` ist dies genau das, was nach dem Erstellen eines `MLWindow` aufgerufen wird; **der Abschluss der Kodierung erfolgt durch das `close`, das von `record._AutoRecord` umschlossen wird, das von `fast_record_scene` / `record_scene` installiert wird, welches zuerst `_finish_fast_record()` (oder `stop_record()`) aufruft und dann das echte `MLWindow.close()` ausführt** (`record.py:181-186`, `window/recording.py:217-221`).

Für den Alltag reicht `fast_record_scene`; verwenden Sie diese Ebene nur, wenn Sie das Fenster direkt steuern müssen. Das Low-Level-Gegenstück zur Live-Aufzeichnung ist `win.start_record(path, fps=60)` ... `win.stop_record()` (dieses Paar verwendet `record_scene`).

Dieser Abschnitt hat keinen Clip: Jeder seiner Parameter teilt Name und Bedeutung mit `fast_record_scene`, und der Bildschirmeffekt ist in den entsprechenden Beispielen oben zu sehen.

> Hinweis: Diese Ebene direkt zu verwenden bedeutet, dass Sie für den Abschluss verantwortlich sind — `MLWindow.close()` selbst **führt keinen Abschluss der Aufzeichnungskodierung durch**, und **`enable_fast_record(...)` + `win.close()` von Hand aufzurufen schließt nicht ab**; Sie müssen das interne `win._finish_fast_record()` aufrufen (interne API, in normalen Szenen nicht erforderlich). Wenn Sie es vergessen (bei Verwendung von `fast_record_scene` bedeutet das, `win.close()` zu vergessen), wird die ffmpeg-Pipe nicht geschlossen, und das Video ist unvollständig / existiert nicht.
>
> Außerdem beginnen die im `segment`-Modus geschriebenen BMP-Dateinamen bei `frame_000000.bmp`; sortieren Sie sie nach Bedarf.

**Zusammenfassung**: Drei Dinge erzeugen einen Clip — übergeben Sie die Szene an `fast_record_scene` (oder `record_scene`, wenn Sie ein sichtbares Fenster möchten), geben Sie die Datei an `out_path` und erkennen Sie den Frame als 1920×1080 von `MLWindow` an; die Framerate ist nur 60, und jede andere `config`-/Kommandozeilen-Gewohnheit muss abgelegt werden.

Die Hintergrundfarbe ist der einzige verdrahtete Config-Schlüssel, siehe [01-Qualität-und-Ausgabe](01-Qualität-und-Ausgabe.md).

Clip-Status: `scene_forms` 342 Frames / 5,70 s, `out_path` 114 Frames / 1,90 s, `fps` 228 Frames / 3,80 s, `mlwindow` 228 Frames / 3,80 s Frame für Frame ausgerichtet; `record_scene` 130 Frames / 2,17 s.

---

Siehe auch: [01-Qualität-und-Ausgabe](01-Qualität-und-Ausgabe.md) | [03-Pfade-und-Fenster](03-Pfade-und-Fenster.md) | [04-ManimCE-CLI-Cheat-Sheet-von-RTM-nicht-unterstützt](04-ManimCE-CLI-Cheat-Sheet-von-RTM-nicht-unterstützt.md)