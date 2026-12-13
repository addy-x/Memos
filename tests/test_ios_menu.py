"""iOS 디자인 메뉴의 아이콘 입히기(ui/ios_menu.py)와 새 선 아이콘."""
import unittest

import support  # noqa: F401  (offscreen 설정과 프로젝트 경로)
from PyQt6.QtWidgets import QMenu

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


if __name__ == "__main__":
    unittest.main()
