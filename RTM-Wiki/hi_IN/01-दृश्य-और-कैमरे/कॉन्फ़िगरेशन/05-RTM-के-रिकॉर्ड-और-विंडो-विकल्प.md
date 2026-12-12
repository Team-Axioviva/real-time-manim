# RTM के रिकॉर्ड और विंडो विकल्प

RTM में कोई `manim` कमांड लाइन नहीं है और यह manim का `config` नहीं पढ़ता: **रिकॉर्डिंग** `real_time_manim.record` के दो फ़ंक्शन से होती है (`fast_record_scene` पूरी गति पर ऑफ़लाइन / `record_scene` लाइव और दृश्यमान), **विंडो और फ़्रेम** `MLWindow(w, h, hidden)` से तय होते हैं, और **फ़्रेम दर** केवल 60 का समर्थन करती है। यह पेज RTM के अपने मुख्य पैरामीटर कवर करता है, प्रत्येक के लिए एक क्लिप के साथ।

## पैरामीटर

### `fast_record_scene(...)` (ऑफ़लाइन तेज़ रिकॉर्डिंग)

```python
def fast_record_scene(scene, out_path=None, *, fps=60, hidden=True,
                      count_only=False, segment=None, overwrite=True,
                      cleanup=True, verbose=True, jobs=None,
                      encoder=None, crf=None, preset=None, bitrate=None,
                      threads=None, vaapi_device=None) -> dict:
```

| पैरामीटर | प्रकार | डिफ़ॉल्ट | विवरण |
| --- | --- | --- | --- |
| `scene` | `Scene` क्लास / इंस्टेंस / बिना-आर्ग्युमेंट कॉलेबल | —(required) | चलाने के लिए दृश्य। **भर सकते हैं**: एक दृश्य क्लास (सबसे सामान्य), एक दृश्य इंस्टेंस, कोई भी ऐसा फ़ंक्शन जो कोई आर्ग्युमेंट न ले (उदाहरण देखें) |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | आउटपुट `.mp4` का **फ़ाइल पाथ** (कोई डायरेक्टरी टेम्पलेट नहीं); सबडायरेक्टरियाँ स्वचालित रूप से बनती हैं; जब एक दृश्य कई विंडो खोलता है, तो बाद की विंडो में `_partN` जोड़ा जाता है |
| `fps` | `int` | `60` | आउटपुट फ़्रेम दर। **केवल 60 भर सकते हैं**: इसके अलावा कोई भी मान `[rtm] forcing 60 fps` प्रिंट करता है और फिर भी 60 पर रेंडर करता है (उदाहरण देखें) |
| `hidden` | `bool` | `True` | **भर सकते हैं** `True` (विंडो कभी नहीं खुलती, पूरी गति पर ऑफ़लाइन) / `False` (रेंडर करते समय विंडो खोलें) |
| `count_only` | `bool` | `False` | प्रोब मोड: केवल फ़्रेम गिनें, कोई कैप्चर नहीं, कोई GPU रेंडरिंग नहीं, कोई फ़ाइल नहीं लिखी जाती |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` फ़्रेम रेंज के अनुसार **BMP निर्देशिका** एक्सपोर्ट करता है (`out_path` एक निर्देशिका बन जाता है), एकल MP4 के बजाय |
| `overwrite` | `bool` | `True` | जब `False` हो, तो पहले से मौजूद लक्ष्य फ़ाइल `FileExistsError` उठाती है |
| `cleanup` | `bool` | `True` | रिकॉर्डिंग के बाद इस रन का अस्थायी आउटपुट हटाएँ; साझा `media/Tex` / `media/texts` कैश बने रहते हैं। `False` इस रन का अस्थायी आउटपुट भी रखता है |
| `verbose` | `bool` | `True` | प्रत्येक विंडो के लिए प्रगति पंक्ति प्रिंट करनी है या नहीं |
| `jobs` | `int \| "auto" \| None` | `None` (`RTM_JOBS` डिफ़ॉल्ट बदल सकता है) | समानांतर रिकॉर्डिंग के worker प्रोसेस, नीचे "समानांतर रिकॉर्ड" देखें |

**रिटर्न**: `dict` — `{"out_path": ..., "windows": [...], "files": [...], "with_audio": [...]}`; `files` वह आउटपुट है जो वास्तव में डिस्क पर मौजूद है (`count_only` होने पर खाली)।

**समानांतर रिकॉर्ड** (`jobs=N`) दृश्य को कई प्रोसेस में चलाते हैं। हर वर्कर को अभी भी mobject फिर से बनाने पड़ते हैं (manim दृश्य पिकल नहीं किए जा सकते), लेकिन महँगा शुद्ध डेटा एक बार तैयार किया जा सकता है: इसे `@classmethod prepare()` में रखें और `prepared()` से पढ़ें। पैरेंट इसे एक बार गणना करता है और हर वर्कर पिकल लोड करता है।

हर कॉल में `jobs=` देने से बचने के लिए एनवायरनमेंट वेरिएबल सेट करें: `export RTM_JOBS=auto` (या `RTM_JOBS=4`). उसके बाद उस शेल में हर `fast_record_scene` इसी का पालन करेगा। स्पष्ट आर्ग्युमेंट प्राथमिकता रखता है, और वेरिएबल सेट होने पर भी `jobs=1` सिंगल पास को बाध्य करता है। समझ न आने वाला मान अनदेखा किया जाता है, रेंडर विफल नहीं होता।

सिंगल पास एक Python कोर और एनकोडर (16-कोर मशीन पर लगभग 3 कोर) ही उपयोग करता है, इसलिए **कई कोर इस्तेमाल करने का एकमात्र स्विच समानांतर रिकॉर्डिंग है**। 1080-फ्रेम सीन पर मापा गया: सिंगल पास 14.0 s / 3.4 कोर, `RTM_JOBS=auto` 8.9 s / 8.5 कोर।

> `jobs=N` जो **फ्रेम** रेंडर करता है वे सिंगल पास (`jobs=None`) से मेल खाते हैं (240 और 1080 फ्रेम, updater वाले सीन सहित सत्यापित), लेकिन दोनों `.mp4` फ़ाइलें बाइट-दर-बाइट समान नहीं होतीं: हर worker अपना सेगमेंट अलग एनकोड करता है और टुकड़े `-c copy` से जोड़े जाते हैं, इसलिए हर सेगमेंट IDR से शुरू होता है और x264 का पुनर्निर्माण थोड़ा अलग होता है। रेंडरर की समानता जाँचने के लिए लॉसलेस एनकोड (`crf=0`, जहाँ पुनर्निर्माण इनपुट ही है) से तुलना करें; कमांड `tests/README.md` में हैं। जिन सीन में हर एनिमेशन के `finish()` साइड इफ़ेक्ट पर निर्भरता है, वहाँ `jobs=None` ही रखें।

```python
from real_time_manim import Scene, prepared, shared_prepare

