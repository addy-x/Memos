"""코드 메모의 언어 규칙: 문법 나누기(Pygments)와 자동 정렬. 화면과 무관한 계산만 둡니다.

정렬은 줄 앞의 공백만 바꾸고 글자는 그대로 둡니다. 들여쓰기가 곧 뜻인 언어(Python 등)나 중괄호로 묶지 않는 언어
(SQL·HTML 등)는 정렬하지 않습니다. 모양만 보고 들여쓰기를 새로 정하면 코드가 망가지기 때문입니다.
"""
import json
import re
from functools import lru_cache
from typing import Any, List, Optional, Tuple

# 메모의 언어 이름 → Pygments 의 이름
LEXERS = {"JSON": "json", "C#": "csharp", "VB.NET": "vbnet", "POWERSHELL": "powershell", "BATCH (CMD)": "batch", "SQL": "sql",
          "MARKDOWN": "markdown", "PYTHON": "python", "JAVASCRIPT": "javascript", "HTML": "html", "CSS": "css", "C++": "cpp",
          "JAVA": "java"}
# 중괄호로 묶는 언어 → 들여쓰기 칸 수
BRACES = {"C#": 4, "C++": 4, "JAVA": 4, "POWERSHELL": 4, "JAVASCRIPT": 2, "CSS": 2}

Token = Tuple[int, Any, str]            # (시작 위치, Pygments 종류, 글자)


def can_format(lang: str) -> bool:
    return lang.upper() == "JSON" or lang.upper() in BRACES


# ── 문법 나누기 ────────────────────────────────────────────────────────────────
@lru_cache(maxsize=None)
def _lexer(lang: str) -> Any:
    """언어의 Pygments 분석기. 없으면 None. (처음 쓸 때 불러와 앱이 켜지는 시간을 늘리지 않음)"""
    if lang == "POWER AUTOMATE":
        return _power_automate()
    if lang not in LEXERS:
        return None
    from pygments.lexers import get_lexer_by_name
    return get_lexer_by_name(LEXERS[lang])


def _power_automate() -> Any:
    """Power Automate 의 식. 흐름 정의(JSON)도 같은 메모에 적으므로 큰따옴표 글자도 봅니다."""
    from pygments.lexer import RegexLexer
    from pygments.token import Keyword, Name, Number, Punctuation, String, Text

    class PowerAutomateLexer(RegexLexer):
        flags = re.IGNORECASE
        tokens = {"root": [
            (r'"(?:\\.|[^"\\])*"(?=\s*:)', Name.Tag),
            (r"'(?:''|[^'])*'", String),
            (r'"(?:\\.|[^"\\])*"', String),
            (r"\b(?:true|false|null)\b", Keyword.Constant),
            (r"[a-z_]\w*(?=\s*\()", Keyword),
            (r"-?\b\d+(?:\.\d+)?(?:e[-+]?\d+)?\b", Number),
            (r"[a-z_]\w*", Name),
            (r"[()\[\]{},.?@:]", Punctuation),
            (r"\s+|.", Text)]}
    return PowerAutomateLexer()


def tokens(lang: str, text: str) -> List[Token]:
    lexer = _lexer(lang.upper())
    if lexer is None:
        return []
    # 끝에 줄바꿈이 없으면 마지막 줄의 주석 등을 알아보지 못하는 분석기가 있습니다.
    found = [(at, kind, word) for at, kind, word in lexer.get_tokens_unprocessed(text + "\n") if word]
    if lang.upper() == "MARKDOWN" and "".join(word for _, _, word in found) == text + "\n":
        # Pygments 는 ``` 안의 코드 위치를 글 전체가 아니라 그 코드의 처음부터 셉니다. 길이를 더해 다시 셉니다.
        at, counted = 0, []
        for _, kind, word in found:
            counted.append((at, kind, word))
            at += len(word)
        return counted
    if lang.upper() == "SQL":            # FROM customers c 의 c 같은 한 글자 별칭은 키워드가 아님
        from pygments.token import Keyword, Name
        found = [(at, Name if kind in Keyword and len(word) == 1 else kind, word) for at, kind, word in found]
    return found


def category(lang: str, kind: Any) -> Optional[str]:
    """칠할 색의 종류: comment / string / number / keyword / name. 바탕 글자색이면 None."""
    from pygments.token import Comment, Generic, Keyword, Literal, Name, Number, Operator, String
    if kind in Comment.Preproc or kind in Comment.PreprocFile:
        return "keyword"
    if kind in Comment:
        return "comment"
    if kind in String:
        return "string"
    if kind in Number or kind in Literal.Date:
        return "number"
    if kind in Keyword or kind in Operator.Word or kind in Generic.Heading or kind in Generic.Subheading or kind in Generic.Strong:
        return "keyword"
    if lang.upper() == "HTML" and kind in Name.Tag:
        return "keyword"
    if any(kind in group for group in (Name.Tag, Name.Class, Name.Function, Name.Builtin, Name.Decorator, Name.Attribute,
                                       Name.Namespace, Name.Exception, Generic.Emph)):
        return "name"
    return None


