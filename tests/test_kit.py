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
    s = "\ufee3\ufeae\ufea3\ufe92\ufe8e"  # "مرحبا" as PDF glyph forms
    assert "AR003" in rules(check_text(s))
    assert fix_text(s) == "مرحبا"


def test_tatweel_removed():
    s = "ت\u0640\u0640\u0640جريبي"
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


def test_docx_paragraph_props_without_bidi(tmp_path):
    body = ('<w:p><w:pPr><w:jc w:val="right"/></w:pPr><w:r><w:rPr><w:rFonts w:cs="Amiri"/><w:rtl/></w:rPr>'
            '<w:t>نص عربي محاذى لليمين فقط</w:t></w:r></w:p>')
    f = check_docx(_docx(tmp_path, body))
    assert [x["rule"] for x in f] == ["AR005"] and "bidi" in f[0]["message"]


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


# ---- acceptance: words never glued, malformed input, output safety ----
def test_fix_keeps_words_apart():
    assert fix_text("مرحبا ,كيف") == "مرحبا، كيف"
    assert fix_text("مرحبا ،كيف") == "مرحبا، كيف"
    assert fix_text("هل أنت بخير?نعم") == "هل أنت بخير؟ نعم"


def test_fix_space_rule_leaves_latin_and_digits():
    assert fix_text("نعم،2026") == "نعم،2026"
    assert fix_text("hello,world") == "hello,world"


import pytest  # noqa: E402


@pytest.mark.parametrize("name,maker,expect", [
    ("fake.docx", lambda p: p.write_text("not a zip"), "not a zip"),
    ("nodoc.docx", lambda p: zipfile.ZipFile(p, "w").writestr("x.txt", "y"), "document.xml missing"),
    ("broken.docx", lambda p: zipfile.ZipFile(p, "w").writestr("word/document.xml", "<w:document"), "XML error"),
    ("bad.txt", lambda p: p.write_bytes(b"\xff\xfe\x00bad"), "not UTF-8"),
    ("x.pdf", lambda p: p.write_text("x"), "unsupported"),
    ("missing.txt", lambda p: None, "not found"),
])
def test_cli_input_errors_are_clean(tmp_path, capsys, name, maker, expect):
    p = tmp_path / name
    maker(p)
    assert main(["check", str(p)]) == 2
    err = capsys.readouterr().err
    assert "INPUT ERROR" in err and expect in err and "Traceback" not in err


def test_cli_other_files_still_checked_when_one_fails(tmp_path, capsys):
    good = tmp_path / "g.txt"
    good.write_text("كيف حالك?", encoding="utf-8")
    assert main(["check", str(tmp_path / "nope.txt"), str(good), "--json"]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out and out[0]["rule"] == "AR001"


def test_utf8_bom_accepted(tmp_path):
    p = tmp_path / "bom.txt"
    p.write_bytes("\ufeffكيف حالك?".encode("utf-8"))
    assert main(["check", str(p), "--fail-on", "never"]) == 0


def test_fix_refuses_to_overwrite_input(tmp_path, capsys):
    p = tmp_path / "a.txt"
    p.write_text("كيف حالك?", encoding="utf-8")
    assert main(["fix", str(p), "-o", str(p)]) == 2
    assert p.read_text(encoding="utf-8") == "كيف حالك?"
    assert "must not be the input" in capsys.readouterr().err


def test_fix_refuses_to_overwrite_existing(tmp_path):
    p = tmp_path / "a.txt"
    p.write_text("كيف حالك?", encoding="utf-8")
    o = tmp_path / "keep.txt"
    o.write_text("keep", encoding="utf-8")
    assert main(["fix", str(p), "-o", str(o)]) == 2
    assert o.read_text(encoding="utf-8") == "keep"


def test_docx_oversize_refused(tmp_path, capsys):
    from arabic_rtl_kit import cli
    p = _docx(tmp_path, "<w:p><w:r><w:t>نص</w:t></w:r></w:p>")
    old = cli.MAX_BYTES
    cli.MAX_BYTES = 10
    try:
        assert main(["check", p]) == 2
    finally:
        cli.MAX_BYTES = old
    assert "larger than" in capsys.readouterr().err


# ---- round 1 review regressions ----
import random  # noqa: E402
import time  # noqa: E402
import zlib  # noqa: E402

from arabic_rtl_kit import check_csv  # noqa: E402


def test_comma_between_arabic_word_and_digit():
    assert fix_text("الصف الأول,2") == "الصف الأول\u060c2"


def test_arabic_indic_digits_untouched():
    for s in ["القيمة ٣,٥", "القيمة ۳,۵", "العدد ١٢,٥٠٠ ريال"]:
        assert fix_text(s) == s and check_text(s) == []


def test_urls_emails_code_untouched():
    for s in ["https://example.com/بحث?q=1", "www.example.com/بحث?x", "راسل info@example.com?",
              "استخدم `print(a,b)` ثم", "```\nس = ف(أ,ب)?\n```"]:
        assert fix_text(s) == s, s
        assert check_text(s) == [], s


def test_url_inside_arabic_sentence():
    s = "زر الموقع https://example.com/a?b=1 ثم عد, شكرا"
    assert fix_text(s) == "زر الموقع https://example.com/a?b=1 ثم عد، شكرا"


def test_no_gluing_with_period_colon_exclamation():
    assert fix_text("قال .انتهى") == "قال. انتهى"
    assert fix_text("قال :انتهى") == "قال: انتهى"
    assert fix_text("رائع !جدا") == "رائع! جدا"


def test_missing_space_is_reported():
    assert [x["rule"] for x in check_text("كلمة،كلمة")] == ["AR007"]


def test_ligatures_and_bom_not_flagged():
    assert check_text("صلى الله عليه \ufdfa") == [] and fix_text("قال \ufdfa") == "قال \ufdfa"
    assert check_text("نص\ufeffعربي") == []


def test_tatweel_then_punctuation_idempotent():
    s = "كلمة \u0640\u0640\u0640، أخرى"
    # A tatweel run not attached to a letter is left alone (removing it could create Markdown syntax).
    assert fix_text(s) == fix_text(fix_text(s)) == s
    t = "كلمــــة ، أخرى"
    assert fix_text(t) == fix_text(fix_text(t)) == "كلمة، أخرى"


ALPHABET = list("كلمةعربيمن") + [" ", ",", "?", ";", "،", "؟", "؛", ".", ":", "!", "\u0640", "\u064e",
                                  "٣", "5", "a", "\n", "\u00a0", "\ufee3", "\ufdfa"]


def test_property_idempotent_and_consistent():
    rng = random.Random(20261207)
    for _ in range(20000):
        s = "".join(rng.choice(ALPHABET) for _ in range(rng.randint(0, 14)))
        f = fix_text(s)
        assert fix_text(f) == f, repr(s)
        if f != s:
            assert check_text(s), repr(s)  # never a silent change


def test_fix_preserves_non_arabic_text_exactly():
    rng = random.Random(7)
    for _ in range(3000):
        s = "".join(rng.choice("abc ,?;.:!12\n") for _ in range(rng.randint(0, 20)))
        assert fix_text(s) == s


# CSV
def test_csv_delimiters_not_flagged():
    assert check_csv("الاسم,العمر,المدينة\nمحمد,25,القاهرة\n") == []


def test_csv_cell_content_checked():
    f = check_csv('الاسم,ملاحظة\nمحمد,"كيف حالك? جيد"\n')
    assert [x["rule"] for x in f] == ["AR001"] and "row 2 col 2" in f[0]["location"]


def test_cli_fix_refuses_csv(tmp_path, capsys):
    p = tmp_path / "a.csv"
    p.write_text("الاسم,العمر\n", encoding="utf-8")
    assert main(["fix", str(p)]) == 2 and "check-only" in capsys.readouterr().err


# HTML
def test_html_body_dir_accepted():
    assert check_html('<html lang="ar"><body dir="rtl"><p>نص عربي سليم</p></body></html>') == []


def test_html_deep_nesting_refused_fast(tmp_path, capsys):
    p = tmp_path / "deep.html"
    p.write_text("<div>" * 20000 + "نص" + "</div>" * 20000, encoding="utf-8")
    t = time.time()
    assert main(["check", str(p)]) == 2
    assert time.time() - t < 3 and "nesting" in capsys.readouterr().err


# DOCX
def test_docx_deep_nesting_refused_fast(tmp_path, capsys):
    p = _docx(tmp_path, "<w:p>" * 200000 + "</w:p>" * 200000)
    t = time.time()
    assert main(["check", p]) == 2
    assert time.time() - t < 3 and "nesting" in capsys.readouterr().err


def test_docx_bidi_from_style_and_defaults(tmp_path):
    styles = (f'<w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:cs="Amiri"/><w:rtl/></w:rPr>'
              '</w:rPrDefault></w:docDefaults><w:style w:styleId="AR"><w:pPr><w:bidi/></w:pPr></w:style></w:styles>')
    body = '<w:p><w:pPr><w:pStyle w:val="AR"/></w:pPr><w:r><w:t>نص عربي من نمط</w:t></w:r></w:p>'
    assert check_docx(_docx(tmp_path, body, styles)) == []


def test_docx_explicit_val_zero_is_ltr(tmp_path):
    body = ('<w:p><w:pPr><w:bidi w:val="0"/></w:pPr><w:r><w:rPr><w:rFonts w:cs="Amiri"/><w:rtl w:val="false"/>'
            '</w:rPr><w:t>نص عربي معط\u0651ل الاتجاه</w:t></w:r></w:p>')
    assert sorted(x["rule"] for x in check_docx(_docx(tmp_path, body))) == ["AR005", "AR005"]


def test_docx_nested_paragraph_text_not_double_counted(tmp_path):
    body = ('<w:p><w:pPr><w:bidi/></w:pPr><w:r><w:rPr><w:rFonts w:cs="A"/><w:rtl/></w:rPr><w:t>أ</w:t></w:r>'
            '<w:p><w:r><w:t>كيف حالك?</w:t></w:r></w:p></w:p>')
    f = check_docx(_docx(tmp_path, body))
    assert [x["location"].split(":")[-1] for x in f if x["rule"] == "AR001"] == ["paragraph 2"]


def _corrupt_deflate(tmp_path):
    p = tmp_path / "c.docx"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", "<w:document " + W + "><w:body>" + "نص" * 500 + "</w:body></w:document>")
    b = bytearray(p.read_bytes())
    i = b.find(b"PK\x03\x04") + 30 + len("word/document.xml") + 10
    b[i:i + 20] = b"\xff" * 20
    p.write_bytes(bytes(b))
    return p


def _flag_encrypted(tmp_path):
    p = tmp_path / "e.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", "<w:document " + W + "/>")
    b = bytearray(p.read_bytes())
    b[6] |= 1
    cd = b.find(b"PK\x01\x02")
    b[cd + 8] |= 1
    p.write_bytes(bytes(b))
    return p


