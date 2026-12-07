"""Mutation check: disable each safety rule in a scratch copy and confirm the test suite fails.

Usage (from the repository root):  python tools/mutation_check.py [-j 8]   (-j runs mutations in parallel)
Needs pytest. Writes only to a temporary folder. Exit 0 when every mutation is caught.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

SRC = pathlib.Path(__file__).resolve().parent.parent
M = [
    ("core.py", 'for rid, sev, msg, rx, _ in _RULES:', 'for rid, sev, msg, rx, _ in []:', "rule checks off"),
    ("core.py", '("AR007", "warning"', '("AR007x", "warning"', "AR007 id changed"),
    ("core.py", 'pf = PRESENTATION_FORMS_RE.findall(chunk)', 'pf = []', "AR003 check off"),
    ("core.py", 'if protected:\n            continue', 'if False:\n            continue', "check protects off"),
    ("core.py", 'if protected:\n            out.append(chunk)', 'if False:\n            out.append(chunk)', "fix protects off"),
    ("core.py", "[" + chr(92) + "ufb50-" + chr(92) + "ufd3d" + chr(92) + "ufd50-" + chr(92) + "ufdcf" + chr(92) + "ufe70-" + chr(92) + "ufefc]", "[" + chr(92) + "ufb50-" + chr(92) + "ufdff" + chr(92) + "ufe70-" + chr(92) + "ufeff]", "ligature/BOM exemption off"),
    ("formats.py", 'if page_dir not in ("rtl", "auto"):', 'if True:', "HTML dir check always"),
    ("formats.py", 'page_dir = s.body_dir or (root.get("dir") or "").lower()', 'page_dir = (root.get("dir") or "").lower()', "body dir off"),
    ("formats.py", 'and d == "ltr":', 'and d == "never":', "HTML ltr check off"),
    ("formats.py", 'raise NestingError(f"HTML nesting', 'pass  # (f"HTML nesting', "HTML depth cap off"),
    ("formats.py", 'raise NestingError(f"document nesting', 'pass  # (f"document nesting', "DOCX depth cap off"),
    ("formats.py", 'if arabic_ratio(text) >= 0.5 and not bidi:', 'if False:', "DOCX bidi check off"),
    ("formats.py", 'bidi = _on(bidi_el)', 'bidi = True', "w:val=0 honour off"),
    ("formats.py", 'sb = _style_prop(styles, psid, "bidi")', 'sb = None', "style bidi off"),
    ("formats.py", 'if not rtl:', 'if False:', "DOCX rtl check off"),
    ("formats.py", 'if not (cs or pcs or d_cs):', 'if False:', "DOCX font check off"),
    ("formats.py", 'if info.file_size > max_bytes:', 'if False:', "size limit off"),
    ("formats.py", 'if self.stack and self.stack[-1][0] in ("script", "style"):', 'if False:', "script skip off"),
    ("formats.py", 'findings.extend(check_text(cell,', 'findings.extend(check_text(",".join(row),', "CSV per-cell off"),
    ("formats.py", 'paras[-1]["text"].append(rt)', 'pass', "paragraph text off"),
    ("cli.py", 'with open(out, "x", encoding="utf-8", newline="")', 'with open(out, "w", encoding="utf-8", newline="")', "no-overwrite off"),
    ("cli.py", 'raise InputError("output must not be the input file")', 'pass', "self-overwrite guard off"),
    ("cli.py", 'with open(p, encoding="utf-8", newline="") as fh:', 'with open(p, encoding="utf-8", errors="replace") as fh:', "UTF-8 + newline guard off"),
    ("cli.py", 'if ext not in SUPPORTED:', 'if False:', "type guard off"),
    ("cli.py", 'except (zlib.error, EOFError, NotImplementedError, RuntimeError, LookupError) as e:', 'except (KeyboardInterrupt,) as e:', "damaged-zip catch off"),
    ("cli.py", 'if p.suffix.lower() not in FIXABLE:', 'if False:', "fix CSV guard off"),
    ("cli.py", 'if p.is_dir():', 'if False:', "folder message off"),
    ("cli.py", 'except OSError as e:\n        raise InputError(f"cannot write', 'except KeyboardInterrupt as e:\n        raise InputError(f"cannot write', "write OSError catch off"),
    ("cli.py", 'raise InputError("binary file (contains control characters such as NUL)")', 'pass', "binary guard off"),
    ("formats.py", 'raise ValueError("not a Word document (unexpected root element)")', 'pass', "docx root guard off"),
    ("formats.py", 'if DOCTYPE_RE.search(data):', 'if False:', "DTD guard off"),
    ("formats.py", 'info.file_size > MAX_RATIO * max(info.compress_size, 1):', 'False:', "zip-bomb ratio off"),
    ("formats.py", 'if page_dir not in ("rtl", "auto"):', 'if page_dir != "rtl":', "dir=auto acceptance off"),
    ("formats.py", 'if page_lang not in ARABIC_SCRIPT_LANGS:', 'if page_lang != "ar":', "Arabic-script langs off"),
    ("formats.py", '.split("-")[0]', '[:2]', "lang primary subtag off"),
    ("formats.py", 'elif (has_arabic(text) and arabic_ratio(text) >= 0.5 and d is None and not mostly_arabic', 'elif (False', "LTR-page block check off"),
    ("formats.py", 'if has_arabic(text) or PRESENTATION_FORMS_RE.search(text):', 'if has_arabic(text):', "presentation-only paragraph off"),
    ("core.py", 'if limit is not None and len(findings) >= limit:\n                    return findings', 'pass', "check_text cap off"),
    ("cli.py", 'if len(got) > MAX_FINDINGS:', 'if False:', "per-file cap off"),
    ("cli.py", 'x["snippet"] = ""', 'pass', "no-snippets off"),
    ("cli.py", 'except csv.Error as e:', 'except KeyboardInterrupt as e:', "csv.Error catch off"),
    ("formats.py", 'csv.field_size_limit(50 * 1024 * 1024)', 'pass', "CSV field limit off"),
    ("formats.py", '            if i >= 0 and self.stack[i][0] in closes:\n                del self.stack[i:]', '            if False:\n                pass', "implied end tags off"),
    ("core.py", '(?<![^\\s<>()\\[\\]\\"\'])[^\\s@<>()\\[\\]\\"\']{1,64}@', '[^\\s@<>()\\[\\]\\"\']+@', "email regex anchor off"),
    ("core.py", "`{3,}(?!`)|~{3,}(?!~)", "`{3,}|~{3,}", "fence backtrack guard off"),
    ("core.py", "PROTECTED_RE = re.compile(_PROTECTED, re.S | re.I)", "PROTECTED_RE = re.compile(_PROTECTED, re.S)", "case-insensitive URLs off"),
    ("formats.py", 'raise NestingError(f"styles nesting', 'pass  # (f"styles nesting', "styles depth cap off"),
    ("formats.py", 'page_dir = s.body_dir or (root.get("dir") or "").lower()', 'page_dir = (root.get("dir") or "").lower() or s.body_dir', "body-dir priority off"),
    ("formats.py", 'return limit is not None and len(findings) >= limit', 'return False', "strict docx limit off"),
    ("cli.py", 'got = got[:MAX_FINDINGS] + [{"rule": "AR000", "severity": "error",', 'got = got[:MAX_FINDINGS] + [{"rule": "AR000", "severity": "info",', "AR000 severity off"),
    ("cli.py", 'markdown=ext == ".md")', 'markdown=False)', "md mode in check off"),
    ("core.py", 'out.append((odd[0] or "`" in chunk or ("[" in chunk and "]" in chunk) or bool(_LINK_HINT.search(chunk)), chunk))', 'out.append((False, chunk))', "md paragraph protection off"),
    ("core.py", '            if limit is not None and len(findings) >= limit:\n                return findings\n        if not has_arabic(chunk):', '        if not has_arabic(chunk):', "AR003 limit off"),
    ("cli.py", 'return 1  # an incomplete check never passes', 'pass  # an incomplete check never passes', "AR000 exit override off"),
    ("cli.py", '    if p.stat().st_size > MAX_BYTES:\n        raise InputError("file larger than 50 MB")\n    ext = p.suffix.lower()', '    ext = p.suffix.lower()', "size limit for all files off"),
    ("formats.py", 'data.decode("utf-8")  # every byte', 'pass  # every byte', "strict UTF-8 decode off"),
    ("formats.py", 'm = XML_ENCODING_RE.search(head[:end])', 'm = None', "full declaration check off"),
    ("formats.py", 'while i >= 0 and self.stack[i][0] in _INLINE:', 'while False:', "implied close through inline off"),
    ("formats.py", '                if psid not in styles:\n                    psid = default_para', '                if psid is None:\n                    psid = default_para', "missing-style fallback off"),
    ("core.py", '            add(line)  # an ATX heading is one line: nothing continues it\n            flush()', '            add(line)', 'md ATX heading ends paragraph off'),
    ("core.py", '            add(line)  # setext underline (also "-" or "- "): the heading ends here\n            flush()', '            add(line)', 'md setext ends paragraph off'),
    ("core.py", '    if q.startswith("<?"):\n        return "?>"', '    if False:\n        return "?>"', 'md HTML type 3 off'),
    ("core.py", '    if q.startswith("<![CDATA["):\n        return "]]>"', '    if False:\n        return "]]>"', 'md HTML type 5 off'),
    ("core.py", '            out.append((True, line))  # link reference definition: never fixed, not a paragraph\n', '            para.append(line)\n', 'md reference definitions off'),
    ("core.py", '                out.append((True, line))  # destination of the "[label]:" line above\n                ref_title = True\n                continue', '                pass', 'md two-line reference off'),
    ("core.py", '                add(line)  # paragraph continuation text, not a list item', '                marker = False', 'md marker demotion off'),
    ("core.py", '            flush()  # each list item starts its own paragraph', '            pass', 'md item paragraph flush off'),
    ("core.py", '                list_cc = _vcol(body, m_end) - cs + 1', '                list_cc = _vcol(body, m_end) - cs', "md empty item width off"),
    ("core.py", '            if ">" in prefix[m.start():]:  # the item holds a blockquote', '            if False:  # the item holds a blockquote', 'md list-around-quote column off'),
    ("core.py", 'or bool(_ATX.match(q))', '', 'md heading ends list off'),
    ("core.py", '        if (marker or ws - base < 4) and _ATX.match(q):', '        if not marker and ws - base < 4 and _ATX.match(q):', 'md heading in list item off'),
    ("core.py", '                out.append((True, line))  # title line of the reference definition above\n                continue', '                pass', 'md reference title off'),
    ("core.py", 'by_blank = raw_end == "" and blank and depth == raw_depth', 'by_blank = raw_end == "" and blank', "md HTML blank at depth off"),
    ("core.py", 'or (depth > list_depth and _cols(body, list_cc) < list_cc)', 'or depth > list_depth', 'md quote inside item off'),
    ("core.py", '                flush()  # a block start at a lower indent cannot continue', '                pass  # a block start at a lower indent cannot continue', 'md item paragraph ends on block off'),
    ("core.py", '                marker = False  # indented 4+ columns into its container', '                pass  # indented 4+ columns into its container', 'md indented marker off'),
    ("core.py", '                    list_cc = after + 1  # CommonMark W+1: the item starts with indented code\n                    code_start = True', '                    pass', 'md W+1 rule off'),
    ("core.py", '                if _unescaped(rest, title_close) >= 0:\n                    title_close = ""\n                continue', '                title_close = ""\n                continue', 'md multi-line title off'),
    ("core.py", '        if para and depth > para_depth[0]:\n            flush()', '        if False:\n            flush()', 'md quote ends paragraph off'),
    ("core.py", '        if raw_end is not None and depth < raw_depth and not raw_in_item and body.strip():', '        if False:', 'md HTML ends with quote off'),
    ("core.py", '_RAW_END = re.compile(r"</(?:pre|script|style|textarea)>")', '_RAW_END = re.compile(r"</(?:pre|script|style|textarea)")', 'md complete end tag off'),
    ("core.py", '                        stack.append((col - cs, list_depth))', '                        pass', 'md nested markers off'),
    ("core.py", '                stack.pop()  # items this line is not inside are closed', '                break  # items this line is not inside are closed', 'md stack pop on marker off'),
    ("core.py", '        if (para and depth == para_depth[0] and not outside_item and base <= ws', '        if (para and base <= ws', 'md setext same container off'),
    ("core.py", '            odd[0] = True\n            continue\n', '            continue\n', 'md tab ambiguity protection off'),
    ("core.py", '                raw_in_item = bool(list_cc) or marker  # in a list item: keep protecting when unsure', '                raw_in_item = False', 'md HTML in item kept off'),
    ("core.py", '                guarded = True  # ambiguous region', '                guarded = False  # ambiguous region', "md guard protection off"),
    ("core.py", '                guard_next = True  # renderers differ on what follows', '                pass  # renderers differ on what follows', 'md guard after list-quote off'),
    ("core.py", '        outside_item = bool(list_cc) and depth > list_depth and _cols(body, list_cc) < list_cc', '        outside_item = False', 'md setext outside item off'),
    ("core.py", '                guard_next = True  # an HTML block in a list item that ends on its own line', '                pass  # an HTML block in a list item that ends on its own line', 'md one-line HTML guard off'),
    ("core.py", '                    raw_end, raw_depth, raw_in_item = "", depth, False', '                    guard = True', 'md end tag outside item off'),
    ("core.py", '                    stack.pop()  # a line at a lower column closes the list items around the HTML block\n                    outside = True', '                    break', 'md list closes in HTML block off'),
    ("core.py", '                    guard = guard or raw_in_item  # an HTML block in a list item', '                    pass  # an HTML block in a list item', "md guard after HTML in item off"),
    ("core.py", '                while stack and (depth < stack[-1][1] or col < stack[-1][0]):\n                    stack.pop()  # a line at a lower column closes the list items around the HTML block', '                while stack and (depth < stack[-1][1] or (depth == stack[-1][1] and col < stack[-1][0])):\n                    stack.pop()  # a line at a lower column closes the list items around the HTML block', 'md quote closes item in HTML off'),
    ("core.py", '                raw_end, raw_in_item, guard = None, False, True', '                pass', 'md type 6 ends with item off'),
    ("core.py", '                    guard = False  # a blank line ends the block', '                    pass  # a blank line ends the block', "md no guard after blank off"),
    ("core.py", 'elif raw_in_item and outside and _TAG_LINE.match(q):', 'elif raw_in_item and outside:', 'md tag line check off'),
    ("core.py", 'or ("[" in chunk and "]" in chunk)', '', "md bracket paragraphs off"),
    ("core.py", '(?<!{TATWEEL})', '', "tatweel run start guard off"),
    ("core.py", 'raise ValueError("limit must be None or an integer >= 1")', 'pass', "limit validation off"),
    ("formats.py", 'return findings if limit is None else findings[:limit]', 'return findings', "html limit truncation off"),
    ("formats.py", 'if os.path.getsize(path) > max_bytes:', 'if False:', "docx api archive size off"),
    ("core.py", '[^\\s@<>()\\[\\]\\"\']{1,64}@', '[\\w.+-]{1,64}@', "email local part narrowed"),
    ("core.py", '            fence = (f.group(1)[0], len(f.group(1)), depth, cc, cc + 3, cc > 0, outer)\n            out.append((True, line))', '            out.append((False, line))', 'md fence protection off'),
    ("core.py", 'if c and ind <= top and', 'if c and', 'md closer indent cap off'),
    ("core.py", '                if ind < cc and in_item:', '                if False:', 'md list item ends fence off'),
    ("core.py", '                if in_item and _cols(body, cc + 4) < cc:', '                if False:', 'md quote ends list fence off'),
    ("core.py", 'if is_fence and (marker or ws - base < 4):', 'if is_fence:', 'md indented fence opener off'),
    ("core.py", '                out.append((True, line))  # indented code', '                para.append(line)', 'md indented code off'),
    ("core.py", '                add(line)  # a lazy continuation line belongs to the paragraph', '                out.append((True, line))', 'md lazy continuation off'),
    ("core.py", '            raw_end = ""  # other HTML blocks run to the next blank line', '            pass', 'md HTML block to blank off'),
    ("core.py", '(?:(?<={LETTER})|(?<={LETTER}[{ARABIC_MARKS}])|(?<={LETTER}[{ARABIC_MARKS}]{{2}}))', '(?<={WORD_END})', 'tatweel after mark only'),
    ("core.py", '    r"|\\"[^\\"\\n]{1,64}\\"@[\\w-]{1,63}(?:\\.[\\w-]{1,63})+"  # e-mail with a quoted local part\n', '', 'quoted e-mail off'),
    ("core.py", '_LINE_RE = re.compile(r"[^\\r\\n]*(?:\\r\\n|\\r|\\n)|[^\\r\\n]+")', '_LINE_RE = re.compile(r"[^\\n]*\\n|[^\\n]+")', 'md CR line endings off'),
    ("core.py", '    start = _vcol(body, gt + 1) + 1  # content starts one column after the last ">"', '    return _cols(rest, cap)', 'md quote tab columns off'),
    ("core.py", '        return bool(_RAW_END.search(low))', '        return False', "md type-1 any end tag off"),
    ("core.py", '        if thematic:\n            marker = False\n            list_cc = 0', '        if False:\n            pass', 'md thematic break off'),
    ("core.py", '                while stack and (depth < stack[-1][1] or col < stack[-1][0]):\n                    stack.pop()\n                list_cc', '                list_cc', "md list end off"),
    ("core.py", '        blank = not rest.strip()', '        blank = not q.strip()', 'md blank uses q'),
    ("core.py", 'ws - base < 4 and (not para or hb.group(1).lower() in _HTML_BLOCK_TAGS)', 'ws - base < 4', 'md HTML type 7 interrupts paragraph'),
    ("core.py", '        if blank and depth == fdepth:', '        if blank:', 'md quote line counts as blank in fence'),
    ("core.py", 'body = body.lstrip(_BOM)', 'pass', "md BOM handling off"),
    ("core.py", 'prefix = _CONTAINER.match(body).group(0)', 'prefix = ""', "md container prefix off"),
    ("core.py", '        if fence and depth < fence[2]:\n            fence = None', '        if False:\n            fence = None', "md fence ends with quote off"),
    ("core.py", 'rest = body[_BQ_ONLY.match(body).end():]', 'rest = body', "md indented in quote off"),
    ("core.py", '_LINE_RE = re.compile(r"[^\\r\\n]*(?:\\r\\n|\\r|\\n)|[^\\r\\n]+")', '_LINE_RE = re.compile(r"[^\\r\\n\\u2028]*(?:\\r\\n|\\r|\\n|\\u2028)|[^\\r\\n\\u2028]+")', "md LF-only lines off"),
    ("core.py", '        if (h or special) and ws - base < 4:', '        if False:', "md raw HTML blocks off"),
    ("core.py", 'raw_end = closer', 'pass', "md raw HTML continuation off"),
    ("core.py", '_LINK_HINT = re.compile(r"\\]\\(|\\]:|<[A-Za-z!/?]")', '_LINK_HINT = re.compile(r"\\]\\(|\\]:")', "md HTML tag hint off"),
]


def run_one(i, mutation, tmp):
    f, old, new, name = mutation
    w = tmp / f"w{i}"
    shutil.copytree(SRC, w, ignore=shutil.ignore_patterns(".venv", ".git", "__pycache__", "*.egg-info"))
    p = w / "src/arabic_rtl_kit" / f
    s = p.read_text()
    assert s.count(old) == 1, (name, s.count(old))
    p.write_text(s.replace(old, new))
    note = ""
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", str(w / "tests")],
                           env={"PYTHONPATH": str(w / "src"), "PATH": ""}, capture_output=True, text=True, timeout=60)
        ok = r.returncode == 1  # pytest: 1 = tests failed. 2-5 = usage/collection/internal error, not a catch
        if r.returncode not in (0, 1):
            note = f" (pytest exit {r.returncode})"
    except subprocess.TimeoutExpired:
        ok = True  # a speed test turned the slowdown into a hang: there is no passing run
        note = " (by timeout)"
    shutil.rmtree(w, ignore_errors=True)
    return name, ok, note


def main():
    import argparse
    from concurrent.futures import ThreadPoolExecutor
    ap = argparse.ArgumentParser(description="Disable each safety rule and confirm the tests fail.")
    ap.add_argument("-j", "--jobs", type=int, default=1, help="mutations to test in parallel (default 1)")
    jobs = max(1, ap.parse_args().jobs)
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="artk-mut-"))
    killed, survived, timeouts = 0, [], 0
    try:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            for name, ok, note in pool.map(lambda im: run_one(im[0], im[1], tmp), enumerate(M)):
                killed += ok
                if not ok:
                    survived.append(name)
                timeouts += note == " (by timeout)"
                print(("KILLED  " if ok else "SURVIVED"), name + note, flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{killed}/{len(M)} mutations killed ({timeouts} by timeout, the rest by failing tests)")
    print("survived:", survived)
    return 0 if not survived else 1


if __name__ == "__main__":
    sys.exit(main())
