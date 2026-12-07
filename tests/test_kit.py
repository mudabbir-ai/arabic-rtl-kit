import json
import zipfile
from pathlib import Path

from arabic_rtl_kit import check_docx, check_html, check_text, fix_text
from arabic_rtl_kit.cli import main

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def rules(findings):
    return sorted({f["rule"] for f in findings})


# ---- text ----
def test_latin_punctuation_detected_and_fixed():
    s = "كيف حالك? أنا بخير, شكرا; مع السلامة"
    assert "AR001" in rules(check_text(s))
    assert fix_text(s) == "كيف حالك؟ أنا بخير، شكرا؛ مع السلامة"


def test_english_text_untouched():
    s = "Hello, how are you? Fine; thanks."
    assert check_text(s) == []
    assert fix_text(s) == s


def test_mixed_sentence_keeps_english_punctuation():
    s = "استخدم Python, ثم Excel? نعم"
    # comma after a Latin word stays; only Arabic-adjacent punctuation changes
    assert fix_text(s) == "استخدم Python, ثم Excel? نعم"


def test_space_before_arabic_punctuation():
    s = "مرحبا ، كيف الحال ؟"
    assert "AR002" in rules(check_text(s))
    assert fix_text(s) == "مرحبا، كيف الحال؟"


def test_presentation_forms_normalized():
    s = "ﻣﺮﺣﺒﺎ"  # "مرحبا" as PDF glyph forms
    assert "AR003" in rules(check_text(s))
    assert fix_text(s) == "مرحبا"


def test_tatweel_removed():
    s = "تـــجريبي"
    assert "AR004" in rules(check_text(s))
    assert fix_text(s) == "تجريبي"


def test_numbers_and_decimals_untouched():
    s = "المبلغ 1,250.50 دينار"
    assert fix_text(s) == s


# ---- html ----
def test_html_missing_dir_and_lang():
    h = "<html><body><p>هذا نص عربي تجريبي للاختبار</p></body></html>"
    f = check_html(h)
    msgs = " ".join(x["message"] for x in f)
    assert 'dir="rtl"' in msgs and 'lang="ar"' in msgs


def test_html_correct_page_clean():
    h = '<html dir="rtl" lang="ar"><body><p>هذا نص عربي تجريبي، سليم.</p></body></html>'
    assert check_html(h) == []


def test_html_arabic_inside_ltr():
    h = '<html dir="rtl" lang="ar"><body><div dir="ltr"><p>نص عربي داخل اتجاه خاطئ</p></div></body></html>'
    assert any("ltr" in x["message"] for x in check_html(h))


def test_html_script_ignored():
    h = '<html dir="rtl" lang="ar"><body><script>var a = "نص, تجريبي";</script><p>سليم</p></body></html>'
    assert check_html(h) == []


# ---- docx ----
def _docx(tmp_path, body, styles=""):
    p = tmp_path / "t.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
        if styles:
            z.writestr("word/styles.xml", styles)
    return str(p)


def test_docx_missing_bidi_and_rtl(tmp_path):
    p = _docx(tmp_path, "<w:p><w:r><w:t>نص عربي تجريبي</w:t></w:r></w:p>")
    f = check_docx(p)
    msgs = " ".join(x["message"] for x in f)
    assert "bidi" in msgs and "w:rtl" in msgs and "AR006" in rules(f)


def test_docx_correct_paragraph_clean(tmp_path):
    body = ('<w:p><w:pPr><w:bidi/></w:pPr><w:r><w:rPr><w:rFonts w:cs="Amiri"/><w:rtl/></w:rPr>'
            '<w:t>نص عربي تجريبي سليم</w:t></w:r></w:p>')
    assert check_docx(_docx(tmp_path, body)) == []


def test_docx_english_ignored(tmp_path):
    assert check_docx(_docx(tmp_path, "<w:p><w:r><w:t>Plain English, fine?</w:t></w:r></w:p>")) == []


# ---- cli ----
def test_cli_check_json_and_exit_code(tmp_path, capsys):
    f = tmp_path / "a.html"
    f.write_text("<html><body><p>نص عربي تجريبي</p></body></html>", encoding="utf-8")
    code = main(["check", str(f), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out


def test_cli_fix_writes_file(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("مرحبا ,كيف حالك?", encoding="utf-8")
    dst = tmp_path / "b.txt"
    assert main(["fix", str(src), "-o", str(dst)]) == 0
    assert "؟" in dst.read_text(encoding="utf-8")


def test_cli_rules(capsys):
    assert main(["rules"]) == 0
    assert "AR001" in capsys.readouterr().out
