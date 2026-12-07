"""Core checks and fixes for Arabic (RTL) text.

Pure standard library. One rule table drives both check_text and fix_text, so
anything fix_text changes is reported by check_text first.

Each finding is a dict:
{"rule": str, "severity": "error"|"warning"|"info", "message": str, "location": str, "snippet": str}
"""
from __future__ import annotations

import re
import unicodedata

# Arabic-script letters only: no digits (U+0660-0669, U+06F0-06F9) and no punctuation.
ARABIC_LETTERS = (r"\u0621-\u064a\u066e\u066f\u0671-\u06d3\u06d5\u06ee\u06ef\u06fa-\u06fc\u06ff"
                  r"\u0750-\u077f\u08a0-\u08c9")
ARABIC_MARKS = r"\u064b-\u065f\u0670"  # tashkeel: may end a word before punctuation
LETTER = f"[{ARABIC_LETTERS}]"
WORD_END = f"[{ARABIC_LETTERS}{ARABIC_MARKS}]"
ARABIC_RE = re.compile(LETTER)

# Presentation forms (PDF copy-paste). Excludes U+FEFF (BOM / zero-width no-break space)
# U+FD3E-FD4F (ornate brackets around Quran quotes, honorifics) and U+FDF0-U+FDFD (word ligatures such as ﷺ and ﷲ, used deliberately).
PRESENTATION_FORMS_RE = re.compile(r"[\ufb50-\ufd3d\ufd50-\ufdcf\ufe70-\ufefc]")
TATWEEL = "\u0640"

# Spans never touched: URLs, e-mail addresses, inline code, fenced code.
_PROTECTED = (
    r"(?m:^[ \t]{0,3}(?P<fence>`{3,}(?!`)|~{3,}(?!~))[^\n]*\n.*?(?:^[ \t]{0,3}(?P=fence)[^\n]*$|\Z))"  # fenced code
    r"|`[^`\n]*`"  # inline code
    r"|\]\([^()\[\]\s]{0,2048}(?:\s+\"[^\"\n]{0,512}\")?\)"  # Markdown link/image target
    r"|<[a-z][a-z0-9+.-]{1,31}:[^<>\s]{0,2048}>"  # autolink <scheme:...>
    r"|\b(?:https?|ftp|file|mailto)://\S+"
    r"|\bwww\.\S+"
    r"|(?<![^\s<>()\[\]\"'])[^\s@<>()\[\]\"']{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+"  # e-mail, any local part; anchored + bounded = linear
    r"|\"[^\"\n]{1,64}\"@[\w-]{1,63}(?:\.[\w-]{1,63})+"  # e-mail with a quoted local part
)
PROTECTED_RE = re.compile(_PROTECTED, re.S | re.I)

_PUNCT_MAP = {",": "\u060c", "?": "\u061f", ";": "\u061b"}
AR_PUNCT = "\u060c\u061b\u061f"

# (id, severity, message, pattern, replacement) — applied in this order by fix_text.
_RULES = [
    ("AR004", "info", "Stretching with tatweel breaks search and justification; prefer CSS/Word justification",
     re.compile(rf"(?:(?<={LETTER})|(?<={LETTER}[{ARABIC_MARKS}])|(?<={LETTER}[{ARABIC_MARKS}]{{2}}))(?<!{TATWEEL})"
                + TATWEEL + r"{2,}"), ""),  # only after a letter: never creates Markdown syntax
    ("AR001", "warning", "Latin punctuation after Arabic text; use the Arabic mark (\u060c \u061f \u061b)",
     re.compile(rf"({WORD_END})[ \u00a0]?([,?;])"),
     lambda m: m.group(1) + _PUNCT_MAP[m.group(2)]),
    ("AR002", "warning", "Remove the space before the punctuation mark",
     re.compile(rf"({WORD_END})[ \u00a0]+([{AR_PUNCT}.!:])"),
     lambda m: m.group(1) + m.group(2)),
    ("AR007", "warning", "Add a space after the punctuation mark",
     re.compile(rf"({WORD_END}[{AR_PUNCT}.!:])(?={LETTER})"),
     lambda m: m.group(1) + " "),
]

