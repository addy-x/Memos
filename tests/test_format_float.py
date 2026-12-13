"""iOS 디자인의 서식 캡슐: 본문 위에 떠 있고, 글을 가린 채로 두지 않으며, 저장되는 내용을 바꾸지 않습니다."""
import unittest

from PyQt6.QtCore import QPoint, QPointF, Qt
from PyQt6.QtGui import QTextCursor, QWheelEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

# support 를 먼저 가져와야 합니다. (offscreen 설정과 프로젝트 경로)
import support

pump = support.app.processEvents


class FloatingFormatBarTest(support.UiTestCase):
    def memo(self, style: str = "ios", lines: int = 60):
        self.sm.settings["ui_style"] = style
        w = self.open_window("memo-0000")
        w.resize(420, 360)
        w.text_edit.setPlainText("\n".join(f"line {i}" for i in range(lines)))
        w.apply_look()
        pump()
        return w

    def bar_top(self, w) -> int:
        return w.fmt_widget.mapTo(w, QPoint(0, 0)).y()

    def caret_bottom(self, w) -> int:
        view = w.text_edit.viewport()
        return view.mapTo(w, w.text_edit.cursorRect().bottomLeft()).y()

    def test_text_uses_the_whole_memo_behind_the_bar(self) -> None:
        w = self.memo()
        box = w.content_container
        self.assertEqual(w.text_edit.height(), box.height())                         # 본문이 끝까지
        self.assertTrue(w.text_edit.geometry().contains(w.fmt_widget.geometry()))
        center = w.fmt_widget.geometry().center()
        self.assertTrue(w.fmt_widget.isAncestorOf(box.childAt(center)) or box.childAt(center) is w.fmt_widget)
        self.assertTrue(w.text_edit.isAncestorOf(box.childAt(4, center.y())))         # 캡슐 양옆은 글을 쓰는 자리
        w.resize(600, 500)
        pump()
        self.assertEqual(w.fmt_widget.geometry().bottom(), box.height() - w.FLOAT_BOTTOM - 1)
        self.assertLessEqual(abs(w.fmt_widget.geometry().center().x() - box.rect().center().x()), 1)

    def test_last_line_scrolls_clear_of_the_bar(self) -> None:
        w = self.memo()
        w.text_edit.moveCursor(QTextCursor.MoveOperation.End)
        w.text_edit.verticalScrollBar().setValue(w.text_edit.verticalScrollBar().maximum())
        self.assertLess(self.caret_bottom(w), self.bar_top(w))

    def test_typing_behind_the_bar_lifts_the_line_above_it(self) -> None:
        w = self.memo(lines=3)
        w.activateWindow()
        w.text_edit.moveCursor(QTextCursor.MoveOperation.End)
        for _ in range(30):
            QTest.keyClick(w.text_edit, Qt.Key.Key_Return)
            QTest.keyClicks(w.text_edit, "a")
            self.assertLess(self.caret_bottom(w), self.bar_top(w))
        for _ in range(30):
            QTest.keyClick(w.text_edit, Qt.Key.Key_Up)
        for _ in range(30):
            QTest.keyClick(w.text_edit, Qt.Key.Key_Down)
            self.assertLess(self.caret_bottom(w), self.bar_top(w))

    def test_room_at_the_end_is_not_saved_undone_or_counted_as_an_edit(self) -> None:
        w = self.memo()
        w.text_edit.setHtml("<p>앞 <b>굵게</b></p><ol><li>하나</li></ol><table><tr><td>표</td></tr></table><p align='center'>끝</p>")
        floating = w.text_edit.toHtml()
        self.assertNotIn("table-type: root", floating)
        self.assertFalse(w.text_edit.document().isUndoAvailable())
        self.assertGreater(w.text_edit.document().rootFrame().frameFormat().bottomMargin(), 40)
        w.text_edit.document().setModified(False)
        self.sm.settings["ui_style"] = "modern"
        w.apply_look()
        self.assertEqual(w.text_edit.toHtml(), floating)
        self.assertFalse(w.text_edit.document().isModified())
        self.assertEqual(w.text_edit.document().rootFrame().frameFormat().bottomMargin(), 12)

    def test_font_and_search_rows_are_not_covered(self) -> None:
        w = self.memo()
        full = w.text_edit.height()
        for row in (w.sub_fmt_widget, w.search_bar):
            row.show()
            pump()
            self.assertLess(row.geometry().bottom(), w.fmt_widget.geometry().top())
            row.hide()
            pump()
            self.assertEqual(w.text_edit.height(), full)

    def test_wheel_over_the_bar_scrolls_the_text(self) -> None:
        w = self.memo()
        spot = QPointF(w.btn_check.rect().center())
        event = QWheelEvent(spot, QPointF(w.btn_check.mapToGlobal(spot.toPoint())), QPoint(), QPoint(0, -120),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(w.btn_check, event)
        self.assertGreater(w.text_edit.verticalScrollBar().value(), 0)

    def test_bar_makes_way_for_the_password_box(self) -> None:
        w = self.memo()
        w.memo_data.update(is_locked=True, _locked=True)
        w.apply_look()
        self.assertFalse(w.fmt_widget.isVisibleTo(w))
        w.memo_data.update(is_locked=False, _locked=False)
        w.apply_look()
        self.assertTrue(w.fmt_widget.isVisibleTo(w))

    def test_modern_keeps_its_own_row(self) -> None:
        w = self.memo("ios")
        self.sm.settings["ui_style"] = "modern"
        w.apply_look()
        pump()
        self.assertGreaterEqual(w.content_container.layout().indexOf(w.fmt_widget), 0)
        self.assertLess(w.text_edit.geometry().bottom(), w.fmt_widget.geometry().top())
        self.assertEqual(w.format_bar_cover(), 0)


class RolledLockBadgeTest(support.UiTestCase):
    def test_lock_is_not_cut_off_after_folding(self) -> None:
        self.sm.settings.update(ui_style="ios", default_rolled_height=36)
        w = self.open_window("memo-0001")
        self.answers[:] = ["pw12", "pw12"]
        w.set_memo_password()
        for _ in range(2):
            w.toggle_rollup()                                                          # 접는 도중에는 제목 칸이 잠깐 아주 낮아짐
            pump()
            self.assertTrue(w.lbl_lock.isVisibleTo(w))
            self.assertEqual(w.lbl_lock.height(), w.title_edit.height())
            self.assertGreaterEqual(w.lbl_lock.height(), 13)                           # 자물쇠 그림의 높이
            w.toggle_rollup()


if __name__ == "__main__":
    unittest.main()
