"""코드 메모: 언어별 색 구분, 자동 정렬, 실행 취소."""
import ast
import time
import unittest

import support
from PyQt6.QtGui import QTextCursor

from ui.code_highlight import line_spans
from utils import code_tools

# 언어: (코드, [(글자, 종류)]). any = 색이 있기만 하면 됨, plain = 키워드로 보면 안 됨
SAMPLES = {
    'JSON': (
        '{\n'
        '  "name": "Memos",\n'
        '  "tags": ["a", "b"],\n'
        '  "ratio": -1.5e3,\n'
        '  "on": true\n'
        '}'
        "", [
            ('"Memos"', 'string'),
            ('"a"', 'string'),
            ('true', 'keyword'),
            ('-1.5e3', 'number'),
        ]),
    'C#': (
        'using System;\n'
        '/* 여러 줄\n'
        '   주석 */\n'
        'public class Order {\n'
        '    // 합계\n'
        '    public decimal Total = 10.5m;\n'
        '    string url = "http://a.com/if";\n'
        '    static void Main() {\n'
        '        foreach (var x in list) {\n'
        '            if (x == null) continue;\n'
        '        }\n'
        '    }\n'
        '}'
        "", [
            ('// 합계', 'comment'),
            ('여러 줄', 'comment'),
            ('"http://a.com/if"', 'string'),
            ('static', 'keyword'),
            ('null', 'keyword'),
            ('foreach', 'keyword'),
        ]),
    'VB.NET': (
        "' 인사\n"
        'Public Sub Hello()\n'
        '    Dim s As String = "it\'s ok"\n'
        '    If s <> "" Then\n'
        '        Console.WriteLine(s)\n'
        '    End If\n'
        'End Sub'
        "", [
            ("' 인사", 'comment'),
            ('"it\'s ok"', 'string'),
            ('Sub', 'keyword'),
            ('Then', 'keyword'),
            ('End', 'keyword'),
            ('Dim', 'keyword'),
        ]),
    'Power Automate': (
        "if(equals(triggerBody()?['status'], 'done'), concat('a', '#1'), null)"
        "", [
            ("'done'", 'string'),
            ("'#1'", 'string'),
            ('if', 'keyword'),
            ('equals', 'keyword'),
            ('null', 'keyword'),
        ]),
    'PowerShell': (
        '# 파일 목록\n'
        '<# 여러\n'
        '줄 #>\n'
        'function Get-Big {\n'
        '    param([int]$Size = 10)\n'
        '    foreach ($f in Get-ChildItem -Path "C:\\Temp") {\n'
        '        if ($f.Length -gt $Size) { Write-Host "item #1" }\n'
        '    }\n'
        '}'
        "", [
            ('# 파일 목록', 'comment'),
            ('줄 #>', 'comment'),
            ('"item #1"', 'string'),
            ('function', 'keyword'),
            ('param', 'keyword'),
            ('$Size = 10', 'plain'),
            ('"C:\\Temp"', 'string'),
        ]),
    'Batch (CMD)': (
        '@echo off\n'
        'REM 백업\n'
        ':: 설명\n'
        'set SRC=C:\\data\n'
        'if not exist "%SRC%" (\n'
        '    echo 없음\n'
        '    goto :end\n'
        ')\n'
        ':end'
        "", [
            ('REM 백업', 'comment'),
            ('설명', 'comment'),
            ('echo', 'keyword'),
            ('set', 'keyword'),
            ('goto', 'keyword'),
            ('SRC', 'plain'),
        ]),
    'SQL': (
        '-- 주문 합계\n'
        'SELECT c.name, SUM(o.total) AS total\n'
        'FROM orders o\n'
        '  JOIN customers c ON c.id = o.cid\n'
        "WHERE o.status = 'done'\n"
        '  AND o.total > 100\n'
        'GROUP BY c.name;'
        "", [
            ('-- 주문 합계', 'comment'),
            ('SELECT', 'keyword'),
            ('FROM', 'keyword'),
            ('WHERE', 'keyword'),
            ("'done'", 'string'),
            ('100', 'number'),
        ]),
    'Markdown': (
        '# 제목\n'
        '\n'
        '- 항목\n'
        '  - 하위 항목\n'
        '\n'
        '**굵게** `code`\n'
        '\n'
        '```python\n'
        'def f():\n'
        '    return 1\n'
        '```'
        "", [
            ('# 제목', 'keyword'),
            ('**굵게**', 'any'),
            ('`code`', 'any'),
        ]),
    'Python': (
        '# 합계\n'
        'def total(items):\n'
        '    """설명\n'
        '    if 여기도 문자열"""\n'
        '    s = 0\n'
        '    for x in items:\n'
        '        if x is None:\n'
        '            continue\n'
        '        s += x\n'
        '    color = "#FFFFFF"\n'
        '    return s\n'
        '\n'
        'print(total([1, 2]))'
        "", [
            ('# 합계', 'comment'),
            ('if 여기도', 'string'),
            ('"#FFFFFF"', 'string'),
            ('def', 'keyword'),
            ('in', 'keyword'),
            ('None', 'keyword'),
            ('continue', 'keyword'),
        ]),
    'JavaScript': (
        '/* 여러\n'
        '줄 */\n'
        'async function load(url) {\n'
        '  // 요청\n'
        '  const r = await fetch("https://a.com/x");\n'
        '  const t = `값 ${r.status}`;\n'
        '  return r.ok ? t : null;\n'
        '}'
        "", [
            ('// 요청', 'comment'),
            ('줄 */', 'comment'),
            ('"https://a.com/x"', 'string'),
            ('`값', 'string'),
            ('async', 'keyword'),
            ('await', 'keyword'),
            ('null', 'keyword'),
        ]),
    'HTML': (
        '<!-- 머리 -->\n'
        '<div class="box">\n'
        '  <p>안녕 2</p>\n'
        '  <img src="a.png">\n'
        '</div>'
        "", [
            ('<!-- 머리 -->', 'comment'),
            ('div', 'keyword'),
            ('class', 'any'),
            ('"box"', 'string'),
        ]),
    'CSS': (
        '/* 상자 */\n'
        '.box {\n'
        '  color: #ff0000;\n'
        '  margin: 10px 2em;\n'
        '}\n'
        '@media (max-width: 600px) {\n'
        '  .box { display: none; }\n'
        '}'
        "", [
            ('/* 상자 */', 'comment'),
            ('color', 'any'),
            ('#ff0000', 'any'),
            ('10', 'number'),
            ('media', 'keyword'),
        ]),
    'C++': (
        '#include <vector>\n'
        '// 합\n'
        'template <typename T>\n'
        'T sum(const std::vector<T>& v) {\n'
        '    T s = 0;\n'
        '    for (auto x : v) s += x;\n'
        '    return s;\n'
        '}'
        "", [
            ('#include', 'any'),
            ('// 합', 'comment'),
            ('template', 'keyword'),
            ('auto', 'keyword'),
            ('const', 'keyword'),
            ('return', 'keyword'),
        ]),
    'Java': (
        'import java.util.List;\n'
        '/** 설명\n'
        ' * 문서 */\n'
        'public final class App {\n'
        '    @Override\n'
        '    public static void main(String[] args) {\n'
        '        String s = "a//b";\n'
        '        boolean ok = true;\n'
        '        throw new RuntimeException(s);\n'
        '    }\n'
        '}'
        "", [
            ('* 문서 */', 'comment'),
            ('"a//b"', 'string'),
            ('static', 'keyword'),
            ('final', 'keyword'),
            ('boolean', 'keyword'),
            ('new', 'keyword'),
            ('true', 'keyword'),
        ]),
    'Plain Text': (
        '제목\n'
        '    들여쓴 줄\n'
        '  1. 항목'
        "", [
        ]),
}

