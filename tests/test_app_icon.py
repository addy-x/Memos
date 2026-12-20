"""작업표시줄 아이콘이 색 테마를 따라가는지, 트레이 아이콘은 그대로인지."""
import unittest

import support

from ui import app_icon
from ui.themes import DARK_THEMES, LIGHT_THEMES, app_palette, contrast


def settings(style: str, theme: str, mode: str) -> dict:
    return {"ui_style": style, "app_theme": theme, "light_theme_mode": mode, "dark_theme_mode": mode}


class AppIconTest(support.UiTestCase):
    def test_tile_and_mark_follow_theme(self) -> None:
        for style in ("neo", "modern", "ios", "ios_mono"):
            for theme, modes in (("white", LIGHT_THEMES), ("dark", DARK_THEMES)):
                for mode in modes:
                    with self.subTest(style=style, theme=theme, mode=mode):
                        chosen = settings(style, theme, mode)
                        image = app_icon.for_settings(chosen).pixmap(32, 32).toImage()
                        size = image.width()
                        tile = image.pixelColor(size * 3 // 32, size // 2).name()
                        mark = image.pixelColor(size * 9 // 32, size * 18 // 32).name()
                        self.assertEqual(tile.upper(), app_palette(chosen)[0]["card"].upper())
                        self.assertGreaterEqual(contrast(tile, mark), 3)      # 그림이 바탕에서 구별되는 최소 대비

    def test_tray_icon_follows_theme_only_when_chosen(self) -> None:
        def tray():
            return self.ui.tray_icon.icon().pixmap(32, 32).toImage()

        def window():
            return support.app.windowIcon().pixmap(32, 32).toImage()

        plain = self.ui.plain_icon.pixmap(32, 32).toImage()
        self.ui.apply_settings_to_windows()
        self.assertEqual(tray(), plain)                              # 고르지 않았으면 원래 그림
        before = window()
        self.sm.settings["tray_icon_style"] = "theme"
        self.ui.apply_settings_to_windows()
        self.assertEqual(tray(), window())
        self.ui.open_memo_explorer()
        self.ui.explorer_window.toggle_app_theme()                   # 라이트 ↔ 다크
        self.assertNotEqual(window(), before)
        self.assertEqual(tray(), window())
        self.sm.settings["tray_icon_style"] = "default"
        self.ui.apply_settings_to_windows()
        self.assertEqual(tray(), plain)


if __name__ == "__main__":
    unittest.main()
