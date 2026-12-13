"""iOS 디자인의 글자·아이콘 대비와 다크 모드 메모 바탕 (애플 지침 검토에서 고친 값)."""
import unittest

from PyQt6.QtGui import QColor

import support  # noqa: F401  (offscreen 설정과 프로젝트 경로)
from ui import modern_style
from ui.themes import app_palette


def _lum(color: QColor) -> float:
    def ch(x: float) -> float:
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(color.redF()) + 0.7152 * ch(color.greenF()) + 0.0722 * ch(color.blueF())


def _over(fg: str, bg: str) -> QColor:
    """rgba(...) 또는 #색을 바탕 위에 섞은 실제 색."""
    if fg.startswith("rgba("):
        r, g, b, a = [float(v) for v in fg[5:-1].split(",")]
    else:
        c = QColor(fg)
        r, g, b, a = c.red(), c.green(), c.blue(), 1.0
    base = QColor(bg)
    return QColor(round(r * a + base.red() * (1 - a)), round(g * a + base.green() * (1 - a)), round(b * a + base.blue() * (1 - a)))


def _ratio(a: QColor, b: QColor) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class IosContrastTest(unittest.TestCase):
    def test_muted_text_meets_4_5_in_light_and_dark(self) -> None:
        for text, card, dark in (("#1C1C1E", "#FFFFFF", False), ("#F2F2F7", "#141416", True)):
            for faint in (False, True):
                color = _over(modern_style.ios_muted(text, dark, faint), card)
                self.assertGreaterEqual(_ratio(color, QColor(card)), 4.5, (text, faint))

    def test_white_on_selected_row(self) -> None:
        self.assertGreaterEqual(_ratio(QColor("#FFFFFF"), QColor(app_palette({"ui_style": "ios"})[0]["select"])), 4.5)

    def test_yellow_icon_meets_3_to_1(self) -> None:
        for bg in ("#FFFFFF", "#F2F2F7"):
            self.assertGreaterEqual(_ratio(QColor(app_palette({"ui_style": "ios", "light_theme_mode": "yellow"})[0]["accent_icon"]), QColor(bg)), 3.0, bg)

    def test_dark_memo_tone_keeps_hue_and_is_dark(self) -> None:
        dark = QColor(modern_style.ios_dark_memo_color("#FEF9C3"))
        self.assertLess(dark.lightnessF(), 0.2)
        self.assertAlmostEqual(dark.hslHueF(), QColor("#FEF9C3").hslHueF(), delta=0.03)
        self.assertEqual(modern_style.ios_dark_memo_color("#2E3440"), "#2E3440")   # 원래 어두운 색은 그대로


if __name__ == "__main__":
    unittest.main()
