> [English](Home) · [简体中文](ZH-Home) · [繁體中文](TW-Home) · [日本語](JA-Home) · [한국어](KO-Home) · **हिन्दी** · [Español](ES-Home) · [Português](PT-Home) · [Français](FR-Home) · [Deutsch](DE-Home) · [Русский](RU-Home)

> यह पृष्ठ अनुवाद है; अंग्रेज़ी [English](Home) और सोर्स ट्री मान्य हैं।

# RTM कैसे काम करता है

RTM (`real-time-manim`) एक **Vulkan-त्वरित, रियल-टाइम रेंडरिंग बैकएंड है ManimCE के लिए** — Manim का fork नहीं। यह ManimCE का अपना `Mobject` / `Animation` डेटा मॉडल रखता है और सिर्फ़ वह परत बदलता है जो दृश्य को स्क्रीन पर लाती है।

मुख्य मार्ग:

```text
construct()
   │  win.play(...) / self.add(...)
   ▼
Timeline (वैश्विक, किसी भी फ़्रेम पर सीधे जाना जा सकता है)
   │  evaluate(t)
   ▼
MLWindow.sync(scene)
   │  कैमरा / पृष्ठभूमि / ड्रॉ क्रम / mesh
   ▼
native command list (AddRect / AddPolygon / AddImageQuad / AddMesh...)
   │  Render_DrawScene → vertex buffers
   ▼
Vulkan render pass
   │  mesh → painter → images → post
   ▼
swapchain → present / readback → ffmpeg / PNG
```

## अध्याय

| अध्याय | किस बारे में |
| --- | --- |
| [01 अवलोकन और वास्तुकला](HI-01-Overview) | RTM बनाम ManimCE, घटक, execution modes, कोड नक्शा |
| [02 रनटाइम मॉडल](HI-02-Runtime-Model) | `Scene` का जीवन-चक्र, `MLWindow`, `play()`, scheduling mode |
| [03 टाइमलाइन और फ़्रेम एड्रेसिंग](HI-03-Timeline) | `Timeline`, `begin/evaluate/finalize`, किसी भी फ़्रेम पर O(1) पहुँच |
| [04 ड्रॉ क्यू और क्रम](HI-04-Paint-Pipeline) | CE का ड्रॉ क्रम, `z_index`, 3D गहराई, static परत, command list |
| [05 नेटिव Vulkan परत](HI-05-Native-Layer) | swapchain, MSAA, native pipelines, गहराई, post, readback |
| [06 रिकॉर्डिंग और समानांतरता](HI-06-Recording) | fast record, `FrameServer`, ffmpeg pipe, `jobs=N`, `prepare()` |
| [07 mesh और 3D](HI-07-Mesh-And-3D) | `MeshBatch`, `MeshMobject`, indexed meshes, प्रकाश, painter गहराई |
| [08 कैश, प्रदर्शन और सीमाएँ](HI-08-Caching-and-Limits) | कैश की परतें, प्रदर्शन मॉडल, कड़े प्रतिबंध, निदान |
| [09 दृश्य-प्रकारवार प्रदर्शन](HI-09-Performance) | हर वर्कलोड पर नापी गई रेंडरर तेज़ी, अनुकूलन से पहले/बाद, विधि |
| [10 llms.txt की रणनीति](HI-10-LLMs-Txt-Strategy) | वह अकेली फ़ाइल जो मॉडल के लिए लिखी गई: संरचना, नियम, रखरखाव, और यह दूसरा मैनुअल क्यों नहीं है |

## ज़रूरी तथ्य

- **डेटा मॉडल ManimCE है**: RTM सिर्फ़ `setup()` / `construct()` / `tear_down()` बुलाता है, `Scene.render()` को कभी नहीं चलाता।
- **आउटपुट 1920×1080@60 पर स्थिर**, प्रति प्रक्रिया एक `MLWindow`।
- **दृश्य एड्रेस-योग्य हैं**: `FrameServer` एक बार `construct()` चलाता है, फिर `render_frame(t)` O(1) है।
- **रिकॉर्डिंग उसी रेंडर पथ को साझा करती है**: `fast_record_scene` बस readback के पिक्सेल ffmpeg को थमाता है।
- **स्रोत ही दस्तावेज़ है**: हर अध्याय के अंत में ज़रूरी फ़ाइलें दी हैं; शक हो तो कोड पढ़ें।

> इंस्टॉल: `pip install -U real-time-manim`। macOS पर अलग से `brew install molten-vk`; रिकॉर्डिंग के लिए `ffmpeg` चाहिए।
