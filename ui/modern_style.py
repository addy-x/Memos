"""화면 디자인 스타일.

디자인은 네 가지입니다. (settings 의 "ui_style")
- "modern"  : 이 파일. 면을 옅게 칠한 버튼과 카드 위주의 기본 디자인.
- "neo"     : ui/neo_style.py. 선과 여백 위주의 미니멀 디자인.
- "ios"     : ui/ios_style.py. 둥근 모서리·회색 원 버튼·캡슐 서식 바의 iOS 풍 디자인. 강조색은 색 테마를 따름.
- "ios_mono": iOS 디자인의 흑백판. 강조색 대신 글자색(검정/흰색) 한 가지로 강조합니다.

각 창은 모양을 직접 정하지 않고 여기의 apply_* 함수만 부릅니다. 디자인 스타일이 "neo"이면
같은 이름의 neo_style 함수로, iOS 디자인이면 ios_style 함수로 넘어갑니다. (ios_style 에 없는 함수는 이 파일의 것을
그대로 쓰며, 모서리 둥글기와 강조색만 iOS 값으로 바뀝니다) 여러 디자인이 함께 쓰는 도우미도 이 파일에 있습니다.
Modern·Neo 의 모서리는 모두 각지게(border-radius 0) 유지하고, iOS 디자인에서만 r() 의 값만큼 둥글립니다.
"""
import functools
import tempfile
from pathlib import Path
from datetime import datetime
from typing import Any, Callable, Dict, Iterator

from PyQt6.QtCore import QRectF, QPointF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PyQt6.QtWidgets import QPushButton, QStyle, QStyleOption

from ui.themes import app_palette

# ── 앱 글꼴 ─────────────────────────────────────────────────────────────────────
# 앱의 모든 화면이 쓰는 글꼴입니다. 환경설정(테마 탭)의 '앱 글꼴'로 바꾸며, 이 PC에만 둡니다. (PC마다 설치된 글꼴이 다름)
# 그 글꼴이 없거나 한글이 없으면 맑은 고딕으로 그립니다. 한글이 없는 글꼴(Segoe UI 등)을 맑은 고딕보다 앞에 두면,
# Qt 가 글자 칸의 높이를 그 글꼴로 정한 채 한글만 맑은 고딕으로 빌려 그려서 '트'의 'ㅡ'처럼 아래쪽이 잘립니다.
DEFAULT_APP_FONT = "D2Coding"
HANGUL_FALLBACK = "Malgun Gothic"


def font_stack(family: str) -> str:
    """스타일시트의 font-family 값. 고른 글꼴 다음에 한글이 있는 글꼴을 둡니다."""
    family = str(family or DEFAULT_APP_FONT).replace("'", "")
    return f"'{family}', '{HANGUL_FALLBACK}', sans-serif"


_app_font = DEFAULT_APP_FONT
UI_FONT = MONO_FONT = font_stack(DEFAULT_APP_FONT)     # 스타일시트를 만들 때마다 읽으므로, 바꾸면 다음에 그릴 때부터 적용


def set_app_font(family: str) -> None:
    """앱 글꼴을 바꿉니다. 이미 그려진 창은 모양(스타일)을 다시 입힐 때 바뀝니다."""
    global _app_font, UI_FONT, MONO_FONT
    _app_font = str(family or DEFAULT_APP_FONT)
    UI_FONT = MONO_FONT = font_stack(_app_font)


def app_font() -> str:
    return _app_font


def app_qfont(point_size: float, bold: bool = False) -> QFont:
    """앱 글꼴로 된 QFont. 그 글꼴이 없거나 한글이 없으면 맑은 고딕으로 그립니다."""
    font = QFont()
    font.setFamilies([_app_font, HANGUL_FALLBACK])
    font.setPointSizeF(float(point_size))
    font.setBold(bold)
    return font


def font_installed(family: str) -> bool:
    from PyQt6.QtGui import QFontDatabase
    return str(family) in QFontDatabase.families()


DANGER = "#FF453A"
DEFAULT_STYLE = "modern"         # 값이 없거나 모르는 값일 때의 모양. (처음 켤 때의 기본은 설정 기본값의 "neo")

# 메모 창에서 테두리 상자 모양으로 그리는 컨트롤
MEMO_BOX_CONTROLS = ("btn_code_theme", "code_lang_box", "btn_format_code", "font_box", "size_box", "btn_toggle_sub_fmt",
                     "btn_font_drop", "btn_size_drop")
# 적는 칸과 목록 여는 버튼을 따로 두는 상자 (칸 안의 기본 화살표는 숨기고, 옆의 ▾ 버튼으로 목록을 엽니다)
MEMO_EDIT_BOXES = ("font_box", "size_box")
NO_BOX_ARROW = " QComboBox::drop-down { width: 0px; border: none; } QComboBox::down-arrow { image: none; width: 0px; height: 0px; }"
# 켜짐/꺼짐이 표시되는 서식 버튼과, 표시 없이 동작만 하는 버튼(목록·들여쓰기)
MEMO_TOGGLE_BUTTONS = ("btn_bold", "btn_italic", "btn_underline", "btn_strike")
MEMO_ACTION_BUTTONS = ("btn_bullet", "btn_num", "btn_check", "btn_indent", "btn_outdent")


STYLES = ("modern", "neo", "ios", "ios_mono")
IOS_STYLES = ("ios", "ios_mono")


def style_of(settings: Dict[str, Any]) -> str:
    """설정의 디자인 스타일. 모르는 값은 Modern 입니다. (예전 설정의 "classic" 값도 Modern 으로 취급)"""
    style = settings.get("ui_style", DEFAULT_STYLE)
    return style if style in STYLES else DEFAULT_STYLE


def is_neo(settings: Dict[str, Any]) -> bool:
    return style_of(settings) == "neo"


def is_ios(settings: Dict[str, Any]) -> bool:
    return style_of(settings) in IOS_STYLES


def is_ink(settings: Dict[str, Any]) -> bool:
    """강조색 대신 글자색으로 강조하는 디자인인지. (Neo, iOS 흑백)"""
    return style_of(settings) in ("neo", "ios_mono")


# 지금 그리는 디자인. 모서리 둥글기(r)처럼 설정을 받지 않는 도우미가 읽습니다.
# apply_* 함수가 불릴 때마다(_styled), 그리고 앱이 설정을 적용할 때(UIManager.apply_app_font) 맞춥니다.
_current_style = DEFAULT_STYLE


def set_ui_style(style: str) -> None:
    global _current_style
    _current_style = style if style in STYLES else DEFAULT_STYLE


def current_style() -> str:
    return _current_style


def r(px: int) -> str:
    """모서리 둥글기. iOS 디자인에서만 px 만큼 둥글리고, Modern·Neo 는 각진 모서리(0)입니다."""
    return f"{px}px" if _current_style in IOS_STYLES else "0px"


def _settings_of(target: Any) -> Dict[str, Any]:
    """메모 창 / 환경설정 창 / 탐색기 어느 것이든 그 창이 쓰는 설정을 돌려줍니다."""
    if hasattr(target, "memo_window_get_settings"):
        return target.memo_window_get_settings()
    if hasattr(target, "sm"):
        return target.sm.settings
    return target.ui_manager.sync_manager.settings


def _styled(func: Callable[[Any], None]) -> Callable[[Any], None]:
    """디자인 스타일이 "neo"이면 neo_style, iOS 디자인이면 ios_style 의 같은 이름 함수로 넘깁니다.
    (ios_style 에 그 함수가 없으면 이 파일의 것을 iOS 의 둥글기·강조색으로 그립니다)"""
    @functools.wraps(func)
    def wrapper(target: Any) -> None:
        style = style_of(_settings_of(target))
        set_ui_style(style)
        if style == "neo":
            from ui import neo_style
            getattr(neo_style, func.__name__)(target)
        elif style in IOS_STYLES:
            from ui import ios_style
            getattr(ios_style, func.__name__, func)(target)
        else:
            func(target)
    return wrapper


