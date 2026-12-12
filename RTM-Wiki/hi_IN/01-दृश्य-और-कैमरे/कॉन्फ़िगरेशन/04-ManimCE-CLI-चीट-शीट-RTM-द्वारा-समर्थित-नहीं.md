# ManimCE CLI चीट शीट (RTM द्वारा समर्थित नहीं)

RTM में **कोई कमांड लाइन नहीं है**: यह `manim` CLI के फ़्लैग इंस्टॉल नहीं करता; फ़्रेम `MLWindow(w, h)` से तय होता है और आउटपुट `fast_record_scene` / `record_scene` के `out_path` / `fps` से।

पूरे विकी में यही एक पेज है जिसमें ManimCE सामग्री है; यह `manim [options] file.py [scene names ...]` के फ़्लैग एक-एक करके देखता है और RTM का समतुल्य बताता है — RTM के लिए सभी फ़्लैग एकसमान रूप से (मौजूद ही नहीं हैं)।

## पैरामीटर

### मुख्य रेंडर पैरामीटर (RTM में CLI नहीं है)

| पैरामीटर | प्रकार | डिफ़ॉल्ट | विवरण |
| --- | --- | --- | --- |
| `-ql` | tier | — | निम्न गुणवत्ता 854×480 @ 15 FPS. RTM समतुल्य: कोई नहीं — 1920×1080@60 पर निश्चित |
| `-qm` | tier | — | मध्यम गुणवत्ता 1280×720 @ 30 FPS. RTM समतुल्य: ऊपर जैसा ही |
| `-qh` | tier | default | उच्च गुणवत्ता 1920×1080 @ 60 FPS. RTM का निश्चित आउटपुट ठीक इसी tier का है |
| `-qp` | tier | — | उत्पादन गुणवत्ता 2560×1440 @ 60 FPS. RTM समतुल्य: ऊपर जैसा ही |
| `-qk` | tier | — | 4K 3840×2160 @ 60 FPS. RTM समतुल्य: ऊपर जैसा ही |
| `-r, --resolution W,H` | `W,H` | `manim.cfg` से | कस्टम रिज़ॉल्यूशन (`W;H`, `W,H`, `W-H` सभी चलते हैं). RTM समतुल्य: `MLWindow(w, h)`, केवल 1920×1080 |
| `--fps, --frame_rate F` | `float` | `60` | कस्टम फ़्रेम दर. RTM समतुल्य: `fast_record_scene(fps=...)`, केवल 60 |
| `--format [png\|gif\|mp4\|webm\|mov]` | enum | `mp4` | आउटपुट प्रारूप (`png` = केवल छवियाँ). RTM: केवल mp4; फ़्रेम-दर-फ़्रेम छवियों के लिए `segment=(...)` का उपयोग करें |
| `-o, --output_file name` | `str` | स्वतः नामित | आउटपुट फ़ाइल नाम निर्दिष्ट करें. RTM समतुल्य: `out_path="my_video.mp4"` |
| `--media_dir path` | path | `./media` | वीडियो/LaTeX आदि सभी उत्पादों के लिए रूट निर्देशिका. RTM समतुल्य: `out_path` सीधे फ़ाइल पथ देता है |
| `-s, --save_last_frame` | flag | बंद | केवल अंतिम फ़्रेम को PNG के रूप में रेंडर और सहेजें (कोई वीडियो नहीं). RTM समतुल्य: `segment=(n, n+1)` BMP निर्यात करता है |
| `-n, --from_animation_number start[;end]` | `int` | `0` | `start`-वें `play` से रेंडरिंग शुरू करें; विभाजक `;` `,` `-` सभी चलते हैं (शेल में `;` को कोटेशन चाहिए, `3;7` या `3-7` लिखें). RTM: पूर्ववर्ती `win.play(...)` को स्वयं कमेंट आउट / हटा दें |
| `-a, --write_all` | flag | बंद | स्क्रिप्ट के हर scene को रेंडर करें. RTM: स्क्रिप्ट में उन्हें स्वयं एक-एक करके कॉल करें |
| `--save_sections` | flag | बंद | प्रत्येक section को `next_section` के माध्यम से अलग वीडियो के रूप में सहेजें. RTM: कई scenes में विभाजित करें और उन्हें अलग-अलग रिकॉर्ड करें |
| `--renderer [cairo\|opengl]` | enum | `cairo` | रेंडरर चुनें. RTM: अपना स्वयं का Vulkan रेंडरर, कोई विकल्प नहीं |
| `--disable_caching` | flag | बंद | आंशिक cache अक्षम करें. RTM: शुरू से ही कोई cache नहीं है |
| `--flush_cache` | flag | बंद | सभी cached आंशिक मूवी हटाएँ. RTM: ऊपर जैसा ही |
| `--seed N` | `int` | अनसेट | रैंडम seed. RTM समतुल्य: `Scene` कंस्ट्रक्टर पैरामीटर `random_seed=...` |
| `-t, --transparent` | flag | बंद | पारदर्शी पृष्ठभूमि (आउटपुट `.mov`/`.webm`). RTM: आउटपुट सदैव अपारदर्शी होता है |
| `-g, --save_pngs` | flag | बंद | फ़्रेम-दर-फ़्रेम PNG सहेजें (**अप्रचलित**, `--format png` का उपयोग करें). RTM: `segment=(...)` BMP निर्यात करता है |
| `-i, --save_as_gif` | flag | बंद | GIF सहेजें (**अप्रचलित**, `--format gif` का उपयोग करें). RTM: कोई GIF आउटपुट नहीं |
| `--dry_run` | flag | बंद | फ़ाइलें लिखे या विंडो खोले बिना पाइपलाइन चलाएँ. RTM समतुल्य: `count_only=True` (केवल फ़्रेम गिनें) |