@pytest.mark.parametrize("maker", [_corrupt_deflate, _flag_encrypted])
def test_damaged_docx_is_input_error_and_others_still_checked(tmp_path, capsys, maker):
    bad = maker(tmp_path)
    good = tmp_path / "g.txt"
    good.write_text("كيف حالك?", encoding="utf-8")
    assert main(["check", str(bad), str(good), "--json"]) == 2
    io_ = capsys.readouterr()
    assert "INPUT ERROR" in io_.err and "Traceback" not in io_.err and json.loads(io_.out)


def test_docx_bad_encoding_declared(tmp_path, capsys):
    p = tmp_path / "x.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", '<?xml version="1.0" encoding="bogus"?><a/>')
    assert main(["check", str(p)]) == 2 and "INPUT ERROR" in capsys.readouterr().err


def test_folder_is_reported_as_folder(tmp_path, capsys):
    d = tmp_path / "dir.txt"
    d.mkdir()
    assert main(["check", str(d)]) == 2 and "is a folder, not a file" in capsys.readouterr().err


def test_fix_output_into_missing_folder(tmp_path, capsys):
    p = tmp_path / "a.txt"
    p.write_text("كيف?", encoding="utf-8")
    assert main(["fix", str(p), "-o", str(tmp_path / "nope" / "o.txt")]) == 2
    assert "cannot write" in capsys.readouterr().err


def test_fix_keeps_crlf_and_bom(tmp_path):
    p = tmp_path / "a.txt"
    p.write_bytes("\ufeffكيف حالك?\r\nبخير\r\n".encode("utf-8"))
    o = tmp_path / "o.txt"
    assert main(["fix", str(p), "-o", str(o)]) == 0
    assert o.read_bytes() == "\ufeffكيف حالك؟\r\nبخير\r\n".encode("utf-8")


# ---- round 1 ChatGPT review regressions ----
def test_binary_with_nul_is_input_error(tmp_path, capsys):
    p = tmp_path / "b.txt"
    p.write_bytes("نص\x00عربي".encode("utf-8"))
    assert main(["check", str(p)]) == 2 and "NUL" in capsys.readouterr().err


def test_empty_file_passes(tmp_path):
    p = tmp_path / "e.txt"
    p.write_text("", encoding="utf-8")
    assert main(["check", str(p)]) == 0


def test_docx_wrong_root_is_input_error(tmp_path, capsys):
    p = tmp_path / "r.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", "<html><p>نص</p></html>")
    assert main(["check", str(p)]) == 2 and "not a Word document" in capsys.readouterr().err


@pytest.mark.parametrize("decl", ['<!DOCTYPE d [<!ENTITY e "نص">]>', '<!ENTITY x "y">'])
def test_docx_dtd_and_entities_refused(tmp_path, capsys, decl):
    p = tmp_path / "d.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", f"<?xml version='1.0'?>{decl}<w:document {W}/>")
    assert main(["check", str(p)]) == 2 and "DTD" in capsys.readouterr().err


def test_docx_zip_bomb_ratio_refused(tmp_path, capsys):
    p = tmp_path / "z.docx"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", f"<w:document {W}><w:body>" + " " * 3_000_000 + "</w:body></w:document>")
    assert main(["check", str(p)]) == 2 and "zip bomb" in capsys.readouterr().err


def test_docx_presentation_forms_only_paragraph(tmp_path):
    body = ('<w:p><w:pPr><w:bidi/></w:pPr><w:r><w:rPr><w:rFonts w:cs="A"/><w:rtl/></w:rPr>'
            '<w:t>\ufee3\ufeae\ufea3\ufe92\ufe8e</w:t></w:r></w:p>')
    assert [x["rule"] for x in check_docx(_docx(tmp_path, body))] == ["AR003"]