# ═══ 공용 도우미 ═════════════════════════════════════════════════════════════
def rgba(color: str, alpha: float) -> str:
    """color 를 alpha 만큼 비치게 한 색. (스타일시트용 글자)"""
    c = QColor(color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha})"


def tint(is_dark: bool, alpha: float) -> str:
    """배경 위에 얹는 옅은 음영 (다크에서는 밝게, 라이트에서는 어둡게)."""
    return f"rgba(255, 255, 255, {alpha})" if is_dark else f"rgba(0, 0, 0, {alpha})"


# 이 파일과 neo_style 안에서 쓰는 예전 이름
_rgba, _tint = rgba, tint


# iOS 디자인의 보조 글자색. (포인트 색은 ui/themes.py) 대비는 실제 색으로 계산한 값입니다 (WCAG AA: 작은 글자 4.5:1, 아이콘 3:1).


def ios_muted(text: str, dark: bool, faint: bool = False) -> str:
    """iOS 보조 글자색. 라이트 0.66(흰 바탕 5.3:1) / 옅은 0.64(4.9:1), 다크 0.55(5.5:1) / 0.48."""
    if dark:
        return rgba(text, 0.48 if faint else 0.55)
    return rgba(text, 0.64 if faint else 0.66)


def ios_dark_memo_color(color: str) -> str:
    """밝은 메모 바탕색의 다크 모드 톤: 같은 색상(hue)에 채도는 낮추고 밝기 13%. (원래 어두운 색은 그대로)"""
    c = QColor(color)
    if not c.isValid() or c.lightnessF() < 0.5:
        return color
    h, s, _, _ = c.getHslF()
    out = QColor.fromHslF(max(h, 0.0), min(s, 0.38), 0.13)
    return out.name()


def _muted(is_dark: bool) -> str:
    if _current_style in ("ios", "ios_mono") and not is_dark:
        return "rgba(60, 60, 67, 0.78)"                  # 흰 바탕 5.6:1 (기본 0.6 은 3.4:1 로 기준 미달)
    return "rgba(235, 235, 245, 0.55)" if is_dark else "rgba(60, 60, 67, 0.6)"


def _icon_file(name: str, size: int, draw: Callable[[QPainter], None]) -> str:
    """작은 그림을 한 번 그려 임시 폴더에 저장해 두고 그 경로를 돌려줍니다. (스타일시트의 image: url 용)"""
    path = Path(tempfile.gettempdir()) / "memoit_ui" / f"{name}.png"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        pix = QPixmap(size, size)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw(painter)
        painter.end()
        pix.save(str(path))
    return path.as_posix()


def _check_icon(color: str = "#FFFFFF") -> str:
    """체크박스 안에 그릴 체크 표시."""
    def draw(painter: QPainter) -> None:
        pen = QPen(QColor(color))
        pen.setWidthF(4.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPolyline(QPointF(9, 19), QPointF(15.5, 25), QPointF(27, 12))
    return _icon_file(f"check_{QColor(color).name()[1:]}", 36, draw)


def _switch_icon(on: bool, accent: str, is_dark: bool, knob_color: str = "#FFFFFF") -> str:
    """iOS 켜고 끄는 스위치(체크박스 대신). 켜짐: 강조색 바탕에 오른쪽 원 / 꺼짐: 회색 바탕에 왼쪽 흰 원.
    흑백 다크처럼 강조색이 흰색이면 켜진 원은 knob_color(강조색 위 글자색)로 그려 보이게 합니다."""
    w, h = 102, 62                                       # 2배로 그려 51×31 로 보임
    track = QColor(accent) if on else (QColor(120, 120, 128, 92) if is_dark else QColor(120, 120, 128, 40))
    knob_fill = QColor(knob_color) if on else QColor("#FFFFFF")
    path = Path(tempfile.gettempdir()) / "memoit_ui" / f"switch_{int(on)}_{track.name(QColor.NameFormat.HexArgb)[1:]}_{knob_fill.name()[1:]}.png"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        pix = QPixmap(w, h)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track)
        painter.drawRoundedRect(QRectF(0, 0, w, h), h / 2, h / 2)
        painter.setBrush(QColor(0, 0, 0, 40))
        knob = h - 8
        x = w - knob - 4 if on else 4
        painter.drawEllipse(QRectF(x, 5, knob, knob))
        painter.setBrush(knob_fill)
        painter.drawEllipse(QRectF(x, 4, knob, knob))
        painter.end()
        pix.save(str(path))
    return path.as_posix()


def _arrow_icon(direction: str, is_dark: bool) -> str:
    """콤보박스·숫자 입력칸에 쓰는 작은 화살표."""
    def draw(painter: QPainter) -> None:
        pen = QPen(QColor(235, 235, 245, 190) if is_dark else QColor(60, 60, 67, 190))
        pen.setWidthF(2.6)
        pen.setCapStyle(Qt.PenCapStyle.SquareCap)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(pen)
        tip, base = (15, 9) if direction == "down" else (9, 15)
        painter.drawPolyline(QPointF(6, base), QPointF(12, tip), QPointF(18, base))
    return _icon_file(f"arrow_{direction}_{'light' if is_dark else 'dark'}", 24, draw)


def scrollbars(is_dark: bool) -> str:
    handle = _tint(is_dark, 0.22)
    handle_hover = _tint(is_dark, 0.38)
    return f"""
        QScrollBar:vertical {{ width: 10px; background: transparent; margin: 4px 2px 4px 0; }}
        QScrollBar::handle:vertical {{ background: {handle}; border-radius: {r(4)}; min-height: 28px; margin: 0 2px; }}
        QScrollBar::handle:vertical:hover {{ background: {handle_hover}; }}
        QScrollBar:horizontal {{ height: 10px; background: transparent; margin: 0 4px 2px 4px; }}
        QScrollBar::handle:horizontal {{ background: {handle}; border-radius: {r(4)}; min-width: 28px; margin: 2px 0; }}
        QScrollBar::handle:horizontal:hover {{ background: {handle_hover}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    """


def menu_qss(settings: Dict[str, Any]) -> str:
    """우클릭·트레이 메뉴. (앱 색 테마를 따름)"""
    set_ui_style(style_of(settings))                 # 모서리 둥글기(r)가 이 설정의 디자인을 따르게
    pal, is_dark = app_palette(settings)
    on_bg, on_text = (pal['text'], pal['bg']) if is_neo(settings) else (pal['accent'], pal['highlight_text'])
    ios = (f"QMenu::item {{ padding: 6px 22px 6px 10px; border-radius: 6px; }} QMenu::icon {{ padding-left: 8px; }} "
           f"QMenu::item:disabled {{ color: {_muted(is_dark)}; }} "
           f"QMenu::separator {{ height: 1px; background: {pal['border']}; margin: 4px 10px; }} " if is_ios(settings) else "")
    return (f"QMenu {{ background: {pal['card']}; color: {pal['text']}; border: 1px solid {pal['border']}; "
            f"border-radius: {r(10)}; padding: 4px; }} {ios}"
            f"QMenu::item:selected {{ background-color: {on_bg}; color: {on_text}; }}")