# ── 자동 정렬 ──────────────────────────────────────────────────────────────────
def format_code(lang: str, text: str) -> str:
    """정렬한 코드. JSON 문법이 틀렸으면 ValueError."""
    lang = lang.upper()
    if lang == "JSON":
        return _format_json(text)
    if lang in BRACES:
        return _format_braces(lang, text)
    return text


def _format_json(text: str) -> str:
    """값은 적힌 글자 그대로 옮깁니다. (json.dumps 로 다시 쓰면 1.50 이 1.5 가 되고, 겹친 이름은 사라짐)"""
    json.loads(text)
    out, depth, step = [], 0, "  "
    parts = re.findall(r'"(?:\\.|[^"\\])*"|[{}\[\],:]|[^\s{}\[\],:"]+', text)
    for i, part in enumerate(parts):
        if part in "{[":
            empty = parts[i + 1] in "}]"
            depth += 1
            out.append(part if empty else part + "\n" + step * depth)
        elif part in "}]":
            depth -= 1
            out.append(part if parts[i - 1] in ("{", "[") else "\n" + step * depth + part)
        elif part == ",":
            out.append(",\n" + step * depth)
        else:
            out.append(": " if part == ":" else part)
    return "".join(out)


def _format_braces(lang: str, text: str) -> str:
    from pygments.token import Comment, Keyword, Operator, Punctuation, String
    lines = text.split("\n")
    starts, at = [], 0
    for line in lines:
        starts.append(at)
        at += len(line) + 1
    words: List[List[Token]] = [[] for _ in lines]       # 줄마다 그 줄에서 시작하는 낱말 (공백·주석·문자열 제외)
    inside: List[Optional[str]] = [None] * len(lines)    # 줄이 여러 줄짜리 문자열·주석·전처리 안에서 시작하는지
    row = 0
    for pos, kind, word in tokens(lang, text):
        while row + 1 < len(lines) and starts[row + 1] <= pos:
            row += 1
        if kind in Comment or kind in String:
            whole = "comment" if kind in Comment.Multiline else "keep" if kind in String or kind in Comment.Preproc else None
            for offset in (m.end() for m in re.finditer("\n", word)):
                later = _row_at(starts, pos + offset)
                if whole and later < len(lines):
                    inside[later] = whole
        elif word.strip():
            words[row].append((pos, kind, word))

    unit = " " * BRACES[lang]
    out: List[str] = []
    stack: List[dict] = []                               # 열린 괄호 (연 줄, case 아래인지)
    shift, switch, hanging = 0, False, False
    for i, line in enumerate(lines):
        body = line.strip()
        here = words[i]
        own = len(line) - len(line.lstrip())
        marks = [w for _, kind, word in here if kind in Punctuation or kind in Operator for w in word if w in "{}[]()"]
        if inside[i] == "keep" or (body.startswith("#") and lang in ("C#", "C++")):
            out.append(line)                             # 여러 줄 문자열과 전처리 줄은 공백도 내용
        elif inside[i] == "comment":
            out.append(" " * max(0, own + shift) + body if body else "")
        else:
            first = here[0][2] if here else ""
            label = first in ("case", "default") and here[0][1] in Keyword and any(s["switch"] for s in stack)
            rest = list(stack)
            lead = re.match(r"[}\])\s]*", body).group() if here and marks and first[0] in "}])" else ""
            for mark in lead.replace(" ", ""):
                if rest:
                    rest.pop()
            level = len({s["row"] for s in rest}) + sum(s["label"] for s in rest)
            if label and rest and rest[-1]["label"]:
                level -= 1
            joined = lang not in ("CSS", "POWERSHELL") and re.match(r"(\.(?!\.)|\?|&&|\|\||:(?!:))", body)
            if (hanging and first != "{") or joined:
                level += 1
            out.append(unit * level + body if body else "")
            shift = len(unit) * level - own
            if label and stack:
                stack[-1]["label"] = True
        switch = switch or any(word == "switch" for _, _, word in here)
        for mark in marks:
            if mark in "{[(":
                stack.append({"row": i, "label": False, "switch": switch and mark == "{"})
                switch = switch and mark != "{"
            elif stack:
                stack.pop()
        if here and inside[i] is None:
            # 중괄호 없이 다음 한 줄만 딸린 if·for·else
            names = [word for _, _, word in here if word not in "{}"]
            hanging = (lang not in ("CSS", "POWERSHELL") and bool(names) and here[-1][2] not in ("{", "}", ";")
                       and ((names[0] in ("if", "for", "foreach", "while") and here[-1][2].endswith(")") and _balanced(marks))
                            or names[-1] == "else" or (names[:2] == ["else", "if"] and here[-1][2].endswith(")"))))
    return "\n".join(out)


def _row_at(starts: List[int], pos: int) -> int:
    from bisect import bisect_right
    return bisect_right(starts, pos) - 1


def _balanced(marks: List[str]) -> bool:
    return sum(m in "([" for m in marks) == sum(m in ")]" for m in marks)
