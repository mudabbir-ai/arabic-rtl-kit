# Changelog · سجل الإصدارات

## 0.1.1 — 2026-12-11

Packaging only · تغييرات في التوزيع فقط، دون أي تغيير في القواعد أو السلوك.

- Published on PyPI: install with `pip install arabic-rtl-kit` (README updated). Releases are published from GitHub Actions with PyPI Trusted Publishing (no stored token) and need a maintainer's approval.
- New test: the version in `pyproject.toml` and `arabic_rtl_kit.__version__` must match.

## 0.1.0 — 2026-12-07

First release · الإصدار الأول.

- Rules AR001–AR007: Latin punctuation after Arabic, space before punctuation, missing space after punctuation, presentation forms, tatweel, missing RTL direction (HTML and Word), missing complex-script font in Word.
- `check` for .txt, .md, .csv (cell by cell), .html, .htm and .docx; text or JSON output.
- `fix` for .txt and .md: Arabic punctuation, spacing, presentation forms, tatweel runs attached to a letter. Idempotent, and changes nothing that `check` does not report.
- Protected (Markdown structure as described in the README, with the known limitations below): numbers (including Arabic-Indic digits), URLs in any letter case, e-mail addresses, Markdown link targets and autolinks, inline code, `` ``` `` and `~~~` fenced code, indented code in .md files, word ligatures such as ﷺ, Quranic ornate brackets ﴿ ﴾.
- Word: direction is read from the paragraph, its style chain and the document defaults; `w:val="0"` is honoured.
- Safe by default: `fix -o` never overwrites a file and refuses its own input; line endings and a leading BOM are kept. Unreadable, damaged or unsupported files are reported as `INPUT ERROR` (exit code 2) without stopping the other files. Files over 50 MB and documents nested deeper than 1,000 levels are refused.
- Refused with `INPUT ERROR`: binary files (control characters), Word XML that is not UTF-8, declares a DTD/entities, has a compression ratio above 200:1, a root other than `w:document`, or nesting deeper than 1,000 levels (document and styles); CSV read errors.
- HTML: `dir="auto"` accepted; any Arabic-script page language accepted (`ar`, `fa`, `ur`, …); Arabic blocks without direction in left-to-right pages reported.
- Reports stop after 1,000 findings per file (AR000, an error: an incomplete check never passes); `--no-snippets` hides file content.
- Word: the default paragraph style is resolved. HTML: `dir` on `<body>` takes priority over `<html>`; optional end tags are closed as browsers do.
- All text patterns run in linear time; Markdown is protected by a line scanner (fences in lists and blockquotes, read by CommonMark container and indentation rules (list items, blockquotes, lazy lines, HTML block types 1-7), checked against markdown-it in tests, raw HTML blocks, indented lines, paragraphs with code, links or HTML tags; LF, CRLF and CR line breaks).
- Word XML must be valid UTF-8 in every byte; the whole XML declaration is checked. Size limit also applies to .docx archives. Missing paragraph styles fall back to the default style.
- HTML optional end tags are closed through unclosed inline elements.
- An incomplete check (AR000) returns exit 1 even with `--fail-on never`.
- `tools/mutation_check.py` ships with the tests and counts only real test failures (pytest exit 1) or hangs as catches.
- Exit codes: 0 no findings at or above `--fail-on`, 1 findings at or above `--fail-on`, 2 a file could not be checked.
- SECURITY.md; CI runs with read-only permissions.
- Python 3.10+, standard library only. CI on 3.10, 3.11, 3.12 and 3.13.

### Known limitations · قيود معروفة

- Markdown: paragraphs that contain code, square brackets, links or HTML tags are skipped entirely (safe, but Arabic punctuation in them is not reported). Every 2- and 3-line combination of about 100 typical lines (787,152 documents) matches markdown-it for code, HTML blocks, link targets and titles. A tab in the indentation of a list item protects that whole paragraph, and a list item that holds a blockquote or an HTML block (even one that ends on the same line) protects every following line up to the next blank line (safe; Arabic punctuation there is not reported). A full Markdown parser is planned for v0.2.
- The e-mail detector accepts any characters before `@` except spaces, brackets and quotes, so punctuation glued to an address is not reported (no text is changed).
- `fix` applies its rules in order on the text it is building, so one finding can lead to a second change: `س,ص` is reported as AR001 only, but `fix` gives `س، ص` (the space comes from AR007). A per-change report is planned for v0.2.
- Rare stress-test documents of four or more lines that mix blockquotes, list items, tabs and `<pre>` blocks (for example `> - \t- a` followed by `>\t\t   text`) can still be read differently from CommonMark: about 20 of 15,000 generated documents of this kind. Ordinary README, documentation and article shapes showed none.
- Unusual reference definitions with unclosed titles followed by more definitions (for example two `[r]: /u "t` lines in a row) can still be read differently from CommonMark.
- A tatweel run that does not follow a letter (optionally with up to two diacritics) is left alone, because removing it could create Markdown syntax.
- AR007 adds a space after `،` `؛` `؟` `.` `!` `:` between Arabic letters, including in abbreviations such as `د.محمد`.
