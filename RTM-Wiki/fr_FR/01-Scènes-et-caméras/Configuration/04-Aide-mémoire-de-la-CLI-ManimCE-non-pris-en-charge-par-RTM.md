# Aide-mémoire de la CLI ManimCE (non pris en charge par RTM)

RTM **n'a pas de ligne de commande** : il n'installe pas les drapeaux de la CLI `manim` ; la fenêtre est déterminée par `MLWindow(w, h)` et la sortie par `out_path` / `fps` de `fast_record_scene` / `record_scene`.

Cette page est le seul endroit de tout le wiki qui contient du contenu ManimCE ; elle parcourt point par point les drapeaux de `manim [options] file.py [scene names ...]` et donne l'équivalent RTM — pour RTM, tous les drapeaux sont uniformément (inexistants).

## Paramètres

### Paramètres de rendu principaux (RTM n'a pas de CLI)

| Paramètre | Type | Défaut | Description |
| --- | --- | --- | --- |
| `-ql` | niveau | — | basse qualité 854×480 @ 15 FPS. Équivalent RTM : aucun — fixé à 1920×1080@60 |
| `-qm` | niveau | — | qualité moyenne 1280×720 @ 30 FPS. Équivalent RTM : identique à ci-dessus |
| `-qh` | niveau | par défaut | haute qualité 1920×1080 @ 60 FPS. La sortie fixe de RTM est exactement ce niveau |
| `-qp` | niveau | — | qualité production 2560×1440 @ 60 FPS. Équivalent RTM : identique à ci-dessus |
| `-qk` | niveau | — | 4K 3840×2160 @ 60 FPS. Équivalent RTM : identique à ci-dessus |
| `-r, --resolution W,H` | `W,H` | depuis `manim.cfg` | résolution personnalisée (`W;H`, `W,H`, `W-H` fonctionnent tous). Équivalent RTM : `MLWindow(w, h)`, uniquement 1920×1080 |
| `--fps, --frame_rate F` | `float` | `60` | fréquence d'images personnalisée. Équivalent RTM : `fast_record_scene(fps=...)`, uniquement 60 |
| `--format [png\|gif\|mp4\|webm\|mov]` | enum | `mp4` | format de sortie (`png` = images uniquement). RTM : mp4 uniquement ; pour des images image par image, utilisez `segment=(...)` |
| `-o, --output_file name` | `str` | nommé automatiquement | spécifie le nom du fichier de sortie. Équivalent RTM : `out_path="my_video.mp4"` |
| `--media_dir path` | chemin | `./media` | répertoire racine de tous les produits comme la vidéo/LaTeX. Équivalent RTM : `out_path` donne directement le chemin du fichier |
| `-s, --save_last_frame` | drapeau | off | rend et enregistre uniquement la dernière image en PNG (pas de vidéo). Équivalent RTM : `segment=(n, n+1)` exporte en BMP |
| `-n, --from_animation_number start[;end]` | `int` | `0` | commence le rendu à partir du `start`-ième `play` ; les séparateurs `;` `,` `-` fonctionnent tous (dans le shell, `;` doit être protégé par des guillemets, écrivez `3;7` ou `3-7`). RTM : commentez / supprimez vous-même le `win.play(...)` précédent |
| `-a, --write_all` | drapeau | off | rend toutes les scènes du script. RTM : appelez-les une par une vous-même dans le script |
| `--save_sections` | drapeau | off | enregistre chaque section comme une vidéo séparée via `next_section`. RTM : découpez en plusieurs scènes et enregistrez-les séparément |
| `--renderer [cairo\|opengl]` | enum | `cairo` | choisit le moteur de rendu. RTM : son propre moteur de rendu Vulkan, aucun choix |
| `--disable_caching` | drapeau | off | désactive le cache partiel. RTM : il n'y a pas de cache du tout au départ |
| `--flush_cache` | drapeau | off | supprime tous les films partiels mis en cache. RTM : identique à ci-dessus |
| `--seed N` | `int` | non défini | graine aléatoire. Équivalent RTM : le paramètre du constructeur `Scene` `random_seed=...` |
| `-t, --transparent` | drapeau | off | fond transparent (sortie `.mov`/`.webm`). RTM : la sortie est toujours opaque |
| `-g, --save_pngs` | drapeau | off | enregistre des PNG image par image (**déprécié**, utilisez `--format png`). RTM : `segment=(...)` exporte en BMP |
| `-i, --save_as_gif` | drapeau | off | enregistre un GIF (**déprécié**, utilisez `--format gif`). RTM : pas de sortie GIF |
| `--dry_run` | drapeau | off | exécute le pipeline sans écrire de fichiers ni ouvrir de fenêtre. Équivalent RTM : `count_only=True` (compte uniquement les images) |

