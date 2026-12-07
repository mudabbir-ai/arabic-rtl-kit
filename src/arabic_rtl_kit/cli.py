"""Command line: arabic-rtl-kit check|fix|rules"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import RULES, check_text, fix_text
from .formats import check_docx, check_html

TEXT_EXT = {".txt", ".md", ".csv"}
HTML_EXT = {".html", ".htm"}


def check_path(p: Path) -> list[dict]:
    ext = p.suffix.lower()
    if ext == ".docx":
        return check_docx(str(p))
    content = p.read_text(encoding="utf-8")
    if ext in HTML_EXT:
        return check_html(content, str(p))
    return check_text(content, str(p))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="arabic-rtl-kit",
                                 description="Check and fix Arabic RTL issues in text, HTML and Word files.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="report issues")
    c.add_argument("files", nargs="+")
    c.add_argument("--json", action="store_true")
    c.add_argument("--fail-on", choices=["error", "warning", "never"], default="error")
    f = sub.add_parser("fix", help="fix punctuation, spacing, presentation forms (text files only)")
    f.add_argument("file")
    f.add_argument("-o", "--output", help="output file (default: print)")
    sub.add_parser("rules", help="list rules")
    a = ap.parse_args(argv)

    if a.cmd == "rules":
        for k, v in RULES.items():
            print(f"{k}  {v}")
        return 0
    if a.cmd == "fix":
        p = Path(a.file)
        if p.suffix.lower() not in TEXT_EXT:
            print("fix supports .txt/.md/.csv only in v0.1", file=sys.stderr)
            return 2
        out = fix_text(p.read_text(encoding="utf-8"))
        if a.output:
            Path(a.output).write_text(out, encoding="utf-8")
        else:
            sys.stdout.write(out)
        return 0

    findings: list[dict] = []
    for name in a.files:
        findings.extend(check_path(Path(name)))
    if a.json:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
    else:
        for x in findings:
            print(f"{x['severity'].upper():7} {x['rule']} {x['location']}: {x['message']}"
                  + (f"  «{x['snippet']}»" if x["snippet"] else ""))
        print(f"\n{len(findings)} finding(s)")
    levels = {"error": {"error"}, "warning": {"error", "warning"}, "never": set()}[a.fail_on]
    return 1 if any(x["severity"] in levels for x in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