RULES = {
    "AR000": "Check incomplete: stopped after too many findings in one file (counts as an error)",
    "AR001": "Latin comma/question mark/semicolon used after Arabic text",
    "AR002": "Space before punctuation mark",
    "AR003": "Arabic presentation forms (text likely copied from a PDF); normalize with NFKC",
    "AR004": "Repeated tatweel (kashida) used for stretching",
    "AR005": "Arabic text without RTL direction",
    "AR006": "Arabic run without a complex-script font set",
    "AR007": "No space after punctuation between Arabic words",
}


# ---- Markdown: line scanner (linear, conservative) ----
# When unsure, a line is protected (left untouched): a missed finding is better than changed code.
_LINE_RE = re.compile(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+")  # LF, CRLF or CR, as in CommonMark (not U+2028, NEL, FF)
_CONTAINER = re.compile(r"^(?:[ \t]*(?:>|(?:[-*+]|\d{1,9}[.)])(?=[ \t]|$)))*[ \t]*")
_BQ_ONLY = re.compile(r"^(?:[ \t]{0,3}>[ \t]?)*")
_FENCE_OPEN = re.compile(r"(`{3,}|~{3,})")
_FENCE_CLOSE = re.compile(r"([ \t]*)(`{3,}|~{3,})[ \t]*$")
_MARKER = re.compile(r"[-*+0-9]")
_RAW_END = re.compile(r"</(?:pre|script|style|textarea)>")
_RAW_HTML_OPEN = re.compile(r"<(pre|script|style|textarea)(?=[\s>/]|$)", re.I)
_LINK_HINT = re.compile(r"\]\(|\]:|<[A-Za-z!/?]")
_BOM = chr(0xFEFF)
_MARKS_TO_SPACE = str.maketrans("0123456789-*+.)>", " " * 16)
_REFDEF = re.compile(r"\[[^\]\n]{1,999}\]:(.*)")
_REFDEST = re.compile(r"(?:<[^<>\n]*>|[^\s<]\S*)(?:[ \t]+(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\)))?[ \t]*$")
_REFTITLE = re.compile(r"[ \t]*(?:\"[^\"\n]*\"|'[^'\n]*'|\([^()\n]*\))[ \t]*$")
_TITLE_OPEN = re.compile(r"[ \t]*([\"'(])[^\"'()\n]*$")
_UNCLOSED_TITLE = re.compile(r"\S[ \t]+([\"'(])[^\"'()\n]*$")
_CLOSE_OF = {'"': '"', "'": "'", "(": ")"}
_ORDERED = re.compile(r"(\d{1,9})[.)]")
_MARK_RE = re.compile(r"(?:[-*+]|\d{1,9}[.)])(?=[ \t]|$)")
_ATX = re.compile(r"#{1,6}(?:[ \t]|$)")
_SETEXT = re.compile(r"(?:=+|-+)[ \t]*$")
_THEMATIC = re.compile(r" {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$")
_TAG_LINE = re.compile(r"</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>[ \t]*$")  # a whole-line tag: HTML block type 7
_HTML_BLOCK = re.compile(r"</?([A-Za-z][A-Za-z0-9-]*)(?=[\s/>]|$)")
# CommonMark HTML block type 6: these tags may interrupt a paragraph.
_HTML_BLOCK_TAGS = frozenset("""address article aside base basefont blockquote body caption center col colgroup dd
details dialog dir div dl dt fieldset figcaption figure footer form frame frameset h1 h2 h3 h4 h5 h6 head header
hr html iframe legend li link main menu menuitem nav noframes ol optgroup option p param search section summary
table tbody td tfoot th thead title tr track ul""".split())


def _cols(s: str, cap: int = 64) -> int:
    """Columns taken by the leading spaces and tabs of s (tabs to the next multiple of 4), up to cap."""
    col = 0
    for ch in s:
        if ch == " ":
            col += 1
        elif ch == "\t":
            col = (col // 4 + 1) * 4
        else:
            break
        if col >= cap:
            break
    return col


def _special_html_end(q: str):
    """End marker of CommonMark HTML block types 2-5 that start this line, else None."""
    if q.startswith("<!--"):
        return "-->"
    if q.startswith("<?"):
        return "?>"
    if q.startswith("<![CDATA["):
        return "]]>"
    if len(q) > 2 and q[0] == "<" and q[1] == "!" and q[2].isalpha():
        return ">"
    return None


def _vcol(s: str, end: int) -> int:
    """Visual column of position end in s (tabs to the next multiple of 4)."""
    col = 0
    for ch in s[:end]:
        col = (col // 4 + 1) * 4 if ch == "\t" else col + 1
    return col


def _indent(body: str, rest: str, cap: int) -> int:
    """Indent of rest in columns. After blockquote markers, a tab is expanded from its real column
    and the ">" may take one column of it as its optional space (CommonMark 5.1)."""
    if len(rest) == len(body):
        return _cols(rest, cap)
    head = body[:len(body) - len(rest)]
    gt = head.rfind(">")
    start = _vcol(body, gt + 1) + 1  # content starts one column after the last ">"
    first = len(body) - len(rest.lstrip(" \t"))  # index of the first non-blank character
    width = _vcol(body, first) - start
    return max(0, min(width, cap))


def _raw_ended(closer: str, low: str) -> bool:
    """CommonMark HTML block types 1 and 2: pre/script/style/textarea end at any of their end tags."""
    if closer == "</":
        return bool(_RAW_END.search(low))
    return closer in low


def _unescaped(text: str, ch: str) -> int:
    """Index of the first ch in text that is not escaped by a backslash, else -1."""
    i = 0
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == ch:
            return i
        i += 1
    return -1


def _title(text: str):
    """For text that may start a link title: ("closed", "") or ("open", closer) or (None, "")."""
    t = text.lstrip(" \t")
    if not t or t[0] not in "\"'(":
        return None, ""
    closer = _CLOSE_OF[t[0]]
    return ("closed", "") if _unescaped(t[1:], closer) >= 0 else ("open", closer)


def _def_title(rest_of_def: str):
    """Title state after the destination on a reference definition line."""
    t = rest_of_def.lstrip(" \t")
    if t.startswith("<"):
        end = _unescaped(t[1:], ">")
        t = t[end + 2:] if end >= 0 else ""
    else:
        t = t.split(None, 1)[1] if len(t.split(None, 1)) > 1 else ""
    return _title(t)


def check_limit(limit) -> None:
    """A findings limit is None (no limit) or an int >= 1."""
    if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 1):
        raise ValueError("limit must be None or an integer >= 1")


def _md_blocks(text: str):
    """Split Markdown into (protected, chunk) by lines, following CommonMark's block rules closely
    and, where a rule is not tracked, protecting rather than fixing.

    Protected, never checked or fixed: fenced code (in lists and blockquotes too: a fence ends with
    its blockquote or list item, and is closed only by a line at its own depth, without a list
    marker, indented at most 3 columns into its container), raw HTML blocks (pre, script, style,
    textarea, comments) up to their end tag, other HTML blocks up to the next blank line, indented
    code (4+ columns, tabs to the next multiple of 4, beyond the list item), and every paragraph that
    contains a backtick, square brackets, a link or reference marker, or an HTML tag. Lines indented
    4+ columns that continue a paragraph stay in it. Linear in the text length.
    """
    out: list[tuple[bool, str]] = []
    fence = None  # (char, length, depth, container column, highest closer indent, in a list item)
    raw_end = None  # closing marker of an open raw HTML block ("" = until a blank line)
    raw_depth = 0
    raw_in_item = False
    guard = False  # protect every line up to the next blank line
    guard_next = False
    list_cc = 0  # content column of the open list item (0 = none)
    empty_item = False
    list_depth = 0  # blockquote depth of that list item
    stack: list[tuple[int, int]] = []  # open list items: (content column, blockquote depth)
    para: list[str] = []
    odd = [False]  # the open paragraph holds a line that renderers read differently
    para_depth = [0]  # blockquote depth of the open paragraph
    ref_pending = False  # a "[label]:" line waits for its destination on the next line
    ref_title = False  # a reference definition may take a title on the next line
    title_close = ""  # closing quote of a multi-line reference title

    guarded = False  # this line lies in an ambiguous region (see guard)

    def add(ln):
        if guarded:
            odd[0] = True  # a paragraph that touches an ambiguous region is protected whole
        para.append(ln)

    def flush():
        if para:
            chunk = "".join(para)
            out.append((odd[0] or "`" in chunk or ("[" in chunk and "]" in chunk) or bool(_LINK_HINT.search(chunk)), chunk))
            para.clear()
            odd[0] = False

    for n, m_line in enumerate(_LINE_RE.finditer(text)):
        if guard_next:
            guard, guard_next = True, False
        line = m_line.group(0)
        body = line.rstrip("\n").rstrip("\r")
        if n == 0:
            body = body.lstrip(_BOM)
        prefix = _CONTAINER.match(body).group(0)
        depth = prefix.count(">")
        q = body[len(prefix):]
        rest = body[_BQ_ONLY.match(body).end():]
        blank = not rest.strip()  # "* * *" or "- " leave q empty but are not blank
        m = _MARKER.search(prefix)
        marker = bool(m)
        if fence and depth < fence[2]:
            fence = None  # the blockquote that held the fence has ended
        if fence:
            char, length, fdepth, cc, top, in_item, outer = fence
            if outer and body.strip() and _cols(body, outer + 1) < outer:
                fence = None  # the list item around the blockquote has ended: read this line again
        if fence:
            char, length, fdepth, cc, top, in_item, outer = fence
            if blank and depth == fdepth:
                out.append((True, line))
                continue
            if depth > fdepth:
                if in_item and _cols(body, cc + 4) < cc:
                    fence = None  # a blockquote at a lower indent ends the list item: read again
                else:
                    out.append((True, line))
                    continue
            else:
                ind = _indent(body, rest, cc + 4)
                if ind < cc and in_item:
                    fence = None  # the list item that held the fence has ended: read this line again
                else:
                    c = _FENCE_CLOSE.match(rest)
                    if c and ind <= top and c.group(2)[0] == char and len(c.group(2)) >= length:
                        fence = None  # closer
                    out.append((True, line))
                    continue
        if raw_end is not None and depth < raw_depth and not raw_in_item and body.strip():
            raw_end = None  # the blockquote that held the HTML block has ended: read this line again
        if raw_end is not None:
            outside = False
            if body.strip() and stack:
                col = _cols(body, 4096)
                while stack and (depth < stack[-1][1] or col < stack[-1][0]):
                    stack.pop()  # a line at a lower column closes the list items around the HTML block
                    outside = True
                list_cc, list_depth = stack[-1] if stack else (0, 0)
            if outside and raw_end == "" and raw_in_item:
                # A type 6/7 HTML block ends with its list item; read this line again, guarded.
                raw_end, raw_in_item, guard = None, False, True
        if raw_end is not None:
            out.append((True, line))
            by_blank = raw_end == "" and blank and depth == raw_depth
            if by_blank or (raw_end and _raw_ended(raw_end, body.lower())):
                raw_end = None
                if by_blank:
                    guard = False  # a blank line ends the block and the uncertainty with it
                elif raw_in_item and outside and _TAG_LINE.match(q):
                    # The end tag sits outside the item: CommonMark reads it as a new HTML block
                    # that runs to the next blank line.
                    raw_end, raw_depth, raw_in_item = "", depth, False
                else:
                    guard = guard or raw_in_item  # an HTML block in a list item: unsure where it really ends
            continue
        guarded = False
        if guard:
            if body.strip():
                guarded = True  # ambiguous region: read as usual, but protect everything up to the next blank line
            else:
                guard = False
        ws = _indent(body, rest, 4096)
        if para and depth > para_depth[0]:
            flush()  # a blockquote starts: the paragraph before it has ended
        if marker and m.start() >= len(body) - len(rest):
            if ws - (list_cc if (list_cc and depth == list_depth) else 0) >= 4:
                marker = False  # indented 4+ columns into its container: code or paragraph text, not a list
        outside_item = bool(list_cc) and depth > list_depth and _cols(body, list_cc) < list_cc
        if (para and depth == para_depth[0] and not outside_item and base <= ws < base + 4
                and _SETEXT.match(rest.lstrip(" \t"))):
            add(line)  # setext underline (also "-" or "- "): the heading ends here
            flush()
            continue
        if marker and para and not list_cc and para_depth[0] == depth and not _THEMATIC.match(rest):
            # Only "1." and non-empty items can interrupt a paragraph; anything else is paragraph text.
            num = _ORDERED.match(rest.lstrip(" \t"))
            if not q.strip() or (num and int(num.group(1)) != 1) or ws - base >= 4:
                add(line)  # paragraph continuation text, not a list item
                odd[0] = True  # renderers differ on such lines: protect the whole paragraph
                continue
        thematic = bool(_THEMATIC.match(rest))
        if thematic:
            marker = False
            list_cc = 0
            stack.clear()
        f = _FENCE_OPEN.match(q)
        is_fence = bool(f) and not (f.group(1)[0] == "`" and "`" in q[f.end():])
        code_start = False
        if q.strip() and prefix.rstrip(" \t").endswith(">"):
            gtc = len(prefix.rstrip(" \t"))  # index just after the last ">"
            if _vcol(body, len(prefix)) - _vcol(body, gtc) - 1 >= 4 and (">" in prefix[:gtc] and _MARKER.search(prefix)):
                code_start = True  # list item holding a blockquote whose content is indented code
        # Track the open list item (content column) at this blockquote depth.
        if marker:
            mark = rest[:len(rest) - len(q)]
            # Columns in the frame of this line's blockquote content (tabs from their real column).
            head = body[:len(body) - len(rest)]
            cs = _vcol(body, head.rfind(">") + 1) + 1 if ">" in head else 0
            q_at = len(body) - len(q)
            m_end = q_at - (len(mark) - len(mark.rstrip(" \t")))
            if ">" in prefix[m.start():]:  # the item holds a blockquote: its content starts at the ">"
                guard_next = True  # renderers differ on what follows: protect up to the next blank line
                list_cc = _cols(body[:prefix.index(">", m.start())].translate(_MARKS_TO_SPACE), 4096)
                empty_item = False
            elif not q.strip():  # empty item: content column is the marker width + 1
                list_cc = _vcol(body, m_end) - cs + 1
                empty_item = True
            else:
                list_cc = _vcol(body, q_at) - cs
                empty_item = False
                after = _vcol(body, m_end) - cs  # column just after the marker
                if list_cc - after >= 5:
                    list_cc = after + 1  # CommonMark W+1: the item starts with indented code
                    code_start = True
            list_depth = prefix[:m.start()].count(">")
            lead0 = _cols(body, 4096)
            while stack and (stack[-1][1] > list_depth
                             or (stack[-1][1] == list_depth and stack[-1][0] > ws)
                             or (stack[-1][1] < list_depth and lead0 < stack[-1][0])):
                stack.pop()  # items this line is not inside are closed
            seg_at = len(body) - len(rest)
            starts = [seg_at + x.start() for x in _MARK_RE.finditer(rest[:len(rest) - len(q)])]
            if len(starts) > 1:  # "- - a": each outer marker opens an item whose content is the next marker
                want, col, k = set(starts[1:]), 0, 0
                for k, ch in enumerate(body[:starts[-1] + 1]):
                    if k in want:
                        stack.append((col - cs, list_depth))
                    col = (col // 4 + 1) * 4 if ch == "\t" else col + 1
            stack.append((list_cc, list_depth))
        elif empty_item and blank:
            list_cc = 0  # an empty item followed by a blank line has ended
            if stack:
                stack.pop()
            if stack:
                list_cc, list_depth = stack[-1]
            empty_item = False
        elif list_cc and (depth < list_depth
                          or (depth > list_depth and _cols(body, list_cc) < list_cc)
                          or (depth == list_depth and not blank and ws < list_cc)):
            # A line at a lower indent ends the list item, unless it is a lazy paragraph line.
            hb0 = _HTML_BLOCK.match(q)
            starts_block = (is_fence or thematic or depth != list_depth or bool(_ATX.match(q))
                            or (hb0 and hb0.group(1).lower() in _HTML_BLOCK_TAGS)
                            or _RAW_HTML_OPEN.match(q) or _special_html_end(q))
            if not para or starts_block:
                # Close the items this line is not inside; an outer item may still hold it.
                col = _cols(body, 4096) if depth > list_depth else ws
                while stack and (depth < stack[-1][1] or col < stack[-1][0]):
                    stack.pop()
                list_cc, list_depth = stack[-1] if stack else (0, 0)
                flush()  # a block start at a lower indent cannot continue the item's paragraph
        base = list_cc if (list_cc and depth == list_depth) else 0  # container column of this line
        if code_start:
            flush()
            out.append((True, line))  # the item (or quote in it) starts with indented code
            continue
        if is_fence and (marker or ws - base < 4):
            flush()
            if marker:
                cc = list_cc
            else:
                cc = base
            if marker and ">" in prefix and prefix.index(">") > m.start():
                cc = 0  # list item holding a blockquote: the quote's own rules apply inside it
                outer = _cols(body[:prefix.index(">", m.start())].translate(_MARKS_TO_SPACE), 4096)
            else:
                outer = 0
            fence = (f.group(1)[0], len(f.group(1)), depth, cc, cc + 3, cc > 0, outer)
            out.append((True, line))
            continue
        h = _RAW_HTML_OPEN.match(q)
        special = None if h else _special_html_end(q)
        if (h or special) and ws - base < 4:
            flush()
            out.append((True, line))
            closer = special or "</"
            skip = 4 if closer in ("</", "-->") else 2
            if (list_cc or marker) and _raw_ended(closer, q.lower()[skip:]):
                guard_next = True  # an HTML block in a list item that ends on its own line
            if not _raw_ended(closer, q.lower()[skip:]):
                raw_end = closer
                raw_depth = depth
                raw_in_item = bool(list_cc) or marker  # in a list item: keep protecting when unsure
            continue
        hb = _HTML_BLOCK.match(q)
        if hb and ws - base < 4 and (not para or hb.group(1).lower() in _HTML_BLOCK_TAGS):
            flush()
            out.append((True, line))
            raw_end = ""  # other HTML blocks run to the next blank line
            raw_depth = depth
            raw_in_item = bool(list_cc) or marker
            continue
        if title_close:
            if blank:
                title_close = ""
            else:
                out.append((True, line))  # inside a multi-line reference title
                if _unescaped(rest, title_close) >= 0:
                    title_close = ""
                continue
        if ref_title and not blank:
            state, closer = _title(rest)
            if state:
                ref_title = False
                title_close = closer  # "" when the title closes on this line
                out.append((True, line))  # title line of the reference definition above
                continue
        ref_title = False
        if ref_pending:
            ref_pending = False
            if not blank and ws - base < 4 and _REFDEST.match(q):
                out.append((True, line))  # destination of the "[label]:" line above
                ref_title = True
                continue
            odd[0] = True  # "[label]:" was paragraph text after all: protect that paragraph
        rd = None if (para or marker or ws - base >= 4) else _REFDEF.match(q)
        if rd:
            out.append((True, line))  # link reference definition: never fixed, not a paragraph
            ref_pending = not rd.group(1).strip()
            ref_title = not ref_pending
            state, closer = _def_title(rd.group(1))
            if state:
                ref_title = False
                title_close = closer  # an open title continues on the next lines
            continue
        if q.strip() and "\t" in body[:len(body) - len(q)] and (list_cc or marker):
            # A tab in the indentation of a list item or blockquote: renderers differ, so protect.
            if not para:
                para_depth[0] = depth
            add(line)
            odd[0] = True
            continue
        if blank or thematic or not q.strip():
            flush()
            out.append((guarded, line))
            continue
        if (marker or ws - base < 4) and _ATX.match(q):
            flush()
            add(line)  # an ATX heading is one line: nothing continues it
            flush()
            continue
        if marker:
            flush()  # each list item starts its own paragraph
        if ws - base >= 4 and not marker:
            if para:
                add(line)  # a lazy continuation line belongs to the paragraph
            else:
                out.append((True, line))  # indented code
            continue
        if not para:
            para_depth[0] = depth
        add(line)
    flush()
    return out


def has_arabic(text: str) -> bool:
    return bool(ARABIC_RE.search(text or ""))


def arabic_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if ARABIC_RE.match(c)) / len(letters)


def _segments(text: str, markdown: bool = False):
    """Yield (is_protected, chunk) covering the whole text in order."""
    if markdown:
        for protected, block in _md_blocks(text):
            if protected:
                yield True, block
            else:
                yield from _segments(block, False)
        return
    pos = 0
    for m in PROTECTED_RE.finditer(text):
        if m.start() > pos:
            yield False, text[pos:m.start()]
        yield True, m.group(0)
        pos = m.end()
    if pos < len(text):
        yield False, text[pos:]


def _snippet(text: str, start: int, end: int, pad: int = 12) -> str:
    return text[max(0, start - pad): end + pad].replace("\n", " ")


def check_text(text: str, location: str = "text", limit: int | None = None, markdown: bool = False) -> list[dict]:
    """Report rule matches; stop once `limit` findings are collected (None = no limit, else int >= 1)."""
    check_limit(limit)
    findings: list[dict] = []
    if not text:
        return findings
    for protected, chunk in _segments(text, markdown):
        if protected:
            continue
        pf = PRESENTATION_FORMS_RE.findall(chunk)
        if pf:
            findings.append({
                "rule": "AR003", "severity": "error",
                "message": f"{len(pf)} presentation-form characters; search and sorting will fail",
                "location": location, "snippet": "".join(pf[:10]),
            })
            if limit is not None and len(findings) >= limit:
                return findings
        if not has_arabic(chunk):
            continue
        for rid, sev, msg, rx, _ in _RULES:
            for m in rx.finditer(chunk):
                findings.append({"rule": rid, "severity": sev, "message": msg,
                                 "location": location, "snippet": _snippet(chunk, m.start(), m.end())})
                if limit is not None and len(findings) >= limit:
                    return findings
    return findings


def _fix_chunk(chunk: str) -> str:
    if PRESENTATION_FORMS_RE.search(chunk):
        chunk = PRESENTATION_FORMS_RE.sub(lambda m: unicodedata.normalize("NFKC", m.group(0)), chunk)
    if not has_arabic(chunk):
        return chunk
    for _, _, _, rx, repl in _RULES:
        chunk = rx.sub(repl, chunk)
    return chunk


def fix_text(text: str, markdown: bool = False) -> str:
    """Safe fixes only; URLs, e-mails and code are left as they are. Idempotent."""
    out = []
    for protected, chunk in _segments(text, markdown):
        if protected:
            out.append(chunk)
            continue
        out.append(_fix_chunk(chunk))  # one pass is stable: see the property test
    return "".join(out)