def popup_qss(settings: Dict[str, Any]) -> str:
    """빠른 검색 창·알림 팝업처럼 잠깐 떴다 사라지는 작은 창. (앱 색 테마를 따르며, 디자인 스타일에 따라 강조색이 달라짐)"""
    set_ui_style(style_of(settings))                 # 모서리 둥글기(r)가 이 설정의 디자인을 따르게
    pal, is_dark = app_palette(settings)
    neo = is_neo(settings)
    on_bg, on_text = (pal['text'], pal['bg']) if neo else (pal['accent'], pal['highlight_text'])
    soft = _tint(is_dark, 0.08) if neo else _rgba(pal['accent'], 0.16)
    # iOS: 고른 결과는 왼쪽 막대 없이 둥근 바탕으로 (Spotlight 처럼)
    # iOS: 고른 결과는 강조색(흑백은 글자색)을 꽉 채운 둥근 줄, 검색 칸은 테두리 없이 크게 (Spotlight 처럼)
    ios_items = (f"QWidget#ReminderPopup QPushButton {{ border-radius: 12px; padding: 7px 10px; }} "
                 f"QListWidget::item {{ border-left: none; border-radius: 10px; padding: 0; }} "
                 f"QListWidget::item:selected {{ border-left: none; background: {pal.get('select', on_bg)}; }} "
                 f"QWidget#QuickSearch QLineEdit {{ border: none; border-bottom: 1px solid {pal['border']}; border-radius: 0; "
                 f"background: transparent; font-size: 14pt; padding: 8px 4px 12px 4px; }} "
                 f"QWidget#QuickSearch {{ background: transparent; border: none; }}"
                 if is_ios(settings) else "")
    return f"""
        QWidget#QuickSearch, QWidget#ReminderPopup {{ background: {pal['card']}; border: 1px solid {pal['text'] if neo else pal['border']};
            border-radius: {r(16)}; }}
        QLabel {{ color: {pal['text']}; background: transparent; font-family: {UI_FONT}; font-size: 10pt; }}
        QLabel[role="hint"] {{ color: {_muted(is_dark)}; font-size: 9pt; }}
        QLabel[role="title"] {{ font-size: 11.5pt; font-weight: 700; }}
        QLineEdit {{
            padding: 9px 12px; border: 1px solid {pal['border']}; border-radius: {r(10)}; background: {pal['input'] if is_dark else pal['bg']};
            color: {pal['text']}; font-size: 12pt; font-family: {UI_FONT}; selection-background-color: {pal['accent']};
        }}
        QLineEdit:focus {{ border-color: {on_bg}; }}
        QListWidget {{
            background: transparent; border: none; outline: none; color: {pal['text']}; font-size: 10pt; font-family: {UI_FONT};
        }}
        QListWidget::item {{ padding: 6px 10px; border-left: 3px solid transparent; }}
        QListWidget::item:selected {{ background: {soft}; color: {pal['text']}; border-left: 3px solid {on_bg}; }}
        {ios_items}
        QPushButton {{
            padding: 6px 10px; border: 1px solid {pal['border']}; border-radius: {r(8)}; background: transparent;
            color: {pal['text']}; font-size: 9.5pt; font-weight: 600; font-family: {UI_FONT};
        }}
        QPushButton:hover {{ border-color: {on_bg}; }}
        QPushButton[role="primary"] {{ background: {on_bg}; border-color: {on_bg}; color: {on_text}; }}
        {scrollbars(is_dark)}
    """


def round_window(widget: Any, settings: Dict[str, Any], radius: int = 16) -> None:
    """테두리 없는 작은 창(빠른 검색·알림 팝업)의 모서리를 iOS 디자인에서만 둥글게 잘라 냅니다."""
    from PyQt6.QtGui import QPainterPath, QRegion
    if not is_ios(settings):
        widget.clearMask()
        return
    path = QPainterPath()
    path.addRoundedRect(0, 0, widget.width(), widget.height(), radius, radius)
    widget.setMask(QRegion(path.toFillPolygon().toPolygon()))


