> [English](Home) · [简体中文](ZH-Home) · [繁體中文](TW-Home) · [日本語](JA-Home) · [한국어](KO-Home) · [हिन्दी](HI-Home) · [Español](ES-Home) · [Português](PT-Home) · **Français** · [Deutsch](DE-Home) · [Русский](RU-Home)

> Cette page est une traduction ; la version anglaise [English](Home) et l'arbre source font foi.

# Comment fonctionne RTM

RTM (`real-time-manim`) est un **backend de rendu temps réel accéléré par Vulkan pour ManimCE**, et non un fork de Manim. Il conserve le modèle de données `Mobject` / `Animation` de ManimCE et ne remplace que la couche qui pose la scène à l'écran.

Le chemin principal :

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline (global, adressable)
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  caméra / fond / ordre de rendu / maillage
   ▼
liste de commandes natives (AddRect / AddPolygon / AddImageQuad / AddMesh...)
   │  Render_DrawScene → tampons de sommets
   ▼
render pass Vulkan
   │  maillages → painter → images → post
   ▼
swapchain → present / lecture retour → ffmpeg / PNG
```

## Chapitres

| Chapitre | Sujet |
| --- | --- |
| [01 Vue d'ensemble et architecture](FR-01-Overview) | RTM face à ManimCE, composants, modes d'exécution, plan du code |
| [02 Modèle d'exécution](FR-02-Runtime-Model) | cycle de vie de `Scene`, `MLWindow`, `play()`, mode ordonnancement |
| [03 Timeline et adressage d'images](FR-03-Timeline) | `Timeline`, `begin/evaluate/finalize`, accès O(1) à n'importe quelle image |
| [04 File de rendu et ordonnancement](FR-04-Paint-Pipeline) | ordre de rendu CE, `z_index`, profondeur 3D, couche statique, liste de commandes |
| [05 La couche Vulkan native](FR-05-Native-Layer) | swapchain, MSAA, pipelines natifs, profondeur, post, lecture retour |
| [06 Enregistrement et parallélisme](FR-06-Recording) | fast record, `FrameServer`, pipe ffmpeg, `jobs=N`, `prepare()` |
| [07 Maillages et 3D](FR-07-Mesh-And-3D) | `MeshBatch`, `MeshMobject`, maillages indexés, éclairage, profondeur du painter |
| [08 Caches, performance et limites](FR-08-Caching-and-Limits) | niveaux de cache, modèle de performance, contraintes dures, diagnostic |
| [09 Performance par type de scène](FR-09-Performance) | accélérations mesurées par charge, avant/après optimisations, méthode |
| [10 La stratégie llms.txt](FR-10-LLMs-Txt-Strategy) | le seul fichier écrit pour un modèle : structure, règles, entretien, et pourquoi ce n'est pas un second manuel |

## Faits clés

- **Le modèle de données est ManimCE** : RTM appelle `setup()` / `construct()` / `tear_down()` et ne pilote jamais `Scene.render()`.
- **Sortie fixée à 1920×1080@60**, une `MLWindow` par processus.
- **Les scènes sont adressables** : `FrameServer` exécute `construct()` une fois, puis `render_frame(t)` est en O(1).
- **L'enregistrement partage le chemin de rendu** : `fast_record_scene` ne fait que verser les pixels lus à ffmpeg.
- **Le code est la documentation** : chaque chapitre se termine sur les fichiers qui comptent ; dans le doute, lisez le code.

> Installation : `pip install -U real-time-manim`. Sous macOS aussi `brew install molten-vk` ; l'enregistrement exige `ffmpeg`.
