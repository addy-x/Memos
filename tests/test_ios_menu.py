"""iOS 디자인 메뉴의 아이콘 입히기(ui/ios_menu.py)와 새 선 아이콘."""
import unittest

from support import UiTestCase
from unittest import mock

from PyQt6.QtCore import QPoint
from PyQt6.QtWidgets import QMenu, QWidgetAction

from ui import ios_icons, ios_menu

IOS = {"ui_style": "ios_mono"}


class IosMenuTest(unittest.TestCase):
    def test_every_rule_points_to_a_drawn_icon(self) -> None:
        for word, name in ios_menu.RULES:
            self.assertIn(name, ios_icons.PATHS, word)

    def test_every_icon_draws_something(self) -> None:
        for name in ios_icons.PATHS:
            image = ios_icons.pixmap(name, "#000000", 16).toImage()
            drawn = any(image.pixelColor(x, y).alpha() > 60 for x in range(image.width()) for y in range(image.height()))
            self.assertTrue(drawn, name)

    def test_dress_strips_emoji_and_adds_icons_including_submenus(self) -> None:
        menu = QMenu()
        lock = menu.addAction("🔒 이 메모에 암호 걸기")
        sub = menu.addMenu("창 투명도 조절")
        folder = sub.addAction("✓ 업무")
        ios_menu.dress(menu, IOS)
        self.assertEqual(lock.text(), "이 메모에 암호 걸기")
        self.assertEqual(folder.text(), "업무")
        for act in (lock, folder, sub.menuAction()):
            self.assertFalse(act.icon().isNull(), act.text())

    def test_other_designs_are_left_alone(self) -> None:
        menu = QMenu()
        act = menu.addAction("🔒 이 메모에 암호 걸기")
        ios_menu.dress(menu, {"ui_style": "neo"})
        self.assertEqual(act.text(), "🔒 이 메모에 암호 걸기")
        self.assertTrue(act.icon().isNull())

    def test_plain_keeps_checklist_marks(self) -> None:
        self.assertEqual(ios_menu.plain("⚠️ 저장 실패"), "저장 실패")
        self.assertEqual(ios_menu.plain("☐ 할 일"), "☐ 할 일")

    def test_folder_names_keep_their_indent_and_do_not_pick_icons(self) -> None:
        menu = QMenu()
        act = menu.addAction("\u3000\u3000암호 모음")      # ✓ 자리 한 칸 + 하위 폴더 들여쓰기 한 칸
        act.setData("icon:folder")
        ios_menu.dress(menu, IOS)
        self.assertEqual(act.text(), "\u3000암호 모음")
        self.assertFalse(act.icon().isNull())


class IosMenusInTheAppTest(UiTestCase):
    """실제 메뉴를 모두 열어, 아이콘이 빠졌거나 이모지가 남은 항목이 없는지 봅니다."""

    def check(self, menu: QMenu) -> int:
        seen = 0
        for act in menu.actions():
            if act.isSeparator() or isinstance(act, QWidgetAction):
                continue
            seen += 1
            self.assertEqual(act.text(), ios_menu.plain(act.text()))
            if "%" not in act.text():                        # 투명도 100%·80%… 는 글자만
                self.assertFalse(act.icon().isNull(), act.text())
            if act.menu() is not None:
                seen += self.check(act.menu())
        return seen

    def opened(self, open_menu) -> list:
        shown = []
        with mock.patch.object(QMenu, "exec", lambda menu, *a: shown.append(self.check(menu))):
            open_menu()
        return shown

    def test_every_menu_is_dressed(self) -> None:
        self.sm.settings["ui_style"] = "ios_mono"
        self.sm.save_settings({"folders": ["업무", "업무/암호"]})
        w = self.open_window("memo-0000")
        w.apply_look()
        for state in ({}, {"is_locked": True}, {"is_locked": True, "_locked": True}, {"is_code_memo": True}):
            with mock.patch.dict(w.memo_data, state):
                with mock.patch.object(w, "sender", lambda: w.text_edit):
                    self.assertGreater(self.opened(lambda: w.show_menu(QPoint(5, 5)))[0], 20)
                self.assertTrue(self.opened(w.show_lock_menu))
        self.assertTrue(self.opened(w.show_bg_color_menu))
        ex = self.explorer()
        ex.apply_theme_style()
        memo = next(m for m in self.sm.load_local_memos() if m["id"] == "memo-0000")
        self.assertGreater(self.check(ex.ios_view._memo_menu(memo)), 15)
        self.assertTrue(self.opened(ex.ios_view._gear_menu))
        self.assertTrue(self.opened(lambda: ex._show_folder_menu("업무", QPoint(5, 5))))
        self.ui.update_tray_menu()
        self.assertGreater(self.check(self.ui._tray_menu), 8)
        self.ui.toggle_all()
        self.check(self.ui._tray_menu)


if __name__ == "__main__":
    unittest.main()
