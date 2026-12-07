"""Checks for HTML, CSV and DOCX files."""
from __future__ import annotations

import csv
import io
import re
import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

import os

from .core import PRESENTATION_FORMS_RE, arabic_ratio, check_limit, check_text, has_arabic

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MAX_DEPTH = 1000
_FALSE = {"0", "false", "off"}
# Languages written in Arabic script (primary subtags), accepted as the page language.
ARABIC_SCRIPT_LANGS = {"ar", "fa", "ur", "ps", "ckb", "ku", "sd", "ug", "prs", "pnb", "bal", "bqi",
                       "glk", "mzn", "azb", "lrc", "khw", "ks", "bft", "skr", "hnd"}
DOCTYPE_RE = re.compile(rb"<!(DOCTYPE|ENTITY)", re.I)
MAX_RATIO = 200  # unzipped/zipped; real Word XML is usually below 30
XML_ENCODING_RE = re.compile(rb"encoding\s*=\s*[\"']([A-Za-z0-9._-]{1,40})[\"']")


class NestingError(ValueError):
    pass


# ---------------- HTML ----------------
# Start tags that implicitly close an open element, as browsers do (HTML optional end tags).
_BLOCK = {"address", "article", "aside", "blockquote", "details", "div", "dl", "fieldset", "figcaption",
          "figure", "footer", "form", "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "main", "menu",
          "nav", "ol", "p", "pre", "section", "table", "ul"}
_IMPLIED = {"li": {"li", "p"}, "dt": {"dt", "dd", "p"}, "dd": {"dt", "dd", "p"},
            "td": {"td", "th", "p"}, "th": {"td", "th", "p"}, "tr": {"tr", "td", "th", "p"},
            "tbody": {"tbody", "thead", "tr", "td", "th"}, "thead": {"tbody", "tr", "td", "th"},
            "tfoot": {"tbody", "thead", "tr", "td", "th"},
            "option": {"option"}, "optgroup": {"option", "optgroup"}}
_INLINE = {"a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "dfn", "em", "font", "i", "kbd", "label",
           "mark", "q", "s", "samp", "small", "span", "strong", "sub", "sup", "time", "u", "var"}


class _HTMLScanner(HTMLParser):
    VOID = {"br", "img", "meta", "link", "input", "hr", "area", "base", "col", "embed",
            "source", "track", "wbr", "param"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root_attrs: dict = {}
        self.body_dir: str | None = None
        self.stack: list[tuple[str, str | None]] = []  # (tag, effective dir), inherited at push
        self.texts: list[tuple[str, str, str | None]] = []
        self.all_text: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.root_attrs = a
        if tag == "body" and a.get("dir"):
            self.body_dir = (a.get("dir") or "").lower()
        if tag in self.VOID:
            return
        closes = _IMPLIED.get(tag, {"p"} if tag in _BLOCK else set())
        while closes:
            # look down through inline elements (browsers close them with their parent)
            i = len(self.stack) - 1
            while i >= 0 and self.stack[i][0] in _INLINE:
                i -= 1
            if i >= 0 and self.stack[i][0] in closes:
                del self.stack[i:]
            else:
                break
        own = (a.get("dir") or "").lower() or None
        inherited = self.stack[-1][1] if self.stack else None
        self.stack.append((tag, own or inherited))
        if len(self.stack) > MAX_DEPTH:
            raise NestingError(f"HTML nesting deeper than {MAX_DEPTH} levels")

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):  # depth is capped, so this stays cheap
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if not data.strip():
            return
        if self.stack and self.stack[-1][0] in ("script", "style"):
            return
        path = "/".join(t for t, _ in self.stack[-3:]) or "root"
        self.texts.append((path, data, self.stack[-1][1] if self.stack else None))
        self.all_text.append(data)


def check_html(content: str, name: str = "file.html", limit: int | None = None) -> list[dict]:
    check_limit(limit)
    s = _HTMLScanner()
    s.feed(content)
    s.close()
    findings: list[dict] = []
    full = " ".join(s.all_text)
    root = s.root_attrs
    page_dir = s.body_dir or (root.get("dir") or "").lower()  # body is closer to the content
    page_lang = (root.get("lang") or "").strip().lower().replace("_", "-").split("-")[0]
    mostly_arabic = arabic_ratio(full) >= 0.5
    if mostly_arabic:
        if page_dir not in ("rtl", "auto"):
            findings.append({"rule": "AR005", "severity": "error",
                             "message": 'Mostly Arabic page: add dir="rtl" to <html> (or <body>)',
                             "location": f"{name}:<html>", "snippet": ""})
        if page_lang not in ARABIC_SCRIPT_LANGS:
            findings.append({"rule": "AR005", "severity": "warning",
                             "message": 'Add the page language to <html>, e.g. lang="ar" (fonts, screen readers)',
                             "location": f"{name}:<html>", "snippet": ""})
    for path, text, d in s.texts:
        if has_arabic(text) and arabic_ratio(text) >= 0.5 and d == "ltr":
            findings.append({"rule": "AR005", "severity": "warning",
                             "message": 'Arabic text inside dir="ltr"',
                             "location": f"{name}:{path}", "snippet": text.strip()[:40]})
        elif (has_arabic(text) and arabic_ratio(text) >= 0.5 and d is None and not mostly_arabic
              and page_dir not in ("rtl", "auto")):
            findings.append({"rule": "AR005", "severity": "warning",
                             "message": 'Arabic text in a left-to-right page: add dir="rtl" or dir="auto" to its element',
                             "location": f"{name}:{path}", "snippet": text.strip()[:40]})
        if limit is not None and len(findings) >= limit:
            break
        findings.extend(check_text(text, f"{name}:{path}", None if limit is None else limit - len(findings)))
        if limit is not None and len(findings) >= limit:
            break
    return findings if limit is None else findings[:limit]