@pytest.mark.parametrize("html", [
    '<html dir="auto" lang="ar"><body><p>نص عربي سليم</p></body></html>',
    '<html dir="rtl" lang="fa"><body><p>این متن فارسی است</p></body></html>',
    '<html dir="rtl" lang="ur-PK"><body><p>یہ اردو متن ہے</p></body></html>',
])
def test_html_valid_direction_and_arabic_script_langs(html):
    assert check_html(html) == []


def test_html_lang_prefix_is_not_arabic():
    f = check_html('<html dir="rtl" lang="arbitrary"><body><p>نص عربي سليم</p></body></html>')
    assert [x["rule"] for x in f] == ["AR005"] and "language" in f[0]["message"]


def test_html_arabic_block_in_english_page_without_dir():
    h = ('<html lang="en"><body><p>This is an English page with many English words in it.</p>'
         '<p>فقرة عربية بلا اتجاه</p></body></html>')
    f = check_html(h)
    assert [x["rule"] for x in f] == ["AR005"] and "left-to-right page" in f[0]["message"]
    ok = h.replace("<p>فقرة", '<p dir="rtl">فقرة')
    assert check_html(ok) == []


def test_findings_capped_and_fast(tmp_path, capsys):
    p = tmp_path / "dense.txt"
    p.write_text("كلمة ,كلمة ?" * 100000, encoding="utf-8")
    t = time.time()
    assert main(["check", str(p), "--json"]) == 1  # an incomplete check never passes
    out = json.loads(capsys.readouterr().out)
    assert time.time() - t < 5
    assert len(out) == 1001 and out[-1]["rule"] == "AR000"


def test_no_snippets_hides_content(tmp_path, capsys):
    p = tmp_path / "s.txt"
    p.write_text("سر خاص, لا ينشر", encoding="utf-8")
    main(["check", str(p), "--json", "--no-snippets"])
    out = capsys.readouterr().out
    assert "سر خاص" not in out and json.loads(out)[0]["snippet"] == ""


def test_rules_list_matches_engine():
    from arabic_rtl_kit.core import RULES, _RULES
    assert {r[0] for r in _RULES} <= set(RULES)


def test_check_text_limit_is_respected():
    assert len(check_text("كلمة ,كلمة ?" * 50, limit=5)) == 5
    assert len(check_text("كلمة ,كلمة ?" * 50)) == 100


# ---- round 2 internal review regressions ----
def test_csv_huge_cell_checked_not_crash(tmp_path, capsys):
    big = tmp_path / "big.csv"
    big.write_text('a,b\n1,"' + "س" * 200000 + ' ,x"\n', encoding="utf-8")
    good = tmp_path / "a.txt"
    good.write_text("كيف?", encoding="utf-8")
    code = main(["check", str(big), str(good), "--json"])
    io_ = capsys.readouterr()
    assert code == 0 and "Traceback" not in io_.err
    locs = {x["location"].split(":")[0] for x in json.loads(io_.out)}
    assert locs == {str(big), str(good)}  # the huge cell was checked and so was the next file


def test_csv_error_is_input_error(tmp_path, capsys):
    import csv as _csv
    from arabic_rtl_kit import formats
    orig = formats.csv.reader

    def boom(*a, **k):
        raise _csv.Error("simulated")
    formats.csv.reader = boom
    try:
        p = tmp_path / "x.csv"
        p.write_text("a,b\n", encoding="utf-8")
        assert main(["check", str(p)]) == 2
    finally:
        formats.csv.reader = orig
    assert "cannot read this CSV" in capsys.readouterr().err


@pytest.mark.parametrize("html", [
    '<html dir="rtl" lang="ar"><body><ul>' + "<li>عنصر" * 1200 + "</ul></body></html>",
    '<html dir="rtl" lang="ar"><body><table>' + "<tr><td>خلية<td>خلية" * 800 + "</table></body></html>",
    '<html dir="rtl" lang="ar"><body>' + "<p>فقرة" * 1500 + "</body></html>",
])
def test_html_optional_end_tags_are_not_nesting(html):
    assert check_html(html) == []


def test_html_ltr_does_not_leak_past_unclosed_p():
    assert check_html('<html dir="rtl" lang="ar"><body><p dir="ltr">Hello<p>مرحبا بكم</body></html>') == []


def test_quran_ornate_brackets_and_honorifics_allowed():
    for s in ["قال تعالى \ufd3eالحمد لله\ufd3f", "الإمام \ufd40"]:
        assert check_text(s) == [] and fix_text(s) == s


def test_abbreviation_gets_space_documented():
    assert fix_text("د.محمد") == "د. محمد"


