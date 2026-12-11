# RTM style parameters (current values)

> Purpose: check row by row while designing a style. The left column is the parameter; the right
> column is **the value actually in use right now**. Parentheses give the code location, so a row
> can be applied without hunting for it.
> Sources: `examples/four_d_mandelbrot.py` (the reference film's real values),
> `RTM-Wiki/agent/runbook.md` (the 12 s template timeline), `filmcraft.md` (the rules), and
> measurements from ten 3b1b films (2026-11-26; data report `~/Desktop/rtm_3b1b_style/3b1b_测量报告.md`).
> How to edit: write the new value in the right column; formatting does not matter.

---

## Output format

Every **px value in this file** (title 72, body 36-48, minimum 24, stroke 2) is
calibrated at **1080p** (1920x1080, frame height 1080 px). When a scene renders
at another resolution these values scale with the frame height, `px * h / 1080`.
The code already does this: `StrokeMixin._stroke_width` multiplies by
`h / unit_frame_height`.

So the "minimum 24 px" legibility floor is really **2.2 % of the frame height**:
48 px at 4K (2160 px tall) and 16 px at 720p (720 px tall).

Frame rate does not affect sizes, only the time grid and the bitrate. At the same
CRF a 30 fps file is about 60-70 % of the 60 fps file, with slightly higher
subjective quality.

---

## 1. Canvas

| Parameter | Current value |
| --- | --- |
| Resolution / frame rate | 1920×1080 @ 60 fps (RTM hard limit) |
| Background | `#000000` pure black (`BG`; measured in 7/10 films) |
| Background RGB (for grid fade) | `(0.0, 0.0, 0.0)` (`BG_RGB`) |
| Safe margin | 0.4 world units = 40 px (`MARGIN`; 3b1b text measured ≥ 0.4 from the edge) |
| Aspect | 16:9, no letterbox, no frame border, no vignette |
| Subject max width | 8.00 world units (reference-film image width; 3b1b subjects often take 0.8–1.0 of the frame width, full width allowed) |
| Grid / ground plane | None (if unavoidable: grey `#828481`, low opacity, thin lines) |

## 2. Colour

| Parameter | Current value |
| --- | --- |
| Primary text (ink) | `#FFFAFB` (`INK`, measured) |
| Secondary text / captions | `#828481` (`DIM`, measured) |
| Faintest elements (slider track) | `#414240` (`FAINT`) |
| Accent 1 (subject / formulas) | `#17B6CF` cyan-blue (`BLUE1`, measured) |
| Accent 2 (second structure) | `#FFF000` yellow (`YELLOW`, measured) |
| Highlight white (end card) | `#FFFFFF` (`WHITE`) |
| Accent count rule | ≤ 3 semantic colours per frame, everything else greyscale; full-film palette: cyan-blue `#17B6CF`, deep blue `#217AC8`, yellow `#FFF000`, green `#329F35`, orange `#C26D1C`, red `#EF532C`, magenta `#FF4CDB` (all measured) |
| Fill opacity | 0.4–0.9 (3b1b uses fairly opaque flat fills) |
| Gradient direction | Gradients are basically not used; intensity is expressed through opacity or glow |

**2D image palette (escape time, 6 stops)**: `#000000 → #123A52 → #17B6CF → #217AC8 → #EF532C → #FFF000`
(code: `PALETTE`, normalised `[.000,.000,.000] [.071,.227,.322] [.090,.714,.812] [.129,.478,.784] [.937,.325,.173] [1.000,.941,.000]`)

**3D surface palette (6 stops)**: black `(0.000,0.000,0.000)` → `(0.071,0.227,0.322)` → cyan-blue `(0.090,0.714,0.812)` → blue `(0.129,0.478,0.784)` → red `(0.937,0.325,0.173)` → yellow `(1.000,0.941,0.000)`
(code: `SURFACE_PALETTE`, sampled along the profile at `0.06 + 0.88·frac^0.95`)

## 3. Type and text

| Parameter | Current value |
| --- | --- |
| Body / title font | CMU Serif (serif; this machine falls back to Times New Roman when CMU is absent) |
| Math font | Typst (`MathTex`, no LaTeX needed; New Computer Modern Math ≈ 3b1b's Computer Modern) |
| Numbers / readouts (slider labels) | math font `w`, 30 px |
| Title size | 72 px (measured block height corresponds to 60–90) |
| Subtitle size | 40 px |
| Caption size | 36–48 px (explanatory text, centred; 3b1b has no corner captions) |
| Formula size | ≥ 48 px (follows the subject's scale) |
| End-card main line | 64–80 px (centred, symbolic `MathTex`) |
| End-card secondary line | 28 px, line spacing 0.85 |
| Caption length limit | ≤ 72 characters, at most 2 lines |
| Minimum text size | 24 px (below this it is unreadable after video compression) |
| Minimum stroke width | 2 px (lines / outlines) |
| Weight | default (no bold) |
| Letter spacing | default |

## 4. Layout (HUD zones)

| Parameter | Current value |
| --- | --- |
| Title position | horizontally centred, upper area (measured y centre 0.24–0.72 of frame height, mostly upper), 2–3 lines allowed, up to full width |
| Subtitle position | directly below the title, offset 0.12, centred |
| Caption position | no corner captions (3b1b measured); explanatory text sits next to the subject or in the lower-middle, centred |
| Caption alignment | centred (explanatory text) |
| Formula position | follows the subject, or centred |
| End-card position | centre of frame; secondary line 0.34 below it |
| Slider position | right side, `x=5.9`; bar 0.07×2.4 (3b1b has no HUD; kept for RTM when needed) |
| Slider indicator | 0.52×0.055, 0.10 to the left of the bar |
| Slider label | 0.18 above the bar |
| HUD anchoring | no corner HUD (3b1b measured: text is a scene element); the slider still uses `add_fixed_in_frame_mobjects` |
| HUD entrance | opacity fade only; no translation or slide-in |
| Title / subtitle persistent? | no (hold 3–5 s, then fade out and yield to the subject) |

## 5. Timeline: reference film (38.8 s)

| Event | Time (s) |
| --- | --- |
| Title + subtitle fade in | 0.0 → 0.8 (centred) |
| 2D hero image fades in | 0.8 → 2.0 |
| Formula fades in | 5.0 → 6.0 |
| Caption 1 fades in | 4.0 → 4.8 |
| Slow push-in (zoom 1.00 → 1.10) | 4.8 → 14.0 (ease-in-out) |
| Gold outline fades in | 8.0 → 9.2 |
| Caption 1 fades out | 8.1 → 8.7 |
| 2D image fades out | 9.0 → 9.9 |
| Camera tilt (phi 0° → 38°) | 14.0 → 19.0 |
| Camera azimuth (theta -90° → -74°) | 14.0 → 19.0 |
| Camera zoom (1.10 → 0.88 → 0.92) | 14.0 → 18.0 → 19.0 |
| Lathe sweep reveal 0 → 1 | 14.6 → 19.6 |
| Quaternion caption fade in / out | 15.0→16.0 / 17.0→18.0 |
| "Rotation" caption fade in / out | 15.2→16.2 / 24.0→25.0 |
| Gold generatrix fades out | 19.8 → 21.2 |
| 4D slice w: 0 → 0.52·Rmax → 0 | 21.0 → 31.0 (sine + 1.35 power) |
| Slice caption fade in / out | 21.4→22.2 / 30.4→31.2 |
| Slider fade in / out | 21.2→22.0 / 30.6→31.4 |
| Subject shifts right 1.55 units | 31.0 → 33.4 |
| End-card main line fades in | 32.6 → 34.6 |
| End-card secondary line fades in | 33.4 → 34.8 |
| Whole film fades out | 36.6 → 38.2 |
| Total duration | 38.8 s / 2328 frames |
| Fade curve | `smoothstep` (fade); camera `ease-in-out` |

## 6. Timeline: 12 s template (type A, single page)

| Event | Time (s) |
| --- | --- |
| Title fades in | 0.0 → 0.7 |
| Subtitle fades in | 0.2 → 0.9 |
| Subject fades in (0.90→1.00 scale) | 0.7 → 1.7 (opacity fade, no scaling) |
| Caption fades in | 1.7 → 2.5 |
| Hold | 2.5 → 3.5 |
| Slow push-in (zoom 1.00 → 1.08) | 3.5 → 9.5 (ease-in-out) |
| Formula fades in | 5.5 → 6.5 |
| Caption fades out | 7.4 → 8.0 |
| Subject + formula fade out | 8.8 → 9.4 |
| End card fades in | 9.2 → 10.2 (centred) |
| Hold | 10.2 → 11.4 |
| Everything fades out | 11.4 → 11.8 |
| Total duration | 12.0 s |

## 7. Motion and camera

| Parameter | Current value |
| --- | --- |
| Easing | fades `smoothstep`; camera `ease-in-out`; constant rotation/translation `linear` |
| Reveal duration | 1.0–2.0 s |
| Hold after reveal | ≥ 0.8 s |
| Camera move duration | 2–8 s, repeatable (3b1b often holds a slow push for a long time) |
| Camera zoom per move | ≤ 15% per move; ≤ 40% cumulative per film |
| Reference-film camera angles | `phi 0°→38°`, `theta -90°→-74°` |
| 2D hero camera | `phi=0, theta=-90°` (straight on; world x right, y up) |
| Transitions | hard cuts between shots; chapter end fades to black over 0.5–0.8 s; **no** slide/push transitions |
| Subject entrance | opacity fade; no scale or rotate fly-in |
| Loop / breathing | optional, amplitude ≤ 8% |

## 8. 3D material (MeshBatch)

| Parameter | Current value |
| --- | --- |
| Light direction (world, normalised) | `(-0.72, -0.28, 0.63)` |
| Ambient | `0.30` (3b1b faces are flatter) |
| Diffuse | `0.90 × max(n·L, 0)^0.80` |
| Specular | `max(n·H, 0)^32 × 0.12`, colour `(1.0, 1.0, 1.0)` (matte) |
| Rim light | `(1 - n·V)^4 × 0.15`, colour `(0.09, 0.71, 0.81)` (cyan-blue) |
| Surface base colour | sampled along the profile from `SURFACE_PALETTE` |
| Outline | warm white `#FFFAFB`, 2.0 px |
| Sweep generatrix | cyan-blue `#17B6CF`, 2.0 px |
| Profile smoothing | 6 passes of a 5-tap `[1,4,6,4,1]/16` |
| Mesh density | `N_PROFILE=680 × N_AZ=56 = 38,024 quads` (≈ 228k vertices) |
| Mesh cap | `MeshBatch.MAX_QUADS = 131,072` (indexed path) |
| Per-frame geometry cost | ≈ 10.5 ms (38k quads rebuilt + shaded) |
| Transparency | none (opaque only, with depth testing) |
| Post-processing (bloom/DOF) | none; glow comes from baked textures or a faked rim |

## 9. 2D image texture

| Parameter | Current value |
| --- | --- |
| Texture size | 1000 × 911 px |
| Complex-plane window | Re `[-2.06, 0.53]`, Im `±1.18` |
| Max iterations | 300 |
| Colour mapping | `t = (μ/(μ+6.5))^2.1` |
| Interior colour | `(0.0, 0.0, 0.0)` pure black |
| Edge glow | `exp(-(300-μ)/16)`, Gaussian blur 9 px |
| Glow overlay | warm yellow ×0.30 + cyan-blue ×0.25 (warm `(1.00,0.94,0.00)`, cool `(0.09,0.71,0.81)`) |
| Far-field darkening | `smoothstep((μ-2)/12)` |
| Image edge fade to background | 46 px (fade to pure black) |
| Image world width / height | 8.00 / 7.29 world units |

## 10. Ship gates (before release)

| Parameter | Current value |
| --- | --- |
| Shots | 3–6 |
| Shot length | 4–16 s |
| Film length | 10–45 s |
| Captions | ≤ 72 characters, ≤ 2 lines, ≥ 24 px, centred |
| Accent colours | ≤ 3 per frame (within the 7-colour palette) |
| Empty-frame limit | no unintentional empty frame longer than 0.5 s |
| Subject safety | never leaves the frame (≤ 7.4–8.0 world units wide) |
| Voice / music | none (use `add_sound` separately) |
| Reference stills | first / middle / last frame, plus five extra time points |

## 11. Not defined yet (awaiting design)

| Parameter | Current value |
| --- | --- |
| Composition rules (subject share of frame, position, whitespace split) | subject centred, generous whitespace (the black background is the whitespace), very little on-screen text |
| Visual metaphors (what an abstract concept is drawn as) | concept → geometric intuition; the animation is the explanation; keep the A/B/C story shapes |
| Light / paper / neon style presets | one dark set; light scenes exist (measured in image-processing films): white `#FFFFFF` background with `#101010` ink, same palette |
| Font alternatives | CMU Serif (serif) primary + Typst; Times New Roman when CMU is absent |
| Multi-line titles allowed? | yes, centred 1–3 lines, up to full width |
| Sound effects / music / subcaption bars | unused (3b1b relies on narration; RTM has no audio track) |
| Brand elements (corner logo, watermark, intro) | none (3b1b films carry no watermark) |
