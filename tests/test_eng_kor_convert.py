"""한/영 오타 변환 단축키가 메모를 망가뜨리지 않는지 확인합니다. (화면 없이 offscreen 으로 실행)"""
import unittest

from support import UiTestCase
from PyQt6.QtGui import QFont, QTextCharFormat, QTextCursor


class EngKorConvertTest(UiTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.w = self.open_window("memo-0001")
        self.edit = self.w.text_edit
        self.edit.setPlainText("")
        cursor = self.edit.textCursor()
        bold = QTextCharFormat()
        bold.setFontWeight(QFont.Weight.Bold)
        cursor.insertText("dkssud ", QTextCharFormat())
        cursor.insertText("gktpdy", bold)
        cursor.insertBlock()
        cursor.insertText("keep me", QTextCharFormat())
        self.before = self.edit.toHtml()

    def select(self, start: int, end: int) -> None:
        cursor = self.edit.textCursor()
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        self.edit.setTextCursor(cursor)

    def bold_text(self) -> str:
        out, block = "", self.edit.document().begin()
        while block.isValid():
            it = block.begin()
            while not it.atEnd():
                if it.fragment().charFormat().fontWeight() >= QFont.Weight.Bold:
                    out += it.fragment().text()
                it += 1
            block = block.next()
        return out

    def test_without_a_selection_nothing_changes(self) -> None:
        self.w.convert_selected_eng_kor()
        self.assertEqual(self.edit.toHtml(), self.before)
        self.assertIn("선택", self.w.toast_label.text())

    def test_selection_is_converted_with_its_formatting_and_can_be_undone(self) -> None:
        self.select(0, 13)
        self.w.convert_selected_eng_kor()
        self.assertEqual(self.edit.toPlainText(), "안녕 하세요\nkeep me")
        self.assertEqual(self.bold_text(), "하세요")
        self.edit.undo()                                    # Ctrl+Z 한 번에 처음으로
        self.assertEqual(self.edit.toPlainText(), "dkssud gktpdy\nkeep me")
        self.assertEqual(self.bold_text(), "gktpdy")

    def test_selection_over_several_lines(self) -> None:
        self.select(3, 18)
        self.w.convert_selected_eng_kor()
        self.assertEqual(self.edit.toPlainText().count("\n"), 1)
        self.assertTrue(self.edit.toPlainText().startswith("dks"))            # 고르지 않은 앞부분은 그대로
        self.assertTrue(self.edit.toPlainText().endswith(" me"))
        self.assertEqual(self.bold_text(), "하세요")
        self.edit.undo()
        self.assertEqual(self.edit.toPlainText(), "dkssud gktpdy\nkeep me")

    def test_korean_goes_back_to_english(self) -> None:
        self.select(0, 13)
        self.w.convert_selected_eng_kor()
        self.select(0, 6)
        self.w.convert_selected_eng_kor()
        self.assertEqual(self.edit.toPlainText(), "dkssud gktpdy\nkeep me")


if __name__ == "__main__":
    unittest.main()
