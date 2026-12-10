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
            f"font-size: 13pt; font-weight: 700; padding: 0 0 3px 0; }} "
            f"QPushButton:hover {{ background: {rgba(ink, 0.18)}; }}")


def apply_memo(w: Any) -> None:
    """Modern 의 메모 창을 바탕으로: 회색 원 버튼, 캡슐 서식 줄."""
    modern_style.apply_memo.__wrapped__(w)            # 바탕·고르기 칸·검색 줄은 Modern 그대로 (둥글기만 iOS)
    c = memo_colors(w)
    ink = c["ink"]
    gray = rgba(ink, 0.08)
    for btn in (w.btn_min, w.btn_more, w.btn_max):
        btn.setStyleSheet(_circle_button(ink, gray))
    pinned = w.memo_data.get('is_pinned', False)
    # 고정된 메모는 원을 강조색으로 옅게 칠합니다. (흑백은 글자색)
    w.btn_pin.setStyleSheet(_circle_button(ink, rgba(c["strong"], 0.30) if pinned else gray))
    # 서식 캡슐: 본문 위에 떠 있는 밝은(다크는 어두운) 알약
    pill = "rgba(44, 44, 46, 0.95)" if c["dark"] else "rgba(255, 255, 255, 0.92)"
    w.fmt_widget.setStyleSheet(
        f"QFrame#FormatBar {{ background: {pill}; border: 1px solid {rgba(ink, 0.08)}; border-radius: 18px; }}")
    plain = (f"QPushButton {{ border: none; color: {ink}; background: transparent; border-radius: 14px; font-size: 11pt; }} "
             f"QPushButton:hover {{ background: {rgba(ink, 0.10)}; }}")
    for btn in (w.btn_fmt_bell, w.btn_fmt_lock, w.btn_fmt_more):
        btn.setStyleSheet(plain)
    # 서식 버튼(apply_memo_toolbar)은 위의 Modern 함수가 불러 이 파일의 것으로 그려집니다.


def apply_memo_toolbar(w: Any) -> None:
    """서식 버튼: 동그란 버튼. 켜진 굵게·기울임 등은 강조색(흑백은 글자색)으로 채운 원."""
    modern_style.apply_memo_toolbar.__wrapped__(w)
    ink = memo_colors(w)["ink"]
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
