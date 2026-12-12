# ManimCE-CLI-Cheat-Sheet (von RTM nicht unterstützt)

RTM **hat keine Kommandozeile**: Es installiert nicht die Flags der `manim`-CLI; der Frame wird durch `MLWindow(w, h)` bestimmt und die Ausgabe durch `out_path` / `fps` von `fast_record_scene` / `record_scene`.

Diese Seite ist der einzige Ort im gesamten Wiki, der ManimCE-Inhalte enthält; sie geht die Flags von `manim [options] file.py [scene names ...]` Punkt für Punkt durch und gibt jeweils das RTM-Äquivalent an — für RTM sind alle Flags durchweg (nicht vorhanden).

## Parameter

### Haupt-Renderparameter (RTM hat keine CLI)

| Parameter | Typ | Standardwert | Beschreibung |
| --- | --- | --- | --- |
| `-ql` | Stufe | — | niedrige Qualität 854×480 @ 15 FPS. RTM-Äquivalent: keines — fest bei 1920×1080@60 |
| `-qm` | Stufe | — | mittlere Qualität 1280×720 @ 30 FPS. RTM-Äquivalent: wie oben |
| `-qh` | Stufe | Standard | hohe Qualität 1920×1080 @ 60 FPS. RTMs feste Ausgabe entspricht genau dieser Stufe |
| `-qp` | Stufe | — | Produktionsqualität 2560×1440 @ 60 FPS. RTM-Äquivalent: wie oben |
| `-qk` | Stufe | — | 4K 3840×2160 @ 60 FPS. RTM-Äquivalent: wie oben |
| `-r, --resolution W,H` | `W,H` | aus `manim.cfg` | benutzerdefinierte Auflösung (`W;H`, `W,H`, `W-H` funktionieren alle). RTM-Äquivalent: `MLWindow(w, h)`, nur 1920×1080 |
| `--fps, --frame_rate F` | `float` | `60` | benutzerdefinierte Bildrate. RTM-Äquivalent: `fast_record_scene(fps=...)`, nur 60 |
| `--format [png\|gif\|mp4\|webm\|mov]` | Enum | `mp4` | Ausgabeformat (`png` = nur Bilder). RTM: nur mp4; für Einzelbilder `segment=(...)` verwenden |
| `-o, --output_file name` | `str` | automatisch benannt | gibt den Namen der Ausgabedatei an. RTM-Äquivalent: `out_path="my_video.mp4"` |
| `--media_dir path` | Pfad | `./media` | Wurzelverzeichnis für alle Produkte wie Video/LaTeX. RTM-Äquivalent: `out_path` gibt den Dateipfad direkt an |
| `-s, --save_last_frame` | Flag | aus | rendert und speichert nur den letzten Frame als PNG (kein Video). RTM-Äquivalent: `segment=(n, n+1)` exportiert BMP |
| `-n, --from_animation_number start[;end]` | `int` | `0` | beginnt das Rendern ab dem `start`-ten `play`; die Trennzeichen `;` `,` `-` funktionieren alle (in der Shell muss `;` gequotet werden, `3;7` oder `3-7` schreiben). RTM: die vorangehenden `win.play(...)` selbst auskommentieren / löschen |
| `-a, --write_all` | Flag | aus | rendert jede Szene im Skript. RTM: sie selbst nacheinander im Skript aufrufen |
| `--save_sections` | Flag | aus | speichert jeden Abschnitt über `next_section` als separates Video. RTM: in mehrere Szenen aufteilen und getrennt aufzeichnen |
| `--renderer [cairo\|opengl]` | Enum | `cairo` | wählt den Renderer. RTM: eigener Vulkan-Renderer, keine Wahl |
| `--disable_caching` | Flag | aus | deaktiviert den partiellen Cache. RTM: Es gibt von vornherein keinen Cache |
| `--flush_cache` | Flag | aus | löscht alle zwischengespeicherten Teilvideos. RTM: wie oben |
| `--seed N` | `int` | nicht gesetzt | Zufalls-Seed. RTM-Äquivalent: der `Scene`-Konstruktorparameter `random_seed=...` |
| `-t, --transparent` | Flag | aus | transparenter Hintergrund (Ausgabe `.mov`/`.webm`). RTM: Die Ausgabe ist immer opak |
| `-g, --save_pngs` | Flag | aus | speichert PNG Bild für Bild (**veraltet**, `--format png` verwenden). RTM: `segment=(...)` exportiert BMP |
| `-i, --save_as_gif` | Flag | aus | speichert GIF (**veraltet**, `--format gif` verwenden). RTM: keine GIF-Ausgabe |
| `--dry_run` | Flag | aus | führt die Pipeline aus, ohne Dateien zu schreiben oder ein Fenster zu öffnen. RTM-Äquivalent: `count_only=True` (nur Frames zählen) |

