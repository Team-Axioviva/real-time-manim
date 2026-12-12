# RTM-Wiki (manuel français)

> **Cette traduction a une révision de retard.** Pour ce qui est nouveau (le format de sortie : 1920×1080@60 par défaut, configurable jusqu'à 320–7680 px / 1–240 fps), la version anglaise [en_US](../en_US/README.md) et l'arbre source font foi.

Un instantané du manuel français pour Real-Time-Manim (RTM) : **123 pages**, 9 chapitres, **351** clips d’exemple.

Chaque API dispose de sa propre section, chacune avec une vidéo d’exemple ; les tableaux de paramètres précisent « ce que vous pouvez passer / ce que vous ne devez pas passer / pourquoi cela n’a aucun effet ».

## Disposition

```
RTM-Wiki/
└─ fr_FR/
   ├─ README.md          ← ce fichier (vue d’ensemble)
   ├─ 00-Premiers-pas/           6 pages   installation, démarrage rapide, méthodes d’enregistrement, guides utilisateur ManimCE/ManimGL, LLM et agents
   ├─ 01-Scènes-et-caméras/       17 pages   cycle de vie de la scène, play, scènes spéciales, caméras, config
   ├─ 02-Mobject/                 16 pages   construction et conteneurs, positionnement, mesure, transformations, style, copie, updaters
   ├─ 03-Animations/               32 pages   création/suppression, fondus, transformations, mise en valeur, croissance, mouvement/rotation, composition, texte et nombres
   ├─ 04-Formes-et-texte/          23 pages   géométrie, lignes et flèches, polygones, annotations, booléens, styles, Text/LaTeX/Typst/matrices/tableaux/images
   ├─ 05-Coordonnées-et-tracés/    14 pages   droite numérique, Axes, conversion, grilles, courbes, aires, polaire, BarChart, graduations
   ├─ 06-Espace-tridimensionnel/         5 pages   primitives 3D, surfaces, polyèdres, utilitaires
   ├─ 07-Graphiques-et-champs-de-vecteurs/  4 pages   Graph/DiGraph, champs de vecteurs, lignes de courant
   └─ 08-Utilitaires/                 6 pages   couleurs, rate functions, constantes de direction, utilitaires de vecteurs et de géométrie
```

À l’intérieur d’un chapitre :

```
<chapter>/README.md             l’index du chapitre (liste des pages + clip d’exemple et point d’entrée source de chaque page)
<chapter>/<page>.md             la page (titre + intro + une section par fonction : signature / tableau de paramètres / code d’exemple / vidéo / remarques)
../en_US/<chapter>/assets/RTM output    les clips d’exemple du chapitre (les mp4 intégrés dans les pages)
<chapter>/assets/RTM code/      les scripts de démonstration qui produisent ces clips (les blocs de code de la page leur correspondent mot pour mot)
```

## Comment lire

1. Commencez par le `README.md` du chapitre, puis ouvrez les pages dont vous avez besoin ;
2. Chaque page a une structure fixe : **une section par fonction (ou groupe de paramètres)**, contenant une signature, un tableau de paramètres, un code d’exemple complet, une vidéo d’exemple et des remarques facultatives ;
3. Dans les tableaux de paramètres : **vous pouvez renseigner** = valeurs utilisables ; **ne pas renseigner** = la clé agit vraiment, ne pas y toucher ; **non câblé** = RTM ne lit pas cette clé (la description donne l'alternative) ;
4. La vidéo démontre seulement l’effet du paramètre — le tableau de paramètres et le texte « Ce que fait ce code » font autorité.

## Comment produire les exemples

Les scripts d’exemple dépendent uniquement de RTM lui-même (`fast_record_scene` rend hors ligne, sans fenêtre nécessaire) :

```powershell
# une page : rendre chaque exemple de la page et les concaténer dans la vidéo de la page (écrite dans ../en_US/<chapter>/assets/RTM output)
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py"

# rendre un seul exemple
python "...\RTM-Wiki\en_US\04-Shapes-and-Text\assets\RTM code\12-Numbers-and-Variables.py" decimal
```

- La sortie est fixée à **1920×1080@60** (un script qui écrit `MLWindow(960, 540)` est corrigé et affiche un avertissement ; c’est attendu) ;
- L’exécution d’un script nécessite que `PYTHONPATH` pointe vers la racine du dépôt real-time-manim (ou s’exécute depuis l’intérieur de ce dépôt) ;
- Le `<video>` de chaque page se trouve sous `../en_US/<chapter>/assets/RTM output`, nommé `<page>-<sample>.mp4`.

## Caches (trois couches, vidés différemment)

| cache | où | ce qu’il enregistre | comment le vider |
| --- | --- | --- | --- |
| Formules LaTeX / Typst | `media/Tex` (+ `tex_cache/`) | recompilation des mathématiques | `clear_tex_cache()` (`dry_run=True` pour prévisualiser) |
| texte → SVG (Pango) | `media/texts/<hash>.svg` | réexécution de la mise en page Pango, ~2 ms par chaîne | `clear_media()` |
| SVG analysé → mobjects | mémoire du processus (`SVG_HASH_TO_MOB_MAP`) | analyse de `svgelements` + un VMobject par glyphe, 4–20 ms par chaîne | sortie du processus ; `Text(use_svg_cache=False)` permet de désactiver par objet |

```python
from real_time_manim import (
    restore_tex_cache, save_tex_cache, clear_tex_cache, clear_media,
)

restore_tex_cache("tex_cache")   # avant : remettre les SVG de formules enregistrés dans media/Tex
save_tex_cache("tex_cache")      # après : conserver les formules nouvellement compilées
clear_tex_cache()                # effacer media/Tex et tex_cache/ (dry_run=True pour prévisualiser)
clear_media()                    # effacer toute l’arborescence media/, y compris media/texts
```

- **`clear_tex_cache()` ne touche pas `media/texts`** — les SVG de texte nécessitent `clear_media()`.
- `fast_record_scene(..., cleanup=True)` est la valeur par défaut et supprime uniquement la sortie transitoire de cette exécution
  (vidéos, images, films partiels, sections, journaux) ; les caches partagés `media/Tex` et `media/texts`
  survivent et sont réutilisés au rendu suivant. Passez `cleanup=False` pour conserver aussi la sortie transitoire de cette exécution.
- Le hachage de texte couvre le contenu **et** le style (police, taille, couleur, `t2c`, interligne, ligatures), donc une copie rouge et une copie bleue sont des fichiers différents.
- La couche en mémoire est plafonnée en FIFO à 256 entrées et ne stocke qu’à partir de la **deuxième** construction d’une chaîne ; les libellés répétés se construisent ~2,5× plus vite, tandis que chaque nouvelle valeur `DecimalNumber` n’est pas affectée.