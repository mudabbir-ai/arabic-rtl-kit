# arabic-rtl-kit · عُدّة العربية RTL

[English](#english) · [العربية](#العربية)

---

## العربية

<div dir="rtl">

أداة مفتوحة المصدر تفحص النص العربي في الملفات وفق قواعد محددة، وتصلح أخطاءه الشائعة قبل التسليم. هي فاحص لقواعد بعينها، لا مدقق شامل لاتجاه النص:

- علامات الترقيم اللاتينية بعد كلمة عربية (`,` `?` `;` بدل `،` `؟` `؛`)
- المسافة قبل علامة الترقيم، وغيابها بعدها بين كلمتين عربيتين
- حروف «أشكال العرض» المنسوخة من PDF، التي تُفسد البحث والفرز
- التطويل (الكشيدة) المكرر لمطّ الكلمات، بعد حرف عربي فقط (التطويل المنفصل عن الحروف يُترك كما هو)
- صفحات HTML العربية بلا `dir="rtl"` أو `dir="auto"` (على `<html>` أو `<body>`) أو بلا لغة الصفحة (`ar` أو `fa` أو `ur` وغيرها)، ونص عربي داخل `dir="ltr"` أو في صفحة إنجليزية بلا اتجاه
- فقرات Word العربية بلا اتجاه من اليمين إلى اليسار، ومقاطع بلا `rtl` أو بلا خط للنصوص المركّبة (Complex Script)، مع مراعاة الأنماط والإعدادات الافتراضية
- خلايا ملفات CSV، كل خلية على حدة

تحمي الأداة الروابط (بأي حالة أحرف) وعناوين البريد والكود والأرقام، ومنها الأرقام الهندية مثل ٣,٥. وفي ملفات `.md` تقرأ الأداة البنية وفق قواعد CommonMark، وتُترك كما هي: كتل الكود المسيّجة (`` ``` `` و`~~~`، ولو داخل قائمة أو اقتباس؛ وتنتهي الكتلة بانتهاء القائمة أو الاقتباس الذي يحويها، ولا يُغلقها إلا سطر في مستواها بلا علامة قائمة وبإزاحة لا تزيد على ثلاثة أعمدة)، والكود المزاح بأربعة أعمدة أو أكثر بعد إزاحة القائمة (Tab يُحسب حتى مضاعف 4 التالي)، وكتل HTML (`<pre>` و`<script>` و`<style>` و`<textarea>` والتعليقات و`<?…?>` و`<!DOCTYPE…>` و`<![CDATA[…]]>` حتى نهايتها، وغيرها حتى أول سطر فارغ)، وتعريفات الروابط المرجعية، وكل فقرة فيها كود أو أقواس مربعة [ ] أو رابط أو وسم HTML (وكل بند من القائمة فقرة مستقلة). هذه كلها لا تُفحص ولا تُصلح احتياطًا. أما نص العناوين والقوائم والاقتباسات والجداول فيُفحص ويُصلح. وعند الالتباس تُترك الفقرة كما هي: Tab في إزاحة بند قائمة يحمي فقرته، وبند قائمة يحوي اقتباسًا (`- > …`) أو كتلة HTML (ولو انتهت في السطر نفسه) يحمي ما بعده حتى أول سطر فارغ، ووسم نهاية HTML يقع خارج البند (سطر وسم كامل، لا `-->`) يبدأ كتلة HTML جديدة تمتد حتى أول سطر فارغ، وكتلة HTML من نوع `<div>` تنتهي بانتهاء بندها. وتبقى تركيبات نادرة غير مألوفة قد تُقرأ بخلاف CommonMark، وهي موثّقة في «قيود معروفة» في CHANGELOG.

### التثبيت

يتطلب Python 3.10 أو أحدث، ولا يحتاج أي مكتبة إضافية.

```bash
pip install git+https://github.com/mudabbir-ai/arabic-rtl-kit
```

### الاستخدام

```bash
arabic-rtl-kit check report.docx index.html data.csv notes.txt   # تقرير بالمشكلات
arabic-rtl-kit check page.html --json                              # مخرجات JSON
arabic-rtl-kit fix notes.txt -o notes-fixed.txt                    # إصلاح ملف نصي
arabic-rtl-kit rules                                               # قائمة القواعد
```

رموز الخروج: `0` لا مشكلات بمستوى `--fail-on` أو أعلى (قد توجد ملاحظات أدنى منه)، و`1` توجد مشكلات بهذا المستوى (الافتراضي `error`)، فتصلح الأداة للاستخدام في CI. و`2` يعني أن ملفًا لم يُفحص (غير موجود، أو تالف، أو ليس UTF-8، أو ملف ثنائي فيه محارف تحكم، أو ملف Word بغير ترميز UTF-8، أو متداخل بعمق مفرط)، مع رسالة `INPUT ERROR` واضحة، وتُفحص بقية الملفات.

أمر `fix` يعمل على ملفات `.txt` و`.md` فقط، ويضيف مسافة بعد النقطة بين حرفين عربيين، فتصبح الاختصارات المكتوبة بلا مسافة (`د.محمد`) `د. محمد`؛ راجع ملاحظات AR007 أولًا إن كان أسلوبك مختلفًا. ولا يكتب الأمر فوق أي ملف موجود، ويرفض أن يكون الملف الناتج هو الأصل نفسه، ويحافظ على نهايات الأسطر وعلامة BOM. وتطبيقه مرة ثانية لا يغيّر شيئًا، ولا يغيّر إلا ما يظهر في تقرير `check`.

إذا كان التقرير سيُنشر في سجلات CI مشتركة فاستخدم `--no-snippets` لإخفاء مقتطفات النص. ويتوقف التقرير بعد 1000 ملاحظة في الملف الواحد، ويُعدّ الفحص عندها غير مكتمل فيعيد رمز الخروج `1` دائمًا، حتى مع `--fail-on never`. والملف الفارغ يمر دون ملاحظات.

### ما لا تفعله النسخة 0.1

- لا تعدّل ملفات Word أو HTML أو CSV، بل تفحصها فقط.
- لا تفحص PDF والصور بعد. هذا ضمن خارطة الطريق.

### ساهم معنا

المساهمات مرحّب بها بالعربية والإنجليزية. ابدأ بملف [CONTRIBUTING.md](CONTRIBUTING.md) والمهام الموسومة `good first issue`.

</div>

---

## English

Open-source, rule-based checks and fixes for Arabic right-to-left text in plain text, Markdown, CSV, HTML and Word (.docx) files. It checks the specific rules below; it is not a complete bidi validator.
Standard library only, Python 3.10+.

| Rule | Checks |
|---|---|
| AR001 | Latin `,` `?` `;` after Arabic text (use `،` `؟` `؛`) |
| AR002 | Space before a punctuation mark |
| AR003 | Arabic presentation forms (text copied from PDFs); word ligatures such as ﷺ are allowed |
| AR004 | Repeated tatweel used for stretching |
| AR005 | Arabic without RTL direction (HTML `dir="rtl"`/`"auto"` on `<body>` or `<html>` — `<body>` wins, an Arabic-script `lang` such as `ar`, `fa`, `ur`; Arabic blocks in LTR pages; Word `bidi`/`rtl`, including the style chain, the default paragraph style and document defaults, honouring `w:val="0"`) |
| AR006 | Arabic Word run without a complex-script (cs) font |
| AR007 | No space after punctuation between two Arabic words |
| AR000 | Check incomplete: stopped after 1,000 findings in one file (an error, so CI never passes on a partial check) |

```bash
pip install git+https://github.com/mudabbir-ai/arabic-rtl-kit
arabic-rtl-kit check report.docx index.html data.csv --json
arabic-rtl-kit fix notes.txt -o notes-fixed.txt
```

```python
from arabic_rtl_kit import check_text, fix_text
fix_text("كيف حالك? بخير , شكرا")  # -> "كيف حالك؟ بخير، شكرا"
```

Left alone: numbers (`1,250.50`, Arabic-Indic `٣,٥`), punctuation after Latin words, URLs in any letter case, e-mail addresses, inline code and `` ``` `` / `~~~` fenced code. In `.md` files the tool reads the block structure by the CommonMark rules and is deliberately conservative where a rule is not tracked. By design, neither checked nor fixed: fenced code (also in lists and blockquotes; a fence ends with the list item or blockquote that holds it, and only a line at its own depth, without a list marker, indented at most three columns into its container closes it), indented code (four or more columns beyond the list item; a tab counts to the next multiple of four; lines that continue a paragraph stay in it), HTML blocks (`<pre>`, `<script>`, `<style>`, `<textarea>`, `<!-- -->`, `<?…?>`, `<!DOCTYPE…>` and `<![CDATA[…]]>` up to their end, other block tags up to the next blank line), link reference definitions, and every paragraph that contains a backtick, square brackets (links, reference links, images), a link target (`](`, `]:`) or an HTML tag (each list item is its own paragraph). Text in headings, lists, blockquotes and tables is checked and fixed. When the structure is ambiguous it is left alone: a tab in a list item's indentation protects that paragraph, and a list item that holds a blockquote (`- > …`) or an HTML block (even one that ends on the same line) protects every line after it up to the next blank line; an HTML end tag line outside the item (a whole tag, not `-->`) starts a new HTML block that runs to the next blank line, and a `<div>`-type block ends with its list item, as in CommonMark. `tools/commonmark_combos.py 3 --focused` also checks every 4-line combination of two sets of list, quote and HTML lines (1,111,954 documents in all, 0 differences in this release). The test suite compares this with a CommonMark parser (markdown-it, test-only) on every 2-line combination of typical lines, `tools/commonmark_combos.py` checks every 3-line combination (787,152 documents, 0 differences in this release), and random stress documents are also compared; a few rare, unusual combinations are still read differently (see Known limitations in CHANGELOG). Lines break on LF, CRLF or CR, as in CommonMark (U+2028, NEL and form feed do not break lines). CSV files are checked cell by cell, so the delimiter is never reported.

`fix` works on `.txt` and `.md` only. It adds a space after a full stop between Arabic letters, so abbreviations written without one (`د.محمد`) become `د. محمد`; check the AR007 findings first if your style differs. It is idempotent (`fix(fix(x)) == fix(x)`), changes nothing that `check` does not report, keeps line endings and a leading BOM, never overwrites an existing file and refuses to write over its input.

Exit codes: `0` no findings at or above `--fail-on` (lower-severity findings may still be listed), `1` findings at or above `--fail-on` (default `error`), `2` a file could not be checked (`INPUT ERROR` on stderr; other files are still checked). Empty files pass. Refused: binary files (control characters such as NUL), files (including .docx archives) over 50 MB, Word XML that is not valid UTF-8 throughout, declares a DTD or entities, or is compressed more than 200:1, and documents or styles nested deeper than 1,000 levels. In the Python API, `limit` is `None` or an integer of at least 1 (anything else raises `ValueError`), and `check_docx` applies `max_bytes` to the archive as well as to each member. Reports stop after 1,000 findings per file and the incomplete check returns exit code 1 even with `--fail-on never`; `--no-snippets` keeps file content out of CI logs. See [SECURITY.md](SECURITY.md).

Word XML must be valid UTF-8 in every byte (as Word always writes it), its XML declaration must not name another encoding, and XML that declares a DTD or entities is refused before parsing, so entity-expansion and external-entity documents never reach the parser.

HTML is read with Python's lenient `html.parser`; optional end tags (`p`, `li`, `td`, `tr`, `option`, …) are closed the way browsers close them, including through unclosed inline elements such as `<span>` or `<em>`, but this is an approximation, not a full HTML5 parser.

### Roadmap

PDF text checks · writing fixed copies of .docx and HTML (never in place) · mixed-direction number checks · Arabic CLI messages (`--lang ar`) · a GitHub Action · a VS Code extension.

### License

MIT. Maintained by Mudabbir · مُدبِّر.