### Drapeaux globaux / de sortie / d'ergonomie et sous-commandes (RTM n'a pas de CLI)

| Paramètre | Type | Défaut | Description |
| --- | --- | --- | --- |
| `-c, --config_file path` | chemin | none | spécifie un fichier de configuration (**remarque** : il n'y a pas de drapeau `-c` pour la couleur de fond). RTM : ne lit pas les fichiers de configuration |
| `-v, --verbosity` | enum | `INFO` | niveau de journalisation `DEBUG/INFO/WARNING/ERROR/CRITICAL`. Équivalent RTM : `verbose=...` |
| `--progress_bar` | enum | `display` | barre de progression `display` / `leave` (conservée après le rendu) / `none` (ne pas afficher). RTM : n'affiche qu'une seule ligne, `[FastRecord] Saved: ...` |
| `-p, --preview` | drapeau | off | ouvre avec un lecteur après le rendu (OpenGL est une fenêtre d'aperçu en direct). Équivalent RTM : `hidden=False` ou `record_scene` |
| `-f, --show_in_file_browser` | drapeau | off | affiche le fichier de sortie dans le gestionnaire de fichiers |
| `--custom_folders` | drapeau | off | utilise la structure de répertoires de la section `[custom_folders]` du fichier de configuration |
| `--log_dir path` | chemin | — | répertoire des journaux. RTM : n'écrit pas de fichiers journaux |
| `--log_to_file` | drapeau | off | écrit les journaux dans un fichier. RTM : identique à ci-dessus |
| `--tex_template path` | chemin | modèle par défaut | modèle LaTeX personnalisé. Le point d'entrée côté RTM est `config.tex_template` / `config.tex_template_file` (**prend réellement effet**, mesuré le 2026-10-17, voir [03-Chemins-et-fenêtres](03-Chemins-et-fenêtres.md)), sauf qu'il n'y a pas de drapeau en ligne de commande |
| `--notify_outdated_version / --silent` | drapeau | on | s'il faut notifier une nouvelle version |
| `--no_latex_cleanup` | drapeau | off | conserve les fichiers intermédiaires LaTeX. RTM ne supprime pas `media/Tex` pendant l'enregistrement ; utilisez `clear_tex_cache()` pour le vider |
| `--enable_gui` | drapeau | off | panneau GUI OpenGL |
| `--gui_location x,y` | `x,y` | `0,0` | position du panneau GUI |
| `--fullscreen` | drapeau | off | fenêtre en plein écran |
| `--force_window` | drapeau | off | force l'ouverture d'une fenêtre. Équivalent RTM : `hidden=False` |
| `--enable_wireframe` | drapeau | off | débogage fil de fer OpenGL |
| `--jupyter` | drapeau | off | pour le magic Jupyter (ne rend pas immédiatement) |
| `--preview_command command` | `str` | none | commande d'aperçu personnalisée |

Autres sous-commandes (toutes non prises en charge) : **`manim cfg`** gère `manim.cfg` (`write`/`show`/`export -d directory`) ; **`manim init`** échafaude un projet (`project`/`scene`) ; **`manim plugins -l`** liste les plugins ; **`manim checkhealth`** vérifie la santé de l'installation.

> Remarque : dans RTM, ce tableau n'est pas « rempli mais inopérant » — au contraire, **ces points d'entrée n'existent tout simplement pas** — la commande `manim` **n'est disponible que dans un environnement où ManimCE est installé séparément** (RTM lui-même ne la fournit pas : `real_time_manim/manim/` a `cli/` et `__main__.py` supprimés, et `pyproject.toml` n'a pas non plus de script console).
>
> Si seul RTM est installé, vous ne pouvez pas produire la commande `manim` ; après avoir installé ManimCE séparément, elle fonctionnera quand même, sauf que ce qui est rendu est l'image CE. Pour rendre avec RTM, écrivez un script Python qui appelle `fast_record_scene` / `record_scene`. Pour une comparaison visuelle des deux côtés, voir `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/README.md`.

### Commande manim <-> appel RTM

Les deux exemples ci-dessous illustrent les correspondances les plus fréquentes. Les lignes de commande sont copiables-collables :

```bash
# ManimCE : rendu en ligne de commande
manim -qh -o my_video --fps 60 scene.py Hello
```

```python
# RTM : appel de fonction (même effet)
from real_time_manim.record import fast_record_scene
fast_record_scene(Hello, out_path="my_video.mp4", fps=60)
```

#### Exemple : niveaux de qualité `-q`

Cinq niveaux et le niveau fixe de RTM côte à côte à l'écran : ManimCE peut choisir de 854×480@15 jusqu'à 4K@60, tandis que RTM n'a que l'unique niveau 1920×1080@60.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class QualityTiersDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # crée une fenêtre RTM
        win.scene = self   # lie la fenêtre manim nommée "self" à la fenêtre RTM nommée "win"
        rows = VGroup(
            Text("-ql    854x480 @ 15", font_size=32, color=GREY_B),
            Text("-qm    1280x720 @ 30", font_size=32, color=GREY_B),
            Text("-qh    1920x1080 @ 60", font_size=32, color=YELLOW),
            Text("-qp    2560x1440 @ 60", font_size=32, color=GREY_B),
            Text("-qk    3840x2160 @ 60", font_size=32, color=GREY_B),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)   # dispose les cinq niveaux de qualité de haut en bas
        note = Text("RTM: no tiers - size and fps are explicit", font_size=34,
                    color=ORANGE).to_edge(DOWN, buff=0.7)   # RTM n'a que ce seul niveau
        self.add(rows)   # place les cinq niveaux de qualité dans la scène
        win.play(FadeIn(rows, shift=UP * 0.2), run_time=0.8)   # fait apparaître les cinq niveaux de qualité en fondu
        win.play(Write(note), run_time=0.7)   # écrit le niveau fixe de RTM
        win.play(Wait(0.5))   # attend 0,5 s
        win.close()   # ferme la fenêtre RTM
```

Ce que fait ce code : il dispose les cinq niveaux de qualité `-ql` à `-qk` (résolution @ fréquence d'images) en colonne et les fait apparaître en fondu à l'écran, `-qh` étant surligné en jaune — c'est le niveau de sortie fixe de RTM ; enfin, il écrit "RTM = 1920x1080 @ 60 only" en bas de l'image.

Une seule chose suffit à retenir de cette vidéo : **RTM n'a pas de niveaux** ; quelle que soit la taille/fréquence d'images que vous passez, elle est corrigée de force en 1080p60 (pour des images réelles de l'avertissement forcé, voir l'exemple `MLWindow` dans [05-Options-d-enregistrement-et-de-fenêtre-de-RTM](05-Options-d-enregistrement-et-de-fenêtre-de-RTM.md)).

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-quality_tiers.mp4" controls width="560"></video>

> Remarque : les niveaux `-q` et `--fps` n'ont aucun point d'entrée dans RTM ; les valeurs que vous mettez dans `MLWindow(w, h)` ou `fast_record_scene(fps=...)` ne servent qu'à « déclencher une ligne d'avertissement forcé ». Si vous voulez un aperçu basse résolution qui rend plus vite, votre seule option est de réduire l'échelle avec ffmpeg après le rendu.

#### Exemple : ligne de commande <-> appel RTM

Une commande ManimCE et son appel équivalent RTM côte à côte, en haut et en bas : le clip produit est le même, seul le point d'entrée diffère — l'un est la ligne de commande, l'autre une fonction.

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CliEquivDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # crée une fenêtre RTM
        win.scene = self   # lie la fenêtre manim nommée "self" à la fenêtre RTM nommée "win"
        cli = Text("manim -qh -o my_video --fps 60 scene.py Hello",
                   font_size=30, color=ORANGE).shift(UP * 1.2)   # la ligne de commande ManimCE
        same = Text("same output", font_size=26, color=GREY_B)   # la note entre les deux lignes
        call = Text("fast_record_scene(Hello, out_path='my_video.mp4', fps=60)",
                    font_size=30, color=GREEN).shift(DOWN * 1.2)   # l'appel de fonction RTM
        self.add(cli, same, call)   # place les trois lignes de texte dans la scène
        win.play(FadeIn(cli, shift=UP * 0.2), run_time=0.6)   # d'abord la ligne de commande
        win.play(FadeIn(same), run_time=0.4)   # puis la note au milieu
        win.play(FadeIn(call, shift=DOWN * 0.2), run_time=0.6)   # enfin l'appel RTM
        win.play(Wait(0.5))   # attend 0,5 s
        win.close()   # ferme la fenêtre RTM
```

Ce que fait ce code : trois lignes de texte apparaissent en fondu l'une après l'autre — en haut la commande complète de ManimCE `manim -qh -o my_video --fps 60 scene.py Hello`, la ligne du milieu "same output" indique que les deux produisent le même clip, et en bas l'appel équivalent RTM `fast_record_scene(Hello, out_path='my_video.mp4', fps=60)`.

Moyen mnémotechnique : `-o name` sur la ligne de commande correspond à `out_path`, `--fps` correspond à `fps`, et les arguments positionnels nom-de-fichier/nom-de-scène correspondent au premier argument de la fonction.

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-cli_equiv.mp4" controls width="560"></video>

> Remarque : le deuxième argument de `fast_record_scene` est directement un **chemin de fichier** (avec `.mp4`), et non le "nom sans extension" de la ligne de commande ; l'argument de scène peut être une classe, une instance ou un callable sans argument (voir l'exemple `scene` dans [05-Options-d-enregistrement-et-de-fenêtre-de-RTM](05-Options-d-enregistrement-et-de-fenêtre-de-RTM.md)).

**En résumé** : les drapeaux de ligne de commande de ManimCE n'existent pas du tout dans RTM ; la qualité est fixée à 1080p60, la sortie est donnée par les deux arguments `out_path`/`fps`, et pour voir l'effet, utilisez `hidden=False` ou `record_scene`.

Si vous voulez vraiment exécuter la ligne de commande de ManimCE (par exemple, juste pour obtenir un brouillon basse résolution), installez d'abord ManimCE séparément (`pip install "real-time-manim[test]"` ou `pip install manim`) ; ensuite la commande `manim` fonctionne normalement — sauf que ce n'est pas l'image de RTM.

Les deux exemples sont identiques pixel pour pixel entre les deux moteurs (120 images / 2,00 s, 126 images / 2,10 s).

---

Voir aussi : [01-Qualité-et-sortie](01-Qualité-et-sortie.md) | [03-Chemins-et-fenêtres](03-Chemins-et-fenêtres.md) | [05-Options-d-enregistrement-et-de-fenêtre-de-RTM](05-Options-d-enregistrement-et-de-fenêtre-de-RTM.md)