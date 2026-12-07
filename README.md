# arabic-rtl-kit · عُدّة العربية RTL

[English](#english) · [العربية](#العربية)

---

## العربية

<div dir="rtl">

أداة مفتوحة المصدر تفحص النص العربي في الملفات وتصلح أخطاءه الشائعة قبل التسليم:

- علامات الترقيم اللاتينية بعد كلمة عربية (`,` `?` `;` بدل `،` `؟` `؛`)
- المسافة قبل علامة الترقيم
- حروف «أشكال العرض» المنسوخة من PDF، التي تُفسد البحث والفرز
- التطويل (الكشيدة) المستخدم لمطّ الكلمات
- صفحات HTML العربية بلا `dir="rtl"` أو `lang="ar"`، ونص عربي داخل `dir="ltr"`
- فقرات Word العربية بلا اتجاه من اليمين لليسار، ومقاطع بلا `rtl` أو بلا خط عربي

### التثبيت

```bash
pip install git+https://github.com/mudabbir-ai/arabic-rtl-kit
```

### الاستخدام

```bash
arabic-rtl-kit check report.docx index.html notes.txt   # تقرير بالمشكلات
arabic-rtl-kit check page.html --json                     # مخرجات JSON
arabic-rtl-kit fix notes.txt -o notes-fixed.txt           # إصلاح ملف نصي
arabic-rtl-kit rules                                      # قائمة القواعد
```

رمز الخروج `1` عند وجود أخطاء، فتصلح الأداة للاستخدام في CI. غيّر ذلك بـ `--fail-on warning|never`.

### ما لا تفعله النسخة 0.1

- لا تعدّل ملفات Word أو HTML، بل تفحصها فقط (الإصلاح للملفات النصية).
- لا تفحص PDF والصور بعد. هذا ضمن خارطة الطريق.

### ساهم معنا

المساهمات مرحّب بها بالعربية والإنجليزية. ابدأ بملف [CONTRIBUTING.md](CONTRIBUTING.md) والمهام الموسومة `good first issue`.

</div>

---

## English

Open-source checks and fixes for Arabic right-to-left text in plain text, HTML and Word (.docx) files.
Standard library only, Python 3.10+.

| Rule | Checks |
|---|---|
| AR001 | Latin `,` `?` `;` after Arabic text (use `،` `؟` `؛`) |
| AR002 | Space before a punctuation mark |
| AR003 | Arabic presentation forms (text copied from PDFs) |
| AR004 | Repeated tatweel used for stretching |
| AR005 | Arabic without RTL direction (HTML `dir`/`lang`, Word `bidi`/`rtl`) |
| AR006 | Arabic Word run without a complex-script font |

```bash
pip install git+https://github.com/mudabbir-ai/arabic-rtl-kit
arabic-rtl-kit check report.docx index.html --json
arabic-rtl-kit fix notes.txt -o notes-fixed.txt
```

```python
from arabic_rtl_kit import check_text, fix_text
fix_text("كيف حالك? بخير , شكرا")  # -> "كيف حالك؟ بخير، شكرا"
```

Numbers (`1,250.50`) and punctuation after Latin words are left alone.

### Roadmap

PDF text checks · fixing .docx and HTML in place · mixed-direction number checks · a GitHub Action · a VS Code extension.

### License

MIT. Maintained by Mudabbir · مُدبِّر.