### Globale / Ausgabe- / Bedienbarkeits-Flags und Unterbefehle (RTM hat keine CLI)

| Parameter | Typ | Standardwert | Beschreibung |
| --- | --- | --- | --- |
| `-c, --config_file path` | Pfad | keine | gibt eine Konfigurationsdatei an (**Hinweis**: Es gibt kein `-c`-Flag für die Hintergrundfarbe). RTM: liest keine Konfigurationsdateien |
| `-v, --verbosity` | Enum | `INFO` | Log-Level `DEBUG/INFO/WARNING/ERROR/CRITICAL`. RTM-Äquivalent: `verbose=...` |
| `--progress_bar` | Enum | `display` | Fortschrittsbalken `display` / `leave` (nach dem Rendern behalten) / `none` (nicht anzeigen). RTM: gibt nur eine Zeile aus, `[FastRecord] Saved: ...` |
| `-p, --preview` | Flag | aus | öffnet die Ausgabe nach dem Rendern mit einem Player (bei OpenGL ist es ein Live-Vorschaufenster). RTM-Äquivalent: `hidden=False` oder `record_scene` |
| `-f, --show_in_file_browser` | Flag | aus | zeigt die Ausgabedatei im Dateimanager |
| `--custom_folders` | Flag | aus | verwendet die Verzeichnisstruktur aus dem Abschnitt `[custom_folders]` der Konfigurationsdatei |
| `--log_dir path` | Pfad | — | Log-Verzeichnis. RTM: schreibt keine Logdateien |
| `--log_to_file` | Flag | aus | schreibt Logs in eine Datei. RTM: wie oben |
| `--tex_template path` | Pfad | Standardvorlage | benutzerdefinierte LaTeX-Vorlage. Der Einstiegspunkt auf RTM-Seite ist `config.tex_template` / `config.tex_template_file` (**wirkt tatsächlich**, gemessen am 2026-10-17, siehe [03-Pfade-und-Fenster](03-Pfade-und-Fenster.md)), nur gibt es kein Kommandozeilen-Flag |
| `--notify_outdated_version / --silent` | Flag | an | ob über eine neue Version benachrichtigt wird |
| `--no_latex_cleanup` | Flag | aus | behält LaTeX-Zwischendateien. RTM löscht `media/Tex` während der Aufnahme nicht; zum Leeren `clear_tex_cache()` verwenden |
| `--enable_gui` | Flag | aus | OpenGL-GUI-Panel |
| `--gui_location x,y` | `x,y` | `0,0` | Position des GUI-Panels |
| `--fullscreen` | Flag | aus | Fenster im Vollbild |
| `--force_window` | Flag | aus | erzwingt das Öffnen eines Fensters. RTM-Äquivalent: `hidden=False` |
| `--enable_wireframe` | Flag | aus | OpenGL-Wireframe-Debug |
| `--jupyter` | Flag | aus | für die Jupyter-Magic (rendert nicht sofort) |
| `--preview_command command` | `str` | keine | benutzerdefinierter Vorschau-Befehl |

Weitere Unterbefehle (alle nicht unterstützt): **`manim cfg`** verwaltet `manim.cfg` (`write`/`show`/`export -d directory`); **`manim init`** erzeugt Projektgerüste (`project`/`scene`); **`manim plugins -l`** listet Plugins auf; **`manim checkhealth`** prüft die Installation auf Gesundheit.

