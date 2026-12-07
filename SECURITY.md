# Security · الأمان

arabic-rtl-kit reads local files only. It makes no network connections, runs no external programs, and never writes over an existing file.

Limits built in, all refused with `INPUT ERROR`: binary files, files (including .docx archives) over 50 MB, Word XML that is not valid UTF-8 in every byte or whose XML declaration names another encoding (so encoding tricks cannot hide a DTD), Word XML with a DTD or entity declaration, Word XML compressed more than 200:1, and documents or styles nested deeper than 1,000 levels. Every text pattern runs in linear time, and the test suite checks this on 300,000-character worst cases.

The repository ships `tools/mutation_check.py`, which disables each safety rule in a scratch copy and confirms that a test fails.

Reports include short snippets of the checked text. Use `--no-snippets` when the report goes to a shared CI log.

To report a vulnerability, open a private security advisory on GitHub (Security → Report a vulnerability) rather than a public issue.

<div dir="rtl">

تقرأ الأداة الملفات المحلية فقط، ولا تتصل بالشبكة، ولا تشغّل برامج خارجية، ولا تكتب فوق أي ملف موجود. استخدم `--no-snippets` عندما يُنشر التقرير في سجلات CI مشتركة. للإبلاغ عن ثغرة افتح بلاغًا أمنيًا خاصًا على GitHub بدل بلاغ عام.

</div>