@pytest.mark.parametrize("markdown", [False, True])
@pytest.mark.parametrize("unit", ["> ```\n", "`\n", "]:\n", "\n    x", "`" * 3 + "\n", "~~~\n", "](", "](a \"", "<a:", "HTTPS://", "@a.", "\n\n    ", "س", "a", "a.", "a@", ".", "`", "```", "www.", "http://", "س ,", "\u0640", "\ufee3", " ", "1,"])
def test_long_inputs_are_linear(unit, markdown):
    s = unit * (300000 // len(unit))
    t = time.time()
    check_text(s, limit=1000, markdown=markdown)
    fix_text(s, markdown)
    assert time.time() - t < 3, unit


# ---- round 2 ChatGPT review regressions ----
@pytest.mark.parametrize("s", [
    "HTTPS://example.com/بحث?x=1", "Http://example.com/بحث?x", "[رابط](../بحث?x=1)", "![صورة](صور/أ?.png)",
    "<https://example.com/بحث?x>", "~~~\nس = ف(أ,ب)?\n~~~", "````\nس?\n````",
])
def test_links_and_code_untouched(s):
    for md in (False, True):
        assert fix_text(s, markdown=md) == s and check_text(s, markdown=md) == [], md


def test_markdown_indented_code_protected_only_in_markdown():
    s = "فقرة.\n\n    س = ف(أ,ب)?\n\nعاد?"
    assert fix_text(s, markdown=True) == "فقرة.\n\n    س = ف(أ,ب)?\n\nعاد؟"
    assert fix_text(s) == "فقرة.\n\n    س = ف(أ، ب)?\n\nعاد؟"


def test_cli_md_uses_markdown_rules(tmp_path, capsys):
    p = tmp_path / "a.md"
    p.write_text("نص.\n\n    كود?\n", encoding="utf-8")
    assert main(["check", str(p), "--json", "--fail-on", "never"]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_truncated_report_never_passes(tmp_path, capsys):
    p = tmp_path / "t.html"
    p.write_text('<html dir="rtl" lang="ar"><body>' + "<p>كيف ,حالك</p>" * 1100
                 + "<p>\ufee3\ufeae\ufea3\ufe92\ufe8e</p></body></html>", encoding="utf-8")
    assert main(["check", str(p), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out[-1]["rule"] == "AR000" and out[-1]["severity"] == "error"


def _utf16_docx(tmp_path, member, enc):
    p = tmp_path / f"u{enc}{member.replace('/', '_')}.docx"
    dtd = '<?xml version="1.0" encoding="UTF-16"?><!DOCTYPE d [<!ENTITY e "x">]>'
    doc = f"<w:document {W}><w:body/></w:document>"
    with zipfile.ZipFile(p, "w") as z:
        if member == "word/document.xml":
            z.writestr(member, (dtd + doc).encode(enc))
        else:
            z.writestr("word/document.xml", doc)
            z.writestr(member, (dtd + f"<w:styles {W}/>").encode(enc))
    return p


@pytest.mark.parametrize("member", ["word/document.xml", "word/styles.xml"])
@pytest.mark.parametrize("enc", ["utf-16", "utf-16-le", "utf-16-be", "utf-32"])
def test_non_utf8_word_xml_refused(tmp_path, capsys, member, enc):
    assert main(["check", str(_utf16_docx(tmp_path, member, enc))]) == 2
    assert "UTF-8" in capsys.readouterr().err


def test_declared_other_encoding_refused(tmp_path, capsys):
    p = tmp_path / "l.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", f'<?xml version="1.0" encoding="ISO-8859-1"?><w:document {W}/>')
    assert main(["check", str(p)]) == 2 and "must be UTF-8" in capsys.readouterr().err


def test_docx_limit_is_strict_inside_one_paragraph(tmp_path):
    runs = "<w:r><w:t>نص</w:t></w:r>" * 2000
    p = _docx(tmp_path, f"<w:p>{runs}</w:p>")
    assert len(check_docx(p, limit=1001)) == 1001


def test_styles_nesting_capped(tmp_path, capsys):
    styles = f"<w:styles {W}>" + "<w:x>" * 1200 + "</w:x>" * 1200 + "</w:styles>"
    p = _docx(tmp_path, "<w:p/>", styles)
    assert main(["check", p]) == 2 and "nesting" in capsys.readouterr().err


def test_docx_default_paragraph_style_resolved(tmp_path):
    styles = (f'<w:styles {W}><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
              '<w:pPr><w:bidi/></w:pPr><w:rPr><w:rFonts w:cs="Amiri"/><w:rtl/></w:rPr></w:style></w:styles>')
    body = "<w:p><w:r><w:t>نص عربي بالنمط الافتراضي</w:t></w:r></w:p>"
    assert check_docx(_docx(tmp_path, body, styles)) == []


def test_html_body_dir_wins_over_html_dir():
    assert check_html('<html dir="ltr" lang="ar"><body dir="rtl"><p>نص عربي سليم</p></body></html>') == []


@pytest.mark.parametrize("raw", [b"\x01\x02\x03", "نص\x07عربي".encode(), b"abc\x7f"])
def test_control_characters_are_binary(tmp_path, capsys, raw):
    p = tmp_path / "c.txt"
    p.write_bytes(raw)
    assert main(["check", str(p)]) == 2 and "control characters" in capsys.readouterr().err


def test_tab_formfeed_crlf_are_text(tmp_path):
    p = tmp_path / "ok.txt"
    p.write_bytes("نص\tعربي\r\n\x0cصفحة".encode())
    assert main(["check", str(p)]) == 0


# ---- round 3 ChatGPT review regressions ----
@pytest.mark.parametrize("s", [
    "``س = ف(أ,ب)?``\n",
    "نص `كود\nممتد?` نهاية\n",
    "> ```\n> س?\n> ```\n",
    "[رابط](ويكي/(بحث)?x)\n",
    "[ref]: ../بحث?x\n",
    "نص.\r\n\r\n    كود?\r\n",
    "[رابط](" + "ب" * 3000 + "?x)\n",
    "\ufeff```\nمرحبا,شكرا?\n```\n",
    "\ufeff~~~\nمرحبا,شكرا?\n~~~\n",
    "> ~~~\n> س,ص?\n> ~~~\n",
])
def test_markdown_code_and_links_never_changed(s):
    assert fix_text(s, markdown=True) == s
    assert check_text(s, markdown=True) == []


def test_markdown_prose_still_checked_and_fixed():
    s = "نص عادي ,هنا\n\n```\nكود?\n```\n\nكيف حالك?\n"
    assert fix_text(s, markdown=True) == ("نص عادي، هنا\n\n```\n"
                                          "كود?\n```\n\nكيف حالك؟\n")
    assert [x["rule"] for x in check_text(s, markdown=True)] == ["AR001", "AR001"]


def test_cli_md_with_bom_check_and_fix_agree(tmp_path, capsys):
    p = tmp_path / "b.md"
    p.write_bytes(b"\xef\xbb\xbf```\n" + "مرحبا,شكرا?".encode() + b"\n```\n")
    assert main(["check", str(p), "--json", "--fail-on", "never"]) == 0
    assert json.loads(capsys.readouterr().out) == []
    o = tmp_path / "o.md"
    assert main(["fix", str(p), "-o", str(o)]) == 0 and o.read_bytes() == p.read_bytes()


def test_property_markdown_idempotent_and_consistent():
    rng = random.Random(3)
    alphabet = ALPHABET + ["`", "```", "~~~", "](", "]:", ">", "    ", "\r\n", "\n\n", "\ufeff"]
    for _ in range(20000):
        s = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 14)))
        f = fix_text(s, True)
        assert fix_text(f, True) == f, repr(s)
        if f != s:
            assert check_text(s, markdown=True), repr(s)


def test_long_xml_declaration_with_other_encoding_refused(tmp_path, capsys):
    p = tmp_path / "lat.docx"
    decl = '<?xml version="1.0"' + " " * 250 + 'encoding="ISO-8859-1"?>'
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", (decl + f"<w:document {W}/>").encode("latin-1"))
    assert main(["check", str(p)]) == 2 and "UTF-8" in capsys.readouterr().err


def test_ascii_xml_declaring_latin1_refused(tmp_path, capsys):
    p = tmp_path / "a.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", '<?xml version="1.0"' + " " * 300 + f'encoding="ISO-8859-1"?><w:document {W}/>')
    assert main(["check", str(p)]) == 2 and "must be UTF-8" in capsys.readouterr().err


def test_invalid_utf8_late_in_word_xml_refused(tmp_path, capsys):
    p = tmp_path / "bad.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", f"<w:document {W}>".encode() + b"x" * 10000 + b"\xff</w:document>")
    assert main(["check", str(p)]) == 2 and "UTF-8" in capsys.readouterr().err


def test_incomplete_check_fails_even_with_fail_on_never(tmp_path, capsys):
    p = tmp_path / "d.txt"
    p.write_text("كيف ,حالك " * 1100, encoding="utf-8")
    assert main(["check", str(p), "--fail-on", "never"]) == 1


def test_check_text_limit_includes_ar003():
    assert len(check_text("\ufee3 كيف ,حال", limit=1)) == 1


@pytest.mark.parametrize("html", [
    '<html dir="rtl" lang="ar"><body><ul>' + "<li><span>عنصر" * 1200 + "</ul></body></html>",
    '<html dir="rtl" lang="ar"><body>' + "<p><b>نص" * 1200 + "</body></html>",
])
def test_implied_end_tags_through_inline_elements(html):
    assert check_html(html) == []


def test_ltr_does_not_leak_through_inline_element():
    f = check_html('<html dir="rtl" lang="ar"><body><p dir="ltr"><em>Hello<p>مرحبا بكم</body></html>')
    assert f == []


def test_missing_paragraph_style_falls_back_to_default(tmp_path):
    styles = (f'<w:styles {W}><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'
              '<w:pPr><w:bidi/></w:pPr><w:rPr><w:rFonts w:cs="Amiri"/><w:rtl/></w:rPr></w:style></w:styles>')
    body = '<w:p><w:pPr><w:pStyle w:val="Missing"/></w:pPr><w:r><w:t>نص عربي</w:t></w:r></w:p>'
    assert check_docx(_docx(tmp_path, body, styles)) == []


