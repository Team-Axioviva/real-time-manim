> [English](10-LLMs-Txt-Strategy) · [简体中文](ZH-10-LLMs-Txt-Strategy) · [繁體中文](TW-10-LLMs-Txt-Strategy) · [日本語](JA-10-LLMs-Txt-Strategy) · [한국어](KO-10-LLMs-Txt-Strategy) · [हिन्दी](HI-10-LLMs-Txt-Strategy) · [Español](ES-10-LLMs-Txt-Strategy) · [Português](PT-10-LLMs-Txt-Strategy) · **Français** · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

> Cette page décrit une version antérieure de `llms.txt` (37–48 lignes). Il en compte désormais 66, avec `llms-full.txt` et `python -m real_time_manim` ; la version anglaise [English](10-LLMs-Txt-Strategy) et l'arbre source font foi.

# 10 La stratégie llms.txt

`llms.txt` fait 37 lignes et 3 Ko. Le test auquel il se frotte est simple : **un agent qui ne lit que ce fichier doit déjà écrire un code différent de celui qui n'a rien lu.** Cette page le démonte ligne à ligne, pour voir exactement quelle expérience il transmet.

## Le résumé, clause par clause

Le blockquote est une phrase avec six faits dedans. Chaque clause est là parce qu'un agent s'est trompé sans elle.

| Clause de `llms.txt` | Ce que l'agent fait en la lisant | Ce qu'elle évite |
| --- | --- | --- |
| "drives ManimCE's own Mobject/Animation model" | réutilise formes, animations et couleurs ManimCE au lieu de chercher des équivalents propres à RTM | inventer une API, ou croire que RTM est un fork avec son vocabulaire |
| "live 1920x1080@60 window" | cesse de demander résolution ou cadence | écrire `MLWindow(960, 540)` et se prendre `[rtm] forcing 1920x1080` |
| "1.9–2.8x faster MP4 recording" | traite l'enregistrement comme voie normale, et cite une plage plutôt qu'une promesse | clamer « 10× plus vite », ou éviter l'enregistreur parce que ça sonne cher |
| "O(1) frame seeking" | attrape `FrameServer` quand il lui faut une image, au lieu de rendre le film | rendre 300 images pour regarder la 240e |
| "MathTex via an in-process Typst backend" | écrit `MathTex` sans installer LaTeX, et sait que `Tex` est celui qui le réclame encore | refuser toute formule sur une machine sans TeX Live |
| "A Python library (no manim CLI); import `real_time_manim`, never `import manim` first" | appelle `fast_record_scene(...)` depuis un script ; importe RTM d'abord | invoquer `manim` en shell, ou scinder l'identité des classes en important `manim` avant |

Les deux phrases qui suivent sont du routage, pas des faits : lequel des trois documents ouvrir ensuite, la règle de précédent (arbre source > `RTM-Wiki/zh_CN/` > traductions), et où va un bug (un issue avec un `Scene` minimal exécutable ; une erreur du wiki se corrige par PR, pas par issue).

## Ce que l'agent retient

Après une lecture, sans avoir ouvert la moindre page du manuel, il se comporte déjà ainsi :

1. **Ordre d'import** — `import real_time_manim` en premier ; `import manim` avant remplace en silence la copie embarquée.
2. **Pas de CLI** — les entrées sont des fonctions : `fast_record_scene`, `record_scene`, `FrameServer`, `FramePreview`, `MLWindow`, `Timeline`.
3. **La forme de la scène** — `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()` ; les deux derniers sont obligatoires, `atexit` n'est qu'un filet.
4. **Sortie fixée** à 1920×1080 @ 60 fps ; toute autre demande est corrigée avec un avis imprimé.
5. **Deux enregistreurs, deux contrats** — `fast_record_scene` est cachée et exacte à l'image ; `record_scene` montre une fenêtre et échantillonne l'horloge réelle.
6. **Les photos coûtent peu** — `FrameServer.save_frame(t, path)` rend un instant en ~10 ms ; `FramePreview` sert au scrubbing, pas à l'export.
7. **Du math sans LaTeX** — `MathTex` passe par la voie Typst embarquée ; `Tex` réclame encore une installation TeX.
8. **ffmpeg obligatoire** pour la vidéo, et non embarqué.
9. **Une fenêtre par processus** — le parallélisme est `jobs=N` (processus), pas des fils.
10. **Où regarder ensuite** — `RTM-Wiki/agent/README.md` pour les contraintes et le plan de fichiers, puis un fichier de domaine, puis le code.

Les points 1–9 sont les pièges qu'autrement on apprend en lisant un traceback de 200 lignes ; le point 10 explique pourquoi ce fichier est un index et non un manuel.

## Les vingt lignes

Chaque ligne est `- [Titre](chemin : groupe nominal)`. Le groupe nominal est un **menu de ce qu'il y a dedans**, pas une phrase — de quoi décider si un fetch vaut le coup.