> Hinweis: In RTM ist diese Tabelle nicht „ausgefüllt, aber wirkungslos“ — vielmehr **existieren diese Einstiegspunkte schlicht nicht** — der `manim`-Befehl **ist nur in einer Umgebung verfügbar, in der ManimCE separat installiert ist** (RTM selbst stellt ihn nicht bereit: in `real_time_manim/manim/` wurden `cli/` und `__main__.py` entfernt, und `pyproject.toml` enthält ebenfalls kein Konsolenskript).
>
> Mit ausschließlich installiertem RTM lässt sich der `manim`-Befehl nicht erzeugen; nach separater Installation von ManimCE läuft er weiterhin, nur wird dann das CE-Bild gerendert. Um mit RTM zu rendern, schreibt man ein Python-Skript, das `fast_record_scene` / `record_scene` aufruft. Einen Bildvergleich beider Seiten findet man in `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/README.md`.

### manim-Befehl <-> RTM-Aufruf

Die beiden folgenden Beispiele zeigen die am häufigsten verwendeten Entsprechungen. Die Kommandozeilen lassen sich direkt kopieren:

```bash
# ManimCE: Rendern über die Kommandozeile
manim -qh -o my_video --fps 60 scene.py Hello
```

```python
# RTM: Funktionsaufruf (gleicher Effekt)
from real_time_manim.record import fast_record_scene
fast_record_scene(Hello, out_path="my_video.mp4", fps=60)
```

#### Beispiel: Qualitätsstufen `-q`

Fünf Stufen und RTMs feste Stufe nebeneinander auf dem Bildschirm: ManimCE kann von 854×480@15 bis 4K@60 wählen, während RTM nur die einzige Stufe 1920×1080@60 hat.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class QualityTiersDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # ein RTM-Fenster erstellen
        win.scene = self   # das manim-Fenster "self" an das RTM-Fenster "win" binden
        rows = VGroup(
            Text("-ql    854x480 @ 15", font_size=32, color=GREY_B),
            Text("-qm    1280x720 @ 30", font_size=32, color=GREY_B),
            Text("-qh    1920x1080 @ 60", font_size=32, color=YELLOW),
            Text("-qp    2560x1440 @ 60", font_size=32, color=GREY_B),
            Text("-qk    3840x2160 @ 60", font_size=32, color=GREY_B),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)   # die fünf Qualitätsstufen von oben nach unten anordnen
        note = Text("RTM: no tiers - size and fps are explicit", font_size=34,
                    color=ORANGE).to_edge(DOWN, buff=0.7)   # RTM hat nur diese eine Stufe
        self.add(rows)   # die fünf Qualitätsstufen in die Szene setzen
        win.play(FadeIn(rows, shift=UP * 0.2), run_time=0.8)   # die fünf Qualitätsstufen einblenden
        win.play(Write(note), run_time=0.7)   # die feste Stufe von RTM schreiben
        win.play(Wait(0.5))   # 0,5 s warten
        win.close()   # das RTM-Fenster schließen