class Film(Scene):
    @classmethod
    def prepare(cls):
        return {"verts": build_terrain()}      # केवल numpy/dicts/lists

    def construct(self):
        data = prepared()                      # रिकॉर्ड के बाहर None
        world = shared_prepare("world-v3", build_world)   # यह भी एक बार
```

`prepared()` `None` लौटाता है जब दृश्य सीधे चलाया जाता है (कोई रिकॉर्डर नहीं), इसलिए अगर दृश्य को स्टैंडअलोन भी चलना है तो फ़ॉलबैक रखें। `shared_prepare(key, builder, version=...)` एक छोटा क्रॉस-प्रोसेस कैश है उन मामलों के लिए जहाँ classmethod में पुनर्गठन असुविधाजनक है; जब builder के इनपुट बदलें तो `version` बढ़ाएँ।

#### उदाहरण: `scene` (क्लास / इंस्टेंस / बिना-आर्ग्युमेंट कॉलेबल)

वही दृश्य तीन अलग-अलग पासिंग शैलियों से तीन बार रिकॉर्ड किया गया: क्लास पास करें (RTM स्वयं इंस्टेंस बनाता है और `setup()`+`construct()` चलाता है), इंस्टेंस पास करें, ऐसा फ़ंक्शन पास करें जो कोई आर्ग्युमेंट न ले।

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class SceneFormDemo(Scene):
    TAG = "scene = class"   # पास करने की शैली: क्लास / इंस्टेंस / बिना-आर्ग्युमेंट कॉलेबल

    def construct(self):
        win = MLWindow(960, 540)   # एक RTM विंडो बनाएँ
        win.scene = self   # "self" नाम की manim विंडो को "win" नाम की RTM विंडो से बाइंड करें
        label = Text(self.TAG, font_size=40, color=YELLOW).to_edge(UP)   # स्क्रीन पर वर्तमान पासिंग शैली दिखाएँ
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # नीला वर्ग
        self.add(label)   # लेबल को दृश्य में डालें
        win.play(Create(sq), run_time=0.8)   # वर्ग बनाएँ
        win.play(sq.animate.scale(1.2), run_time=0.6)   # वर्ग को बड़ा करें
        win.play(Wait(0.5))   # 0.5s प्रतीक्षा करें
        win.close()   # RTM विंडो बंद करें


class SceneFormInstance(SceneFormDemo):
    TAG = "scene = instance"   # वही दृश्य, इंस्टेंस रूप में बदला गया


class SceneFormCallable(SceneFormDemo):
    TAG = "scene = callable"   # वही दृश्य, बिना-आर्ग्युमेंट कॉलेबल रूप में बदला गया


def run_callable():
    SceneFormCallable().construct()   # बिना-आर्ग्युमेंट कॉलेबल रूप: ऐसा फ़ंक्शन जो कोई आर्ग्युमेंट न ले, दृश्य को पूरा चलाता है


if __name__ == "__main__" and ("scene_forms" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(SceneFormDemo, out_path="scene_class.mp4", verbose=True)   # क्लास: सबसे सामान्य रूप
    fast_record_scene(SceneFormInstance(), out_path="scene_instance.mp4", verbose=True)   # इंस्टेंस: इसे स्वयं बनाएँ और पास करें
    fast_record_scene(run_callable, out_path="scene_callable.mp4", verbose=True)   # बिना-आर्ग्युमेंट कॉलेबल: पूरा प्रवाह आप लिखते हैं
```