MESSY = {       # 언어: (들여쓰기가 흐트러진 코드, 정렬한 결과)
    "C#": ('class A {\nvoid F(int x) {\nswitch (x) {\ncase 1:\nG();\nbreak;\ndefault:\nH("}");\nbreak;\n}\n}\n}',
           'class A {\n    void F(int x) {\n        switch (x) {\n            case 1:\n                G();\n                break;\n'
           '            default:\n                H("}");\n                break;\n        }\n    }\n}'),
    "JavaScript": ('function f() {\nif (a) {\nreturn "{";  // {\n}\n}', 'function f() {\n  if (a) {\n    return "{";  // {\n  }\n}'),
    "CSS": ('.a {\ncolor: red;\n}', '.a {\n  color: red;\n}'),
    "PowerShell": ('function F {\nif ($a) {\nWrite-Host "}"\n}\n}', 'function F {\n    if ($a) {\n        Write-Host "}"\n    }\n}'),
}
NO_FORMAT = ("VB.NET", "Power Automate", "Batch (CMD)", "SQL", "Markdown", "Python", "HTML", "Plain Text")


def kinds(lang: str, code: str, word: str) -> set:
    """그 글자에 칠해진 색의 종류. (공백은 빼고)"""
    at = code.index(word)
    lines = code.split("\n")
    row, col = code[:at].count("\n"), at - (code.rfind("\n", 0, at) + 1)
    spans = line_spans(lang, lines)[row]
    return {next((name for s, n, name in spans if s <= c < s + n), None)
            for c in range(col, col + len(word)) if not lines[row][c].isspace()}


