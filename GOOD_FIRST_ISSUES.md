# Starter issues (to open on GitHub at launch)

1. AR008: detect Latin digits vs Arabic-Indic digits mixed in one paragraph
2. AR009: detect `%` placed on the wrong side of a number in Arabic text
3. Write a fixed copy of HTML: add `dir="rtl"` and `lang="ar"` to `<html>` (never in place)
4. Write a fixed copy of .docx: add `<w:bidi/>` and `<w:rtl/>` to Arabic paragraphs and runs (never in place)
5. Read text from PDF (pypdf, optional extra) and run text rules
6. `--ignore AR004` option to skip rules
7. Arabic translation of CLI messages (`--lang ar`)
8. GitHub Action wrapper (`uses: mudabbir-ai/arabic-rtl-kit@v0`)
9. Pre-commit hook config
10. Check `<input>` and `<textarea>` placeholders
11. AR010: detect English quotation marks "" around Arabic text (suggest « »)
12. Check .pptx slide text
13. Check .xlsx cell text
14. Docs: examples gallery with before/after screenshots
15. Benchmark on a large file and speed up
