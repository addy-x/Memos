"""메모 창의 마크다운 보기: 제목 줄의 MD 버튼을 누르면 본문을 마크다운으로 꾸며 보여 줍니다.

읽기만 하는 화면을 편집기 위에 덮는 것이라 메모에 저장된 내용은 바뀌지 않습니다.
편집기는 그대로 아래에 있으므로 저장·잠금·실행 취소도 평소와 같습니다. (MemoWindow 에 섞어 쓰는 부분)
"""
from typing import Any

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QColor, QDesktopServices, QFont, QTextBlock, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat
from PyQt6.QtWidgets import QFrame, QTextBrowser

from ui import modern_style
from utils.markdown_text import to_markdown_source

# 코드 메모 중 마크다운 보기를 쓸 수 있는 언어
MARKDOWN_LANGS = ("Markdown", "Plain Text")


class MarkdownView(QTextBrowser):
    """마크다운을 보여 주는 읽기 전용 화면. 웹 링크만 열고, 본문에 적힌 그림·파일 주소는 읽지 않습니다."""

    def __init__(self, parent: Any) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setOpenLinks(False)
        self.anchorClicked.connect(self.open_link)

    def loadResource(self, kind: int, url: QUrl) -> Any:
        return None

    @staticmethod
    def open_link(url: QUrl) -> None:
        if url.scheme().lower() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)


