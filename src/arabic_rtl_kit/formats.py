"""Checks for HTML and DOCX files."""
from __future__ import annotations

import zipfile
from html.parser import HTMLParser
from xml.etree import ElementTree as ET

from .core import arabic_ratio, check_text, has_arabic

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class _HTMLScanner(HTMLParser):
    BLOCK = {"p", "div", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "span", "a", "button", "label", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root_attrs: dict | None = None
        self.stack: list[tuple[str, str | None]] = []  # (tag, dir)
        self.texts: list[tuple[str, str, str | None]] = []  # (path, text, effective dir)
        self.all_text: list[str] = []

    def _effective_dir(self):
        for _, d in reversed(self.stack):
            if d:
                return d
        return None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.root_attrs = a
        if tag in ("br", "img", "meta", "link", "input", "hr"):
            return
        self.stack.append((tag, (a.get("dir") or "").lower() or None))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if not data.strip():
            return
        if self.stack and self.stack[-1][0] in ("script", "style"):
            return
        path = "/".join(t for t, _ in self.stack[-3:]) or "root"
        self.texts.append((path, data, self._effective_dir()))
        self.all_text.append(data)


def check_html(content: str, name: str = "file.html") -> list[dict]:
    s = _HTMLScanner()
    s.feed(content)
    findings: list[dict] = []
    full = " ".join(s.all_text)
    root = s.root_attrs or {}
    if arabic_ratio(full) >= 0.5:
        if (root.get("dir") or "").lower() != "rtl":
            findings.append({"rule": "AR005", "severity": "error",
                             "message": 'Mostly Arabic page: add dir="rtl" to <html>',
                             "location": f"{name}:<html>", "snippet": ""})
        if not (root.get("lang") or "").lower().startswith("ar"):
            findings.append({"rule": "AR005", "severity": "warning",
                             "message": 'Add lang="ar" to <html> (fonts, screen readers, hyphenation)',
                             "location": f"{name}:<html>", "snippet": ""})
    for path, text, d in s.texts:
        if has_arabic(text) and arabic_ratio(text) >= 0.5 and d == "ltr":
            findings.append({"rule": "AR005", "severity": "warning",
                             "message": 'Arabic text inside dir="ltr"',
                             "location": f"{name}:{path}", "snippet": text.strip()[:40]})
        findings.extend(check_text(text, f"{name}:{path}"))
    return findings


def check_docx(path: str) -> list[dict]:
    findings: list[dict] = []
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml")
        styles = z.read("word/styles.xml") if "word/styles.xml" in z.namelist() else b""
    root = ET.fromstring(xml)
    default_cs_font = b'w:cs=' in styles or b"w:cstheme=" in styles
    for i, p in enumerate(root.iter(W + "p"), start=1):
        text = "".join(t.text or "" for t in p.iter(W + "t"))
        if not has_arabic(text):
            continue
        loc = f"{path}:paragraph {i}"
        ppr = p.find(W + "pPr")
        if arabic_ratio(text) >= 0.5 and (ppr is None or ppr.find(W + "bidi") is None):
            findings.append({"rule": "AR005", "severity": "error",
                             "message": "Arabic paragraph without right-to-left (bidi) setting",
                             "location": loc, "snippet": text[:40]})
        for r in p.iter(W + "r"):
            rt = "".join(t.text or "" for t in r.iter(W + "t"))
            if not has_arabic(rt):
                continue
            rpr = r.find(W + "rPr")
            if rpr is None or rpr.find(W + "rtl") is None:
                findings.append({"rule": "AR005", "severity": "warning",
                                 "message": "Arabic run without <w:rtl/>; numbers and punctuation may flip",
                                 "location": loc, "snippet": rt[:40]})
            fonts = rpr.find(W + "rFonts") if rpr is not None else None
            has_cs = fonts is not None and (fonts.get(W + "cs") or fonts.get(W + "cstheme"))
            if not has_cs and not default_cs_font:
                findings.append({"rule": "AR006", "severity": "info",
                                 "message": "No complex-script font; Word falls back to a default Arabic font",
                                 "location": loc, "snippet": rt[:40]})
        findings.extend(check_text(text, loc))
    return findings
