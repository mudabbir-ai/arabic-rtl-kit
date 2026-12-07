"""Exhaustive check against a CommonMark parser (test-only; needs markdown-it-py).

Every combination of 2 and 3 lines from LINES is fixed with markdown=True, and the code blocks,
HTML blocks, inline code, link targets and titles that markdown-it sees are compared before and
after. Prints the number of documents and the minimal differing cases.

    PYTHONPATH=src python tools/commonmark_combos.py [max_lines] [--focused]

--focused adds every 4-line combination of two focused line sets (lists, quotes, HTML blocks).
"""
import itertools
import sys

from markdown_it import MarkdownIt

from arabic_rtl_kit import fix_text

MD = MarkdownIt("commonmark")
W = "سلام"
C = "b = " + W + " ,c"
LINES = ["```", "~~~", "````", "- ```", "1. ```", "> ```", "  ```", "    ```", "\t```", "- a", "  - b", "> x", ">",
         "", "    code " + W + " ,c", C, W + " ," + W + "?", "<pre>", "</pre>", "<!--", "-->", "  " + C, "> " + C,
         "[x](http://x?a,b)", "`" + W + " ,c`", "> - ```", ">   " + C, "* * *", W + "ـــ ,x",
         "\t " + C, "-\t" + C, "<div>", "</div>", "<script>", "</script>", "</script", "1) ```", "2) a", "   1) ```",
         "  * ```", "    - ```", "      " + C, "   " + C, "> 1. ```", "> > ```", "> > " + C, "- > ```", "  > " + C,
         W + " ,x", "===", "---", "***", "- ", "1.", "* ", "[r]: http://x?a,b", "[r]:", "  http://y", "<span>",
         "</span>", "<a href=\"x\">", "<table>", "<!-- c -->", "<?php", "?>", "<![CDATA[", "]]>", "<!DOCTYPE html>",
         "<textarea>", "</textarea>", "<style>", "</style>", "  ~~~", "~~~~", "- - ```", "+ ```", "10. ```",
         "         " + C, "# " + W + " ,x", "> # " + W + " ,x", "- # " + W + " ,x", "-     " + C, "> -     " + C,
         ">     " + W + "?", ">\t  " + W + "?", "[r]: /u \"t (x) ,a", "  b ,c\"", "  'a ,b'", "- > a", "   - a",
         "    > " + C, "> <pre>"]


def protected(s):
    env = {}
    out = []
    tokens = MD.parse(s, env)
    for label, ref in sorted(env.get("references", {}).items()):
        out.append(("refdef", label, ref.get("href"), ref.get("title")))  # also unused definitions
    for tok in tokens:
        if tok.type in ("fence", "code_block", "html_block"):
            out.append((tok.type, tok.content))
        if tok.type == "inline":
            for c in tok.children or []:
                if c.type in ("code_inline", "html_inline"):
                    out.append((c.type, c.content))
                if c.type in ("link_open", "image"):
                    out.append(("href", c.attrGet("href") or c.attrGet("src"), c.attrGet("title")))
    return out


def fails(lines):
    s = "\n".join(lines) + "\n"
    f = fix_text(s, markdown=True)
    return f != s and protected(s) != protected(f)


# Focused 4-line sets: every combination of lines around list items, quotes and HTML blocks.
FOCUSED = [
    ["- <pre>", "</pre>", "  </pre>", "- <pre>x</pre>", "<!--", "-->", "- <!--", "- <script>", "</script>", "",
     "    print(\"" + W + " ,ث\")", "```", C, "  " + C, "- a", "> x", "- > a", "> ---", "<div>", "</div>",
     "    > " + W + " ,c"],
    ["- <pre>", "- <!--", "-->", "- <?x", "?>", "- <![CDATA[", "]]>", "</pre>", "> </pre>", "- <div>", "</div>", "",
     "```python", "```", "print(\"" + W + " ,ث\")", "    " + C, "- a", "> x", "  -->"],
]


def main():
    args = sys.argv[1:]
    top = int(args[0]) if args and args[0].isdigit() else 3
    total, bad = 0, []
    for k in range(2, top + 1):
        for combo in itertools.product(LINES, repeat=k):
            total += 1
            if fails(combo):
                bad.append(combo)
    if "--focused" in args:
        for lines in FOCUSED:
            for combo in itertools.product(lines, repeat=4):
                total += 1
                if fails(combo):
                    bad.append(combo)
    minimal = [b for b in bad if not any(fails(b[:j] + b[j + 1:]) for j in range(len(b)))]
    print(f"documents: {total}  differing: {len(bad)}  minimal: {len(minimal)}")
    for b in minimal:
        print(repr("\n".join(b)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