def test_docx_archive_over_size_limit_refused(tmp_path, capsys):
    from arabic_rtl_kit import cli
    p = _docx(tmp_path, "<w:p/>")
    old = cli.MAX_BYTES
    cli.MAX_BYTES = 50
    try:
        assert main(["check", p]) == 2 and "larger than" in capsys.readouterr().err
    finally:
        cli.MAX_BYTES = old


def test_docx_member_size_limit(tmp_path):
    # Archive under the limit, unzipped member over it: only the member check can refuse it.
    p = tmp_path / "m.docx"
    body = "<w:p><w:r><w:t>" + "ن" * 4000 + "</w:t></w:r></w:p>"
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
    limit = p.stat().st_size + 10
    with pytest.raises(ValueError, match="document.xml larger than"):
        check_docx(str(p), max_bytes=limit)


def test_archive_size_limit_independent_of_members(tmp_path, capsys):
    from arabic_rtl_kit import cli
    p = tmp_path / "tiny.docx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("word/document.xml", f"<w:document {W}/>")
    old = cli.MAX_BYTES
    cli.MAX_BYTES = p.stat().st_size - 1  # archive just over, every member far under
    try:
        assert main(["check", str(p)]) == 2 and "larger than 50 MB" in capsys.readouterr().err
    finally:
        cli.MAX_BYTES = old


# ---- cycle 2 internal review regressions (Markdown containers, line breaks, HTML blocks) ----
@pytest.mark.parametrize("s", [
    "- ```\n  a\n\n  b = سلام ,c\n\n  d\n  ```\n",
    "1. ~~~\n   a\n\n   b = سلام ,c\n   ~~~\n",
    "* > ```\n  > b = سلام ,c\n  > ```\n",
    "> para\n>\n>     b = سلام ,c\n",
    "```\nx = 1\u2028```\nb = سلام ,c\n```\n",
    "```\nx\x0c```\nb = سلام ,c\n```\n",
    "```\nx\x85```\nb = سلام ,c\n```\n",
    "> ```\n> a\n```\nb = سلام ,c\n```\n",
    "<pre>\nb = سلام ,c\n\nd = سلام ,e\n</pre>\n",
    "<!--\nتعليق ,هنا\n\nسطر ,آخر\n-->\n",
    "<script>\nalert('هل أنت متأكد?')\n</script>\n",
    "<STYLE>\n/* ملاحظة ,هنا */\n</STYLE>\n",
    "<span title=\"س ,ص?\">نص</span>\n",
])
def test_markdown_containers_and_html_blocks_never_changed(s):
    assert fix_text(s, markdown=True) == s
    assert check_text(s, markdown=True) == []


def test_markdown_prose_in_lists_and_quotes_still_fixed():
    s = "نص ,هنا\n\n- بند ,أول\n\n> اقتباس ,ثان\n"
    assert fix_text(s, markdown=True) == "نص، هنا\n\n- بند، أول\n\n> اقتباس، ثان\n"


def test_markdown_closed_html_block_resumes_prose():
    s = "<pre>\nس ,ص\n</pre>\n\nنص ,بعد\n"
    assert fix_text(s, markdown=True) == "<pre>\nس ,ص\n</pre>\n\nنص، بعد\n"


def test_property_markdown_containers():
    rng = random.Random(11)
    alphabet = ALPHABET + ["`", "```", "~~~", "](", "]:", ">", "> ", "- ", "1. ", "    ", "\t", "\r\n", "\n\n",
                           "<pre>", "</pre>", "<!--", "-->", "<b>", "\u2028", "\x0c", "\x85", "\ufeff"]
    for _ in range(20000):
        s = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 16)))
        f = fix_text(s, True)
        assert fix_text(f, True) == f, repr(s)
        if f != s:
            assert check_text(s, markdown=True), repr(s)


def test_fenced_code_lines_never_change_property():
    """Whatever surrounds it, a line inside a closed ``` fence at top level is never changed."""
    rng = random.Random(5)
    noise = ["نص ,هنا\n", "\n", "- بند\n", "> اقتباس\n", "    مزاح\n", "<b>x</b>\n"]
    code = "س = ف(أ,ب)?\n"
    for _ in range(3000):
        before = "".join(rng.choice(noise) for _ in range(rng.randint(0, 4)))
        after = "".join(rng.choice(noise) for _ in range(rng.randint(0, 4)))
        s = before + "\n```\n" + code + "```\n\n" + after
        assert ("```\n" + code + "```\n") in fix_text(s, True)


# Cycle 2 round 2, F1: a line that only looks like a closer after container/indent stripping is code.
AR_WORD = "".join(map(chr, (0x633, 0x644, 0x627, 0x645)))
_F1_INNER = ["    ```", "- ```", "1. ```", "> ```", "\t```"]


@pytest.mark.parametrize("inner", _F1_INNER)
def test_f1_fake_closer_inside_backtick_fence_stays_code(inner):
    t = "```\n" + inner + "\nb = " + AR_WORD + " ,c\n```\n"
    assert fix_text(t, markdown=True) == t
    assert check_text(t, markdown=True) == []


def test_f1_deep_indented_tilde_closer_stays_code():
    t = "~~~\n        ~~~\nb = " + AR_WORD + " ,c\n~~~\n"
    assert fix_text(t, markdown=True) == t
    assert check_text(t, markdown=True) == []


@pytest.mark.parametrize("doc", [
    "- item\n  ```\n  b = {w} ,c\n  ```\n\n{w} ,c\n",
    "> ```\n> b = {w} ,c\n> ```\n{w} ,c\n",
    "1. x\n   ```\n   b = {w} ,c\n      ```\n{w} ,c\n",
])
def test_f1_real_closers_still_close(doc):
    t = doc.format(w=AR_WORD)
    f = fix_text(t, markdown=True)
    assert ("b = " + AR_WORD + " ,c") in f  # code untouched
    assert f.endswith(AR_WORD + chr(0x060C) + "c\n")  # prose after the fence is fixed


def test_fence_in_quote_ends_when_quote_ends_then_prose_is_fixed():
    t = "> ```\n> a\n\n" + AR_WORD + " ,c\n"
    assert fix_text(t, markdown=True).endswith(AR_WORD + chr(0x060C) + "c\n")


# ChatGPT cycle 2 round 1 findings
def test_c2r1_tatweel_cannot_create_a_fence():
    s = "\u0640\u0640~~~\n" + AR_WORD + "?\n~~~\n" + AR_WORD + "?\n"
    a = fix_text(s, markdown=True)
    assert a == fix_text(a, markdown=True)
    assert a.startswith("\u0640\u0640~~~")


@pytest.mark.parametrize("s", [
    "[a][b?]\n\n[b?]: /t\n", "[b?]\n\n[b?]: /t\n", "x [{w}?] y\n",
    "p\n\n \t{w}?\n", "p\n\n  \t{w} ,c\n",
])
def test_c2r1_reference_links_and_tab_indent_protected(s):
    s = s.replace("{w}", AR_WORD).replace("a", AR_WORD)
    assert fix_text(s, markdown=True) == s
    assert check_text(s, markdown=True) == []


def test_c2r1_email_with_any_local_part_protected():
    s = AR_WORD + "?" + AR_WORD + "@example.com"
    assert fix_text(s) == s and check_text(s) == []