class CodeToolsTest(unittest.TestCase):
    def test_every_language_is_coloured(self):
        for lang, (code, want) in SAMPLES.items():
            for word, kind in want:
                with self.subTest(lang=lang, word=word):
                    got = kinds(lang, code, word)
                    if kind == "any":
                        self.assertNotEqual(got, {None})
                    elif kind == "plain":
                        self.assertNotIn("keyword", got)
                    else:
                        self.assertEqual(got, {kind})

    def test_plain_text_has_no_colour(self):
        self.assertEqual(line_spans("Plain Text", ["if 1 'a'"]), [[]])

    def test_emoji_takes_two_columns(self):
        self.assertIn((5, 1, "number"), line_spans("Python", ["'😀'+1"])[0])

    def test_code_block_in_markdown(self):
        code = "# 제목\n\n```python\ndef f():\n    return 1\n```\n\n**끝**"
        for word, kind in (("def", "keyword"), ("return", "keyword"), ("1", "number"), ("**끝**", "keyword")):
            self.assertEqual(kinds("Markdown", code, word), {kind}, word)

    def test_sql_alias_is_not_a_keyword(self):
        self.assertEqual(kinds("SQL", "SELECT c.name FROM t c", "c"), {None})

    def test_messy_code_is_indented(self):
        for lang, (code, want) in MESSY.items():
            with self.subTest(lang=lang):
                self.assertEqual(code_tools.format_code(lang, code), want)

    def test_format_twice_changes_nothing(self):
        for lang in [k for k in SAMPLES if code_tools.can_format(k)]:
            with self.subTest(lang=lang):
                once = code_tools.format_code(lang, SAMPLES[lang][0])
                self.assertEqual(code_tools.format_code(lang, once), once)

    def test_only_indent_changes(self):
        for lang in [k for k in SAMPLES if code_tools.can_format(k) and k != "JSON"]:
            with self.subTest(lang=lang):
                flat = "\n".join(line.strip() for line in SAMPLES[lang][0].split("\n"))
                done = code_tools.format_code(lang, flat)
                self.assertEqual([line.strip() for line in done.split("\n")], flat.split("\n"))

    def test_lines_inside_strings_are_kept(self):
        for lang, code, keep in (("JavaScript", "function f() {\nreturn `a\n b {\nc`;\n}", "`a\n b {\nc`;"),
                                 ("PowerShell", 'function F {\n$a = @"\n  x {\n"@\n}', '@"\n  x {\n"@\n}'),
                                 ("C#", 'class A {\nstring s = @"a\n b {\nc";\n}', '@"a\n b {\nc";\n}')):
            with self.subTest(lang=lang):
                self.assertIn(keep, code_tools.format_code(lang, code))

    def test_other_languages_are_left_alone(self):
        for lang in NO_FORMAT:
            self.assertFalse(code_tools.can_format(lang))
            self.assertEqual(code_tools.format_code(lang, SAMPLES[lang][0]), SAMPLES[lang][0])

    def test_json_keeps_values(self):
        done = code_tools.format_code("JSON", '{"a":1.50,"a":"가\\u00e9","b":[],"c":{},"n":12345678901234567890.10}')
        for part in ('"a": 1.50', '"a": "가\\u00e9"', '"b": []', '"c": {}', "12345678901234567890.10"):
            self.assertIn(part, done)
        with self.assertRaises(ValueError):
            code_tools.format_code("JSON", '{"a":}')


