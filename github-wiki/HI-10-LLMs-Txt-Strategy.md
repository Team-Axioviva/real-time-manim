> [English](10-LLMs-Txt-Strategy) · [简体中文](ZH-10-LLMs-Txt-Strategy) · [繁體中文](TW-10-LLMs-Txt-Strategy) · [日本語](JA-10-LLMs-Txt-Strategy) · [한국어](KO-10-LLMs-Txt-Strategy) · **हिन्दी** · [Español](ES-10-LLMs-Txt-Strategy) · [Português](PT-10-LLMs-Txt-Strategy) · [Français](FR-10-LLMs-Txt-Strategy) · [Deutsch](DE-10-LLMs-Txt-Strategy) · [Русский](RU-10-LLMs-Txt-Strategy)

> यह पृष्ठ `llms.txt` के पुराने संस्करण (37–48 पंक्तियाँ) का वर्णन करता है। अब यह 66 पंक्तियाँ है, और `llms-full.txt` तथा `python -m real_time_manim` जुड़ चुके हैं; अंग्रेज़ी [English](10-LLMs-Txt-Strategy) और सोर्स ट्री मान्य हैं।

# 10 llms.txt की रणनीति

`llms.txt` 37 पंक्तियाँ, 3 KB। इसे लिखते वक़्त जिस परीक्षा से गुज़ारा गया है वह सीधी है: **सिर्फ़ यही फ़ाइल पढ़ने वाला agent उससे अलग कोड लिखे जो कुछ भी नहीं पढ़ता।** यह पृष्ठ फ़ाइल को पंक्ति-दर-पंक्ति खोलता है, ताकि दिख जाए कि असल में कौन-सा तजुर्बे आगे थमे गए हैं।

## सारांश, हर क्लॉज़ अलग

blockquote एक ही वाक्य है, भीतर छह तथ्य। हर क्लॉज़ इसलिए मौजूद है कि उसके बिना किसी agent ने ग़लत कोड लिखा था।

| `llms.txt` का क्लॉज़ | पढ़ने पर agent क्या करता है | क्या बचाता है |
| --- | --- | --- |
| "drives ManimCE's own Mobject/Animation model" | RTM-विशेष बराबर-चीज़ें ढूँढने के बजाय ManimCE की आकृतियाँ/एनिमेशन/रंग सीधे इस्तेमाल करता है | API गढ़ लेना, या RTM को अपने शब्दकोश वाला fork समझना |
| "live 1920x1080@60 window" | resolution या frame rate माँगना छोड़ देता है | `MLWindow(960, 540)` लिखकर `[rtm] forcing 1920x1080` से टकराना |
| "1.9–2.8x faster MP4 recording" | रिकॉर्डिंग को सामान्य रास्ता मानता है, वादा नहीं सीमा उद्धृत करता है | "10× तेज़" ठोकना, या महँगा लगेगा कहकर रिकॉर्डर टालना |
| "O(1) frame seeking" | एक फ़्रेम चाहिए तो `FrameServer` उठाता है, पूरी फ़िल्म रेंडर नहीं करता | 240वें फ़्रेम देखने के लिए 300 फ़्रेम बनाना |
| "MathTex via an in-process Typst backend" | LaTeX इंस्टॉल किए बिना `MathTex` लिखता है, और जानता है कि `Tex` को अभी भी चाहिए | TeX Live न वाले मशीन पर गणित ही न लिखना |
| "A Python library (no manim CLI); import `real_time_manim`, never `import manim` first" | स्क्रिप्ट से `fast_record_scene(...)` बुलाता है; सबसे पहले RTM import करता है | shell में `manim` चलाना, या पहले `manim` import करके class identity बाँटना |

उसके बाद की दो वाक्य-जोड़ियाँ तथ्य नहीं, रास्ता-बताना हैं: तीनों दस्तावेज़ों में से आगे कौन खोलना, तरजीह-नियम (**source tree > `RTM-Wiki/zh_CN/` > अनुवाद**), और bug कहाँ दर्ज होगा (एक न्यूनतम चलने-योग्य `Scene` वाला issue; wiki की ग़लती issue नहीं, PR)।

## agent क्या लेकर चलता है

एक बार पढ़ने के बाद — मैनुअल का एक पृष्ठ भी खोलने से पहले — उसके पास ये दस बर्ताव हो जाते हैं:

1. **import का क्रम** — पहले `import real_time_manim`; पहले `import manim` चुपचाप भीतरी प्रति को बदल देता है।
2. **CLI नहीं** — प्रवेश-बिंदु फलन हैं: `fast_record_scene`, `record_scene`, `FrameServer`, `FramePreview`, `MLWindow`, `Timeline`।
3. **दृश्य का ढाँचा** — `MLWindow(...)` → `win.scene = self` → `win.play(...)` → `win.close()`; आख़िरी दो अनिवार्य, `atexit` सिर्फ़ सहारा है।
4. **आउटपुट जमा** — 1920×1080 @ 60 fps; दूसरा कुछ माँगो तो सुधार-सूचना के साथ ठीक होगा।
5. **दो रिकॉर्डर, दो अलग अनुबन्ध** — `fast_record_scene` छिपी विंडो, फ़्रेम-सटीक; `record_scene` विंडो दिखाकर असली-समय सैंपल।
6. **टिकियाँ सस्ती हैं** — `FrameServer.save_frame(t, path)` ~10 ms में एक पल रेंडर कर देता है; `FramePreview` scrubbing के लिए, export के लिए नहीं।
7. **LaTeX बिना गणित** — `MathTex` भीतरी Typst रास्ते से; `Tex` को TeX इंस्टॉल अभी भी चाहिए।
8. **ffmpeg अनिवार्य** — वीडियो के लिए, और पैक नहीं किया गया।
9. **प्रति प्रक्रिया एक विंडो** — समानांतरता `jobs=N` (प्रक्रियाएँ) है, threads नहीं।
10. **आगे कहाँ देखना** — प्रतिबंधों और फ़ाइल-नक्शे के लिए `RTM-Wiki/agent/README.md`, फिर एक डोमेन फ़ाइल, फिर कोड।

पहले नौ वे गड्ढे हैं जो न पढ़ने पर 200 पंक्तियों की traceback से सीखने पड़ते हैं; दसवाँ समझाता है कि फ़ाइल मैनुअल नहीं, अनुक्रमणिका है।

## बीस पंक्तियाँ

हर पंक्ति `- [शीर्षक](पथ): संज्ञा-पद` है। संज्ञा-पद **भीतर क्या है मेन्यू** है, वाक्य नहीं — इतना कि तय हो सके कि एक fetch वसूल है या नहीं।

| # | अनुभाग | प्रविष्टि | कहाँ | agent को क्या मिलता है |
| ---: | --- | --- | --- | --- |
| 1 | Documentation | agent wiki (यहीं से) | `RTM-Wiki/agent/README.md` | तथ्य, कड़े प्रतिबंध, प्रवेश-बिंदु, फ़ाइल नक्शा, पढ़ने का क्रम |
| 2 | Documentation | Runtime | `RTM-Wiki/agent/runtime.md` | इंस्टॉल, `MLWindow`, रिकॉर्डर, `Timeline` |
| 3 | Documentation | दृश्य और कैमरे | `RTM-Wiki/agent/scene-camera.md` | दृश्य जीवन-चक्र, `play`/`wait`, कैमरे, config |
| 4 | Documentation | नुस्खे और नमूने | `RTM-Wiki/agent/patterns.md` | चलाने-योग्य `construct()` ढाँचे |
| 5 | Documentation | शैली-विनिर्देश | `RTM-Wiki/agent/style.md` | नापे गए 3b1b मान और पीछे की संपादन-योग्य तालिका |
| 6 | Documentation | गड्ढे और त्रुटि-सूची | `RTM-Wiki/agent/gotchas.md` | त्रुटि → कारण → हल |
| 7 | Documentation | मनुष्य-मैनुअल (zh_CN) | `RTM-Wiki/zh_CN/README.md` | 144 पृष्ठ; तथ्यों का मूल |
| 8 | Documentation | मनुष्य-मैनुअल (en_US) | `RTM-Wiki/en_US/README.md` | वही मैनुअल अंग्रेज़ी में |
| 9 | Documentation | source-स्तरीय सैर | यही GitHub wiki | आंतरिकी की 10 अध्यायों की सैर |
| 10 | Getting Started | इंस्टॉलेशन | `RTM-Wiki/en_US/00-Getting-Started/01-Installation.md` | pip, MoltenVK, ffmpeg, Typst extra |
| 11 | Getting Started | शीघ्रारंभ | `…/02-Quickstart.md` | पहला दृश्य, लाइव विंडो, पहला MP4 |
| 12 | Getting Started | रिकॉर्डिंग के तरीके | `…/03-Recording-Methods.md` | fast बनाम live, `FrameServer`, `FramePreview` |
| 13 | Getting Started | ManimCE उपयोगकर्ता मार्गदर्शिका | `…/04-ManimCE-Users-Guide.md` | पुराना manim कोड ट्रांसप्लान्ट करना |
| 14 | Getting Started | ManimGL उपयोगकर्ता मार्गदर्शिका | `…/05-ManimGL-Users-Guide.md` | ManimGL से स्थानांतरण |
| 15 | Building Videos | शीघ्रारंभ | `…/02-Quickstart.md` | मानक ढाँचा, दोबारा |
| 16 | Building Videos | नुस्खे और नमूने | `RTM-Wiki/agent/patterns.md` | ढाँचे, दोबारा |
| 17 | Building Videos | दृश्य और कैमरे | `RTM-Wiki/agent/scene-camera.md` | play व्याकरण, sections, subcaptions |
| 18 | Building Videos | MP4 में रिकॉर्ड | `RTM-Wiki/agent/runtime.md` | execution modes और रिकॉर्डर APIs |
| 19 | Reporting Issues | issue साँचे | `.github/ISSUE_TEMPLATE/` | पाँच साँचे; सही चुनो और पूरा भरो |
| 20 | Reporting Issues | agent हेतु issue मार्गदर्शन | `AGENTS.md` | न्यूनतम पुनरुत्पादन, वातावरण-जानकारी, `gh` कमांड |