### ग्लोबल / आउटपुट / उपयोगिता फ़्लैग और सबकमांड (RTM में CLI नहीं है)

| पैरामीटर | प्रकार | डिफ़ॉल्ट | विवरण |
| --- | --- | --- | --- |
| `-c, --config_file path` | path | कोई नहीं | config फ़ाइल निर्दिष्ट करें (**नोट**: पृष्ठभूमि रंग के लिए कोई `-c` फ़्लैग नहीं है). RTM: config फ़ाइलें नहीं पढ़ता |
| `-v, --verbosity` | enum | `INFO` | लॉग स्तर `DEBUG/INFO/WARNING/ERROR/CRITICAL`. RTM समतुल्य: `verbose=...` |
| `--progress_bar` | enum | `display` | प्रगति बार `display` / `leave` (रेंडरिंग के बाद बनाए रखें) / `none` (न दिखाएँ). RTM: केवल एक पंक्ति प्रिंट करता है, `[FastRecord] Saved: ...` |
| `-p, --preview` | flag | बंद | रेंडरिंग के बाद प्लेयर से खोलें (OpenGL एक लाइव प्रीव्यू विंडो है). RTM समतुल्य: `hidden=False` या `record_scene` |
| `-f, --show_in_file_browser` | flag | बंद | आउटपुट फ़ाइल को फ़ाइल मैनेजर में दिखाएँ |
| `--custom_folders` | flag | बंद | config फ़ाइल के `[custom_folders]` से निर्देशिका संरचना का उपयोग करें |
| `--log_dir path` | path | — | लॉग निर्देशिका. RTM: लॉग फ़ाइलें नहीं लिखता |
| `--log_to_file` | flag | बंद | लॉग को फ़ाइल में लिखें. RTM: ऊपर जैसा ही |
| `--tex_template path` | path | डिफ़ॉल्ट टेम्पलेट | कस्टम LaTeX टेम्पलेट. RTM-पक्ष प्रवेश बिंदु `config.tex_template` / `config.tex_template_file` है (**वास्तव में प्रभावी**, 2026-10-17 को मापा गया, देखें [03-पथ-और-विंडो](03-पथ-और-विंडो.md)), बस कोई कमांड-लाइन फ़्लैग नहीं है |
| `--notify_outdated_version / --silent` | flag | चालू | नए संस्करण के बारे में सूचित करना है या नहीं |
| `--no_latex_cleanup` | flag | बंद | LaTeX मध्यवर्ती फ़ाइलें रखें. RTM रिकॉर्डिंग के दौरान `media/Tex` नहीं हटाता; इसे साफ़ करने के लिए `clear_tex_cache()` का उपयोग करें |
| `--enable_gui` | flag | बंद | OpenGL GUI पैनल |
| `--gui_location x,y` | `x,y` | `0,0` | GUI पैनल की स्थिति |
| `--fullscreen` | flag | बंद | विंडो फ़ुलस्क्रीन |
| `--force_window` | flag | बंद | विंडो को बलपूर्वक खोलें. RTM समतुल्य: `hidden=False` |
| `--enable_wireframe` | flag | बंद | OpenGL वायरफ़्रेम डिबग |
| `--jupyter` | flag | बंद | Jupyter मैजिक के लिए (तुरंत रेंडर नहीं करता) |
| `--preview_command command` | `str` | कोई नहीं | कस्टम प्रीव्यू कमांड |

