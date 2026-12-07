"""Command line: arabic-rtl-kit check|fix|rules"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import zipfile
import zlib
from pathlib import Path
from xml.etree.ElementTree import ParseError

from . import __version__
from .core import RULES, check_text, fix_text
from .formats import check_csv, check_docx, check_html

TEXT_EXT = {".txt", ".md"}
CSV_EXT = {".csv"}
HTML_EXT = {".html", ".htm"}
SUPPORTED = TEXT_EXT | CSV_EXT | HTML_EXT | {".docx"}
FIXABLE = TEXT_EXT
MAX_BYTES = 50 * 1024 * 1024  # 50 MB per file (and per unzipped document.xml)
MAX_FINDINGS = 1000  # per file; the rest are counted, not listed
BOM = "\ufeff"
# C0 controls other than tab, line feed, form feed and carriage return, plus DEL: never in real text.
CONTROL_RE = re.compile("[\x00-\x08\x0b\x0e-\x1f\x7f]")


class InputError(Exception):
    """A file that cannot be checked; reported, never silently skipped."""


def _read_text(p: Path) -> str:
    """Read UTF-8 exactly as stored: line endings and a leading BOM are kept."""
    if p.stat().st_size > MAX_BYTES:
        raise InputError("file larger than 50 MB")
    try:
        with open(p, encoding="utf-8", newline="") as fh:
            text = fh.read()
        if CONTROL_RE.search(text):
            raise InputError("binary file (contains control characters such as NUL)")
        return text
    except UnicodeDecodeError:
        raise InputError("not UTF-8 text; save it as UTF-8 and retry") from None


def _require_file(p: Path) -> None:
    if p.is_dir():
        raise InputError("is a folder, not a file")
    if not p.is_file():
        raise InputError("file not found")


def check_path(p: Path) -> list[dict]:
    _require_file(p)
    if p.stat().st_size > MAX_BYTES:
        raise InputError("file larger than 50 MB")
    ext = p.suffix.lower()
    if ext not in SUPPORTED:
        raise InputError(f"unsupported file type '{ext or '(none)'}'; supported: "
                         + ", ".join(sorted(SUPPORTED)))
    try:
        if ext == ".docx":
            try:
                return check_docx(str(p), max_bytes=MAX_BYTES, limit=MAX_FINDINGS + 1)
            except zipfile.BadZipFile as e:
                raise InputError(f"not a valid .docx ({e})") from None
            except KeyError:
                raise InputError("not a valid .docx (word/document.xml missing)") from None
            except ParseError as e:
                raise InputError(f"not a valid .docx (XML error: {e})") from None
            except (zlib.error, EOFError, NotImplementedError, RuntimeError, LookupError) as e:
                raise InputError(f"cannot read this .docx ({type(e).__name__}: {e})") from None
        content = _read_text(p)  # same text that fix sees, leading BOM included
        if ext in HTML_EXT:
            return check_html(content.lstrip(BOM), str(p), MAX_FINDINGS + 1)
        if ext in CSV_EXT:
            return check_csv(content.lstrip(BOM), str(p), MAX_FINDINGS + 1)
        return check_text(content, str(p), MAX_FINDINGS + 1, markdown=ext == ".md")
    except ValueError as e:  # size and nesting limits
        raise InputError(str(e)) from None
    except csv.Error as e:
        raise InputError(f"cannot read this CSV ({e})") from None
    except OSError as e:
        raise InputError(f"cannot read file ({e.strerror or e})") from None


def _write_new(out: Path, src: Path, data: str) -> None:
    if out.exists() and os.path.realpath(out) == os.path.realpath(src):
        raise InputError("output must not be the input file")
    try:
        with open(out, "x", encoding="utf-8", newline="") as fh:  # never overwrite
            fh.write(data)
    except FileExistsError:
        raise InputError(f"output file already exists: {out}") from None
    except OSError as e:
        raise InputError(f"cannot write output ({e.strerror or e}): {out}") from None


def _utf8_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv=None) -> int:
    _utf8_console()
    ap = argparse.ArgumentParser(prog="arabic-rtl-kit",
                                 description="Check and fix Arabic RTL issues in text, CSV, HTML and Word files.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="report issues")
    c.add_argument("files", nargs="+")
    c.add_argument("--json", action="store_true")
    c.add_argument("--fail-on", choices=["error", "warning", "never"], default="error")
    c.add_argument("--no-snippets", action="store_true",
                   help="do not print file content in the report (for CI logs of private documents)")
    f = sub.add_parser("fix", help="fix punctuation, spacing, presentation forms (.txt and .md only)")
    f.add_argument("file")
    f.add_argument("-o", "--output", help="new output file (never overwritten; default: print)")
    sub.add_parser("rules", help="list rules")
    a = ap.parse_args(argv)

    if a.cmd == "rules":
        for k, v in sorted(RULES.items()):
            print(f"{k}  {v}")
        return 0

    if a.cmd == "fix":
        p = Path(a.file)
        try:
            _require_file(p)
            if p.suffix.lower() not in FIXABLE:
                raise InputError("fix supports .txt and .md only (CSV, HTML and Word are check-only)")
            try:
                raw = _read_text(p)
            except OSError as e:
                raise InputError(f"cannot read file ({e.strerror or e})") from None
            out = fix_text(raw, markdown=p.suffix.lower() == ".md")  # a leading BOM is not touched by any rule
            if a.output:
                _write_new(Path(a.output), p, out)
            else:
                sys.stdout.write(out)
        except InputError as e:
            print(f"INPUT ERROR {p}: {e}", file=sys.stderr)
            return 2
        return 0

    findings: list[dict] = []
    input_errors = 0
    for name in a.files:
        try:
            got = check_path(Path(name))
            if len(got) > MAX_FINDINGS:
                got = got[:MAX_FINDINGS] + [{"rule": "AR000", "severity": "error",
                                            "message": f"check incomplete: stopped after {MAX_FINDINGS} findings; "
                                                       "fix these and run again",
                                            "location": name, "snippet": ""}]
            findings.extend(got)
        except InputError as e:
            input_errors += 1
            print(f"INPUT ERROR {name}: {e}", file=sys.stderr)
    if a.no_snippets:
        for x in findings:
            x["snippet"] = ""
    if a.json:
        print(json.dumps(findings, ensure_ascii=False, indent=2))
    else:
        for x in findings:
            print(f"{x['severity'].upper():7} {x['rule']} {x['location']}: {x['message']}"
                  + (f"  \u00ab{x['snippet']}\u00bb" if x["snippet"] else ""))
        print(f"\n{len(findings)} finding(s)" + (f", {input_errors} file(s) not checked" if input_errors else ""))
    if input_errors:
        return 2
    if any(x["rule"] == "AR000" for x in findings):
        return 1  # an incomplete check never passes, whatever --fail-on says
    levels = {"error": {"error"}, "warning": {"error", "warning"}, "never": set()}[a.fail_on]
    return 1 if any(x["severity"] in levels for x in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
