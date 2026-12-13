"""iOS 디자인: 둥근 모서리, 회색 원 버튼, 캡슐 모양 서식 바, 둥근 체크 상자.

디자인 스타일이 "ios"(색 테마의 강조색) 또는 "ios_mono"(흑백: 강조는 검정, 다크에서는 흰색)일 때
ui/modern_style.py 의 apply_* 함수가 같은 이름의 이 파일 함수로 넘어옵니다.
여기에 없는 함수는 modern_style 의 것을 그대로 쓰되, 모서리 둥글기(modern_style.r)와 강조색만 iOS 값으로 바뀝니다.
흑백은 색 테마 팔레트의 강조색을 글자색으로 바꿔서 만듭니다. (ui/themes.py 의 app_palette / memo_palette)
"""
from typing import Any

from ui import modern_style
from ui.modern_style import memo_colors, rgba


# ═══ 메모 창 ═════════════════════════════════════════════════════════════════
def _circle_button(ink: str, fill: str) -> str:
    """제목 줄의 회색 원 버튼."""
    return (f"QPushButton {{ background: {fill}; border: none; border-radius: 13px; color: {ink}; "
            f"font-size: 13pt; font-weight: 700; padding: 0; }} "
            f"QPushButton:hover {{ background: {rgba(ink, 0.18)}; }}")


def bar_buttons(w: Any, rolled: bool) -> None:
    """접기/펼치기와 닫기 버튼. 접은 메모의 낮은 막대에서는 원 바탕 없이 ⌄ 와 ✕ 만 둡니다."""
    ink = memo_colors(w)["ink"]
    for btn in (w.btn_min, w.btn_close):
        btn.setStyleSheet(_circle_button(ink, "transparent" if rolled else rgba(ink, 0.08)))


def apply_memo(w: Any) -> None:
    """Modern 의 메모 창을 바탕으로: 회색 원 버튼, 캡슐 서식 줄."""
    modern_style.apply_memo.__wrapped__(w)            # 바탕·고르기 칸·검색 줄은 Modern 그대로 (둥글기만 iOS)
    c = memo_colors(w)
    ink = c["ink"]
    gray = rgba(ink, 0.08)
    for btn in (w.btn_min, w.btn_more, w.btn_max, w.btn_close):
        btn.setStyleSheet(_circle_button(ink, gray))
    pinned = w.memo_data.get('is_pinned', False)
    # 고정된 메모는 원을 강조색으로 옅게 칠합니다. (흑백은 글자색)
    w.btn_pin.setStyleSheet(_circle_button(ink, rgba(c["strong"], 0.30) if pinned else gray))
    _glass_capsule(w, ink, c["dark"])
    # 서식 버튼(apply_memo_toolbar)은 위의 Modern 함수가 불러 이 파일의 것으로 그려집니다.


def _glass_capsule(w: Any, ink: str, dark: bool) -> None:
    """서식 캡슐: 뒤로 지나가는 글이 옅게 비치는 유리 알약 (버튼이 글과 섞이지 않을 만큼만) + 밝은 테두리 + 그림자(그림자는 memo_apply)."""
    from ui import glass as glass_fx
    if glass_fx.transparency_enabled():
        glass = "rgba(44, 44, 46, 0.92)" if dark else "rgba(255, 255, 255, 0.90)"
    else:                                   # Windows '투명 효과' 끔 → 불투명 (애플 지침: 투명도 줄이기에는 불투명 대체)
        glass = "#2C2C2E" if dark else "#F7F7F7"
    edge = "rgba(255, 255, 255, 0.10)" if dark else "rgba(255, 255, 255, 0.85)"
    w.fmt_widget.setStyleSheet(
        f"QFrame#FormatBar {{ background: {glass}; border: 1px solid {edge}; border-radius: 22px; }} "
        f"QFrame#FormatSep {{ background: {rgba(ink, 0.16)}; border: none; }}")
    round_btn = (f"QPushButton {{ border: none; color: {ink}; background: transparent; border-radius: 17px; "
                 f"font-size: 11pt; font-weight: 700; font-family: {modern_style.UI_FONT}; padding: 0; }} "
                 f"QPushButton:hover {{ background: {rgba(ink, 0.10)}; }} "
                 f"QPushButton:pressed {{ background: {rgba(ink, 0.18)}; }}")
    for btn in (w.btn_bullet, w.btn_indent, w.btn_toggle_sub_fmt, w.btn_fmt_bell, w.btn_fmt_lock, w.btn_fmt_more):
        btn.setStyleSheet(round_btn)
    # 커서가 체크리스트 줄에 있으면 체크 버튼을 옅게 칠해 '지금 켜져 있음'을 보여 줌 (컬러는 강조색, 흑백은 회색)
    from ui import checklist
    on = checklist.box_index(w.text_edit.textCursor().block().text()) >= 0
    tint = rgba(ink, 0.14) if modern_style.is_ink(w.memo_window_get_settings()) else rgba(modern_style.memo_colors(w)["accent"], 0.40)
    w.btn_check.setStyleSheet(round_btn.replace("background: transparent;", f"background: {tint};", 1) if on else round_btn)


def apply_memo_toolbar(w: Any) -> None:
    """서식 버튼: 동그란 버튼. 켜진 굵게·기울임 등은 강조색(흑백은 글자색)으로 채운 원."""
    modern_style.apply_memo_toolbar.__wrapped__(w)
    c = memo_colors(w)
    ink = c["ink"]
    _glass_capsule(w, ink, c["dark"])
    w.btn_reminder.setStyleSheet(
        f"QPushButton {{ border: none; border-radius: 12px; background: {rgba(ink, 0.08)}; color: {ink}; "
        f"font-size: 8.5pt; font-weight: 600; padding: 0 8px; font-family: {modern_style.UI_FONT}; }} "
        f"QPushButton:hover {{ background: {rgba(ink, 0.16)}; }}")