```

Was dieser Code tut: Er ordnet die fünf Qualitätsstufen `-ql` bis `-qk` (Auflösung @ Bildrate) in einer Spalte an und blendet sie auf dem Bildschirm ein, wobei `-qh` gelb hervorgehoben ist — es ist RTMs feste Ausgabestufe; schließlich wird „RTM = 1920x1080 @ 60 only“ am unteren Bildrand geschrieben.

Eines genügt als Merksatz aus diesem Video: **RTM hat keine Stufen**; welche Größe/Bildrate auch immer übergeben wird, sie wird zwangsweise auf 1080p60 korrigiert (echte Aufnahmen des erzwungenen Hinweises siehe im `MLWindow`-Beispiel in [05-RTMs-Aufzeichnungs-und-Fensteroptionen](05-RTMs-Aufzeichnungs-und-Fensteroptionen.md)).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-quality_tiers.mp4" controls width="560"></video>

> Hinweis: Die `-q`-Stufen und `--fps` haben in RTM überhaupt keinen Einstiegspunkt; die Werte, die in `MLWindow(w, h)` oder `fast_record_scene(fps=...)` eingetragen werden, dienen nur dazu, „eine Zeile erzwungenen Hinweis auszulösen“. Wer eine niedrig aufgelöste Vorschau möchte, die schneller rendert, hat als einzige Option, das Ergebnis nach dem Rendern mit ffmpeg herunterzuskalieren.

#### Beispiel: Kommandozeile <-> RTM-Aufruf

Ein ManimCE-Befehl und sein RTM-äquivalenter Aufruf oben und unten nebeneinander: Das erzeugte Video ist dasselbe, nur ist der eine Einstiegspunkt die Kommandozeile und der andere eine Funktion.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CliEquivDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # ein RTM-Fenster erstellen
        win.scene = self   # das manim-Fenster "self" an das RTM-Fenster "win" binden
        cli = Text("manim -qh -o my_video --fps 60 scene.py Hello",
                   font_size=30, color=ORANGE).shift(UP * 1.2)   # die ManimCE-Kommandozeile
        same = Text("same output", font_size=26, color=GREY_B)   # der Hinweis zwischen den beiden Zeilen
        call = Text("fast_record_scene(Hello, out_path='my_video.mp4', fps=60)",
                    font_size=30, color=GREEN).shift(DOWN * 1.2)   # der RTM-Funktionsaufruf
        self.add(cli, same, call)   # die drei Textzeilen in die Szene setzen
        win.play(FadeIn(cli, shift=UP * 0.2), run_time=0.6)   # zuerst die Kommandozeile
        win.play(FadeIn(same), run_time=0.4)   # dann der Hinweis in der Mitte
        win.play(FadeIn(call, shift=DOWN * 0.2), run_time=0.6)   # schließlich der RTM-Aufruf
        win.play(Wait(0.5))   # 0,5 s warten
        win.close()   # das RTM-Fenster schließen
```

Was dieser Code tut: Drei Textzeilen werden nacheinander eingeblendet — oben steht ManimCEs vollständiger Befehl `manim -qh -o my_video --fps 60 scene.py Hello`, die mittlere Zeile „same output“ besagt, dass beide dasselbe Video erzeugen, und unten steht der äquivalente RTM-Aufruf `fast_record_scene(Hello, out_path='my_video.mp4', fps=60)`.

Merkhilfe: `-o name` auf der Kommandozeile entspricht `out_path`, `--fps` entspricht `fps`, und die positionellen Dateinamen-/Szenennamen-Argumente entsprechen dem ersten Argument der Funktion.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-cli_equiv.mp4" controls width="560"></video>

> Hinweis: Das zweite Argument von `fast_record_scene` ist direkt ein **Dateipfad** (mit `.mp4`), nicht der „Name ohne Endung“ der Kommandozeile; das Szenen-Argument kann eine Klasse, eine Instanz oder ein aufrufbares Objekt ohne Argumente sein (siehe das `scene`-Beispiel in [05-RTMs-Aufzeichnungs-und-Fensteroptionen](05-RTMs-Aufzeichnungs-und-Fensteroptionen.md)).

**Zusammenfassung**: ManimCEs Kommandozeilen-Flags existieren in RTM überhaupt nicht; die Qualität ist fest auf 1080p60, die Ausgabe wird durch die beiden Argumente `out_path`/`fps` bestimmt, und um das Ergebnis zu sehen, verwendet man `hidden=False` oder `record_scene`.

Wer wirklich die Kommandozeile von ManimCE ausführen möchte (etwa nur, um einen Entwurf in niedriger Auflösung zu erhalten), installiert zuerst ManimCE separat (`pip install "real-time-manim[test]"` oder `pip install manim`); danach funktioniert der `manim`-Befehl wie gewohnt — nur ist das nicht RTMs Bild.

Die beiden Beispiele sind über beide Engines pixelgenau identisch (120 Frames / 2,00 s, 126 Frames / 2,10 s).

---

Siehe auch: [01-Qualität-und-Ausgabe](01-Qualität-und-Ausgabe.md) | [03-Pfade-und-Fenster](03-Pfade-und-Fenster.md) | [05-RTMs-Aufzeichnungs-und-Fensteroptionen](05-RTMs-Aufzeichnungs-und-Fensteroptionen.md)