यह कोड क्या करता है: तीनों सबक्लास केवल लेबल को `scene = class` / `scene = instance` / `scene = callable` में बदलते हैं, और दृश्य की सामग्री बिल्कुल वही रहती है; फिर तीन `fast_record_scene` कॉल इसे **क्लास, इंस्टेंस, बिना-आर्ग्युमेंट कॉलेबल** तीनों रूपों में रिकॉर्ड करते हैं, और बनी तीन क्लिप वीडियो के तीन पैनल से मेल खाती हैं।

जब आप क्लास पास करते हैं तो RTM आपके लिए इंस्टेंस बनाता है और `setup()`+`construct()` चलाता है; जब आप इंस्टेंस पास करते हैं तो वह आपका दिया इंस्टेंस चलाता है; जब आप फ़ंक्शन पास करते हैं तो वह बस उसे कॉल करता है, और वह क्या चलाएगा यह पूरी तरह फ़ंक्शन पर निर्भर है (उदाहरण में यह `SceneFormCallable().construct()` है)।

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-scene_forms.mp4" controls width="560"></video>

> नोट: जब आप बिना-आर्ग्युमेंट कॉलेबल पास करते हैं तो RTM आपके लिए `setup()` **नहीं** कॉल करता — अगर आपका दृश्य `setup()` पर निर्भर है (उदाहरण के लिए `MovingCameraScene` का फ़्रेमिंग बॉक्स `setup()` में बनता है), तो या तो क्लास/इंस्टेंस पास करें या फ़ंक्शन में स्वयं उसे कॉल करें। रोज़मर्रा के उपयोग के लिए बस क्लास पास करें।

#### उदाहरण: `out_path` (आउटपुट पाथ)

`out_path` सीधे "फ़ाइल कहाँ जाती है" है: फ़ाइल पाथ सीधे दें, मौजूद न होने वाली सबडायरेक्टरियाँ स्वचालित रूप से बन जाती हैं, और यह `media_dir` डायरेक्टरी-टेम्पलेट सेट से नहीं गुज़रता।

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class OutPathDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # एक RTM विंडो बनाएँ
        win.scene = self   # "self" नाम की manim विंडो को "win" नाम की RTM विंडो से बाइंड करें
        label = Text("out_path = clips/demo.mp4", font_size=38,
                     color=YELLOW).to_edge(UP)   # स्क्रीन पर आउटपुट पाथ दिखाएँ
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # नीला वर्ग
        self.add(label)   # लेबल को दृश्य में डालें
        win.play(Create(sq), run_time=0.8)   # वर्ग बनाएँ
        win.play(sq.animate.scale(1.2), run_time=0.6)   # वर्ग को बड़ा करें
        win.play(Wait(0.5))   # 0.5s प्रतीक्षा करें
        win.close()   # RTM विंडो बंद करें