# ---------------- CSV ----------------
def check_csv(content: str, name: str = "file.csv", limit: int | None = None) -> list[dict]:
    """Check each cell on its own, so the comma delimiter is never reported."""
    check_limit(limit)
    findings: list[dict] = []
    csv.field_size_limit(50 * 1024 * 1024)
    try:
        dialect = csv.Sniffer().sniff(content[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    for r, row in enumerate(csv.reader(io.StringIO(content), dialect), start=1):
        for c, cell in enumerate(row, start=1):
            findings.extend(check_text(cell, f"{name}:row {r} col {c}", None if limit is None else limit - len(findings)))
            if limit is not None and len(findings) >= limit:
                return findings
    return findings


# ---------------- DOCX ----------------
def _on(el) -> bool:
    """A Word on/off property: present and not w:val=0/false/off."""
    return el is not None and (el.get(W + "val") or "true").lower() not in _FALSE


def _parse_styles(data: bytes):
    """Return (default_bidi, default_rtl, default_cs_font, styles) from styles.xml."""
    default_bidi = default_rtl = default_cs = False
    styles: dict[str, dict] = {}
    if not data:
        return default_bidi, default_rtl, default_cs, styles, None
    root = _parse_capped(data)
    default_para = None
    dd = root.find(W + "docDefaults")
    if dd is not None:
        ppr = dd.find(f"{W}pPrDefault/{W}pPr")
        rpr = dd.find(f"{W}rPrDefault/{W}rPr")
        default_bidi = _on(ppr.find(W + "bidi")) if ppr is not None else False
        if rpr is not None:
            default_rtl = _on(rpr.find(W + "rtl"))
            f = rpr.find(W + "rFonts")
            default_cs = f is not None and bool(f.get(W + "cs") or f.get(W + "cstheme"))
    for st in root.findall(W + "style"):
        sid = st.get(W + "styleId")
        if not sid:
            continue
        if st.get(W + "type") == "paragraph" and (st.get(W + "default") or "").lower() in ("1", "true", "on"):
            default_para = sid
        ppr, rpr = st.find(W + "pPr"), st.find(W + "rPr")
        based = st.find(W + "basedOn")
        f = rpr.find(W + "rFonts") if rpr is not None else None
        styles[sid] = {
            "based": based.get(W + "val") if based is not None else None,
            "bidi": None if ppr is None or ppr.find(W + "bidi") is None else _on(ppr.find(W + "bidi")),
            "rtl": None if rpr is None or rpr.find(W + "rtl") is None else _on(rpr.find(W + "rtl")),
            "cs": True if f is not None and (f.get(W + "cs") or f.get(W + "cstheme")) else None,
        }
    return default_bidi, default_rtl, default_cs, styles, default_para


def _parse_capped(data: bytes):
    """ElementTree parse with the same nesting cap as the document."""
    depth = 0
    root = None
    for event, el in ET.iterparse(io.BytesIO(data), events=("start", "end")):
        if event == "start":
            depth += 1
            if root is None:
                root = el
            if depth > MAX_DEPTH:
                raise NestingError(f"styles nesting deeper than {MAX_DEPTH} levels")
        else:
            depth -= 1
    return root


def _style_prop(styles: dict, sid: str | None, key: str):
    seen = 0
    while sid and sid in styles and seen < 20:
        v = styles[sid][key]
        if v is not None:
            return v
        sid, seen = styles[sid]["based"], seen + 1
    return None


def _read_member(z: zipfile.ZipFile, name: str, max_bytes: int) -> bytes:
    info = z.getinfo(name)
    if info.file_size > max_bytes:
        raise ValueError(f"{name} larger than 50 MB when unzipped")
    if info.file_size > 1024 * 1024 and info.file_size > MAX_RATIO * max(info.compress_size, 1):
        raise ValueError(f"{name} is compressed more than {MAX_RATIO}:1 (possible zip bomb)")
    data = z.read(name)
    # Word writes UTF-8. Refusing every other encoding makes the byte-level DTD check below complete.
    try:
        data.decode("utf-8")  # every byte, so no other encoding (UTF-16/32, Latin-1, ...) gets through
    except UnicodeDecodeError:
        raise ValueError(f"{name} is not UTF-8 (Word XML is always UTF-8)") from None
    if b"\x00" in data:
        raise ValueError(f"{name} is not UTF-8 (Word XML is always UTF-8)")
    head = data[3:] if data.startswith(b"\xef\xbb\xbf") else data
    if head.lstrip()[:5] == b"<?xml":
        end = head.find(b"?>", 0, 4096)
        if end < 0:
            raise ValueError(f"{name} has an unterminated or oversized XML declaration")
        m = XML_ENCODING_RE.search(head[:end])
        if m and m.group(1).lower() not in (b"utf-8", b"utf8"):
            raise ValueError(f"{name} declares encoding {m.group(1).decode()!r}; Word XML must be UTF-8")
    if DOCTYPE_RE.search(data):
        raise ValueError(f"{name} contains a DTD or entity declaration, which Word files never need")
    return data


def check_docx(path: str, max_bytes: int = 50 * 1024 * 1024, limit: int | None = None) -> list[dict]:
    check_limit(limit)
    if os.path.getsize(path) > max_bytes:
        raise ValueError(f"file larger than {max_bytes} bytes")
    findings: list[dict] = []
    with zipfile.ZipFile(path) as z:
        xml = _read_member(z, "word/document.xml", max_bytes)  # KeyError if missing
        styles_xml = _read_member(z, "word/styles.xml", max_bytes) if "word/styles.xml" in z.namelist() else b""
    d_bidi, d_rtl, d_cs, styles, default_para = _parse_styles(styles_xml)

    def full() -> bool:
        return limit is not None and len(findings) >= limit

    # One streaming pass: a paragraph's text is the text of its own runs only.
    depth = 0
    para_no = 0
    paras: list[dict] = []  # stack of open paragraphs
    for event, el in ET.iterparse(io.BytesIO(xml), events=("start", "end")):
        if event == "start":
            if depth == 0 and el.tag != W + "document":
                raise ValueError("not a Word document (unexpected root element)")
            depth += 1
            if depth > MAX_DEPTH:
                raise NestingError(f"document nesting deeper than {MAX_DEPTH} levels")
            if el.tag == W + "p":
                para_no += 1
                paras.append({"no": para_no, "text": [], "runs": []})
            continue
        depth -= 1
        if el.tag == W + "r" and paras:
            rt = "".join(t.text or "" for t in el.findall(W + "t"))
            rpr = el.find(W + "rPr")
            rstyle = rpr.find(W + "rStyle") if rpr is not None else None
            rsid = rstyle.get(W + "val") if rstyle is not None else None
            rtl_el = rpr.find(W + "rtl") if rpr is not None else None
            rtl = _on(rtl_el) if rtl_el is not None else _style_prop(styles, rsid, "rtl")
            fonts = rpr.find(W + "rFonts") if rpr is not None else None
            cs = bool(fonts is not None and (fonts.get(W + "cs") or fonts.get(W + "cstheme"))) \
                or bool(_style_prop(styles, rsid, "cs"))
            paras[-1]["text"].append(rt)
            paras[-1]["runs"].append((rt, rtl, cs))
            el.clear()
        elif el.tag == W + "p" and paras:
            p = paras.pop()
            text = "".join(p["text"])
            if has_arabic(text) or PRESENTATION_FORMS_RE.search(text):
                ppr = el.find(W + "pPr")
                pstyle = ppr.find(W + "pStyle") if ppr is not None else None
                psid = pstyle.get(W + "val") if pstyle is not None else None
                if psid not in styles:
                    psid = default_para  # Word falls back to the default paragraph style
                bidi_el = ppr.find(W + "bidi") if ppr is not None else None
                if bidi_el is not None:
                    bidi = _on(bidi_el)
                else:
                    sb = _style_prop(styles, psid, "bidi")
                    bidi = d_bidi if sb is None else sb
                pcs = bool(_style_prop(styles, psid, "cs"))
                loc = f"{path}:paragraph {p['no']}"
                if arabic_ratio(text) >= 0.5 and not bidi:
                    findings.append({"rule": "AR005", "severity": "error",
                                     "message": "Arabic paragraph without right-to-left (bidi) setting",
                                     "location": loc, "snippet": text[:40]})
                    if full():
                        return findings
                for rt, rtl, cs in p["runs"]:
                    if not has_arabic(rt):
                        continue
                    if rtl is None:
                        rtl = _style_prop(styles, psid, "rtl")
                        rtl = d_rtl if rtl is None else rtl
                    if not rtl:
                        findings.append({"rule": "AR005", "severity": "warning",
                                         "message": "Arabic run without <w:rtl/>; numbers and punctuation may flip",
                                         "location": loc, "snippet": rt[:40]})
                        if full():
                            return findings
                    if not (cs or pcs or d_cs):
                        findings.append({"rule": "AR006", "severity": "info",
                                         "message": "No complex-script font; Word falls back to a default Arabic font",
                                         "location": loc, "snippet": rt[:40]})
                        if full():
                            return findings
                findings.extend(check_text(text, loc, None if limit is None else limit - len(findings)))
                if full():
                    return findings
            el.clear()
    return findings
