"""Core checks and fixes for Arabic (RTL) text.

Pure standard library. Each finding is a dict:
{"rule": str, "severity": "error"|"warning"|"info", "message": str, "location": str, "snippet": str}
"""
from __future__ import annotations

import re
import unicodedata

ARABIC_LETTER = r"[؀-ۿݐ-ݿࢠ-ࣿ]"
ARABIC_RE = re.compile(ARABIC_LETTER)
PRESENTATION_FORMS_RE = re.compile(r"[ﭐ-﷿ﹰ-﻿]")
TATWEEL = "ـ"

# Latin punctuation directly after an Arabic letter (optionally a space) -> Arabic form
_PUNCT_MAP = {",": "،", "?": "؟", ";": "؛"}
LATIN_PUNCT_RE = re.compile(rf"({ARABIC_LETTER})\s?([,?;])")
SPACE_BEFORE_PUNCT_RE = re.compile(r"(\S)[  ]+([،؛؟.!:])")
REPEATED_TATWEEL_RE = re.compile(TATWEEL + r"{2,}")

RULES = {
    "AR001": "Latin comma/question mark/semicolon used after Arabic text",
    "AR002": "Space before punctuation mark",
    "AR003": "Arabic presentation forms (text likely copied from a PDF); normalize with NFKC",
    "AR004": "Repeated tatweel (kashida) used for stretching",
    "AR005": "Arabic text without RTL direction",
    "AR006": "Arabic run without a complex-script font set",
}


def has_arabic(text: str) -> bool:
    return bool(ARABIC_RE.search(text or ""))


def arabic_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if ARABIC_RE.match(c)) / len(letters)


def _snippet(text: str, start: int, end: int, pad: int = 12) -> str:
    return text[max(0, start - pad): end + pad].replace("\n", " ")


def check_text(text: str, location: str = "text") -> list[dict]:
    findings: list[dict] = []
    if not has_arabic(text) and not PRESENTATION_FORMS_RE.search(text or ""):
        return findings
    for m in LATIN_PUNCT_RE.finditer(text):
        findings.append({
            "rule": "AR001", "severity": "warning",
            "message": f"'{m.group(2)}' after Arabic text; use '{_PUNCT_MAP[m.group(2)]}'",
            "location": location, "snippet": _snippet(text, m.start(), m.end()),
        })
    for m in SPACE_BEFORE_PUNCT_RE.finditer(text):
        if has_arabic(m.group(1)) or has_arabic(_snippet(text, m.start(), m.end())):
            findings.append({
                "rule": "AR002", "severity": "warning",
                "message": "Remove the space before the punctuation mark",
                "location": location, "snippet": _snippet(text, m.start(), m.end()),
            })
    pf = PRESENTATION_FORMS_RE.findall(text)
    if pf:
        findings.append({
            "rule": "AR003", "severity": "error",
            "message": f"{len(pf)} presentation-form characters; search and sorting will fail",
            "location": location, "snippet": "".join(pf[:10]),
        })
    for m in REPEATED_TATWEEL_RE.finditer(text):
        findings.append({
            "rule": "AR004", "severity": "info",
            "message": "Stretching with tatweel breaks search and justification; prefer CSS/Word justification",
            "location": location, "snippet": _snippet(text, m.start(), m.end()),
        })
    return findings


def fix_text(text: str) -> str:
    """Safe, reversible-in-meaning fixes only."""
    if PRESENTATION_FORMS_RE.search(text):
        text = "".join(
            unicodedata.normalize("NFKC", ch) if PRESENTATION_FORMS_RE.match(ch) else ch
            for ch in text
        )
    if not has_arabic(text):
        return text
    text = LATIN_PUNCT_RE.sub(lambda m: m.group(1) + _PUNCT_MAP[m.group(2)], text)
    text = SPACE_BEFORE_PUNCT_RE.sub(
        lambda m: m.group(1) + m.group(2) if has_arabic(m.group(1)) else m.group(0), text
    )
    text = REPEATED_TATWEEL_RE.sub("", text)
    return text
