# RTM-Wiki (deutsches Handbuch)

> **Diese Übersetzung ist eine Revision zurück.** Für alles Neue (das Ausgabeformat: standardmäßig 1920×1080@60, konfigurierbar bis 320–7680 px / 1–240 fps) gelten die englische Fassung [en_US](../en_US/README.md) und der Quellbaum.

Ein Snapshot des deutschen Handbuchs für Real-Time-Manim (RTM): **123 Seiten**, 9 Kapitel, **351** Beispielclips.

Jede API erhält ihren eigenen Abschnitt, jeweils mit einem Beispielvideo; die Parametertabellen legen dar, „was übergeben werden darf / was man vermeiden sollte / warum es keine Wirkung hat“.

## Aufbau

```
RTM-Wiki/
└─ de_DE/
   ├─ README.md          ← diese Datei (Übersicht)
   ├─ 00-Erste-Schritte/           6 Seiten   Installation, Quickstart, Aufnahmemethoden, Benutzerhandbücher für ManimCE/ManimGL, LLMs und Agenten
   ├─ 01-Szenen-und-Kameras/       17 Seiten   Szenen-Lebenszyklus, play, spezielle Szenen, Kameras, config
   ├─ 02-Mobject/                 16 Seiten   Konstruktion und Container, Positionierung, Messung, Transformationen, Stil, Kopieren, Updater
   ├─ 03-Animationen/               32 Seiten   Erzeugen/Entfernen, Ein-/Ausblenden, Transformationen, Betonung, Wachstum, Bewegung/Rotation, Komposition, Text und Zahlen
   ├─ 04-Formen-und-Text/          23 Seiten   Geometrie, Linien und Pfeile, Polygone, Annotationen, Boolesche Operationen, Stile, Text/LaTeX/Typst/Matrizen/Tabellen/Bilder
   ├─ 05-Koordinaten-und-Diagramme/    14 Seiten   Zahlenstrahl, Axes, Umrechnung, Gitter, Kurven, Flächen, Polar, BarChart, Ticks
   ├─ 06-Dreidimensional/         5 Seiten   3D-Primitive, Oberflächen, Polyeder, Utilities
   ├─ 07-Graphen-und-Vektorfelder/  4 Seiten   Graph/DiGraph, Vektorfelder, Stromlinien
   └─ 08-Hilfsprogramme/                 6 Seiten   Farben, Rate Functions, Richtungskonstanten, Vektor- und Geometrie-Utilities
```

Innerhalb eines Kapitels:

```
<chapter>/README.md             der Kapitelindex (Seitenliste + Beispielclip und Einstiegspunkt im Quellcode jeder Seite)
<chapter>/<page>.md             die Seite (Titel + Einleitung + ein Abschnitt pro Funktion: Signatur / Parametertabelle / Beispielcode / Video / Hinweise)
../en_US/<chapter>/assets/RTM output    die Beispielclips des Kapitels (die in den Seiten eingebetteten mp4s)
<chapter>/assets/RTM code/      die Demo-Skripte, die diese Clips erzeugen (die Codeblöcke der Seiten stimmen Wort für Wort damit überein)
```

## So liest man

1. Mit der `README.md` des Kapitels beginnen und dann in die benötigten Seiten wechseln;
2. Jede Seite hat eine feste Struktur: **ein Abschnitt pro Funktion (oder Parametergruppe)** mit Signatur, Parametertabelle, vollständigem Beispielcode, einem Beispielvideo und optionalen Hinweisen;
3. In den Parametertabellen bedeutet **eintragen** = zulässige Werte, **nicht ausfüllen** = der Schlüssel wirkt tatsächlich, also Finger weg, und **nicht angebunden** = RTM liest den Schlüssel nicht (die Beschreibung nennt den Ersatz);
4. Das Video zeigt nur die Wirkung des Parameters — maßgeblich sind die Parametertabelle und der Text unter „Was dieser Code tut“.

## Wie die Beispiele erzeugt werden

Die Beispielskripte hängen nur von RTM selbst ab (`fast_record_scene` rendert offline, ohne Fenster):

```powershell
# eine Seite: alle Beispiele der Seite rendern und zum Video der Seite zusammenfügen (geschrieben nach ../en_US/<chapter>/assets/RTM output)
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py"

# ein einzelnes Beispiel rendern
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py" decimal
```

- Die Ausgabe ist auf **1920×1080@60** festgelegt (ein Skript, das `MLWindow(960, 540)` schreibt, wird korrigiert und gibt einen Hinweis aus; das ist beabsichtigt);
- Zum Ausführen eines Skripts muss `PYTHONPATH` auf das Wurzelverzeichnis des real-time-manim-Repositories zeigen (oder man führt es innerhalb dieses Repositories aus);
- Das `<video>` jeder Seite liegt unter `../en_US/<chapter>/assets/RTM output` und heißt `<page>-<sample>.mp4`.

## Caches (drei Ebenen, unterschiedlich geleert)

| Cache | Ort | Was gespeichert wird | Wie geleert wird |
| --- | --- | --- | --- |
| LaTeX-/Typst-Formeln | `media/Tex` (+ `tex_cache/`) | erneutes Kompilieren von Mathe | `clear_tex_cache()` (`dry_run=True` zur Vorschau) |
| Text → SVG (Pango) | `media/texts/<hash>.svg` | erneutes Ausführen des Pango-Layouts, ~2 ms pro Zeichenkette | `clear_media()` |
| geparste SVG → mobjects | Prozessspeicher (`SVG_HASH_TO_MOB_MAP`) | `svgelements`-Parsing + ein VMobject pro Glyphe, 4–20 ms pro Zeichenkette | Prozessende; `Text(use_svg_cache=False)` deaktiviert den Cache pro Objekt |

```python
from real_time_manim import (
    restore_tex_cache, save_tex_cache, clear_tex_cache, clear_media,
)

restore_tex_cache("tex_cache")   # vorher: gespeicherte Formel-SVGs zurück nach media/Tex kopieren
save_tex_cache("tex_cache")      # nachher: die neu kompilierten Formeln sichern
clear_tex_cache()                # media/Tex und tex_cache/ löschen (dry_run=True zur Vorschau)
clear_media()                    # den gesamten media/-Baum löschen, einschließlich media/texts
```

- **`clear_tex_cache()` berührt `media/texts` nicht** — Text-SVGs benötigen `clear_media()`.
- `fast_record_scene(..., cleanup=True)` ist der Standard und entfernt nur die temporäre Ausgabe dieses Laufs
  (Videos, Bilder, Teilfilme, Abschnitte, Logs); die gemeinsamen Caches `media/Tex` und `media/texts`
  bleiben erhalten und werden beim nächsten Rendern wiederverwendet. Mit `cleanup=False` bleibt auch die
  temporäre Ausgabe dieses Laufs erhalten.
- Der Text-Hash umfasst Inhalt **und** Stil (Schriftart, Größe, Farbe, `t2c`, Zeilenabstand, Ligaturen), daher sind eine rote und eine blaue Kopie unterschiedliche Dateien.
- Die In-Memory-Ebene ist FIFO-begrenzt auf 256 Einträge und speichert erst ab dem **zweiten** Aufbau einer Zeichenkette; wiederholte Labels werden ~2,5× schneller konstruiert, während jeder neue `DecimalNumber`-Wert nicht betroffen ist.