@pytest.mark.parametrize("bad", [0, -1, True, 1.5])
def test_c2r1_limit_must_be_positive_int(bad):
    for fn, arg in ((check_text, "x"), (check_html, "<p>x</p>"), (check_csv, "a,b")):
        with pytest.raises(ValueError):
            fn(arg, limit=bad)


def test_c2r1_html_limit_is_exact():
    page = "<html><body>" + ("<p dir=\"ltr\">" + AR_WORD + " ," + AR_WORD + " ," + AR_WORD + "</p>") * 3 + "</body></html>"
    for n in (1, 2, 3, 4):
        assert len(check_html(page, limit=n)) == n


def test_c2r1_docx_api_rejects_large_archive(tmp_path):
    p = tmp_path / "big.docx"
    p.write_bytes(b"0" * 2048)
    with pytest.raises(ValueError):
        check_docx(str(p), max_bytes=1024)


# Internal review C2R3, G1: fence indentation and list containers follow CommonMark.
_G1_CODE = [
    "- ```\n  a\n```\nb = {w} ,c\n```\n",
    "\t```\n```\nb = {w} ,c\n",
    "    ```\n```\nb = {w} ,c\n",
    "  ```\n    ```\nb = {w} ,c\n",
    "1. ```\n  ```\nb = {w} ,c\n",
    "- a\n\t```\n  b = {w} ,c\n",
    "{w} ,x\n\t```\nb = {w} ,c\n\t```\n",
    "- ```\n>\n  ```\nb = {w} ,c\n",
    "- ```\n* * *\n  ```\n{w} ,x\n",
    "<div>\n<!--\n* * *\n{w} ,c\n-->\n",
    "<pre>\n</script>\n~~~\n</pre>\nb = {w} ,c\n",
    "</div>\n>\n  - b\n\n    code {w} ,c\n",
]


@pytest.mark.parametrize("doc", _G1_CODE)
def test_g1_code_per_commonmark_is_untouched(doc):
    t = doc.format(w=AR_WORD)
    assert fix_text(t, markdown=True) == t
    assert check_text(t, markdown=True) == []


@pytest.mark.parametrize("doc", [
    "```\nx\n```\n{w} ,c\n",
    "- ```\n  x\n  ```\n{w} ,c\n",
    "> ```\n> x\n> ```\n{w} ,c\n",
    "- ```\n  x\n{w} ,c\n",
    "- item\n\n  ```\n  x\n  ```\n\n{w} ,c\n",
    "* * *\n{w} ,c\n",
    "<div>\nx\n</div>\n\n{w} ,c\n",
])
def test_g1_prose_after_code_is_still_fixed(doc):
    t = doc.format(w=AR_WORD)
    assert fix_text(t, markdown=True).endswith(AR_WORD + chr(0x060C) + "c\n")


def test_g1_differential_against_commonmark_parser():
    """Optional: compare with markdown-it (test-only dependency; skipped if not installed)."""
    import random
    markdown_it = pytest.importorskip("markdown_it")
    md = markdown_it.MarkdownIt("commonmark")

    def protected(s):
        out = []
        for tok in md.parse(s):
            if tok.type in ("fence", "code_block", "html_block"):
                out.append((tok.type, tok.content))
            if tok.type == "inline":
                for c in tok.children or []:
                    if c.type in ("code_inline", "html_inline"):
                        out.append((c.type, c.content))
                    if c.type in ("link_open", "image"):
                        out.append(("href", c.attrGet("href") or c.attrGet("src")))
        return out

    w = AR_WORD
    lines = ["```", "~~~", "````", "- ```", "1. ```", "> ```", "  ```", "    ```", "\t```", "- a", "  - b",
             "> x", ">", "", "    code " + w + " ,c", "b = " + w + " ,c", w + " ," + w + "?", "<pre>", "</pre>",
             "<!--", "-->", "  b = " + w + " ,c", "> b = " + w + " ,c", "[x](http://x?a,b)", "`" + w + " ,c`",
             "> - ```", ">   b = " + w + " ,c", "* * *", w + "ـــ ,x", "\t b = " + w + " ,c",
             "-\tb = " + w + " ,c", "<div>", "</div>", "<script>", "</script>"]
    rnd = random.Random(2026)
    bad = []
    for _ in range(3000):
        s = "\n".join(rnd.choice(lines) for _ in range(rnd.randint(2, 9))) + "\n"
        f = fix_text(s, markdown=True)
        if f != s and protected(s) != protected(f):
            bad.append(s)
    assert not bad, bad[:3]


def test_inline_html_tag_protects_its_paragraph():
    t = AR_WORD + " ,c <span title=\"a,b\">x</span>\n"
    assert fix_text(t, markdown=True) == t


def test_end_tag_line_does_not_interrupt_a_paragraph():
    # "</span>" is a lazy paragraph line (HTML block type 7 cannot interrupt a paragraph),
    # so the fence after it closes normally and the prose after the fence is fixed.
    t = "a\n</span>\n```\nx\n```\n" + AR_WORD + " ,c\n"
    assert fix_text(t, markdown=True).endswith(AR_WORD + chr(0x060C) + "c\n")


# Internal review C2R4: headings, HTML types 2-5, empty items, list paragraphs, reference definitions.
_C2R4_CODE = [
    "## {w}\n    x = {w} ,c\n",                      # H1: indented code under an ATX heading
    "{w}\n===\n    x = {w} ,c\n",                   # H1: under a setext heading
    "<?php\n\n$a = {w} ,c;\n?>\n",                  # H2: type 3
    "<![CDATA[\n\n{w} ,c\n]]>\n",                   # H2: type 5
    "<!DOCTYPE html\n\n{w} ,c\n>\n",                # H2: type 4
    "1.\n  ```\nb = {w} ,c\n",                      # H3: empty item
    "- > ```\n      b = {w} ,c\n",                  # list item holding a blockquote
    "[r]:\n</style>\n</span>\n> ```\n{w} ,c\n",     # two-line reference definition, then HTML
    "{w} ,x\n10. ```\n```\nb = {w} ,c\n",           # "10." cannot interrupt a paragraph
]


@pytest.mark.parametrize("doc", _C2R4_CODE)
def test_c2r4_code_per_commonmark_is_untouched(doc):
    t = doc.format(w=AR_WORD)
    assert fix_text(t, markdown=True) == t
    assert check_text(t, markdown=True) == []


@pytest.mark.parametrize("doc", [
    "## {w} ,c\n",                                   # heading text is still fixed
    "{w} ,c\n===\n",                                 # setext heading text too
    "- [a](b)\n- {w} ,c\n",                          # H4: a link protects only its own item
    "[r]: http://x\n{w} ,c\n",                       # text after a reference definition
])
def test_c2r4_prose_is_still_fixed(doc):
    t = doc.format(w=AR_WORD)
    assert (AR_WORD + chr(0x060C) + "c") in fix_text(t, markdown=True)