class MemoMarkdownMixin:
    """메모 창의 마크다운 보기."""

    def _build_markdown_view(self) -> None:
        self.md_view = MarkdownView(self.text_edit)       # 편집기에 얹어 두면 자리·크기와 암호 가림막이 편집기를 따름
        self.md_view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.md_view.customContextMenuRequested.connect(self.show_menu)
        self.md_view.hide()
        self._markdown_on = False
        self.text_edit.textChanged.connect(self._fill_markdown)

    def is_markdown_view(self) -> bool:
        return self._markdown_on

    def can_show_markdown(self) -> bool:
        """잠긴 메모와, 마크다운일 리 없는 코드 메모(JSON·SQL 등)에는 버튼을 두지 않습니다."""
        if self.is_sealed():
            return False
        return not self.memo_data.get('is_code_memo', False) or self.memo_data.get('code_lang', 'JSON') in MARKDOWN_LANGS

    def toggle_markdown_view(self) -> None:
        self.set_markdown_view(not self._markdown_on)
        (self.md_view if self._markdown_on else self.text_edit).setFocus()

    def set_markdown_view(self, on: bool) -> None:
        """마크다운 보기를 켜거나 끕니다. 보는 동안 서식 줄과 찾기 줄은 숨깁니다."""
        on = on and self.can_show_markdown()
        if on == self._markdown_on:
            return
        self._markdown_on = on
        if on:
            self.search_bar.hide()
            self.sub_fmt_widget.hide()
            if not self.is_ios_look():
                self.btn_toggle_sub_fmt.setText("Aa ▴")
        self.fmt_widget.setVisible(not on)
        # 본문으로 가는 포커스를 보기 화면이 대신 받습니다. (가려진 편집기에 글자가 쳐지지 않게)
        self.text_edit.setFocusProxy(self.md_view if on else None)
        self.refresh_markdown_view()

    def refresh_markdown_view(self) -> None:
        """메모의 내용·색·글꼴·잠금·접힘에 버튼과 보기 화면을 맞춥니다."""
        if self._markdown_on and not self.can_show_markdown():
            self.set_markdown_view(False)                 # 잠겼거나 언어가 바뀜 → 여기로 다시 들어와 마무리
            return
        on = self._markdown_on
        self.btn_md.setVisible(self.can_show_markdown() and not self._is_rolled_up)
        self.btn_md.setToolTip("편집 화면으로 돌아가기" if on else "마크다운으로 보기")
        modern_style.style_md_button(self)
        if on:
            colors = modern_style.memo_colors(self)
            # 편집기를 덮어야 하므로 바탕은 메모 색으로 불투명하게 칠합니다.
            self.md_view.setStyleSheet(
                f"QTextBrowser {{ border: none; background: {colors['bg']}; color: {colors['ink']}; }}"
                + modern_style.scrollbars(colors["dark"]))
            self._place_markdown_view()
            self._fill_markdown()
            self.md_view.raise_()
        else:
            self.md_view.clear()                          # 잠근 메모의 글자가 남지 않게
        self.md_view.setVisible(on)

    def _place_markdown_view(self) -> None:
        self.md_view.setGeometry(self.text_edit.rect())
        self.md_view.setViewportMargins(self.text_edit.viewport().x(), 0, 0, 0)      # 글이 편집기와 같은 자리에서 시작하게

    # ── 본문 → 마크다운 ──────────────────────────────────────────────────────
    def markdown_source(self) -> str:
        """지금 본문의 마크다운 원문. 서식 버튼으로 넣은 목록·굵게·기울임·취소선도 마크다운 기호로 옮깁니다."""
        if self.memo_data.get('is_code_memo', False):
            return to_markdown_source(self.current_content())
        lines = []
        block = self.text_edit.document().begin()
        while block.isValid():
            lines.append(self._block_prefix(block) + self._block_text(block))
            block = block.next()
        return to_markdown_source("\n".join(lines))

    @staticmethod
    def _block_prefix(block: QTextBlock) -> str:
        items = block.textList()
        if items is None:
            return ""
        numbered = items.format().style().value <= -4     # ListDecimal(-4) 이하는 번호·글자 목록
        depth = max(0, items.format().indent() - 1) + block.blockFormat().indent()
        return "    " * depth + (f"{items.itemNumber(block) + 1}. " if numbered else "- ")

    @staticmethod
    def _block_text(block: QTextBlock) -> str:
        out = []
        it = block.begin()
        while not it.atEnd():
            fragment = it.fragment()
            text, fmt = fragment.text().replace("\u2028", "\n"), fragment.charFormat()
            core = text.strip()
            if core:
                mark = ("**" if fmt.fontWeight() >= 600 else "") + ("*" if fmt.fontItalic() else "") + ("~~" if fmt.fontStrikeOut() else "")
                closing = ("~~" if fmt.fontStrikeOut() else "") + ("*" if fmt.fontItalic() else "") + ("**" if fmt.fontWeight() >= 600 else "")
                start = text.index(core)
                text = text[:start] + mark + core + closing + text[start + len(core):]
            out.append(text)
            it += 1
        return "".join(out)

    def _fill_markdown(self) -> None:
        if not self._markdown_on:
            return
        bar = self.md_view.verticalScrollBar()
        where = bar.value()
        doc = self.md_view.document()
        doc.setDefaultFont(QFont(self.text_edit.font()))
        doc.setDocumentMargin(self.text_edit.document().documentMargin())
        feature = QTextDocument.MarkdownFeature
        # HTML 태그는 해석하지 않고 적은 글자 그대로 보여 줍니다.
        doc.setMarkdown(self.markdown_source(), feature.MarkdownDialectGitHub | feature.MarkdownNoHTML)
        self._tint_markdown(doc)
        bar.setValue(where)

    def _tint_markdown(self, doc: QTextDocument) -> None:
        """메모 색에 맞추기: 코드는 옅은 바탕과 앱의 고정폭 글꼴, 인용과 끝낸 일은 흐리게, 링크는 강조색."""
        colors = modern_style.memo_colors(self)
        shade, muted, link = QColor(colors["ink"]), QColor(colors["ink"]), QColor(colors["strong"])
        shade.setAlphaF(0.08)
        muted.setAlphaF(0.70)
        mono = [name.strip(" '\"") for name in modern_style.MONO_FONT.split(",")]
        block = doc.begin()
        while block.isValid():
            style = block.blockFormat()
            fenced = style.hasProperty(QTextFormat.Property.BlockCodeFence) or style.hasProperty(QTextFormat.Property.BlockCodeLanguage)
            quoted = style.hasProperty(QTextFormat.Property.BlockQuoteLevel)
            done = style.marker() == QTextBlockFormat.MarkerType.Checked
            if fenced:
                style.setBackground(shade)
                QTextCursor(block).setBlockFormat(style)
            spans = []
            it = block.begin()
            while not it.atEnd():                         # 고치면서 훑으면 조각이 달라지므로 먼저 모아 둠
                f = it.fragment()
                spans.append((f.position(), f.length(), f.charFormat()))
                it += 1
            for position, length, old in spans:
                new = QTextCharFormat()
                if quoted or done:
                    new.setForeground(muted)
                if done:
                    new.setFontStrikeOut(True)
                if fenced or old.fontFixedPitch():
                    new.setFontFamilies(mono)
                    if not fenced:
                        new.setBackground(shade)
                if old.isAnchor():
                    new.setForeground(link)
                cursor = QTextCursor(doc)
                cursor.setPosition(position)
                cursor.setPosition(position + length, QTextCursor.MoveMode.KeepAnchor)
                cursor.mergeCharFormat(new)
            block = block.next()
