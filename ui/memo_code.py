"""코드 메모: 코드 테마 전환, 언어 고르기, 코드 자동 정렬.

(MemoWindow 에 섞어 쓰는 부분)
"""
from ui.code_highlight import CodeHighlighter
from utils import code_tools
from PyQt6.QtGui import QColor, QTextCursor, QTextCharFormat


class MemoCodeMixin:
    """코드 메모의 기능."""

    def toggle_code_theme(self) -> None:
        """코드 테마 사용자 수동 전환"""
        self.memo_data['content'] = self.current_content()
        cur = self.memo_data.get('code_theme',
              'dark' if self.memo_window_get_settings().get('app_theme', 'white') == 'dark' else 'light')
        new_theme = "light" if cur == "dark" else "dark"
        self.memo_data['code_theme'] = new_theme
        self.memo_data['code_theme_user_set'] = True
        self.apply_look()
        self.update()
        self.repaint()
        self.text_edit.viewport().update()
        self._mark_edited()

    def on_code_lang_changed(self, lang: str) -> None:
        self.memo_data['code_lang'] = lang
        theme = self.memo_data.get('code_theme', 'dark')
        self.set_highlighter(lang, theme)
        self.refresh_markdown_view()
        self._mark_edited()

    def set_highlighter(self, lang: str, theme: str) -> None:
        """본문의 문법 강조와 정렬 버튼을 그 언어에 맞춥니다."""
        if self.highlighter is not None:
            self.highlighter.detach()
        self.highlighter = CodeHighlighter(self.text_edit.document(), lang, theme)
        self.highlighter.rehighlight()
        can = code_tools.can_format(lang)
        self.btn_format_code.setEnabled(can)
        self.btn_format_code.setToolTip("코드 자동 정렬" if can else f"{lang} 코드는 자동 정렬하지 않습니다")

    def prettify_code(self) -> None:
        """코드의 들여쓰기를 맞춥니다. 실행 취소(Ctrl+Z) 한 번으로 되돌아갑니다."""
        if not self.memo_data.get('is_code_memo') or self.text_edit.isReadOnly():
            return
        lang, code = self.memo_data.get('code_lang', 'JSON'), self.text_edit.toPlainText()
        if not code.strip():
            return
        if not code_tools.can_format(lang):
            self.show_toast(f"{lang} 코드는 들여쓰기가 망가질 수 있어 자동 정렬하지 않습니다")
            return
        try:
            formatted = code_tools.format_code(lang, code)
        except (ValueError, RecursionError):
            self.show_toast("⚠️ JSON 구문 오류 (정렬 안 됨)")
            return
        if formatted == code:
            self.show_toast("이미 정렬되어 있습니다")
            return
        line, top = self.text_edit.textCursor().blockNumber(), self.text_edit.verticalScrollBar().value()
        cursor = QTextCursor(self.text_edit.document())
        base = QTextCharFormat(self.text_edit.currentCharFormat())
        base.setForeground(QColor("#F2F2F7" if self.memo_data.get('code_theme', 'dark') == "dark" else "#1C1C1E"))
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(formatted, base)
        cursor.endEditBlock()
        document = self.text_edit.document()
        cursor.setPosition(document.findBlockByNumber(min(line, document.blockCount() - 1)).position())
        self.text_edit.setTextCursor(cursor)
        self.text_edit.verticalScrollBar().setValue(top)
        self._mark_edited()
        self.show_toast("✨ 코드 자동 정렬 완료")
