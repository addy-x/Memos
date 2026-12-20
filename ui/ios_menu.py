"""iOS 디자인의 메뉴(우클릭·트레이·⋯)와 짧은 글에서 이모지를 걷어 내고 같은 선 아이콘을 입힙니다.

메뉴를 만드는 곳은 디자인을 신경 쓰지 않고 글자만 넣고, 띄우기 직전에 dress(menu, settings) 를 한 번 부릅니다.
iOS 디자인이 아니면 아무것도 하지 않으므로 Modern·Neo 의 메뉴는 그대로입니다.
새 항목을 넣었는데 맞는 규칙이 없으면 아이콘 없이 나옵니다. (tests/test_ios_menu.py 가 찾아 줍니다)
"""
import re
from typing import Any, Dict, Optional, Tuple

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QIcon
from PyQt6.QtWidgets import QMenu, QWidgetAction

from ui import ios_icons, live_settings, modern_style

# 글자 앞에 붙는 이모지·기호. 본문에 저장되는 체크 상자(☐ ☑)는 건드리지 않습니다.
_LEAD = re.compile("^(?:[\U0001F300-\U0001FAFF\u23F0\u26A0\u2728\u274C\u2713\u2716\u2600\u2744\u25FB\u25FC\uFE0F\uFF0B]+ *)+")

# (메뉴 글자에 들어 있는 말, 아이콘). 위에서부터 처음 맞는 것을 씁니다.
RULES: Tuple[Tuple[str, str], ...] = (
    ("휴지통 비우기", "broom"), ("삭제 방지 해제", "unlock"), ("삭제 방지", "lock"), ("폴더 삭제", "trash"), ("삭제", "trash"),
    ("잠금 해제", "unlock"), ("암호 제거", "unlock"), ("관리자 키", "person"), ("암호", "lock"), ("잠그기", "lock"),
    ("접은 메모 정렬", "stack"), ("정렬: 접은", "stack"), ("펼친 메모 정렬", "grid"), ("정렬: 펼친", "grid"),
    ("고정 풀기", "pin"), ("고정", "pin"), ("알림", "bell"), ("이전 내용", "history"),
    ("모두 숨기기", "eye_off"), ("모두 보이기", "eye"), ("빠른 검색", "search"), ("검색", "search"), ("제목 바꾸기", "new"), ("이름 바꾸기", "new"),
    ("바꾸기", "repeat"), ("크기와 위치", "restore"),
    ("새 코드 메모", "code"), ("코드 자동 정렬", "code"), ("코드만", "copy"), ("테마 전환", "moon"),
    ("새 폴더", "plus"), ("폴더", "folder"), ("새 메모", "new"), ("탐색기", "sidebar"), ("메모 열기", "note"),
    ("즐겨찾기 해제", "star_on"), ("즐겨찾기", "star"),
    ("복사", "copy"), ("잘라내기", "cut"), ("붙여넣기", "note"), ("모두 선택", "checklist"), ("저장", "save"),
    ("한/영", "language"), ("창 펼치기", "down"), ("창 접기", "up"), ("행번호", "list"), ("줄노트", "outdent"),
    ("배경색 없음", "close"), ("형광펜", "highlight"), ("색", "palette"), ("체크리스트", "checklist"), ("투명", "opacity"),
    ("창 최대화", "maximize"), ("창 복원", "unmaximize"), ("복구", "restore"), ("동기화", "cloud"), ("환경설정", "gear"),
    ("라이트 모드", "sun"), ("다크 모드", "moon"), ("닫기", "close"), ("종료", "power"), ("미리보기", "panel_bottom"),
)


def plain(text: str) -> str:
    """글자 앞의 이모지·기호를 뗍니다. '🔒 암호 메모' → '암호 메모'"""
    return _LEAD.sub("", text)


def clean(text: str, settings: Dict[str, Any]) -> str:
    """iOS 디자인이면 plain(text), 아니면 그대로. (토스트·안내 글에 씀)"""
    return plain(text) if modern_style.is_ios(settings) else text