if __name__ == "__main__" and ("out_path" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(OutPathDemo, out_path="clips/demo.mp4", verbose=True)   # out_path सीधे फ़ाइल पाथ देता है, सबडायरेक्टरियाँ स्वचालित रूप से बनती हैं
```

यह कोड क्या करता है: दृश्य की सामग्री पिछले उदाहरण जैसी ही है, बस कॉल में `out_path="clips/demo.mp4"` है — आउटपुट सीधे `clips/` सबडायरेक्टरी के अंदर `demo.mp4` में जाता है, और `clips/` मौजूद न हो तो स्वचालित रूप से बन जाती है।

पेज में एम्बेड किया गया वीडियो यही फ़ाइल है (अंत में नामकरण परंपरा के अनुसार `../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4` के रूप में प्रकाशित)।

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-out_path.mp4" controls width="560"></video>

> नोट:
>
> - जब `out_path` नहीं दिया जाता तो यह डिफ़ॉल्ट रूप से `~/Downloads/output.mp4` में लिखता है, और डेस्कटॉप की Downloads निर्देशिका गलती से भर जाना आसान है — हर बार स्पष्ट रूप से पाथ देना बेहतर है।
> - मल्टी-विंडो दृश्य में दूसरी विंडो `xxx_part2.mp4` लिखती है; इसे आपके द्वारा दिए गए फ़ाइल नाम से टकराने न दें।

#### उदाहरण: `fps` (फ़्रेम दर, केवल 60)

वही दृश्य `fps=30` और `fps=60` का अनुरोध करता है और एक-एक क्लिप रिकॉर्ड करता है: 30 का अनुरोध बाध्य-रूप से 60 में सुधार दिया जाता है और एक संकेत प्रिंट होता है, और दोनों क्लिप के फ़्रेम काउंट और अवधि बिल्कुल समान होती हैं।

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class FpsDemo(Scene):
    FPS = 30   # अनुरोधित फ़्रेम दर: इसे 60 कर दें तो बाध्य सुधार ट्रिगर नहीं होगा

    def construct(self):
        win = MLWindow(960, 540)   # एक RTM विंडो बनाएँ
        win.scene = self   # "self" नाम की manim विंडो को "win" नाम की RTM विंडो से बाइंड करें
        label = Text("fps = %d" % self.FPS, font_size=40, color=YELLOW).to_edge(UP)   # स्क्रीन पर अनुरोधित फ़्रेम दर दिखाएँ
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # नीला वर्ग
        self.add(label)   # लेबल को दृश्य में डालें
        win.play(Create(sq), run_time=0.8)   # वर्ग बनाएँ
        win.play(sq.animate.scale(1.2), run_time=0.6)   # वर्ग को बड़ा करें
        win.play(Wait(0.5))   # 0.5s प्रतीक्षा करें
        win.close()   # RTM विंडो बंद करें


class FpsDemo60(FpsDemo):
    FPS = 60   # वही दृश्य, 60 fps का अनुरोध करता है


if __name__ == "__main__" and ("fps" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(FpsDemo, out_path="fps_30.mp4", fps=30, verbose=True)   # fps=30: "[rtm] forcing 60 fps" प्रिंट करता है और फिर भी रेंडर करता है
    fast_record_scene(FpsDemo60, out_path="fps_60.mp4", fps=60, verbose=True)   # fps=60: संकेत ट्रिगर नहीं करता
```

यह कोड क्या करता है: दोनों क्लिप के बीच एकमात्र अंतर कॉल में `fps=30` / `fps=60` है (दृश्य केवल लेबल पर संख्या प्रिंट करता है)।

`fps=30` वाला रन कंसोल पर `[rtm] forcing 60 fps: RTM supports high quality only (asked for 30)` प्रिंट करता है, फिर भी क्लिप 60fps पर बनाता है — इसलिए वीडियो में दोनों क्लिप प्रत्येक 114 फ़्रेम / 1.90s हैं, फ़्रेम-दर-फ़्रेम संरेखित, केवल लेबल टेक्स्ट अलग है।

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-fps-60.mp4" controls width="560"></video>

> नोट: अगर आप 30fps क्लिप चाहते हैं, तो पहले 60fps पर रेंडर करें, फिर `ffmpeg -i in.mp4 -r 30 out.mp4` से कन्वर्ट करें — सीधे `fps=30` भरने से आपको केवल एक पंक्ति का संकेत मिलता है। यही `MLWindow` के `w`/`h` पर लागू होता है: 1920×1080 के अलावा कोई भी अनुरोध बाध्य-रूप से सुधारा जाता है (अगले अनुभाग में वास्तविक फुटेज है)।

#### उदाहरण: `count_only` / `segment` / `overwrite` / `cleanup` / `verbose` (कोई क्लिप नहीं)

ये पाँच पैरामीटर "रिकॉर्ड करना है या नहीं, कहाँ रिकॉर्ड करना है, ओवरराइट करना है या नहीं, अस्थायी निर्देशिका रखनी है या नहीं, बोलना है या नहीं" बदलते हैं; चित्र की सामग्री बिल्कुल वही रहती है (शायद वीडियो ही न बने), इसलिए केवल कोड और मापा गया आउटपुट दिया गया है, कोई वीडियो नहीं। नीचे दिया गया प्रोब डेमो स्क्रिप्ट में है; इसे दोहराने के लिए `python 05-RTM-Record-and-Window-Options.py probes` चलाएँ:

```python
if __name__ == "__main__" and "probes" in sys.argv[1:]:
    result = fast_record_scene(FpsDemo, out_path="probe_count.mp4", count_only=True, verbose=True)   # count_only: केवल फ़्रेम गिनें, कोई कैप्चर और कोई फ़ाइल नहीं
    print("count_only return value: ", result)   # out_path सामान्य रूप से लौटाया जाता है, लेकिन फ़ाइल डिस्क पर नहीं है
    fast_record_scene(FpsDemo, out_path="probe_bmp", segment=(0, 30), verbose=True)   # segment: फ़्रेम रेंज के अनुसार BMP निर्देशिका एक्सपोर्ट करें, MP4 नहीं
    fast_record_scene(FpsDemo, out_path="probe_clean.mp4", cleanup=False, verbose=True)   # cleanup=False: इस रन का अस्थायी आउटपुट रखें
    try:
        fast_record_scene(FpsDemo, out_path="probe_clean.mp4", overwrite=False, verbose=True)   # overwrite=False: लक्ष्य पहले से मौजूद हो तो त्रुटि
    except FileExistsError as exc:
        print("overwrite=False error: ", exc)   # FileExistsError: लक्ष्य पहले से मौजूद है
    fast_record_scene(FpsDemo, out_path="probe_quiet.mp4", verbose=False)   # verbose=False: प्रगति पंक्तियाँ प्रिंट न करें
```

मापा गया आउटपुट (क्रम में):

| पैरामीटर | मापा गया व्यवहार |
| --- | --- |
| `count_only=True` | `[FastRecord] Count: 114 frames` प्रिंट करता है, कोई फ़ाइल नहीं लिखता; रिटर्न मान का `files` खाली सूची है |
| `segment=(0, 30)` | `[FastRecord] BMP mode (0, 30)` और `[FastRecord] BMP: 30 frames in ...` प्रिंट करता है; निर्देशिका में `frame_000000.bmp` ~ `frame_000029.bmp` होते हैं |
| `cleanup=False` | इस रन का अस्थायी आउटपुट उसी स्थान पर रहता है (डिफ़ॉल्ट रूप से केवल वही हटाया जाता है; साझा कैश हमेशा बने रहते हैं) |
| `overwrite=False` | जब लक्ष्य पहले से मौजूद हो तो यह `FileExistsError: target already exists: ... (pass overwrite=True to replace it)` उठाता है |
| `verbose=False` | `[record] window #1 -> ...` / `[FastRecord] ...` जैसी प्रगति पंक्तियाँ प्रिंट नहीं करता |

> नोट:
>
> - `segment` एक **BMP अनुक्रम** एक्सपोर्ट करता है (असंपीड़ित, बहुत डिस्क स्थान लेता है); इसका उपयोग फ़्रेम-दर-फ़्रेम टूलचेन से जोड़ने के लिए करें; अगर आप केवल यह जानना चाहते हैं कि "इस एनिमेशन में कितने फ़्रेम हैं", तो `count_only=True` उपयोग करें, जो सबसे तेज़ है।
> - `overwrite=False` की सुरक्षा केवल यह देखती है कि फ़ाइल मौजूद है या नहीं, सामग्री की तुलना नहीं करती — यह बैच स्क्रिप्ट में ओवरराइट रोकने के लिए बहुत उपयुक्त है।

### `record_scene(...)` (लाइव दृश्यमान-विंडो रिकॉर्डिंग)

```python
def record_scene(scene, out_path=None, *, fps=60, overwrite=True,
                 cleanup=True, verbose=True, encoder=None, crf=None,
                 preset=None, bitrate=None, threads=None,
                 vaapi_device=None) -> dict:
```

| पैरामीटर | प्रकार | डिफ़ॉल्ट | विवरण |
| --- | --- | --- | --- |
| `scene` | `Scene` क्लास / इंस्टेंस / बिना-आर्ग्युमेंट कॉलेबल | —(required) | चलाने के लिए दृश्य, तीनों रूप `fast_record_scene` जैसे ही हैं |
| `out_path` | `str \| None` | `None` → `~/Downloads/output.mp4` | आउटपुट `.mp4` फ़ाइल पाथ, ऊपर जैसा ही |
| `fps` | `int` | `60` | कैप्चर फ़्रेम दर (एक बैकग्राउंड थ्रेड इस दर पर विंडो पकड़ता है); इसी तरह केवल 60 समर्थित है |
| `overwrite` | `bool` | `True` | `fast_record_scene` जैसा ही |
| `cleanup` | `bool` | `True` | `fast_record_scene` जैसा ही |
| `verbose` | `bool` | `True` | `fast_record_scene` जैसा ही |

`fast_record_scene` से एकमात्र अंतर यह है: **विंडो दृश्यमान होनी चाहिए**; एनिमेशन वास्तविक समय में चलता है और देखते हुए एक बैकग्राउंड थ्रेड स्क्रीन पकड़ता है (अंदर से यह `win.start_record(...)` ... `win.stop_record()` है)। यह उन स्थितियों के लिए उपयुक्त है जहाँ आप किसी को दिखाते हुए रेंडर करते हैं; बैच क्लिप उत्पादन के लिए `fast_record_scene` बहुत तेज़ है।

#### उदाहरण: `record_scene`

वही एनिमेशन लाइव रिकॉर्डिंग से गुज़रता है: एक दृश्यमान विंडो खुलती है, यह वॉल क्लॉक से पूरा चलता है, और एक बैकग्राउंड थ्रेड स्क्रीन कैप्चर करके mp4 संयोजित करता है।

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class RecordSceneDemo(Scene):
    def construct(self):
        win = MLWindow(960, 540)   # एक RTM विंडो बनाएँ
        win.scene = self   # "self" नाम की manim विंडो को "win" नाम की RTM विंडो से बाइंड करें
        label = Text("record_scene = live window", font_size=38,
                     color=YELLOW).to_edge(UP)   # लाइव रिकॉर्डिंग: विंडो दृश्यमान रहती है
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # नीला वर्ग
        self.add(label)   # लेबल को दृश्य में डालें
        win.play(Create(sq), run_time=0.8)   # वर्ग बनाएँ
        win.play(sq.animate.scale(1.2), run_time=0.6)   # वर्ग को बड़ा करें
        win.play(Wait(0.5))   # 0.5s प्रतीक्षा करें
        win.close()   # RTM विंडो बंद करें


if __name__ == "__main__" and ("record_scene" in sys.argv[1:] or not sys.argv[1:]):
    record_scene(RecordSceneDemo, out_path="record_scene.mp4", fps=60, verbose=True)   # लाइव दृश्यमान-विंडो रिकॉर्डिंग: विंडो खोलें, वास्तविक समय से चलाएँ
```

यह कोड क्या करता है: दृश्य की सामग्री पहले जैसी ही है (लेबल `record_scene = live window` में बदला गया), लेकिन रिकॉर्डिंग `record_scene` से होती है — आप देखेंगे कि विंडो वास्तव में खुलती है और एनिमेशन अंत तक चलता है, कंसोल `[Record] Recording to ... at 60 fps` प्रिंट करता है, और अंत में `Captured N frames in X.Xs (... fps), encoding ...` रिपोर्ट करता है।

आउटपुट वीडियो का समय वास्तविक प्लेबैक से मेल खाता है।

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-record_scene.mp4" controls width="560"></video>

> नोट: लाइव रिकॉर्डिंग का **फ़्रेम काउंट ऑफ़लाइन रेंडरिंग से संरेखित होने की गारंटी नहीं है** — यह वॉल क्लॉक से चलता है (विंडो स्टार्टअप/फ़िनिश-अप समय सहित), और कैप्चर गति भी मशीन के प्रदर्शन से सीमित है (इस मशीन पर, लगभग 6.5 फ़्रेम/सेकंड कैप्चर मापा गया; क्लिप को वास्तविक अवधि से 60fps में पुनर्व्यवस्थित किया जाता है, इसलिए चित्र थोड़ा असमान है लेकिन लय सही है: 130 फ़्रेम / 2.17s, ऑफ़लाइन 114 फ़्रेम / 1.90s की तुलना में)।
>
> फ़्रेम-स्तरीय पुनरुत्पाद्य आउटपुट के लिए `fast_record_scene` उपयोग करें।

### `MLWindow(w, h, hidden)` (विंडो और फ़्रेम)

```python
def __init__(self, w=None, h=None, hidden=None, *, fps=None, device=None):
```

| पैरामीटर | प्रकार | डिफ़ॉल्ट | विवरण |
| --- | --- | --- | --- |
| `w` | `int` | `1920` | विंडो/फ़्रेमबफ़र चौड़ाई = RTM का "रेज़ोल्यूशन"। **केवल 1920 भर सकते हैं**: इसके अलावा कुछ भी पास करने पर `[rtm] forcing 1920x1080` प्रिंट होता है और फिर बाध्य-रूप से सुधारा जाता है |
| `h` | `int` | `1080` | विंडो/फ़्रेमबफ़र ऊँचाई, ऊपर जैसा ही |
| `hidden` | `bool \| None` | `None` → क्लास विशेषता `_hidden_default` का पालन करता है | **भर सकते हैं** `True` (छिपी विंडो के रूप में बनाएँ) / `False` / `None` (डिफ़ॉल्ट का पालन करें)। सामान्यतः सीधे पास नहीं किया जाता: `fast_record_scene(hidden=...)` इसे आपके लिए पहले ही सेट कर चुका होता है |

**लागू विनिर्देश**: फ़्रेम केवल `1920×1080` का समर्थन करता है (`MLWindow.SUPPORTED_WIDTH/HEIGHT`), और फ़्रेम दर केवल `60` का (`SUPPORTED_FPS`)। अन्य मान पास करने पर त्रुटि नहीं उठती; बल्कि उन्हें बाध्य-रूप से सुधारा जाता है और एक संकेत प्रिंट होता है — इसलिए `MLWindow(960, 540)` का `[rtm] forcing 1920x1080` प्रिंट करना **सामान्य** है और इसमें कोई बदलाव आवश्यक नहीं।

विंडो बनने के बाद, `win.scene = self` manim दृश्य को उससे बाइंड करता है, `win.play(...)` प्लेबैक चलाता है, और `win.close()` समापन करता है (जब **रिकॉर्डिंग हेल्पर द्वारा लपेटा जाता है** तो यह साथ में एन्कोडिंग भी समाप्त करता है: `record._AutoRecord` वास्तविक `MLWindow.close()` से पहले `_finish_fast_record()` / `stop_record()` चलाता है, इस पेज का `enable_fast_record` अनुभाग देखें)।

#### उदाहरण: `w` / `h` / `hidden` (गहराई से जुड़े पैरामीटरों का समूह)

दोनों क्लिप अलग-अलग विंडो पैरामीटर सेट का अनुरोध करते हैं (960×540 छिपी / 3840×2160 दृश्यमान), और आउटपुट चित्र फ़्रेम-दर-फ़्रेम समान है — आकार का अनुरोध बाध्य-रूप से सुधारा जाता है, और दृश्यता केवल यह प्रभावित करती है कि डेस्कटॉप पर विंडो खुलती है या नहीं।

```python
import sys

from real_time_manim import Scene, Square, Text, BLUE, YELLOW, UP, Create
from real_time_manim.vulkan_bind import MLWindow, Wait
from real_time_manim.record import fast_record_scene, record_scene

class MLWindowDemo(Scene):
    SIZE = "MLWindow(960, 540)"   # विंडो पैरामीटर: आकार + छिपी है या नहीं
    W, H = 960, 540   # विंडो आकार: कोई भी अन्य मान 1920x1080 में बाध्य-रूप से सुधारा जाता है

    def construct(self):
        win = MLWindow(self.W, self.H)   # एक RTM विंडो बनाएँ: "w" / "h" ठीक ये दो पैरामीटर हैं
        win.scene = self   # "self" नाम की manim विंडो को "win" नाम की RTM विंडो से बाइंड करें
        label = Text(self.SIZE, font_size=38, color=YELLOW).to_edge(UP)   # स्क्रीन पर विंडो पैरामीटरों का यह समूह दिखाएँ
        sq = Square(side_length=1.8, color=BLUE).set_fill(BLUE, 0.5).set_stroke(width=4)   # नीला वर्ग
        self.add(label)   # लेबल को दृश्य में डालें
        win.play(Create(sq), run_time=0.8)   # वर्ग बनाएँ
        win.play(sq.animate.scale(1.2), run_time=0.6)   # वर्ग को बड़ा करें
        win.play(Wait(0.5))   # 0.5s प्रतीक्षा करें
        win.close()   # RTM विंडो बंद करें


class MLWindowBig(MLWindowDemo):
    SIZE = "MLWindow(1080, 1080)"   # 4K + दृश्यमान विंडो का अनुरोध: फिर भी 1920x1080 में बाध्य-रूप से सुधारा जाता है
    W, H = 1080, 1080   # 4K आकार: केवल बाध्य-सुधार संकेत ट्रिगर करने के लिए


if __name__ == "__main__" and ("mlwindow" in sys.argv[1:] or not sys.argv[1:]):
    fast_record_scene(MLWindowDemo, out_path="mlwin_small.mp4", hidden=True, verbose=True)   # hidden=True: विंडो कभी नहीं खुलती
    fast_record_scene(MLWindowBig, out_path="mlwin_big.mp4", hidden=True, verbose=True)   # hidden=False: रेंडर करते समय विंडो खोलें
```

यह कोड क्या करता है: `MLWindowDemo` लेबल पर `MLWindow(960, 540)` का अनुरोध प्रिंट करता है, और `MLWindowBig` `MLWindow(3840, 2160)` का अनुरोध करता है; दोनों रिकॉर्डिंग एक बार `hidden=True` (कोई पॉपअप नहीं) और एक बार `hidden=False` (पॉपअप) से करते हैं।

कंसोल प्रत्येक बार एक बाध्य-सुधार संकेत प्रिंट करता है; वीडियो में दोनों क्लिप लेबल टेक्स्ट के अलावा पूरी तरह समान हैं: 540p का अनुरोध 1080p पाता है, 4K का अनुरोध भी 1080p पाता है, और विंडो खुलती है या नहीं इससे चित्र प्रभावित नहीं होता।

<video src="../../../en_US/01-Scenes-and-Cameras/Configuration/assets/RTM output/05-RTM-Record-and-Window-Options-mlwindow-540.mp4" controls width="560"></video>

> नोट:
>
> - रेज़ोल्यूशन ट्यून करने की कोशिश बंद करें — RTM में केवल एकल 1920×1080@60 आउटपुट है (स्रोत में `SUPPORTED_WIDTH/HEIGHT/FPS` के रूप में हार्ड-कोडेड, कारण यह है कि छोटी विंडो रेज़ोल्यूशन-संबंधी बग छिपा देती हैं)। अगर आपको कम रेज़ोल्यूशन चाहिए, तो रेंडर के बाद ffmpeg से डाउनस्केल करें।
> - `hidden=False` के साथ विंडो फ़ोकस चुरा लेती है, और रिकॉर्डिंग के बाद स्वचालित रूप से बंद हो जाती है।

### `MLWindow.set_post(...)` (ब्लूम / टोनमैप)

```python
def set_post(self, enabled=True, *, bloom=None, threshold=None, knee=None,
             exposure=None, radius=None, tonemap=None)
```

इस विंडो के लिए नेटिव पोस्ट पास चालू करता है। सब कुछ वैकल्पिक है; जिस पैरामीटर को
आप छोड़ देते हैं वह अपना वर्तमान मान रखता है।

| पैरामीटर | प्रकार | डिफ़ॉल्ट | विवरण |
| --- | --- | --- | --- |
| `enabled` | `bool` | `True` | `False` कॉपी और हर पोस्ट पास छोड़ देता है; तब चित्र बिल्कुल नो-पोस्ट पाथ जैसा होता है |
| `bloom` | `float` | `0.6` | कितना धुँधला हाइलाइट जोड़ा जाता है (`0` ग्लो अक्षम करता है) |
| `threshold` | `float` | `0.82` | वह लूमा जिससे ऊपर पिक्सेल ब्राइट पास में जाता है |
| `knee` | `float` | `0.12` | `threshold` के आसपास सॉफ़्ट-नी चौड़ाई |
| `exposure` | `float` | `1.0` | टोन कर्व से पहले गुणक |
| `radius` | `float` | `1.6` | हाफ़-रेज़ोल्यूशन टेक्सेल में ब्लर त्रिज्या |
| `tonemap` | `str` | `"none"` | `"none"`, `"aces"` या `"reinhard"` |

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

नोट:

- यह पास दृश्य के हल होने के बाद और readback/present से पहले चलता है, इसलिए `win.screenshot(...)`, `fast_record_scene` और `record_scene` सभी इसे शामिल करते हैं।
- `set_post(bloom=0, tonemap="none")` पोस्ट बंद छोड़ने के पिक्सेल-समान है।
- `tonemap="aces"` एक वास्तविक ग्रेड है (सफ़ेद 255 लगभग ~204 हो जाता है और मिडटोन उठते हैं)। पहले से चमकीले दृश्य पर उपयोग करते समय `exposure` से क्षतिपूर्ति करें; `"none"` आधार छवि को अछूता रखता है और केवल ग्लो जोड़ता है।
- लागत एक फ़ुल-रेज़ोल्यूशन कॉपी और क्वार्टर-रेज़ोल्यूशन पास हैं; 1080p पर मापा गया यह फ़्रेम-टाइम शोर के भीतर रहता है।
- कोड के बिना: `RTM_POST=1` (या `RTM_POST=aces`) इसे हर विंडो के लिए सक्षम करता है; `RTM_POST_BLOOM`, `RTM_POST_THRESHOLD`, `RTM_POST_KNEE`, `RTM_POST_EXPOSURE`, `RTM_POST_RADIUS` और `RTM_POST_TONEMAP` मानों को ओवरराइड करते हैं।

### `MLWindow.enable_fast_record(...)` (निम्न-स्तरीय रिकॉर्डिंग प्रवेश बिंदु)

```python
def enable_fast_record(self, path, fps=60, segment=None, hidden=True, count_only=False):
```

| पैरामीटर | प्रकार | डिफ़ॉल्ट | विवरण |
| --- | --- | --- | --- |
| `path` | `str` | —(required) | MP4 आउटपुट पाथ (पाइप मोड), या `segment` मोड में BMP फ़्रेम निर्देशिका |
| `fps` | `int` | `60` | फ़्रेम दर; 60 के अलावा कुछ भी `SUPPORTED_FPS` में बाध्य किया जाता है और संकेत प्रिंट होता है |
| `segment` | `tuple \| None` | `None` | `(start_frame, end_frame)` → BMP निर्देशिका मोड |
| `hidden` | `bool` | `True` | विंडो छिपाएँ (win32 पर `ShowWindow(SW_HIDE)`) |
| `count_only` | `bool` | `False` | केवल फ़्रेम गिनें: कोई कैप्चर नहीं, कोई GPU रेंडरिंग नहीं |

`fast_record_scene` के अंदर `MLWindow` बनाने के बाद ठीक यही कॉल किया जाता है; **एन्कोडिंग फ़िनिश-अप उस `close` से होता है जिसे `fast_record_scene` / `record_scene` द्वारा इंस्टॉल किया गया `record._AutoRecord` लपेटता है, जो पहले `_finish_fast_record()` (या `stop_record()`) कॉल करता है, और फिर वास्तविक `MLWindow.close()` निष्पादित करता है** (`record.py:181-186`, `window/recording.py:217-221`)।

रोज़मर्रा के उपयोग के लिए `fast_record_scene` पर्याप्त है; इस परत का उपयोग केवल तब करें जब आपको विंडो को सीधे नियंत्रित करना हो। लाइव रिकॉर्डिंग का निम्न-स्तरीय समकक्ष `win.start_record(path, fps=60)` ... `win.stop_record()` है (यही जोड़ी `record_scene` उपयोग करता है)।

इस अनुभाग में कोई क्लिप नहीं है: इसके प्रत्येक पैरामीटर का नाम और अर्थ `fast_record_scene` जैसा ही है, और स्क्रीन पर प्रभाव ऊपर के संबंधित उदाहरणों में है।

> नोट: इस परत का सीधे उपयोग करने का अर्थ है कि फ़िनिश-अप की ज़िम्मेदारी आपकी है — `MLWindow.close()` स्वयं **कोई रिकॉर्डिंग-एन्कोडिंग फ़िनिश-अप नहीं करता**, और **`enable_fast_record(...)` + `win.close()` को हाथ से कॉल करने से फ़िनिश-अप नहीं होता**; आपको आंतरिक `win._finish_fast_record()` कॉल करना होगा (आंतरिक API, सामान्य दृश्यों में आवश्यक नहीं)। अगर आप इसे भूल जाते हैं (`fast_record_scene` से जाते समय इसका अर्थ है `win.close()` भूलना) तो ffmpeg पाइप बंद नहीं होता, और वीडियो अधूरा रहता है / मौजूद ही नहीं होता।
>
> साथ ही, `segment` मोड में लिखे गए BMP फ़ाइल नाम `frame_000000.bmp` से शुरू होते हैं; आवश्यकतानुसार उन्हें सॉर्ट करें।

**सारांश**: क्लिप बनाने के लिए तीन चीज़ें हैं — दृश्य को `fast_record_scene` को पास करें (या यदि दृश्यमान विंडो चाहिए तो `record_scene`), फ़ाइल को `out_path` में दें, और फ़्रेम को `MLWindow` के 1920×1080 के रूप में पहचानें; फ़्रेम दर केवल 60 है, और बाकी हर `config`/कमांड-लाइन आदत छोड़नी होगी।

पृष्ठभूमि रंग ही एकमात्र वायर्ड-अप config कुंजी है, देखें [01-गुणवत्ता-और-आउटपुट](01-गुणवत्ता-और-आउटपुट.md)।

क्लिप स्थिति: `scene_forms` 342 फ़्रेम / 5.70s, `out_path` 114 फ़्रेम / 1.90s, `fps` 228 फ़्रेम / 3.80s, `mlwindow` 228 फ़्रेम / 3.80s फ़्रेम-दर-फ़्रेम संरेखित; `record_scene` 130 फ़्रेम / 2.17s।

---

इन्हें भी देखें: [01-गुणवत्ता-और-आउटपुट](01-गुणवत्ता-और-आउटपुट.md) | [03-पाथ-और-विंडो](03-पथ-और-विंडो.md) | [04-ManimCE-CLI-चीट-शीट](04-ManimCE-CLI-चीट-शीट-RTM-द्वारा-समर्थित-नहीं.md)