@pytest.mark.parametrize("src, expected", [
    # a "[label]:" line takes the next line as its destination; the text after it is prose
    ("[ref]:\n[ref]:\n1.\nســـ ,x\n", "[ref]:\n[ref]:\n1.\nس،x\n"),
    # a list item that holds a blockquote is ambiguous: protected up to the next blank line
    ("- > ```\n> b = سلام ,c\n", "- > ```\n> b = سلام ,c\n"),
    # an ATX heading ends the list item; the tab-indented line after it is code
    ("- \n   b = سلام ,c\nb = سلام ,c\n<custom-tag>\n# عنوان ,ثان\n\t b = سلام ,c\n",
     "- \n   b = سلام ,c\nb = سلام ,c\n<custom-tag>\n# عنوان، ثان\n\t b = سلام ,c\n"),
    # "* * *" is a thematic break, not a list item: the indented line after it is code
    ("* * *\n         b = سلام ,c\n", "* * *\n         b = سلام ,c\n"),
])
def test_c2r4_block_boundaries(src, expected):
    assert fix_text(src, markdown=True) == expected


@pytest.mark.parametrize("src, expected", [
    # J1: a heading inside a list item ends there; the indented line after it is code
    ("- # عنوان ,ثان\n      b = سلام ,c\n", "- # عنوان، ثان\n      b = سلام ,c\n"),
    # J2: the title line of a reference definition is protected (one- and two-line forms)
    ("[r]: http://x\n  'عنوان ,ث'\n", "[r]: http://x\n  'عنوان ,ث'\n"),
    ('[r]:\n/u\n  "عنوان ,ث"\n', '[r]:\n/u\n  "عنوان ,ث"\n'),
    ("[r]: http://x\nعنوان ,ث\n", "[r]: http://x\nعنوان، ث\n"),
])
def test_c2r5_heading_in_item_and_reference_titles(src, expected):
    assert fix_text(src, markdown=True) == expected


# ChatGPT C2R2 (on f4838c7a)
@pytest.mark.parametrize("s", [
    "  ~~~\n     ~~~\nس?\n~~~\n",                   # R2-C01: closer indent is relative to the container
    ">\t  س?\n",                                    # R2-C02: tab after ">" counted from its real column
    "<script>\n</scriptx>\n\nس?\n\n</script>\n",    # R2-C04: only a real end tag ends the block
    "<![CDATA[\n\nس?\n]]>\n",                       # R2-C04: CDATA across blank lines
])
def test_c2r2_protected_content(s):
    assert fix_text(s, markdown=True) == s
    assert check_text(s, markdown=True) == []


def test_c2r2_cr_line_endings():
    s = "نص?\r~~~\rس?\r~~~\r"
    assert fix_text(s, markdown=True) == "نص؟\r~~~\rس?\r~~~\r"


def test_c2r2_quoted_email_local_part():
    s = '"س?ص"@example.com'
    assert fix_text(s) == s and check_text(s) == []


def test_c2r2_tatweel_after_lone_mark_kept():
    s = "َــ"
    assert fix_text(s) == s and check_text(s) == []
    assert fix_text("بَـــ") == "بَ"


def test_c2r2_prose_in_quote_after_tab_still_fixed():
    assert fix_text(">\tس ,c\n", markdown=True) == ">\tس،c\n"


# Cycle 3: ChatGPT C2R3 (on dab7f193) and internal L1
@pytest.mark.parametrize("s", [
    "نص\n>     س?\n",                                   # R3-C01: a quote after a paragraph starts fresh
    "<script>\n</script\n\nس?\n\n</script>\n",          # R3-C02: only a complete end tag ends the block
    "[r]: http://x\n  'عنوان ,ث\n  تكملة ,ث'\n",        # R3-M02: multi-line title
    "[r]: http://x 'عنوان ,ث\nتكملة ,ث'\n",             # R3-M02: title opened on the definition line
    "-     b = سلام ,c\n",                               # L1: list item starting with indented code
    "> -     b = سلام ,c\n",
    "- >     b = سلام ,c\n",
    "> - \tb = سلام ,c\n",                               # L1 with a tab after the marker inside a quote
    "- a\n  > b ,c\n>     سلام?\n",                     # a quote at a lower indent ends the item
    "<div>\n>\nس ,c\n",                                 # HTML block keeps a ">" line until a blank line
])
def test_c3_protected(s):
    assert fix_text(s, markdown=True) == s
    assert check_text(s, markdown=True) == []


@pytest.mark.parametrize("src, expected", [
    ("> <pre>\n> x\nس ,c\n", "> <pre>\n> x\nس،c\n"),     # R3-M01: HTML block ends with its quote
    ("[r]: http://x\n  'عنوان ,ث\n  تكملة ,ث'\nس ,c\n", "[r]: http://x\n  'عنوان ,ث\n  تكملة ,ث'\nس،c\n"),
    ("-    b = سلام ,c\n", "-    b = سلام،c\n"),          # 4 columns after the marker is still prose
])
def test_c3_prose_after(src, expected):
    assert fix_text(src, markdown=True) == expected


@pytest.mark.parametrize("s", [
    "- ```\n> \t\t- a\n>     سلام?\n",          # a marker indented 4+ columns is code, not a list item
    "[r]: /u 'عنوان ,ث\n- \n    code سلام ,c\n",  # an unclosed title: the lines after it stay protected
])
def test_c3_marker_indent_and_open_title(s):
    assert fix_text(s, markdown=True) == s


def test_c3_every_two_line_combination_matches_commonmark():
    """Optional: every 2-line combination of typical lines, compared with markdown-it (test-only)."""
    import itertools
    markdown_it = pytest.importorskip("markdown_it")
    md = markdown_it.MarkdownIt("commonmark")

    def protected(s):
        env = {}
        out = [("refdef", k, v.get("href"), v.get("title")) for k, v in sorted(md.parse(s, env) and env.get("references", {}).items())]
        for tok in md.parse(s):
            if tok.type in ("fence", "code_block", "html_block"):
                out.append((tok.type, tok.content))
            if tok.type == "inline":
                for c in tok.children or []:
                    if c.type in ("code_inline", "html_inline"):
                        out.append((c.type, c.content))
                    if c.type in ("link_open", "image"):
                        out.append(("href", c.attrGet("href") or c.attrGet("src")))
        return out

    w = AR_WORD
    c = "b = " + w + " ,c"
    lines = ["```", "~~~", "- ```", "1. ```", "> ```", "  ```", "    ```", "\t```", "- a", "  - b", "> x", ">", "",
             "    code " + w + " ,c", c, "<pre>", "</pre>", "<!--", "-->", "  " + c, "> " + c, ">     " + c,
             ">\t  " + c, "* * *", "-     " + c, "> -     " + c, "# " + w + " ,c", "===", "---", "- ", "1.",
             "[r]: http://x", "  'a ,b'", "<div>", "</div>", "<script>", "</script", "<?php", "?>", "<![CDATA[",
             "]]>", "- > ```", "  > " + c, "10. ```", w + " ,x", "<span>"]
    bad = []
    for a, b in itertools.product(lines, repeat=2):
        s = a + "\n" + b + "\n"
        f = fix_text(s, markdown=True)
        if f != s and protected(s) != protected(f):
            bad.append(s)
    assert not bad, bad[:5]


# ChatGPT C3R1 (on 42a4ffa9) and internal P1
@pytest.mark.parametrize("s", [
    "- > <pre>\n>\n code سلام ,c\n",                 # C3-C01: HTML block in a list item stays protected
    '[r]: /u "عنوان (خاص) ,ث\nتكملة ,ث"\n',          # C3-M01: parentheses inside a quoted title
    '[r]: /u\n  "a \\" ,b\n  تكملة ,ث"\n',           # C3-M01: escaped quote inside a title
    "- a\n  \tb = سلام ,c\n",                         # C3-I01: tab in a list item's indentation
    "- > a\n---\n    code سلام ,c\n",                # P1: thematic break, then indented code
])
def test_c3r1_protected(s):
    assert fix_text(s, markdown=True) == s
    assert check_text(s, markdown=True) == []