class CodeMemoTest(support.UiTestCase):
    def open(self, lang, code, memo_id="code-1"):
        self.ui.create_new_memo({"id": memo_id, "title": lang, "content": code, "is_code_memo": True, "code_lang": lang,
                                 "code_theme": "dark", "updated_at": "2026-12-20T10:00:00", "is_visible": True}, show_on_create=True)
        window = self.ui.memo_windows[memo_id]
        support.app.processEvents()
        return window

    def painted(self, window, word):
        doc, at = window.text_edit.document(), window.text_edit.toPlainText().index(word)
        block = doc.findBlock(at)
        col = at - block.position()
        return next((f.format.foreground().color().name() for f in block.layout().formats()
                     if f.start <= col < f.start + f.length), None)

    def test_format_is_one_undo_step_in_every_design(self):
        code = MESSY["C#"][0]
        for design in ("ios", "modern", "neo"):
            with self.subTest(design=design):
                self.sm.settings["ui_style"] = design
                window = self.open("C#", code, "code-" + design)
                window.prettify_code()
                self.assertEqual(window.text_edit.toPlainText(), MESSY["C#"][1])
                window.text_edit.undo()
                self.assertEqual(window.text_edit.toPlainText(), code)
                window.close()

    def test_button_is_off_where_it_would_break_code(self):
        window = self.open("Python", SAMPLES["Python"][0])
        self.assertFalse(window.btn_format_code.isEnabled())
        window.prettify_code()
        self.assertEqual(window.text_edit.toPlainText(), SAMPLES["Python"][0])
        ast.parse(window.text_edit.toPlainText())
        window.on_code_lang_changed("JavaScript")
        self.assertTrue(window.btn_format_code.isEnabled())

    def test_broken_json_is_left_alone(self):
        window = self.open("JSON", '{"a": }')
        window.prettify_code()
        self.assertEqual(window.text_edit.toPlainText(), '{"a": }')

    def test_opening_a_comment_recolours_lines_below(self):
        window = self.open("C#", "int a;\nint c; */\nint d;")
        before = self.painted(window, "int c")
        cursor = QTextCursor(window.text_edit.document())
        cursor.insertText("/* ")
        self.assertNotEqual(self.painted(window, "int c"), before)
        window.text_edit.undo()
        self.assertEqual(self.painted(window, "int c"), before)

    def test_replacing_the_whole_text_recolours(self):
        """예전 글의 색 정보를 줄 수가 다른 새 글에 쓰면 앱이 꺼졌습니다."""
        window = self.open("Python", "a = 1")
        for code in ("x = 1\ny = 2\nif x:\n    z = 3", "# xxxxx", "if 1: 2"):
            window.text_edit.setPlainText(code)
        self.assertEqual(self.painted(window, "if"), "#ff7b72")

    def test_changing_language_drops_old_colours(self):
        window = self.open("Python", "# x")
        comment = self.painted(window, "x")
        window.on_code_lang_changed("Plain Text")
        support.app.processEvents()
        self.assertNotEqual(self.painted(window, "x"), comment)

    def test_typing_in_a_long_memo_stays_quick(self):
        window = self.open("Python", "\n".join(f"value_{i} = {i}  # 설명" for i in range(3000)))
        cursor = QTextCursor(window.text_edit.document())
        start = time.perf_counter()
        for _ in range(20):
            cursor.insertText("a")
        self.assertLess(time.perf_counter() - start, 2)
        cursor.insertText("\n\'\'\'")
        window.highlighter._catch_up()
        self.assertEqual(self.painted(window, "value_2999"), "#a5d6ff")


if __name__ == "__main__":
    unittest.main()