def tidy(text: str) -> str:
    """clean 과 같되, 설정을 따로 받지 않는 화면 부품용. (지금 앱의 디자인을 따름)"""
    return clean(text, live_settings.current())


def icon_name(text: str) -> Optional[str]:
    """메뉴 글자에 맞는 아이콘 이름. 없으면 None."""
    return next((name for word, name in RULES if word in text), None)


def menu_icon(name: str, color: str, selected: str, size: int = 16) -> QIcon:
    """고른 줄(강조색 바탕) 위에서는 글자처럼 밝게 바뀌는 메뉴 아이콘."""
    icon = QIcon(ios_icons.pixmap(name, color, size))
    icon.addPixmap(ios_icons.pixmap(name, selected, size), QIcon.Mode.Active)
    icon.addPixmap(ios_icons.pixmap(name, selected, size), QIcon.Mode.Selected)
    return icon


def swatch(color: str, edge: str, size: int = 16) -> QIcon:
    """색 고르기 항목의 동그란 색 견본."""
    from PyQt6.QtGui import QPainter, QPen
    pm = ios_icons.pixmap("", edge, size)            # 빈 그림 (화면 배율을 맞춰 둔 것)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    name, alpha = ios_icons.split_color(edge)
    line = QColor(name)
    line.setAlphaF(min(1.0, alpha * 2))
    painter.setPen(QPen(line, 1))
    painter.setBrush(QColor(color))
    painter.drawEllipse(1, 1, size - 3, size - 3)
    painter.end()
    return QIcon(pm)


def dress(menu: QMenu, settings: Dict[str, Any]) -> QMenu:
    """iOS 디자인이면 메뉴와 그 하위 메뉴의 이모지를 떼고 아이콘을 입히고 모서리를 둥글립니다. 메뉴를 그대로 돌려줍니다."""
    if not modern_style.is_ios(settings):
        return menu
    pal, _ = modern_style.app_palette(settings)
    ink, on = pal["text"], pal["highlight_text"]
    danger = ink if modern_style.is_ink(settings) else "#FF3B30"
    # QSS 의 둥근 모서리 바깥이 네모로 남지 않게 창 바탕을 비웁니다.
    menu.setWindowFlags(menu.windowFlags() | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    menu.setStyleSheet(modern_style.menu_qss(settings))
    for act in menu.actions():
        if act.isSeparator() or isinstance(act, QWidgetAction):
            continue
        chosen = act.text().startswith("✓") or (act.isCheckable() and act.isChecked())
        text = act.text()
        act.setText(text[1:] if text.startswith("\u3000") else plain(text))      # '　' 는 ✓ 와 줄을 맞추던 빈 칸
        hint = act.data() if isinstance(act.data(), str) else ""                # '#색' 이나 'icon:이름' 으로 직접 정할 수 있음
        if hint.startswith("#"):
            act.setIcon(swatch(hint, pal["border"]))
        else:
            name = "check" if chosen else hint[5:] if hint.startswith("icon:") else icon_name(act.text())
            if name:
                act.setIcon(menu_icon(name, danger if name == "trash" else ink, on))
        if act.menu() is not None:
            dress(act.menu(), settings)
    return menu


def dress_labels(root: Any, settings: Dict[str, Any]) -> None:
    """화면에 늘 놓여 있는 글(안내문·버튼) 앞의 이모지를 iOS 디자인에서만 뗍니다. 디자인을 되돌리면 원래 글로 돌아옵니다."""
    from PyQt6.QtWidgets import QAbstractButton, QLabel
    ios = modern_style.is_ios(settings)
    for widget in [*root.findChildren(QLabel), *root.findChildren(QAbstractButton)]:
        now, full = widget.text(), widget.property("full_text")
        if full is None or now not in (full, plain(full)):      # 처음 보거나 그사이 글이 바뀐 것
            full = now
        if plain(full) != full:
            widget.setProperty("full_text", full)
            widget.setText(plain(full) if ios else full)