# ═══ 메모 탐색기 ═════════════════════════════════════════════════════════════
def apply_explorer_filters(ex: Any) -> None:
    """전체/일반/코드: Modern 처럼 고른 것만 채우고, 채운 버튼의 아이콘은 그 위에서 보이는 색으로. (흑백에서 검정 위 검정이 되지 않게)"""
    modern_style.apply_explorer_filters.__wrapped__(ex)
    settings = ex.ui_manager.sync_manager.settings
    if not hasattr(ex.ui_manager, 'get_theme_icon'):
        return
    c = modern_style.app_colors(settings)
    for btn, mode, icon in ((ex.btn_filter_all, "ALL", "total.svg"), (ex.btn_filter_gen, "GENERAL", "memo.svg"),
                            (ex.btn_filter_code, "CODE", "codememo.svg")):
        color = c["on_strong"] if ex.filter_mode == mode else c["ink"]
        btn.setIcon(ex.ui_manager.get_theme_icon(icon, c["dark"], override_color=color))


# ═══ 닫기 버튼 ═══════════════════════════════════════════════════════════════
def round_close(btn: Any, ink: str) -> None:
    """패널·대화상자·환경설정의 닫기: 회색 원 안의 가는 ✕."""
    from PyQt6.QtCore import QSize
    from ui import ios_icons
    btn.setText("")
    btn.setIcon(ios_icons.icon("close", ink, 14))
    btn.setIconSize(QSize(14, 14))
    btn.setFixedSize(26, 26)
    btn.setStyleSheet(_circle_button(ink, rgba(ink, 0.08)))


# ═══ 환경설정 ════════════════════════════════════════════════════════════════
SETTINGS_TABS = ("gear", "cloud", "palette", "keyboard")


def apply_settings(win: Any) -> None:
    """iPhone 설정처럼: 옅은 회색 바탕에 테두리 없는 흰 카드, 제목 줄의 작은 '저장' 과 회색 닫기."""
    from PyQt6.QtGui import QIcon
    from ui import ios_icons
    settings = win.sm.settings
    modern_style.apply_settings.__wrapped__(win)
    pal, dark = modern_style.app_palette(settings)
    c = modern_style.app_colors(settings)
    ink, muted = c["ink"], modern_style.ios_muted(c["ink"], dark)
    ground = pal['bg']
    if c["neo"] and not dark:
        ground = "#F2F2F2"
    line = rgba(ink, 0.10)
    win.setStyleSheet(win.styleSheet() + f"""
        QWidget {{ background-color: transparent; }}
        QWidget#SettingsWindow {{ background-color: {ground}; border-radius: 14px; }}
        QToolTip, QComboBoxPrivateContainer, QMenu {{ background-color: {pal['card']}; color: {ink}; }}
        QTabWidget::pane, QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
        QTabBar::tab {{ background: transparent; color: {muted}; padding: 7px 12px; margin-right: 2px; }}
        QTabBar::tab:hover {{ background: {rgba(ink, 0.05)}; color: {ink}; }}
        QTabBar::tab:selected {{ background: {pal['card'] if not dark else rgba(ink, 0.14)}; color: {ink}; }}
        QGroupBox {{ border: none; border-radius: 12px; margin-top: 26px; padding-top: 0; background: {pal['card']}; }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 10px; top: 4px; padding: 0 4px; color: {muted}; }}
        QGroupBox QLineEdit, QGroupBox QComboBox, QGroupBox QSpinBox {{ border: 1px solid transparent; background-color: {rgba(ink, 0.06)}; }}
        QGroupBox QLineEdit:focus, QGroupBox QComboBox:focus, QGroupBox QSpinBox:focus {{ border-color: {c['strong']}; }}
        QGroupBox QSpinBox QLineEdit, QGroupBox QComboBox QLineEdit {{ background: transparent; border: none; }}
        QGroupBox QComboBox QAbstractItemView {{ background-color: {pal['card']}; }}
        QGroupBox QPushButton {{ background-color: {rgba(ink, 0.07)}; }}
        QGroupBox QPushButton:hover {{ background-color: {rgba(ink, 0.13)}; }}
        QKeySequenceEdit QLineEdit {{ background-color: {rgba(ink, 0.06)}; }}
        QComboBox QAbstractItemView {{ background-color: {pal['card']}; }}
        QTableWidget {{ border: none; border-radius: 12px; background: {pal['card']}; }}
        QHeaderView::section {{ border-bottom: 1px solid {line}; }}
    """)
    for i, name in enumerate(SETTINGS_TABS):
        win.tabs.setTabIcon(i, ios_icons.icon(name, ink, 16))
    win.btn_test_url.setIcon(ios_icons.icon("search", ink, 16))
    win.btn_change_path.setIcon(ios_icons.icon("folder", ink, 16))
    round_close(win.btn_win_close, ink)
    win.place_save_button(True)
    win.sb.setIcon(QIcon())
    win.sb.setStyleSheet(
        f"QPushButton {{ background: {rgba(ink, 0.08)}; color: {muted}; border: none; border-radius: 14px; padding: 0 14px; "
        f"font-weight: 700; font-size: 9.5pt; font-family: {modern_style.UI_FONT}; }} "
        f"QPushButton[dirty=\"true\"] {{ background: {c['strong']}; color: {c['on_strong']}; }}")