अन्य सबकमांड (सभी असमर्थित): **`manim cfg`** `manim.cfg` का प्रबंधन करता है (`write`/`show`/`export -d directory`); **`manim init`** स्कैफ़ोल्डिंग (`project`/`scene`); **`manim plugins -l`** प्लगइन की सूची दिखाता है; **`manim checkhealth`** इंस्टॉलेशन स्वास्थ्य जाँच।

> नोट: RTM में यह तालिका "भरी हुई पर अप्रभावी" नहीं है — बल्कि, **ये प्रवेश बिंदु बस मौजूद ही नहीं हैं** — `manim` कमांड **केवल उस वातावरण में उपलब्ध है जहाँ ManimCE अलग से इंस्टॉल हो** (RTM स्वयं इसे प्रदान नहीं करता: `real_time_manim/manim/` से `cli/` और `__main__.py` हटा दिए गए हैं, और `pyproject.toml` में भी कोई console script नहीं है)।
>
> केवल RTM इंस्टॉल होने पर आप `manim` कमांड नहीं बना सकते; ManimCE अलग से इंस्टॉल करने के बाद यह फिर भी चलेगा, सिवाय इसके कि जो रेंडर होगा वह CE का चित्र होगा। RTM से रेंडर करने के लिए, एक Python स्क्रिप्ट लिखें जो `fast_record_scene` / `record_scene` को कॉल करे। दोनों पक्षों की चित्र तुलना के लिए `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/README.md` देखें।

### manim कमांड <-> RTM कॉल

नीचे दोनों उदाहरण सबसे अधिक उपयोग किए जाने वाले संबंधों को दर्शाते हैं। कमांड लाइनें कॉपी-पेस्ट करने योग्य हैं:

```bash
# ManimCE: कमांड-लाइन रेंडरिंग
manim -qh -o my_video --fps 60 scene.py Hello
```

```python
# RTM: फ़ंक्शन कॉल (समान प्रभाव)
from real_time_manim.record import fast_record_scene
fast_record_scene(Hello, out_path="my_video.mp4", fps=60)
```

#### उदाहरण: गुणवत्ता tier `-q`

