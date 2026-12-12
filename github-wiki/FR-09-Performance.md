> [English](09-Performance) · [简体中文](ZH-09-Performance) · [繁體中文](TW-09-Performance) · [日本語](JA-09-Performance) · [한국어](KO-09-Performance) · [हिन्दी](HI-09-Performance) · [Español](ES-09-Performance) · [Português](PT-09-Performance) · **Français** · [Deutsch](DE-09-Performance) · [Русский](RU-09-Performance)

> Le tableau de performances de cette page est l'ancienne version à 2 colonnes. Le tableau principal actuel en a 4 (RTM par défaut / CE par défaut / RTM optimal / CE optimal) ; la version anglaise [English](09-Performance) et l'arbre source font foi.

# 09 Performance par type de scène

RTM n'est pas N× plus rapide de façon uniforme. Une scène de 9 800 faces de surface et une scène de 10 étiquettes n'écrasent pas les mêmes parties du stack, et l'écart face à ManimCE dépend de la partie qui domine. Cette page mesure une charge représentative par type de scène, sur la même machine.

## RTM vs. ManimCE

| Type de scène | Charge (4 s @ 1080p60) | ManimCE 0.21 | RTM 2.0.12 | Accélération |
| --- | --- | ---: | ---: | ---: |
| Primitives vectorielles | 120 carrés en rotation + 2 étiquettes | 10.1 s · 42 ms/img | 6.6 s · 27 ms/img | **1.5×** |
| Vectoriel dense | 800 cercles en rotation | 44.3 s · 184 ms/img | 32.7 s · 136 ms/img | **1.4×** |
| Texte | 10 étiquettes avec updaters | 6.9 s · 29 ms/img | 5.6 s · 23 ms/img | **1.2×** |
| Fond statique | 1 200 carrés + 8 étiquettes, un rotor | 4.8 s · 20 ms/img | 3.4 s · 14 ms/img | **1.4×** |
| Image | fixe 1600×900, croissance lente | 44.9 s · 187 ms/img | 3.3 s · 14 ms/img | **14×** |
| Image + scrim | image + scrim alpha 480×270 | 83.4 s · 347 ms/img | 2.6 s · 11 ms/img | **32×** |
| Surface dense — painter | 9 800 faces, 60 images | 4.5 s/image | 3.2 s/image | **1.4×** |
| Surface dense — mesh | mêmes faces via `MeshBatch` | 4.5 s/image | 2.5 ms/image | **~1 800×** |

Les six premières lignes sont des enregistrements complets de 240 images (médiane de 3 passes). Les deux dernières sont le coût par image sur un clip de 60 : CE en 1080p60 complet, RTM via `FrameServer`.

## Lire le tableau

- **Les images sont la plus grosse gagne 2D.** Une texture monte une fois et le GPU la met à l'échelle ; le chemin Cairo de ManimCE redessine et re-échelle l'image sur le CPU à chaque image de sa croissance. Le scrim alpha devient gratuit après sa première montée, donc ajouter une pleine couche d'écran ne coûte presque rien.
- **Le 3D dense dépend du chemin, pas du moteur.** À 9 800 faces, le chemin painter de RTM ne gagne que ~1,4× sur CE, parce que les deux remplissent des polygones sur le CPU. Le vrai saut vient de `MeshBatch` / `MeshMobject`, qui remet la même géométrie au tampon de profondeur GPU — c'est la ligne à ~1 800×. Pour des milliers de faces, prenez le chemin maillage.
- **Vectoriel, statique et texte sont limités CPU des deux côtés**, d'où 1,2–1,5× d'écart. La couche statique rend le redessin de RTM quasi gratuit, mais cairo est déjà rapide quand rien ne bouge ; les images texte sont dominées par la rastérisation sur les deux moteurs, et le cache texte aide la construction, pas la rastérisation par image.
- **Un chiffre unique pour « RTM est plus rapide » égare.** Le 1.9–2.8× du README est une plage pour scènes mixtes de 15 s ; ici les charges sont uniformes, donc les lignes 2D simples tombent à 1,2–1,5× tandis que les lignes image et maillage sont bien au-dessus.

## Avant / après les optimisations

Voici les gains internes qui ont produit les chiffres ci-dessus (issus des journaux d'optimisation ; pas tous re-mesurés aujourd'hui) :

| Optimisation | Charge | Avant | Après |
| --- | --- | ---: | ---: |
| cuisson de la couche statique | 1 200 formes fixes + un rotor | 160 ms/image de redessin | un quad par image |
| cache texture d'image | 8 images invisibles 1600×900 | 82 ms/image (67 ms d'image) | ~15 ms/image de base |
| reconstruction de `Text` | étiquette de 50 caractères, 2e construction | 36 ms | 18 ms |
| construction de batch indexé | 18 432 quads, vue inchangée | 13.4 ms | 0.04 ms (cache) |
| `MeshMobject` éclairé | tour de 9 800 faces en orbite | 3.4–4.2 s/image | 38–41 ms/image |
| cuisson de maillage | 9 800 faces | 0.50 s | 0.137 s |

Les deux premières lignes sont des coûts par image et grossissent avec la durée du clip. `Text` et le batch indexé sont des coûts de construction uniques ; la ligne `MeshMobject` éclairé est par image ; la cuisson du maillage n'arrive qu'une fois.

## Méthode

- **Machine** : Intel Core Ultra 7 356H (16C), GPU intégré Intel Arc, 31.4 Go RAM, Windows 11 26200, Python 3.12.4.
- **Versions** : `real-time-manim` 2.0.12, ManimCE 0.21.0 (Cairo), même arbre source.
- **Charges** : 1920×1080 @ 60 fps, 240 images (4,0 s), un processus ; cache ManimCE désactivé (`disable_caching`), RTM tourne avec ses caches normaux en processus. Les deux côtés utilisent mêmes formes, polices, couleurs et updaters ; seul le moteur diffère.
- **Enregistrement** : RTM avec `fast_record_scene` (fenêtre cachée, lecture par image → pipe ffmpeg) ; ManimCE avec `Scene.render` (Cairo → PyAV). Les deux encodent du H.264 à même résolution et cadence.
- **Passes** : trois par charge ; le tableau donne la médiane. Sur ce portable, les charges légères peuvent varier de 2–3× quand d'autres tâches tournent ; prenez une ligne comme indicative, pas comme exacte.
- **Surfaces** : les temps painter et `MeshBatch` de RTM viennent de `FrameServer.render_frame` (sans encodage, médiane de 3) ; les 4.5 s/image de CE sont un rendu unique complet de 60 images. Cela désavantage un peu RTM (son chiffre exclut l'encodage) et c'est le choix prudent.

## Réserves

- Les résultats dépendent de la charge. Densité géométrique, transparence ou volume de texte différents déplacent les chiffres le long des mêmes axes.
- Les deux moteurs ne produisent pas des images identiques au byte près (antialiasing, MSAA et rastérisation du texte diffèrent) ; ceci est donc une comparaison de débit, pas un pixel-diff.
- Les horloges du portable et la bande passante du GPU intégré varient avec la thermique ; remesurez sur la machine cible avant de citer un chiffre.
- `jobs=N` n'est pas dans ce tableau : il échange le lancement de processus et l'overhead d'encodage contre des images parallèles, et sert aux longues scènes, pas aux clips de 4 s.

> Les étages de cache derrière ces chiffres sont décrits dans [08 Caches, performance et limites](FR-08-Caching-and-Limits).
