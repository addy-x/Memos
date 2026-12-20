"""iOS 탐색기 목록의 묶음 제목: 개수, 접고 펼치기, 폴더별 기억, 위에 붙는 제목."""
import datetime
import json
import time
import unittest
from unittest import mock

import support
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest

from ui import ios_sections

HEAD = "head"


class IosSectionsTest(support.UiTestCase):
    def setUp(self) -> None:
        super().setUp()
        now = datetime.datetime.now()
        for i in range(30):
            self.sm.save_memo_locally({
                "id": f"week-{i:04d}", "title": f"w{i}", "content": "본문", "folder": "업무" if i % 2 else "개인",
                "updated_at": (now - datetime.timedelta(days=3, minutes=i)).isoformat(), "is_visible": False})
        for i in range(20):
            self.sm.save_memo_locally({
                "id": f"month-{i:04d}", "title": f"m{i}", "content": "본문", "folder": "업무",
                "updated_at": (now - datetime.timedelta(days=15, minutes=i)).isoformat(), "is_visible": False})
        self.sm.settings["ui_style"] = "ios"
        patch = mock.patch.object(ios_sections, "motion_allowed", lambda: False)
        patch.start()
        self.addCleanup(patch.stop)
        self.ex = self.explorer()
        self.ex.resize(900, 800)
        support.app.processEvents()
        self.view = self.ex.ios_view
        self.list = self.view.list

    def heads(self) -> dict:
        return {h.data(ios_sections.GROUP_ROLE): h for h in self.list._heads}

    def shown(self, group: str) -> int:
        items = [self.list.item(i) for i in range(self.list.count())]
        return sum(1 for it in items if it.data(ios_sections.KIND_ROLE) != HEAD
                   and it.data(ios_sections.GROUP_ROLE) == group and not it.isHidden())

    def click(self, pos: QPoint) -> None:
        QTest.mouseClick(self.list.viewport(), Qt.MouseButton.LeftButton, pos=pos)

    def click_head(self, group: str, x: int = 200) -> None:
        self.click(QPoint(x, self.list.visualItemRect(self.heads()[group]).center().y()))

    def test_head_shows_count_and_whole_row_toggles(self) -> None:
        item = self.heads()["지난 7일"]
        self.assertEqual(self.list.itemWidget(item).count.text(), "30")
        for x in (20, 300, self.list.viewport().width() - 15):                     # 글자, 빈 곳, 화살표 어디를 눌러도
            self.click_head("지난 7일", x)
            self.assertEqual(self.shown("지난 7일"), 0)
            self.assertIn("접힘", item.data(Qt.ItemDataRole.AccessibleTextRole))
            self.click_head("지난 7일", x)
            self.assertEqual(self.shown("지난 7일"), 30)
        self.assertEqual(self.shown("지난 30일"), 20)

    def test_folds_are_remembered_for_each_folder(self) -> None:
        self.click_head("지난 7일")
        self.ex.select_folder("업무")
        self.assertEqual(self.shown("지난 7일"), 15)                                # 다른 폴더는 펼친 채
        self.click_head("지난 7일")
        self.click_head("지난 30일")
        saved = json.loads((self.home / ".memoit_custom" / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["ios_list_folded"], {"all": ["지난 7일"], "folder:업무": ["지난 30일", "지난 7일"]})
        self.ex.close()
        self.ui.explorer_window = None
        self.ex = self.explorer()                                                   # 다시 열어도 그대로
        self.list = self.ex.ios_view.list
        self.ex.select_folder("업무")
        self.assertEqual((self.shown("지난 7일"), self.shown("지난 30일")), (0, 0))
        self.ex.select_folder("개인")
        self.assertEqual(self.shown("지난 7일"), 15)

    def test_search_shows_folded_memos_without_forgetting(self) -> None:
        self.click_head("지난 7일")
        self.view.search.setText("w1")
        self.ex.on_search()
        self.assertGreater(self.shown("지난 7일"), 0)
        self.click_head("지난 7일")                                                  # 찾는 동안에는 접히지 않음
        self.assertGreater(self.shown("지난 7일"), 0)
        self.view.search.clear()
        self.ex.on_search()
        self.assertEqual(self.shown("지난 7일"), 0)

    def test_current_head_sticks_and_next_head_pushes_it(self) -> None:
        bar, stuck = self.list.verticalScrollBar(), self.list.stuck
        bar.setValue(0)
        self.assertFalse(stuck.isVisible())
        top = self.list.visualItemRect(self.heads()["지난 7일"]).top()
        bar.setValue(top + 200)
        self.assertTrue(stuck.isVisible())
        self.assertEqual((stuck.group, stuck.y()), ("지난 7일", 0))
        following = bar.value() + self.list.visualItemRect(self.heads()["지난 30일"]).top()
        bar.setValue(following - 20)
        self.assertEqual((stuck.group, stuck.y()), ("지난 7일", 20 - ios_sections.HEAD_H))
        bar.setValue(top + 400)
        self.click(QPoint(100, 20))                                                 # 붙은 제목을 눌러 접기
        self.assertEqual(self.shown("지난 7일"), 0)
        self.assertGreaterEqual(self.list.visualItemRect(self.heads()["지난 7일"]).top(), 0)

    def test_arrow_keys_fold_and_skip_hidden_memos(self) -> None:
        first = next(self.list.item(i) for i in range(self.list.count())
                     if self.list.item(i).data(ios_sections.GROUP_ROLE) == "지난 7일"
                     and self.list.item(i).data(ios_sections.KIND_ROLE) != HEAD)
        self.list.setCurrentItem(first)
        QTest.keyClick(self.list, Qt.Key.Key_Left)
        self.assertEqual(self.shown("지난 7일"), 0)
        QTest.keyClick(self.list, Qt.Key.Key_Right)
        self.assertEqual(self.shown("지난 7일"), 30)
        QTest.keyClick(self.list, Qt.Key.Key_Left)
        QTest.keyClick(self.list, Qt.Key.Key_Down)
        self.assertEqual(self.list.currentItem().data(ios_sections.GROUP_ROLE), "지난 30일")
        self.assertFalse(self.list.currentItem().isHidden())

    def test_animation_ends_in_the_folded_state(self) -> None:
        with mock.patch.object(ios_sections, "motion_allowed", lambda: True), \
                mock.patch.object(ios_sections, "FOLD_MS", 30):
            self.click_head("지난 7일")
            self.assertIsNotNone(self.list._movie)
            self.click_head("지난 7일")                                              # 움직이는 중에 다시 눌러도 됨
            self.click_head("지난 7일")
            end = time.monotonic() + 3
            while self.list._movie is not None and time.monotonic() < end:
                QTest.qWait(5)
            self.assertIsNone(self.list._movie)
        self.assertEqual(self.shown("지난 7일"), 0)

    def test_other_sorts_have_no_heads(self) -> None:
        self.click_head("지난 7일")
        self.view._set_sort("title")
        self.assertEqual(self.list._heads, [])
        self.assertFalse(self.list.stuck.isVisible())
        self.assertFalse(any(self.list.item(i).isHidden() for i in range(self.list.count())))


if __name__ == "__main__":
    unittest.main()