पाँच tier और RTM का निश्चित tier स्क्रीन पर साथ-साथ: ManimCE 854×480@15 से लेकर 4K@60 तक चुन सकता है, जबकि RTM में केवल एक ही 1920×1080@60 tier है।

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class QualityTiersDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # एक RTM विंडो बनाएँ
        win.scene = self   # "self" नाम की manim विंडो को "win" नाम की RTM विंडो से बाँधें
        rows = VGroup(
            Text("-ql    854x480 @ 15", font_size=32, color=GREY_B),
            Text("-qm    1280x720 @ 30", font_size=32, color=GREY_B),
            Text("-qh    1920x1080 @ 60", font_size=32, color=YELLOW),
            Text("-qp    2560x1440 @ 60", font_size=32, color=GREY_B),
            Text("-qk    3840x2160 @ 60", font_size=32, color=GREY_B),
        ).arrange(DOWN, buff=0.28, aligned_edge=LEFT)   # पाँच गुणवत्ता tier को ऊपर से नीचे व्यवस्थित करें
        note = Text("RTM: no tiers - size and fps are explicit", font_size=34,
                    color=ORANGE).to_edge(DOWN, buff=0.7)   # RTM में केवल यही एक tier है
        self.add(rows)   # पाँच गुणवत्ता tier को दृश्य में डालें
        win.play(FadeIn(rows, shift=UP * 0.2), run_time=0.8)   # पाँच गुणवत्ता tier को फ़ेड इन करें
        win.play(Write(note), run_time=0.7)   # RTM का निश्चित tier लिखें
        win.play(Wait(0.5))   # 0.5s प्रतीक्षा करें
        win.close()   # RTM विंडो बंद करें
```

यह कोड क्या करता है: यह पाँच गुणवत्ता tier `-ql` से `-qk` तक (रिज़ॉल्यूशन @ फ़्रेम दर) को एक स्तंभ में रखता है और उन्हें स्क्रीन पर फ़ेड इन करता है, `-qh` को पीले रंग में हाइलाइट किया गया है — यही RTM का निश्चित आउटपुट tier है; अंत में यह चित्र के नीचे "RTM = 1920x1080 @ 60 only" लिखता है।

इस वीडियो से याद रखने के लिए एक बात ही काफ़ी है: **RTM में कोई tier नहीं है**; आप जो भी आकार/फ़्रेम दर पास करें, उसे बलपूर्वक 1080p60 में सुधार दिया जाता है (बलपूर्वक संकेत की वास्तविक फ़ुटेज के लिए [05-RTM-के-रिकॉर्ड-और-विंडो-विकल्प](05-RTM-के-रिकॉर्ड-और-विंडो-विकल्प.md) में `MLWindow` उदाहरण देखें)।

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-quality_tiers.mp4" controls width="560"></video>

> नोट: `-q` tier और `--fps` का RTM में कोई प्रवेश बिंदु ही नहीं है; आप `MLWindow(w, h)` या `fast_record_scene(fps=...)` में जो मान भरते हैं, वे केवल "बलपूर्वक संकेत की एक पंक्ति ट्रिगर करने" के लिए होते हैं। यदि आप तेज़ी से रेंडर होने वाला निम्न-रिज़ॉल्यूशन प्रीव्यू चाहते हैं, तो आपका एकमात्र विकल्प रेंडरिंग के बाद ffmpeg से डाउनस्केल करना है।

#### उदाहरण: कमांड लाइन <-> RTM कॉल

एक ManimCE कमांड और उसका RTM समतुल्य कॉल ऊपर-नीचे साथ-साथ: बनने वाली क्लिप समान है, बस एक प्रवेश बिंदु कमांड लाइन है और दूसरा फ़ंक्शन।

```python
from manim import (
    Scene, Text, VGroup,
    ORANGE, GREY_B, YELLOW, GREEN, UP, DOWN, LEFT,
    Write, FadeIn,
)
from real_time_manim.vulkan_bind import MLWindow, Wait

class CliEquivDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # एक RTM विंडो बनाएँ
        win.scene = self   # "self" नाम की manim विंडो को "win" नाम की RTM विंडो से बाँधें
        cli = Text("manim -qh -o my_video --fps 60 scene.py Hello",
                   font_size=30, color=ORANGE).shift(UP * 1.2)   # ManimCE कमांड लाइन
        same = Text("same output", font_size=26, color=GREY_B)   # दोनों पंक्तियों के बीच का नोट
        call = Text("fast_record_scene(Hello, out_path='my_video.mp4', fps=60)",
                    font_size=30, color=GREEN).shift(DOWN * 1.2)   # RTM फ़ंक्शन कॉल
        self.add(cli, same, call)   # तीनों पाठ पंक्तियों को दृश्य में डालें
        win.play(FadeIn(cli, shift=UP * 0.2), run_time=0.6)   # पहले कमांड लाइन
        win.play(FadeIn(same), run_time=0.4)   # फिर बीच का नोट
        win.play(FadeIn(call, shift=DOWN * 0.2), run_time=0.6)   # अंत में RTM कॉल
        win.play(Wait(0.5))   # 0.5s प्रतीक्षा करें
        win.close()   # RTM विंडो बंद करें
```

यह कोड क्या करता है: तीन पाठ पंक्तियाँ बारी-बारी से फ़ेड इन होती हैं — ऊपर ManimCE की पूरी कमांड `manim -qh -o my_video --fps 60 scene.py Hello` है, बीच की पंक्ति "same output" बताती है कि दोनों एक ही क्लिप बनाते हैं, और नीचे RTM का समतुल्य कॉल `fast_record_scene(Hello, out_path='my_video.mp4', fps=60)` है।

स्मरण सहायता: कमांड लाइन पर `-o name` `out_path` के संगत है, `--fps` `fps` के संगत है, और स्थितीय फ़ाइल-नाम/scene-नाम आर्ग्युमेंट फ़ंक्शन के पहले आर्ग्युमेंट के संगत हैं।

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/04-ManimCE-CLI-Cheat-Sheet-cli_equiv.mp4" controls width="560"></video>

> नोट: `fast_record_scene` का दूसरा आर्ग्युमेंट सीधे एक **फ़ाइल पथ** है (`.mp4` के साथ), न कि कमांड लाइन का "बिना एक्सटेंशन वाला नाम"; scene आर्ग्युमेंट एक class, एक instance, या बिना-आर्ग्युमेंट callable हो सकता है ([05-RTM-के-रिकॉर्ड-और-विंडो-विकल्प](05-RTM-के-रिकॉर्ड-और-विंडो-विकल्प.md) में `scene` उदाहरण देखें)।

**सारांश**: ManimCE के कमांड-लाइन फ़्लैग RTM में बिल्कुल मौजूद नहीं हैं; गुणवत्ता 1080p60 पर निश्चित है, आउटपुट `out_path`/`fps` दो आर्ग्युमेंट से दिया जाता है, और प्रभाव देखने के लिए `hidden=False` या `record_scene` का उपयोग करें।

यदि आप वास्तव में ManimCE की कमांड लाइन चलाना चाहते हैं (मान लीजिए, बस एक निम्न-रिज़ॉल्यूशन ड्राफ़्ट पाने के लिए), तो पहले ManimCE अलग से इंस्टॉल करें (`pip install "real-time-manim[test]"` या `pip install manim`); उसके बाद `manim` कमांड सामान्य रूप से काम करता है — सिवाय इसके कि वह RTM का चित्र नहीं है।

दोनों उदाहरण दोनों इंजनों में पिक्सेल-दर-पिक्सेल समान हैं (120 फ़्रेम / 2.00s, 126 फ़्रेम / 2.10s)।

---

इन्हें भी देखें: [01-गुणवत्ता-और-आउटपुट](01-गुणवत्ता-और-आउटपुट.md) | [03-पथ-और-विंडो](03-पथ-और-विंडो.md) | [05-RTM-के-रिकॉर्ड-और-विंडो-विकल्प](05-RTM-के-रिकॉर्ड-और-विंडो-विकल्प.md)