def checkbox_icon(color: str, size: int = 16) -> QIcon:
    """체크리스트 버튼에 쓰는 아이콘. 본문에 그려지는 체크 상자와 같은 모양(네모 안의 체크)입니다."""
    scale = 3                                            # 크게 그려 두어 배율이 높은 화면에서도 또렷하게
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    side = size * scale
    inset = side * 0.16
    box = side - 2 * inset
    painter.setPen(QPen(QColor(color), side * 0.085, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
    painter.drawRect(int(inset), int(inset), int(box), int(box))
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setPen(QPen(QColor(color), side * 0.10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.SquareCap, Qt.PenJoinStyle.MiterJoin))
    painter.drawPolyline(QPolygonF([QPointF(inset + box * 0.22, inset + box * 0.52), QPointF(inset + box * 0.43, inset + box * 0.73),
                                    QPointF(inset + box * 0.80, inset + box * 0.28)]))
    painter.end()
    return QIcon(pixmap)


def dialog_qss(settings: Dict[str, Any]) -> str:
    """확인·입력처럼 탐색기 위에 뜨는 화면과 대화상자. (앱 색 테마를 따름)"""
    set_ui_style(style_of(settings))                 # 모서리 둥글기(r)가 이 설정의 디자인을 따르게
    pal, is_dark = app_palette(settings)
    return _form_qss(pal, is_dark, is_neo(settings), pal['input'] if is_dark else pal['bg'])


def memo_form_qss(w: Any) -> str:
    """메모 옆에 붙는 패널 안의 입력 화면. 앱 색 테마가 아니라 그 메모의 바탕색과 글자색을 따릅니다."""
    set_ui_style(style_of(w.memo_window_get_settings()))
    colors = memo_colors(w)
    base = w._memo_theme_palette()
    pal = dict(base, card=colors["bg"], bg=colors["bg"], border=rgba(colors["ink"], 0.30))
    return _form_qss(pal, colors["dark"], colors["neo"], colors["field"]) + f"""
        QPushButton#PanelClose {{ border: none; padding: 0; background: transparent; font-size: 10.5pt; font-weight: 500; }}
        QPushButton#PanelClose:hover {{ background: {DANGER}; color: white; }}
    """


def _form_qss(pal: Dict[str, Any], is_dark: bool, neo: bool, field: str) -> str:
    """입력 화면(글자 칸·버튼·고르는 단추·달력 등)의 모양. pal 의 색으로 그립니다."""
    on_bg, on_text = (pal['text'], pal['bg']) if neo else (pal['accent'], pal.get('highlight_text', "white"))
    soft = _tint(is_dark, 0.08) if neo else _rgba(pal['accent'], 0.16)
    return f"""
        QDialog {{ background: {pal['card']}; }}
        QDialog#ThemedDialog {{ border: 1px solid {pal['text'] if neo else pal['border']}; }}
        QWidget#DialogTitleBar {{ background: {pal['bg']}; border-bottom: 1px solid {pal['border']}; }}
        QLabel#DialogTitle {{ font-weight: 700; font-size: 10.5pt; }}
        QPushButton#DialogClose {{ border: none; padding: 0; background: transparent; font-size: 10.5pt; font-weight: 500; }}
        QPushButton#DialogClose:hover {{ background: {DANGER}; color: white; }}
        QLabel[role="title"] {{ font-weight: 700; font-size: 11pt; }}
        QLabel[role="error"] {{ color: {DANGER}; font-weight: 600; }}
        QLabel {{ color: {pal['text']}; background: transparent; font-family: {UI_FONT}; font-size: 10pt; }}
        QLineEdit, QDateTimeEdit, QComboBox, QTextEdit, QListWidget {{
            border: 1px solid {pal['border']}; border-radius: {r(8)}; background: {field}; color: {pal['text']};
            font-family: {UI_FONT}; font-size: 10pt; selection-background-color: {pal['accent']};
        }}
        QLineEdit, QDateTimeEdit, QComboBox {{ padding: 6px 8px; }}
        QLineEdit:focus, QDateTimeEdit:focus, QComboBox:focus {{ border-color: {on_bg}; }}
        QDateTimeEdit:disabled {{ color: {_muted(is_dark)}; }}
        QComboBox QAbstractItemView {{
            background: {pal['card']}; color: {pal['text']}; border: 1px solid {pal['border']};
            selection-background-color: {soft}; selection-color: {pal['text']}; outline: none;
        }}
        QListWidget {{ outline: none; }}
        QListWidget::item {{ padding: 6px 8px; border-left: 3px solid transparent; }}
        QListWidget::item:selected {{ background: {soft}; color: {pal['text']}; border-left: 3px solid {on_bg}; }}
        QListWidget::indicator {{ width: 13px; height: 13px; border: 1px solid {pal['text']}; background: {field}; }}
        QListWidget::indicator:checked {{ background: {on_bg}; border: 1px solid {on_bg}; }}
        QTextEdit {{ padding: 8px; }}
        QPushButton {{
            padding: 6px 12px; border: 1px solid {pal['border']}; border-radius: {r(8)}; background: transparent;
            color: {pal['text']}; font-size: 9.5pt; font-weight: 600; font-family: {UI_FONT};
        }}
        QPushButton:hover {{ border-color: {on_bg}; }}
        QPushButton:default, QPushButton[role="primary"] {{ background: {on_bg}; border-color: {on_bg}; color: {on_text}; }}
        QPushButton[role="danger"] {{ background: {DANGER}; border-color: {DANGER}; color: white; }}
        QPushButton:disabled {{ color: {_muted(is_dark)}; background: transparent; border-color: {pal['border']}; }}
        QPushButton[role="pick"] {{ padding: 6px 0; min-width: 30px; font-weight: 500; }}
        QPushButton[role="quick"] {{ padding: 6px 4px; font-weight: 500; }}
        QPushButton[role="pick"]:checked {{ background: {on_bg}; border-color: {on_bg}; color: {on_text}; font-weight: 700; }}
        QPushButton[role="example"] {{
            text-align: left; padding: 5px 10px; font-family: {MONO_FONT}; font-size: 9.5pt; font-weight: 500;
            border-color: transparent; background: {soft};
        }}
        QPushButton[role="example"]:hover {{ border-color: {on_bg}; }}
        QLabel[role="hint"] {{ color: {_muted(is_dark)}; font-size: 9pt; }}
        QComboBox:disabled {{ color: {_muted(is_dark)}; }}
        QCheckBox {{ color: {pal['text']}; font-family: {UI_FONT}; font-size: 10pt; font-weight: 600; spacing: 7px; }}
        QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {pal['text']}; background: {field}; }}
        QCheckBox::indicator:checked {{ background: {on_bg}; border: 3px solid {field}; outline: 1px solid {on_bg}; }}
        QSplitter::handle {{ background: transparent; }}
        QLineEdit[role="time"] {{ padding: 6px 2px; font-size: 12pt; font-weight: 700; }}
        QFrame#OverlayCard {{ background: {pal['card']}; }}
        QScrollArea#OverlayCardScroll {{ background: {pal['card']}; border: 1px solid {pal['text'] if neo else pal['border']}; }}
        QCalendarWidget QWidget {{ background: {pal['card']}; color: {pal['text']}; alternate-background-color: {pal['bg']}; }}
        QCalendarWidget QToolButton {{
            background: transparent; color: {pal['text']}; border: none; padding: 5px 8px; font-weight: 700;
            font-family: {UI_FONT}; font-size: 10pt;
        }}
        QCalendarWidget QToolButton:hover {{ background: {soft}; }}
        QCalendarWidget QToolButton::menu-indicator {{ image: none; }}
        QCalendarWidget QSpinBox {{ background: {field}; color: {pal['text']}; border: 1px solid {pal['border']}; }}
        QCalendarWidget QAbstractItemView {{
            background: {pal['card']}; color: {pal['text']}; outline: none; font-family: {UI_FONT}; font-size: 9.5pt;
            selection-background-color: {on_bg}; selection-color: {on_text};
        }}
        QCalendarWidget QAbstractItemView:disabled {{ color: {_muted(is_dark)}; }}
        {_ios_form_qss(pal, is_dark, on_bg, on_text) if _current_style in ("ios", "ios_mono") else ""}
        {scrollbars(is_dark)}
    """


def _ios_form_qss(pal: Dict[str, Any], is_dark: bool, on_bg: str, on_text: str) -> str:
    """iOS: 체크박스는 스위치, 빠른 선택은 알약, 요일은 원, 묶음은 옅은 카드, 확인 버튼은 큰 알약."""
    fill = _rgba(pal['text'], 0.07)
    return f"""
        QCheckBox[role="switch"]::indicator {{ width: 51px; height: 31px; border: none; background: transparent; outline: none;
            image: url({_switch_icon(False, on_bg, is_dark)}); }}
        QCheckBox[role="switch"]::indicator:checked {{ border: none; background: transparent; outline: none;
            image: url({_switch_icon(True, on_bg, is_dark, on_text)}); }}
        QPushButton[role="quick"] {{ border: none; background: {fill}; border-radius: 15px; padding: 7px 10px; font-weight: 600; }}
        QPushButton[role="quick"]:hover {{ background: {_rgba(pal['text'], 0.13)}; }}
        QPushButton[role="pick"] {{ border: none; background: {fill}; border-radius: 17px; padding: 0; min-width: 34px;
            max-width: 34px; min-height: 34px; max-height: 34px; font-weight: 600; }}
        QPushButton[role="pick"]:checked {{ background: {on_bg}; color: {on_text}; }}
        QPushButton[role="seg"] {{ border: none; background: transparent; border-radius: 8px; padding: 6px 0; font-weight: 600; }}
        QPushButton[role="seg"]:checked {{ background: {pal['card']}; border: 1px solid {pal['border']}; }}
        QWidget#IosSeg {{ background: {fill}; border-radius: 10px; }}
        QWidget#IosCard {{ background: {fill}; border-radius: 14px; }}
        QCalendarWidget QAbstractItemView {{ selection-background-color: transparent; selection-color: {pal['text']}; }}
        QPushButton[role="primary"] {{ border-radius: 12px; padding: 10px 16px; font-size: 10.5pt; }}
        QPushButton {{ border-radius: 12px; }}
        QLineEdit, QTextEdit {{ selection-background-color: {on_bg}; selection-color: {on_text}; }}
        QDialog#ThemedDialog {{ background: {pal['card']}; border: 1px solid {pal['border']}; border-radius: 16px; }}
        QWidget#DialogTitleBar {{ background: transparent; border: none; }}
        QScrollArea#OverlayCardScroll {{ border: 1px solid {pal['border']}; border-radius: 16px; }}
        QScrollArea#OverlayCardScroll > QWidget, QFrame#OverlayCard {{ background: transparent; }}
    """


def _flat_button(ink: str, fill: str = "transparent") -> str:
    """제목 줄의 창 버튼처럼 테두리 없이 올렸을 때만 바탕이 드러나는 버튼."""
    return (f"QPushButton {{ background: {fill}; border: none; border-radius: {r(13)}; }} "
            f"QPushButton:hover {{ background: {_rgba(ink, 0.12)}; }}")


def style_md_button(w: Any) -> None:
    """메모 창의 MD(마크다운 보기) 버튼. 보는 중이면 고정 버튼이 켜졌을 때와 같은 방식으로 칠합니다."""
    c = memo_colors(w)
    on = w.is_markdown_view()
    if c["ios"]:
        fill, text = rgba(c["strong"], 0.30) if on else rgba(c["ink"], 0.08), c["ink"]
    elif c["neo"]:
        fill, text = rgba(c["ink"], 0.16) if on else "transparent", c["ink"]
    else:
        fill, text = (c["accent"], c["on_strong"]) if on else ("transparent", c["ink"])
    w.btn_md.setStyleSheet(
        f"QPushButton {{ background: {fill}; border: none; border-radius: {r(13)}; color: {text}; padding: 0; "
        f"font-size: 8pt; font-weight: 700; font-family: {UI_FONT}; }} "
        f"QPushButton:hover {{ background: {fill if on else rgba(c['ink'], 0.18 if c['ios'] else 0.12)}; }}")


def style_window_buttons(ink: str, close: Any, *others: Any) -> None:
    """최소화·최대화 등은 옅은 호버, 닫기는 빨간 호버."""
    for btn in others:
        btn.setStyleSheet(_flat_button(ink))
    close.setStyleSheet(f"QPushButton {{ background: transparent; border: none; border-radius: {r(13)}; }} "
                        f"QPushButton:hover {{ background: {DANGER}; }}")


def paint_styled(widget: Any) -> None:
    """뒤가 비치는(WA_TranslucentBackground) 창의 바탕·테두리를 스타일시트대로 그립니다. paintEvent 에서 부릅니다.
    (이런 창은 Qt 가 바탕을 저절로 칠하지 않습니다)"""
    option = QStyleOption()
    option.initFrom(widget)
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    widget.style().drawPrimitive(QStyle.PrimitiveElement.PE_Widget, option, painter, widget)
    painter.end()


def polish_property(widget: Any, name: str, value: Any) -> None:
    """스타일시트가 보는 속성을 바꾸고 모양을 다시 입힙니다."""
    widget.setProperty(name, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def set_save_icon(win: Any, color: str) -> None:
    """환경설정의 저장 버튼 아이콘. (색을 채운 버튼이라 아이콘 색을 따로 지정)"""
    ui_manager = getattr(win.sm, 'ui_manager', None)
    if ui_manager is not None and hasattr(ui_manager, 'get_theme_icon'):
        win.sb.setIcon(ui_manager.get_theme_icon("save.svg", True, override_color=color))


def memo_combo_qss(bg_color: str, ink: str) -> str:
    """메모 창의 고르기 칸과 펼친 목록의 색. 지정하지 않으면 윈도우의 다크/라이트 설정을 따라가,
    메모 글자색과 어긋나서 글자가 안 보이는 PC가 생깁니다. 바탕과 글자색을 메모 색으로 함께 정합니다."""
    return (f"QComboBox {{ background-color: {bg_color}; color: {ink}; }} "
            f"QComboBox QAbstractItemView {{ background-color: {bg_color}; color: {ink}; border: 1px solid {_rgba(ink, 0.3)}; "
            f"selection-background-color: {_rgba(ink, 0.16)}; selection-color: {ink}; outline: none; }} "
            f"QComboBox QAbstractItemView::item {{ color: {ink}; }} ")


def memo_tone(w: Any) -> tuple:
    """메모 창의 (팔레트, 다크 여부, 바탕색)."""
    pal = w._memo_theme_palette()
    bg_color = pal['card'] if w.memo_data.get('is_code_memo', False) else w.memo_bg_color()
    return pal, w.is_dark_bg(), bg_color


# ── 색 묶음 ──────────────────────────────────────────────────────────────────
# 화면의 각 부분(체크 상자, 암호 입력 가림막, 메모 옆 패널, 미리보기 등)이 색을 저마다 정하지 않고 여기서 받아 씁니다.
# 디자인 스타일(Modern 은 강조색, Neo 는 흑백)에 따른 차이도 여기에서만 가릅니다.
#   ink       글자색
#   accent    강조색
#   bg        바탕색
#   dark      바탕이 어두운지
#   neo       Neo 디자인인지
#   strong    누르는 단추·체크된 상자처럼 눈에 띄어야 하는 것의 바탕 (Modern: 강조색, Neo: 글자색)
#   on_strong 그 위에 얹는 글자·표시의 색
#   field     글자 칸의 바탕 (바탕 위에 살짝 얹는 색)
#   edge      창 테두리
def memo_colors(w: Any) -> Dict[str, Any]:
    """메모 창 하나의 색 묶음. 앱 색 테마가 아니라 그 메모의 바탕색과 밝기를 따릅니다."""
    pal, dark, bg_color = memo_tone(w)
    neo = is_ink(w.memo_window_get_settings())
    ink = pal['text']
    return {
        "ink": ink, "accent": pal['accent'], "bg": bg_color, "dark": dark, "neo": neo,
        "strong": ink if neo else pal['accent'],
        "on_strong": ("#1C1C1E" if dark else "#FFFFFF") if neo else "#FFFFFF",
        "field": "rgba(0,0,0,0.28)" if dark else "rgba(255,255,255,0.78)",
        "edge": rgba(ink, 0.22) if neo else tint(dark, 0.16 if dark else 0.10),
        "ios": is_ios(w.memo_window_get_settings()),
    }


def app_colors(settings: Dict[str, Any]) -> Dict[str, Any]:
    """탐색기·환경설정처럼 앱 색 테마를 따르는 화면의 색 묶음."""
    pal, dark = app_palette(settings)
    neo = is_ink(settings)
    return {
        "ink": pal['text'], "accent": pal['accent'], "bg": pal['bg'], "dark": dark, "neo": neo,
        "strong": pal['text'] if neo else pal['accent'],
        "on_strong": pal['bg'] if neo else pal['highlight_text'] if is_ios(settings) else "white",
        "field": pal['input'] if dark else pal['bg'],
        "edge": pal['text'] if neo else pal['border'],
        "ios": is_ios(settings),
        "point": pal.get('point', pal['accent']), "point_icon": pal.get('point_icon', pal['accent']),     # iOS 컬러의 포인트 색
        "check": (pal.get('point', IOS_CHECK), pal.get('point_mark', "#1C1C1E")),      # iOS 컬러의 체크 (채움색, 표시색)
    }


IOS_CHECK = "#FFCC00"            # iOS(컬러) 체크 표시의 채움색 (iOS 메모 앱의 노랑)


def check_colors(colors: Dict[str, Any]) -> Dict[str, Any]:
    """체크 상자에 쓸 색. (CheckMarks 가 받는 형식: 테두리·글자색, 채움색, 체크 표시색, 바탕이 어두운지)"""
    tick = "#1C1C1E" if colors["neo"] and colors["dark"] else "#FFFFFF"
    if colors.get("ios") and not colors["neo"]:
        fill, mark = colors.get("check", (IOS_CHECK, "#1C1C1E"))       # 메모 창은 iOS 메모의 노란 체크, 탐색기는 앱 색 테마의 포인트 색
        return {"ink": colors["ink"], "fill": fill, "tick": mark, "dark": colors["dark"], "round": True}
    return {"ink": colors["ink"], "fill": colors["strong"], "tick": tick, "dark": colors["dark"],
            "round": bool(colors.get("ios"))}


def explorer_rows(ex: Any) -> Iterator[tuple]:
    """표가 다시 그려질 때마다: 날짜 열을 읽기 쉽게 맞추고, 행마다 (보호 버튼, 잠김 여부)를 넘겨줍니다."""
    _, is_dark = app_palette(_settings_of(ex))
    date_color = QColor(235, 235, 245, 150) if is_dark else QColor(60, 60, 67, 160)
    fm = QFontMetrics(ex.table.font())
    ex.table.setColumnWidth(3, max(120, fm.horizontalAdvance("00.00.00 00:00") + 40))
    ex.table.setColumnWidth(4, 78)
    for r in range(ex.table.rowCount()):
        date_item = ex.table.item(r, 3)
        title_item = ex.table.item(r, 2)
        if date_item:
            memo = title_item.data(Qt.ItemDataRole.UserRole) if title_item else None
            try:
                stamp = datetime.fromisoformat((memo or {}).get('updated_at', ''))
                date_item.setText(stamp.strftime("%y.%m.%d %H:%M"))    # 26.10.01 09:30
            except (TypeError, ValueError):
                pass
            date_item.setForeground(date_color)
        cell = ex.table.cellWidget(r, 4)
        btn = cell.findChild(QPushButton) if cell else None
        if btn:
            yield btn, btn.text() == "잠김"


def _explorer_pt(ex: Any) -> int:
    return max(9, round(int(getattr(ex, "ui_font_pt", 10)) * 0.88))


# ═══ 메모 탐색기 ══════════════════════════════════════════════════════════════
@_styled
def apply_explorer(ex: Any) -> None:
    pal, is_dark = app_palette(_settings_of(ex))
    pt = _explorer_pt(ex)
    small = max(8, pt - 1)
    accent, text, border = pal['accent'], pal['text'], pal['border']
    on_accent = pal['highlight_text']
    muted = _muted(is_dark)
    field_bg = pal['input'] if is_dark else pal['card']

    ex.bg.setStyleSheet(f"""
        QFrame#ExplorerBg {{ background-color: {pal['bg']}; border: 1px solid {border}; border-radius: {r(14)}; }}
        QLabel {{ color: {text}; font-family: {UI_FONT}; font-size: {pt}pt; }}
        QPushButton {{ font-family: {UI_FONT}; color: {text}; font-size: {pt}pt; }}
        QLineEdit, QComboBox {{
            padding: 6px 12px; border: 1px solid {border}; border-radius: {r(9)};
            color: {text}; background-color: {field_bg};
            selection-background-color: {accent}; font-family: {UI_FONT}; font-size: {pt}pt;
        }}
        QLineEdit:hover, QComboBox:hover {{ border-color: {_tint(is_dark, 0.3)}; }}
        QLineEdit:focus, QComboBox:focus {{ border: 1.5px solid {accent}; }}
        QComboBox::drop-down {{ border: none; width: 22px; }}
        QComboBox::down-arrow {{ image: url({_arrow_icon("down", is_dark)}); width: 12px; height: 12px; }}
        QComboBox QAbstractItemView {{
            background-color: {pal['card']}; color: {text}; border: 1px solid {border};
            selection-background-color: {accent}; selection-color: {on_accent}; outline: none; padding: 4px;
        }}
    """)
    ex.title_label.setStyleSheet(
        f"font-size: 14pt; border: none; font-weight: 700; letter-spacing: -0.5px; font-family: {MONO_FONT};"
    )

    ex.table.setStyleSheet(f"""
        QTableWidget {{
            border: 1px solid {border}; border-radius: {r(12)}; background-color: {pal['card']};
            color: {text}; outline: none; gridline-color: transparent;
            font-family: {UI_FONT}; font-size: {pt}pt;
        }}
        QTableWidget::item {{
            border: none; border-bottom: 1px solid {_tint(is_dark, 0.07)};
            color: {text}; padding: 4px 8px; background-color: transparent;
        }}
        QTableWidget::item:hover {{ background-color: {_tint(is_dark, 0.04)}; }}
        QTableWidget::item:selected {{ background-color: {_rgba(accent, 0.16)}; color: {text}; }}
        QHeaderView {{ background-color: transparent; border: none; }}
        QHeaderView::section {{
            background-color: transparent; color: {muted}; font-weight: 600;
            font-size: {small}pt; font-family: {UI_FONT};
            border: none; border-bottom: 1px solid {border}; padding: 6px 8px;
        }}
        QTableWidget::indicator {{ width: 16px; height: 16px; margin-left: 12px; border-radius: {r(8)}; }}
        QTableWidget::indicator:unchecked {{ border: 1px solid {_tint(is_dark, 0.4)}; background: transparent; }}
        QTableWidget::indicator:checked {{ background: {accent}; border: 1.5px solid {accent}; image: url({_check_icon(on_accent)}); }}
        QTableCornerButton::section {{ background-color: transparent; border: none; }}
        {scrollbars(is_dark)}
    """)

    def button(fill: str, color: str, hover: str, pad: str = "6px 12px") -> str:
        return f"""
            QPushButton {{
                padding: {pad}; background-color: {fill}; border: 1px solid transparent;
                border-radius: {r(8)}; color: {color}; font-weight: 600; font-size: {pt}pt; font-family: {UI_FONT};
            }}
            QPushButton:hover {{ background-color: {hover}; }}
        """
    ghost = button(_tint(is_dark, 0.06), text, _tint(is_dark, 0.12))
    ghost += f"QPushButton:pressed {{ background-color: {_tint(is_dark, 0.18)}; }}"
    danger = button(_rgba(DANGER, 0.10), DANGER, _rgba(DANGER, 0.20))
    accent_soft = button(_rgba(accent, 0.12), accent, _rgba(accent, 0.22))

    ex.b_new.setStyleSheet(button(accent, on_accent, _rgba(accent, 0.85), pad="6px 14px"))
    for btn in (ex.b_new_code, ex.b_ref, ex.b_sync, ex.b_res):
        btn.setStyleSheet(ghost)
    for btn in (ex.b_del, ex.b_empty_trash):
        btn.setStyleSheet(danger)
    for btn in (ex.btn_arrange_rolled, ex.btn_arrange_memos):
        btn.setStyleSheet(accent_soft)
    ex.btn_app_theme.setStyleSheet(f"""
        QPushButton {{
            padding: 0 12px; border: 1px solid {border}; border-radius: {r(8)}; font-weight: 600;
            background: {_tint(is_dark, 0.05)}; color: {text}; font-size: {small}pt; font-family: {UI_FONT};
        }}
        QPushButton:hover {{ background: {_tint(is_dark, 0.12)}; }}
    """)
    ex.t_btn.setStyleSheet(
        button(_tint(is_dark, 0.06), text, _tint(is_dark, 0.12), pad="6px 14px")
        + f"QPushButton:checked {{ background-color: {accent}; color: {on_accent}; }}"
    )
    pager = f"""
        QPushButton {{ background: transparent; border: none; border-radius: {r(8)}; color: {muted}; font-weight: 700; font-size: {pt + 1}pt; }}
        QPushButton:hover {{ background: {_tint(is_dark, 0.10)}; color: {text}; }}
    """
    ex.p_b.setStyleSheet(pager)
    ex.n_b.setStyleSheet(pager)
    ex.btn_first_page.setStyleSheet(pager)
    ex.btn_last_page.setStyleSheet(pager)
    ex.p_l.setStyleSheet(f"font-weight: 600; margin: 0 14px; font-size: {small}pt; color: {muted}; font-family: {UI_FONT};")
    ex.stat_label.setStyleSheet(f"font-size: {small}pt; font-weight: 500; color: {muted}; font-family: {UI_FONT};")
    ex.toast.setStyleSheet(
        f"background-color: {_rgba(accent, 0.14)}; color: {accent}; font-weight: 600; font-size: {small}pt; "
        f"border-radius: {r(10)}; padding: 2px 10px; font-family: {UI_FONT};"
    )
    apply_explorer_preview(ex)
    apply_explorer_filters(ex)
    apply_explorer_folders(ex)
    apply_explorer_table(ex)


@_styled
def apply_explorer_chrome(ex: Any) -> None:
    """제목 줄의 창 버튼과, 색을 채운 버튼 위에 올라가는 아이콘. (아이콘이 바뀔 때마다 호출)"""
    pal, is_dark = app_palette(_settings_of(ex))
    icon = ex.ui_manager.get_theme_icon
    pinned = getattr(ex, 'is_pinned', False)
    style_window_buttons(pal['text'], ex.btn_win_close, ex.btn_win_min, ex.btn_win_max)
    ex.btn_win_pin.setStyleSheet(_flat_button(pal['text'], pal['accent'] if pinned else "transparent"))
    ex.btn_win_pin.setIcon(icon(f"pin_icon_{pinned}.svg", is_dark, override_color=pal['highlight_text'] if pinned else pal['icon']))
    ex.b_new.setIcon(icon("pluse.svg", is_dark, override_color=pal['highlight_text']))


@_styled
def apply_explorer_preview(ex: Any) -> None:
    pal, is_dark = app_palette(_settings_of(ex))
    ex.pv.setStyleSheet(f"""
        QTextEdit {{
            background-color: {pal['card']}; border: 1px solid {pal['border']}; border-radius: {r(12)};
            padding: 10px 12px; color: {pal['text']}; font-size: {_explorer_pt(ex)}pt;
            font-family: {MONO_FONT};
        }}
        QTextEdit:focus {{ border: 1.5px solid {pal['accent']}; }}
        {scrollbars(is_dark)}
    """)


def _segment_qss(ex: Any, pad: str = "6px 14px") -> tuple:
    """여러 개 중 하나를 고르는 버튼 묶음의 (선택됨, 선택 안 됨) 모양. 필터와 폴더 탭이 함께 씁니다."""
    pal, is_dark = app_palette(_settings_of(ex))
    pt = _explorer_pt(ex)
    on = (f"QPushButton {{ padding: {pad}; background: {pal['accent']}; border: 1px solid {pal['accent']}; "
          f"border-radius: {r(8)}; color: {pal['highlight_text']}; font-weight: 600; font-size: {pt}pt; font-family: {UI_FONT}; }}")
    off = (f"QPushButton {{ padding: {pad}; background: {_tint(is_dark, 0.06)}; border: 1px solid transparent; "
           f"border-radius: {r(8)}; color: {pal['text']}; font-weight: 600; font-size: {pt}pt; font-family: {UI_FONT}; }} "
           f"QPushButton:hover {{ background: {_tint(is_dark, 0.12)}; }}")
    return on, off


@_styled
def apply_explorer_folders(ex: Any) -> None:
    """폴더 고르는 화면: 탭 줄의 버튼, 사이드바 목록, 제목 옆의 폴더 버튼. (폴더 목록이 바뀔 때마다 호출)"""
    pal, is_dark = app_palette(_settings_of(ex))
    pt = _explorer_pt(ex)
    accent, text = pal['accent'], pal['text']
    on, off = _segment_qss(ex, pad="4px 12px")
    sub_on = (f"QPushButton {{ padding: 2px 10px; background: {_rgba(accent, 0.14)}; border: 1px solid {_rgba(accent, 0.5)}; "
              f"border-radius: {r(8)}; color: {accent}; font-weight: 600; font-size: {pt}pt; font-family: {UI_FONT}; }}")
    sub_off = (f"QPushButton {{ padding: 2px 10px; background: transparent; border: 1px solid {pal['border']}; "
               f"border-radius: {r(8)}; color: {_muted(is_dark)}; font-weight: 500; font-size: {pt}pt; font-family: {UI_FONT}; }} "
               f"QPushButton:hover {{ color: {text}; border-color: {_tint(is_dark, 0.3)}; }}")
    for btn in ex.folder_tab_buttons:
        if btn.property("sub_tab"):
            btn.setStyleSheet(sub_on if btn.isChecked() else sub_off)
        else:
            btn.setStyleSheet(on if btn.isChecked() else off)
    # 줄이 넘칠 때 나타나는 < > 버튼
    nav = sub_off + f"QPushButton {{ padding: 0; font-weight: 700; }} QPushButton:disabled {{ color: {_tint(is_dark, 0.2)}; }}"
    for strip in (ex.folder_tab_strip, ex.folder_subtab_strip):
        strip.btn_prev.setStyleSheet(nav)
        strip.btn_next.setStyleSheet(nav)
    ex.btn_folder.setIcon(ex.ui_manager.get_theme_icon("folder.svg", is_dark, override_color=accent))
    ex.btn_folder.setStyleSheet(f"""
        QPushButton {{
            padding: 0 12px 0 8px; background: {_rgba(accent, 0.12)}; border: 1px solid transparent; border-radius: {r(8)};
            color: {accent}; font-weight: 700; font-size: {pt}pt; font-family: {UI_FONT}; text-align: left;
        }}
        QPushButton:hover {{ background: {_rgba(accent, 0.22)}; }}
    """)
    ex.folder_list.setStyleSheet(f"""
        QListWidget {{
            background: {pal['card']}; border: 1px solid {pal['border']}; border-radius: {r(12)}; outline: none;
            color: {text}; font-size: {pt}pt; font-family: {UI_FONT}; padding: 4px 0;
        }}
        QListWidget::item {{ padding: 7px 10px; border: none; }}
        QListWidget::item:hover {{ background: {_tint(is_dark, 0.05)}; }}
        QListWidget::item:selected {{ background: {_rgba(accent, 0.16)}; color: {accent}; font-weight: 700; }}
        {scrollbars(is_dark)}
    """)


@_styled
def apply_explorer_filters(ex: Any) -> None:
    """전체/일반/코드 필터: 선택된 항목만 강조색으로 채웁니다."""
    on, off = _segment_qss(ex)
    for btn, mode in ((ex.btn_filter_all, "ALL"), (ex.btn_filter_gen, "GENERAL"), (ex.btn_filter_code, "CODE")):
        btn.setStyleSheet(on if ex.filter_mode == mode else off)


@_styled
def apply_explorer_table(ex: Any) -> None:
    """표가 다시 그려질 때마다 행 안의 보호 버튼을 다듬습니다."""
    _, is_dark = app_palette(_settings_of(ex))
    for btn, locked in explorer_rows(ex):
        color = DANGER if locked else _muted(is_dark)
        bg = _rgba(DANGER, 0.12) if locked else _tint(is_dark, 0.06)
        btn.setStyleSheet(
            f"QPushButton {{ background: {bg}; color: {color}; border: none; border-radius: {r(6)}; "
            f"font-weight: 600; font-size: 8.5pt; font-family: {UI_FONT}; }} "
            f"QPushButton:hover {{ background: {_tint(is_dark, 0.14)}; }}"
        )


# ═══ 환경설정 ════════════════════════════════════════════════════════════════
@_styled
def apply_settings(win: Any) -> None:
    pal, is_dark = app_palette(_settings_of(win))
    pt = max(9, int(getattr(win, "ui_font_pt", 10)) - 1)
    small = max(8, pt - 1)
    accent, text, border = pal['accent'], pal['text'], pal['border']
    on_accent = pal['highlight_text']
    muted = _muted(is_dark)
    field_bg = pal['input'] if is_dark else pal['card']

    win.setStyleSheet(f"""
        SettingsWindow#SettingsWindow, QWidget#SettingsWindow {{ background-color: {pal['bg']}; border: 1px solid {border}; }}
        QWidget {{ font-family: {UI_FONT}; font-size: {pt}pt; color: {text}; background-color: {pal['bg']}; }}
        QTabWidget::pane {{ border: none; background: {pal['bg']}; top: 6px; }}
        QTabBar {{ background: transparent; }}
        QTabBar::tab {{
            padding: 8px 16px; margin-right: 6px; font-weight: 600; font-size: {pt}pt;
            background: {_tint(is_dark, 0.05)}; color: {muted}; border: none; border-radius: {r(8)};
        }}
        QTabBar::tab:hover {{ background: {_tint(is_dark, 0.10)}; color: {text}; }}
        QTabBar::tab:selected {{ background: {_rgba(accent, 0.14)}; color: {accent}; }}
        QGroupBox {{
            font-weight: 600; border: 1px solid {border}; border-radius: {r(12)};
            margin-top: 14px; padding-top: 14px; background: {pal['card']}; color: {text};
        }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 14px; padding: 0 6px; color: {accent}; font-size: {small}pt; }}
        QGroupBox QWidget {{ background-color: transparent; }}
        QLineEdit, QComboBox, QFontComboBox, QSpinBox, QKeySequenceEdit {{
            padding: 6px 10px; border: 1px solid {border}; border-radius: {r(8)};
            color: {text}; background-color: {field_bg}; font-size: {pt}pt;
        }}
        QLineEdit:hover, QComboBox:hover, QSpinBox:hover {{ border-color: {_tint(is_dark, 0.3)}; }}
        QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1.5px solid {accent}; }}
        QKeySequenceEdit {{ padding: 0; border: none; background: transparent; }}
        QKeySequenceEdit QLineEdit {{ padding: 2px 8px; }}
        QComboBox::drop-down {{ border: none; width: 24px; }}
        QComboBox::down-arrow {{ image: url({_arrow_icon("down", is_dark)}); width: 12px; height: 12px; }}
        QComboBox QAbstractItemView {{
            background-color: {pal['card']}; color: {text}; border: 1px solid {border};
            selection-background-color: {accent}; selection-color: {on_accent}; outline: none;
        }}
        QSpinBox::up-button, QSpinBox::down-button {{ width: 20px; border: none; background: transparent; }}
        QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {_tint(is_dark, 0.10)}; }}
        QSpinBox::up-arrow {{ image: url({_arrow_icon("up", is_dark)}); width: 10px; height: 10px; }}
        QSpinBox::down-arrow {{ image: url({_arrow_icon("down", is_dark)}); width: 10px; height: 10px; }}
        QPushButton {{
            padding: 7px 14px; background: {_tint(is_dark, 0.06)}; border: 1px solid transparent;
            border-radius: {r(8)}; color: {text}; font-weight: 600; font-size: {pt}pt;
        }}
        QPushButton:hover {{ background: {_tint(is_dark, 0.12)}; }}
        QPushButton:pressed {{ background: {_tint(is_dark, 0.18)}; }}
        QTableWidget {{
            border: 1px solid {border}; border-radius: {r(10)}; background: {pal['card']}; color: {text};
            font-size: {pt}pt; gridline-color: {_tint(is_dark, 0.06)}; outline: none;
        }}
        QTableWidget::item {{ padding: 4px 8px; border: none; }}
        QTableWidget::item:selected {{ background: {_rgba(accent, 0.14)}; color: {text}; }}
        QHeaderView {{ background: transparent; }}
        QHeaderView::section {{
            background: transparent; color: {muted}; font-weight: 600; border: none;
            border-bottom: 1px solid {border}; padding: 6px 8px; font-size: {small}pt;
        }}
        QCheckBox {{ color: {text}; background: transparent; spacing: 10px; padding: 2px 0; }}
        QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: {r(8)}; border: 1px solid {_tint(is_dark, 0.4)}; background: {field_bg}; }}
        QCheckBox::indicator:hover {{ border-color: {accent}; }}
        QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; image: url({_check_icon(on_accent)}); }}
        QLabel {{ color: {text}; background: transparent; }}
        QLabel[role="hint"] {{ color: {muted}; font-size: {small}pt; }}
        QLabel[role="value"], QCheckBox[role="value"] {{ color: {accent}; font-weight: 700; }}
        QSlider::groove:horizontal {{ height: 4px; background: {_tint(is_dark, 0.15)}; border-radius: {r(2)}; }}
        QSlider::sub-page:horizontal {{ background: {accent}; border-radius: {r(2)}; }}
        QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -7px 0; background: {accent}; border-radius: {r(8)}; border: 2px solid {pal['card']}; }}
        QScrollArea {{ background: {pal['bg']}; border: none; }}
        QScrollArea > QWidget > QWidget {{ background: {pal['bg']}; }}
        {scrollbars(is_dark)}
    """)
    win.sb.setStyleSheet(f"""
        QPushButton {{
            background: {accent}; color: {on_accent}; padding: 10px; font-weight: 700;
            font-size: {pt + 1}pt; border-radius: {r(12)}; border: none; font-family: {UI_FONT};
        }}
        QPushButton:hover {{ background: {_rgba(accent, 0.85)}; }}
    """)
    set_save_icon(win, on_accent)
    # 자체 제목 줄
    win.title_label.setStyleSheet(
        f"font-size: {pt + 1}pt; font-weight: 700; color: {text}; background: transparent; font-family: {UI_FONT};")
    style_window_buttons(text, win.btn_win_close, win.btn_win_min)
    win.place_save_button(False)


# ═══ 메모 창 ═════════════════════════════════════════════════════════════════
@_styled
def apply_memo(w: Any) -> None:
    pal, is_dark, bg_color = memo_tone(w)
    ink = pal['text']
    w.bg.setStyleSheet(
        f"QWidget#MemoBackground {{ background-color: {bg_color}; "
        f"border: 1px solid {_tint(is_dark, 0.16 if is_dark else 0.10)}; border-radius: {r(16)}; }}"
    )
    w.toast_label.setStyleSheet(
        f"background-color: {_tint(is_dark, 0.78 if not is_dark else 0.22)}; color: white; font-weight: 600; "
        f"border-radius: {r(10)}; padding: 5px 12px; font-size: 9pt; font-family: {UI_FONT};"
    )
    style_window_buttons(ink, w.btn_close, w.btn_min, w.btn_max)
    pinned = w.memo_data.get('is_pinned', False)
    w.btn_pin.setStyleSheet(_flat_button(ink, pal['accent'] if pinned else "transparent"))
    box = (f"QPushButton, QComboBox {{ font-size: 8.5pt; font-weight: 600; padding: 2px 6px; border: 1px solid {_rgba(ink, 0.2)}; "
           f"border-radius: {r(7)}; background: {_rgba(ink, 0.06)}; color: {ink}; font-family: {UI_FONT}; }} "
           f"QPushButton:hover, QComboBox:hover {{ background: {_rgba(ink, 0.14)}; }} QComboBox::drop-down {{ border: none; }}")
    box = memo_combo_qss(bg_color, ink) + box
    for name in MEMO_BOX_CONTROLS:
        getattr(w, name).setStyleSheet(box)
    for name in MEMO_EDIT_BOXES:
        getattr(w, name).setStyleSheet(box + NO_BOX_ARROW)
    swatch = (f"QPushButton {{ font-size: 9pt; font-weight: 700; padding: 0; border: 1px solid {_rgba(ink, 0.2)}; "
              f"border-radius: {r(7)}; background: {_rgba(ink, 0.06)}; color: {ink}; }} "
              f"QPushButton:hover {{ background: {_rgba(ink, 0.14)}; }}")
    w.btn_fg_color.setStyleSheet(swatch)
    w.btn_bg_color.setStyleSheet(swatch)
    w.search_bar.setStyleSheet(
        box + f"QLineEdit {{ padding: 4px 8px; border: 1px solid {_rgba(ink, 0.25)}; border-radius: {r(8)}; "
        f"background: transparent; color: {ink}; font-family: {UI_FONT}; }} "
        f"QLineEdit:focus {{ border-color: {pal['accent']}; }} "
        f"QLabel {{ color: {ink}; font-weight: 600; padding: 0 5px; }}"
    )
    apply_memo_toolbar(w)


@_styled
def apply_memo_toolbar(w: Any) -> None:
    """서식 버튼. 굵게·기울임·밑줄·취소선만 켜진 상태를 강조색으로 표시하고, 목록·들여쓰기 버튼은 칠하지 않습니다."""
    pal = w._memo_theme_palette()
    ink = pal['text']
    off = (f"QPushButton {{ border: none; color: {ink}; font-size: 10pt; background: transparent; font-weight: bold; border-radius: {r(12)}; }} "
           f"QPushButton:hover {{ background: {_rgba(ink, 0.12)}; }}")
    on = (f"QPushButton {{ border: none; color: {pal['highlight_text']}; font-size: 10pt; background: {pal['accent']}; "
          f"font-weight: bold; border-radius: {r(12)}; }}")
    for name in MEMO_TOGGLE_BUTTONS:
        btn = getattr(w, name)
        btn.setStyleSheet(on if btn.isChecked() else off)
    # 취소선 버튼은 글자 'S'에 줄을 그어 보여 줍니다.
    w.btn_strike.setStyleSheet(w.btn_strike.styleSheet() + " QPushButton { text-decoration: line-through; }")
    for name in MEMO_ACTION_BUTTONS:
        getattr(w, name).setStyleSheet(off)
    # 알림이 걸려 있을 때 서식 줄 오른쪽에 보이는 알림 시각
    w.btn_reminder.setStyleSheet(
        f"QPushButton {{ border: 1px solid {_rgba(ink, 0.25)}; border-radius: {r(12)}; background: transparent; color: {ink}; "
        f"font-size: 8.5pt; font-weight: 600; padding: 0 6px; font-family: {UI_FONT}; }} "
        f"QPushButton:hover {{ background: {_rgba(ink, 0.12)}; }}")