@pytest.mark.parametrize("src, expected", [
    ('[r]: /u "t"\nس ,c\n', '[r]: /u "t"\nس،c\n'),
    ("عنوان ,c\n---\n", "عنوان،c\n---\n"),
    ("> <pre>\n> x\nس ,c\n", "> <pre>\n> x\nس،c\n"),
])
def test_c3r1_prose_still_fixed(src, expected):
    assert fix_text(src, markdown=True) == expected


@pytest.mark.parametrize("s", [
    "- - ```\n  > b = سلام ,c\n>     سلام?\n",   # nested items on one line: the quote at column 0 ends both
    "- ```\n> - ```\n    code سلام ,c\n",        # a quoted list at column 0 closes the outer item
    "   - a\n    > b ,c\n    code سلام ,c\n",    # a line indented less than the item is not inside it
])
def test_c3r1_list_stack(s):
    assert fix_text(s, markdown=True) == s or check_text(s, markdown=True)
    import importlib.util
    if importlib.util.find_spec("markdown_it"):
        from markdown_it import MarkdownIt
        md = MarkdownIt("commonmark")
        code = [t.content for t in md.parse(s) if t.type in ("fence", "code_block")]
        out = fix_text(s, markdown=True)
        assert code == [t.content for t in md.parse(out) if t.type in ("fence", "code_block")]


def test_c3r1_nested_markers_linear_time():
    import time
    t = time.time()
    fix_text("- " * 200000 + "x\n", markdown=True)
    assert time.time() - t < 5


@pytest.mark.parametrize("src, expected", [
    ("- a\n# سلام ,x\n    code سلام ,c\n", "- a\n# سلام،x\n    code سلام ,c\n"),        # heading ends the item
    ("- ```\n- > a\n    > b = سلام ,c\n", "- ```\n- > a\n    > b = سلام ,c\n"),       # list item holding a quote: protected
    ("- ```\nb = سلام ,c\n\t- a\n", "- ```\nb = سلام،c\n\t- a\n"),                  # tab-indented marker is code
])
def test_c3r1_boundaries(src, expected):
    assert fix_text(src, markdown=True) == expected


# ChatGPT C3R2 (on 1b916f64): ambiguous zones are protected up to the next blank line
@pytest.mark.parametrize("s", [
    '- > a\n> ---\nprint("سلام ,ث")\n',
    "- > a\n> ---\n```\nسلام ,ث\n```\n",
    "- <pre>\n</pre>\nسلام ,ث\n",
])
def test_c3r2_guarded(s):
    assert fix_text(s, markdown=True) == s
    assert check_text(s, markdown=True) == []


@pytest.mark.parametrize("src, expected", [
    ("- > a\n\nسلام ,ث\n", "- > a\n\nسلام، ث\n"),
    ("- <pre>\n  </pre>\n\nسلام ,ث\n", "- <pre>\n  </pre>\n\nسلام، ث\n"),
])
def test_c3r2_guard_ends_at_blank_line(src, expected):
    assert fix_text(src, markdown=True) == expected


@pytest.mark.parametrize("src, expected", [
    ("- a\n  > b = سلام ,c\n    > b = سلام ,c\n", "- a\n  > b = سلام،c\n    > b = سلام،c\n"),  # quote in a list item is prose
    ("> x\n===\n    code سلام ,c\n", "> x\n===\n    code سلام،c\n"),  # "===" outside the quote is lazy text, not a heading
])
def test_c3r2_containers_still_fixed(src, expected):
    assert fix_text(src, markdown=True) == expected


# ChatGPT C3R3 (on dedafe72) and internal R1
@pytest.mark.parametrize("s", [
    '- <pre>\n</pre>\n\n    print("سلام ,ث")\n',        # the end tag at column 0 closed the item: code after the blank line
    '- <script>\n</script>\n\n    print("سلام ,ث")\n',
    '- <!--\n-->\n\n    print("سلام ,ث")\n',
    "- <pre>x</pre>\nسلام ,ث\n",                         # one-line HTML block in an item: guarded to the blank line
    "- <pre>\n</pre>\n```\n\nb = سلام ,c\n```\n\nنص ,نص\n",  # end tag outside the item starts an HTML block
    '- > a\n> ---\n\n    print("سلام ,ث")\n',            # "> ---" outside the item is a thematic break, not setext
])
def test_c3r3_code_unchanged(s):
    out = fix_text(s, markdown=True)
    if "نص ,نص" in s or "b = سلام ,c" in s:
        assert "نص ,نص" in out  # the fenced text stays as it is
    else:
        assert out == s and check_text(s, markdown=True) == []


def test_c3r3_prose_after_blank_line():
    assert fix_text("- <pre>x</pre>\n\nسلام ,ث\n", markdown=True) == "- <pre>x</pre>\n\nسلام، ث\n"


def test_c3r3_nested_html_items_guarded():
    s = "- <pre>\n- <pre>\n</pre>\nb = سلام ,c\n"
    assert fix_text(s, markdown=True) == s


# ChatGPT C4R1 (on b4bd6161) and internal S1/S2
@pytest.mark.parametrize("s", [
    '- <!--\n-->\n```python\n\nprint("سلام ,ث")\n```\n',   # "-->" outside the item does not start an HTML block
    "- <pre>\n> </pre>\n\n    b = سلام ,c\n",               # a quote at column 0 closes the item around the block
    '- <div>\n```python\n\nprint("سلام ,ث")\n```\n',      # a type 6 block ends with its list item
])
def test_c4r1_code_unchanged(s):
    assert "سلام ,ث" in fix_text(s, markdown=True) or fix_text(s, markdown=True) == s
    assert fix_text(s, markdown=True) == s


@pytest.mark.parametrize("src, expected", [
    ("- <div>\nمحتوى\n</div>\n\nفقرة ,عربية\n", "- <div>\nمحتوى\n</div>\n\nفقرة، عربية\n"),  # no guard after a blank line
    ("- <div>x</div>\n\nنص ,نص\n", "- <div>x</div>\n\nنص، نص\n"),
])
def test_c4r1_prose_after_blank_line(src, expected):
    assert fix_text(src, markdown=True) == expected


def test_docs_have_no_unpaired_backtick_runs():
    # GitHub renders a bare ``` inside a paragraph as literal text and then
    # stops pairing the code spans after it, so <pre> etc. leak as raw HTML.
    # Outside fences, a run of three backticks must be wrapped as `` ``` ``.
    import re
    root = Path(__file__).resolve().parent.parent
    for doc in sorted(root.glob("*.md")):
        in_fence = False
        for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            if re.match(r"\s*```", line):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            bare = re.sub(r"`` ``` ``", "", line)
            assert "```" not in bare, f"{doc.name}:{n}: wrap ``` as `` ``` ``"


def test_version_matches_pyproject():
    # The release workflow checks the tag against pyproject.toml; the CLI
    # prints __version__. Both must name the same release.
    import re
    import arabic_rtl_kit
    root = Path(__file__).resolve().parent.parent
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    assert m and m.group(1) == arabic_rtl_kit.__version__