दो जान-बूझकर दोहरावियाँ: `Quickstart`, `patterns` और `scene-camera` "Getting Started"/"Documentation" और "Building Videos" दोनों नीचे दिखती हैं। यह फ़ाइल ऊपर से पढ़ी नहीं, काम मिलाकर खोली जाती है — इसलिए एक ही गंतव्य उस काम के नीचे भी आ सकता है जिसका जवाब है।

## जिस शैली में लिखा है

- **पहले गड्ढा, फिर फ़ीचर।** जो एकमात्र क्लॉज़ मनाही के रूप में लिखा है, वही चुपचाप बर्ताव बिगाड़ने वाला है: *"never `import manim` first"*।
- **विशेषण नहीं, अंक।** `1.9–2.8x`, `1920x1080@60`, `O(1)` — सीमा, "बहुत तेज़" नहीं।
- **कोलॉन के बाद संज्ञा-पद।** `recording methods: fast_record_scene vs record_scene, FrameServer, FramePreview` मेन्यू है; वाक्य मैनुअल में लिखे जाते हैं।
- **कार्यों का imperative रूप।** "Start with the agent-facing condensed reference", "pick the right one and fill it fully"।
- **हर पंक्ति एक खुलने-योग्य गंतव्य पर ठहरती है।** कोई प्रविष्टि ऐसा कुछ नहीं बताती जो पाठक एक fetch में न खोल सके।
- **एक ही मसौदा।** agent-हेतु दस्तावेज़ सिर्फ़ अंग्रेज़ी में, इसलिए सच रखने लायक एक ही वाक्य है।

## जो जान-बूझकर नहीं डाला

- **API सिग्नेचर और पैरामीटर-तालिकाएँ** — `RTM-Wiki/agent/*.md` का काम; यहाँ नकल करने पर दूसरा, रेंगता हुआ तथ्य-स्रोत बन जाता है।
- **144-पृष्ठ मैनुअल का पृष्ठ-दर-पृष्ठ सारांश** — वह मैनुअल की अपनी विषय-सूची है।
- **परिवर्तन-सूची, बेंचमार्क, प्रचार-बाज़ी** — इनमें से कुछ भी agent के लिखे कोड को नहीं बदलता।
- **अनुवाद** — रख-रखाव एक ही मसौदे का।

## रखरखाव: सारांश को कोड के साथ जमा रखना

कोई जनरेटर नहीं, कोई CI जाँच नहीं। फ़ाइल का हर पथ खुलना चाहिए (टूटा लिंक बिना अनुक्रमणिका से भी बुरा, क्योंकि agent फिर अंदाज़ पर गिरता है), पर **वाक्य** पुराने पड़ सकते हैं: Linux बैकएंड आने पर सारांश में अभी भी "Windows 10+/macOS" लिखा था, जब तक किसी ने पढ़कर ठीक नहीं किया। असल में एक ही रखरखाव-नियम मायने रखता है — **platform-matrix, प्रवेश-बिंदु या कड़े प्रतिबंध बदलें तो सारांश उसी commit में बदले।**

पेज जोड़ना एक पंक्ति जोड़ना है; नाम बदलना उसी पंक्ति को उसी commit में सुधारना है। फ़ाइल का और कुछ नहीं हिलता।

## सीमाएँ

- यह अनुक्रमणिका है, विनिर्देश नहीं: `llms.txt` और `real_time_manim/` में टकराहो तो कोड सही।
- यह मानता है कि मॉडल लिंक फॉलो करेगा; फ़ाइल न लाद सकने वाले मॉडल तक सिर्फ़ सारांश पहुँचता है — इसलिए सबसे पहले टूटने वाले छह तथ्य सारांश में ही रखे गए।
- अनुभाग-नाम इसी भंडार की शक्ल (एक पैकेज, एक मैनुअल, एक सार-संदर्भ) के कपड़े हैं; दूसरे प्रोजेक्ट को शीर्षक नहीं, आईडिया कপি करना चाहिए।

> जिस सार-संदर्भ तक यह रास्ता दिखाता है, वह [02 रनटाइम मॉडल](HI-02-Runtime-Model) में खुलता है; नाम लिए गए रिकॉर्डिंग-अनुबंध [06 रिकॉर्डिंग और समानांतरता](HI-06-Recording) में।
