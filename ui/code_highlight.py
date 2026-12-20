"""코드 메모의 문법 강조. 글을 통째로 나눈 뒤(utils/code_tools) 줄마다 색을 입힙니다.

여러 줄에 걸친 주석·문자열은 한 줄만 보고는 알 수 없어서 문서 전체를 나눕니다. 긴 글은 치는 동안 고친 줄만 바로 칠하고,
잠깐 멈추면 전체를 다시 나눕니다.
"""
from typing import Dict, List, Tuple

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat, QTextDocument

from utils import code_tools

Span = Tuple[int, int, str]             # (줄 안의 시작, 길이, 색의 종류)

COLORS = {                              # 종류: (어두운 테마, 밝은 테마)
    "keyword": ("#FF7B72", "#D73A49"), "string": ("#A5D6FF", "#032F62"), "number": ("#79C0FF", "#005CC5"),
    "comment": ("#8B949E", "#6A737D"), "name": ("#D2A8FF", "#6F42C1"), "base": ("#FFFFFF", "#000000"),
}


def line_spans(lang: str, lines: List[str]) -> List[List[Span]]:
    """줄마다 칠할 자리. 위치는 Qt 처럼 UTF-16 단위입니다. (이모지는 두 칸)"""
    spans: List[List[Span]] = [[] for _ in lines]
    row, start = 0, 0                   # 지금 줄과 그 줄의 시작 위치
    for at, kind, word in code_tools.tokens(lang, "\n".join(lines)):
        name = code_tools.category(lang, kind)
        for piece in word.split("\n"):
            while row + 1 < len(lines) and at > start + len(lines[row]):
                start += len(lines[row]) + 1
                row += 1
            if name and piece and at - start < len(lines[row]):
                line, col = lines[row], at - start
                spans[row].append((_units(line[:col]), _units(piece), name))
            at += len(piece) + 1
    return spans


def _units(text: str) -> int:
    return len(text) if text.isascii() else len(text.encode("utf-16-le")) // 2


class CodeHighlighter(QSyntaxHighlighter):
    LONG = 20_000                       # 이보다 긴 글은 칠 때마다 전체를 나누지 않음
    TOO_LONG = 500_000                  # 이보다 긴 글은 칠하지 않음

    def __init__(self, document: QTextDocument, lang: str = "JSON", theme: str = "dark") -> None:
        super().__init__(None)
        self.setParent(document)
        self.lang = lang.upper()
        self.theme = theme.lower()
        self._stale = True              # 글이 바뀌어 다시 나눠야 함
        self._typing = False            # 바뀐 양이 적음 (글자를 치는 중)
        self._spans: List[List[Span]] = []
        self._states: List[int] = []
        self._formats: Dict[str, QTextCharFormat] = {}
        for name, pair in COLORS.items():
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(pair[0] if self.theme == "dark" else pair[1]))
            if name == "keyword":
                fmt.setFontWeight(QFont.Weight.Bold)
            fmt.setFontItalic(name == "comment")
            self._formats[name] = fmt
        self._later = QTimer(self)
        self._later.setSingleShot(True)
        self._later.setInterval(300)
        self._later.timeout.connect(self._catch_up)
        document.contentsChange.connect(self._on_change)    # 강조기가 문서에 붙기 전에 이어야 칠하기보다 먼저 불림
        self.setDocument(document)

    def _on_change(self, _at: int, removed: int, added: int) -> None:
        self._stale = True
        self._typing = max(removed, added) < 2_000

    def detach(self) -> None:
        """다른 강조기로 바꾸기 전에 문서에서 뗍니다. (떼지 않으면 예전 언어의 색도 계속 칠함)"""
        self._later.stop()
        if self.document() is not None:
            self.document().contentsChange.disconnect(self._on_change)
        self.setDocument(None)
        self.deleteLater()

    def _catch_up(self) -> None:
        if self.document() is not None:
            self._split_all()
            self.rehighlight()

    def _split_all(self) -> None:
        document = self.document()
        self._stale = False
        lines, block = [], document.begin()
        while block.isValid():
            lines.append(block.text().replace("\u2028", " "))
            block = block.next()
        try:
            self._spans = line_spans(self.lang, lines) if document.characterCount() <= self.TOO_LONG else [[] for _ in lines]
        except Exception:                # 분석기가 실패해도 글은 보여야 함
            self._spans = [[] for _ in lines]
        # 줄의 상태 = 그 아래 모든 줄의 색. 고친 줄 때문에 아래의 색이 달라지면 상태도 달라져, Qt 가 달라진 데까지만 이어서 칠합니다.
        self._states = [0] * len(lines)
        for i in range(len(lines) - 2, -1, -1):
            self._states[i] = hash((tuple(self._spans[i + 1]), self._states[i + 1])) & 0x3FFFFFFF

    def highlightBlock(self, text: str) -> None:
        self.setFormat(0, _units(text), self._formats["base"])
        row = self.currentBlock().blockNumber()
        if self._stale:
            if self._spans and self._typing and self.document().characterCount() > self.LONG:
                self._later.start()
                try:
                    spans = line_spans(self.lang, [text])[0]
                except Exception:
                    spans = []
                self.setCurrentBlockState(self.currentBlockState())
                self._paint(spans)
                return
            self._split_all()
        if row < len(self._spans):
            self._paint(self._spans[row])
            self.setCurrentBlockState(self._states[row])

    def _paint(self, spans: List[Span]) -> None:
        for start, length, name in spans:
            self.setFormat(start, length, self._formats[name])