| # | Section | Entrée | Destination | Ce que l'agent y gagne |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | Wiki agent (commencer ici) | `RTM-Wiki/agent/README.md` | faits, contraintes dures, entrées, plan de fichiers, ordre de lecture |
| 2 | Documentation | Runtime | `RTM-Wiki/agent/runtime.md` | installation, `MLWindow`, enregistreurs, `Timeline` |
| 3 | Documentation | Scènes et caméras | `RTM-Wiki/agent/scene-camera.md` | cycle de vie, `play`/`wait`, caméras, config |
| 4 | Documentation | Recettes et motifs | `RTM-Wiki/agent/patterns.md` | squelettes `construct()` exécutables |
| 5 | Documentation | Spécification de style | `RTM-Wiki/agent/style.md` | valeurs 3b1b mesurées et la table éditable derrière |
| 6 | Documentation | Pièges et catalogue d'erreurs | `RTM-Wiki/agent/gotchas.md` | erreur → cause → correctif |
| 7 | Documentation | Manuel humain (zh_CN) | `RTM-Wiki/zh_CN/README.md` | 144 pages ; la source de vérité |
| 8 | Documentation | Manuel humain (en_US) | `RTM-Wiki/en_US/README.md` | le même manuel en anglais |
| 9 | Documentation | Parcours niveau code | ce GitHub wiki | la visite des tripes en 10 chapitres |
| 10 | Getting Started | Installation | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip, MoltenVK, ffmpeg, l'extra Typst |
| 11 | Getting Started | Démarrage rapide | `…/02-Quickstart.md` | première scène, fenêtre directe, premier MP4 |
| 12 | Getting Started | Méthodes d'enregistrement | `…/03-Recording-Methods.md` | fast contre live, `FrameServer`, `FramePreview` |
| 13 | Getting Started | Guide utilisateur ManimCE | `…/04-ManimCE-Users-Guide.md` | porter du code manim existant |
| 14 | Getting Started | Guide utilisateur ManimGL | `…/05-ManimGL-Users-Guide.md` | migrer depuis ManimGL |
| 15 | Building Videos | Démarrage rapide | `…/02-Quickstart.md` | la forme canonique, encore |
| 16 | Building Videos | Recettes et motifs | `RTM-Wiki/agent/patterns.md` | les squelettes, encore |
| 17 | Building Videos | Scènes et caméras | `RTM-Wiki/agent/scene-camera.md` | grammaire de play, sections, sous-titres |
| 18 | Building Videos | Enregistrer en MP4 | `RTM-Wiki/agent/runtime.md` | modes d'exécution et APIs d'enregistrement |
| 19 | Reporting Issues | Modèles d'issue | `.github/ISSUE_TEMPLATE/` | cinq modèles ; choisir le bon et le remplir |
| 20 | Reporting Issues | Consignes issue pour agents | `AGENTS.md` | reproduction minimale, environnement, commande `gh` |

Deux répétitions voulues : `Quickstart`, `patterns` et `scene-camera` apparaissent sous « Getting Started »/« Documentation » et sous « Building Videos ». Le fichier se lit en appariant la tâche, pas de haut en bas, donc une même destination peut figurer sous chaque tâche qu'elle sert.

## Le style d'écriture

- **Le piège d'abord, la fonction ensuite.** La seule clause écrite en interdiction est celle qui corrompt le comportement en silence : *"never `import manim` first"*.
- **Des nombres, pas d'adjectifs.** `1.9–2.8x`, `1920x1080@60`, `O(1)` — une plage, pas « ultra rapide ».
- **Groupe nominal après les deux-points.** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` est un menu ; les phrases vivent dans le manuel.
- **Impératif pour les actions.** "Start with the agent-facing condensed reference", "pick the right one and fill it fully".
- **Chaque ligne finit sur une destination.** Aucune entrée ne décrit quelque chose que le lecteur ne peut pas ouvrir en un fetch.
- **Un seul énoncé.** La documentation agent est en anglais seulement, il n'y a donc qu'une phrase à garder vraie.

## Ce qui n'y est pas, volontairement

- **Signatures d'API et tables de paramètres** — elles vivent dans `RTM-Wiki/agent/*.md` ; les dupliquer ici créerait une seconde source de vérité qui dérive.
- **Résumés page à page du manuel de 144** — c'est la table des matières du manuel lui-même.
- **Changelog, benchmarks, marketing** — rien qui change le code qu'un agent écrit.
- **Traductions** — un seul énoncé à maintenir.

## Garder le résumé synchronisé avec le code

Il n'y a ni générateur ni contrôle CI. Chaque chemin du fichier se résout (un lien mort est pire que pas d'index, car l'agent retombe sur de la supposition), mais une **phrase** peut périmer : quand le backend Linux est arrivé, le résumé disait encore "Windows 10+/macOS", jusqu'à ce qu quelqu'un le lise et corrige. La seule règle de maintien qui compte : **si la matrice de plateformes, les entrées ou les contraintes dures bougent, le résumé bouge dans le même commit.**

Ajouter une page est une ligne de plus ; renommer une page est éditer cette ligne dans le même commit. Rien d'autre dans le fichier ne bouge.

## Limites

- C'est un index, pas une spécification : si `llms.txt` et `real_time_manim/` divergent, le code a raison.
- Il suppose que le modèle suit les liens ; un modèle qui ne peut rien aller chercher ne reçoit que le résumé — d'où les six faits qui sautent en premier, placés dedans.
- Les noms de sections collent à la forme de ce dépôt (un paquet, un manuel, une référence condensée) ; un autre projet devrait copier l'idée, pas les titres.

> La référence condensée vers laquelle mène ce routage se détaille dans [02 Modèle d'exécution](FR-02-Runtime-Model) ; les contrats d'enregistrement qu'il nomme sont dans [06 Enregistrement et parallélisme](FR-06-Recording).
