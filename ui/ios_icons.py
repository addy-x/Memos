"""iOS 디자인에서 쓰는 가는 선 아이콘. (모양 일부는 Lucide 아이콘, ISC 라이선스)

시안에서 그린 모양 그대로(24×24 격자, 선 굵기 1.8, 끝 둥글게)를 코드로 갖고 있다가
원하는 색·크기의 QIcon / QPixmap 으로 만들어 줍니다. 파일이 따로 필요 없습니다.
"""

from typing import Dict, Tuple

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QRectF, Qt
from PyQt6.QtGui import QColor, QGuiApplication, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer

PATHS: Dict[str, str] = {
    "pin": "M12 17v5M9 10.76a2 2 0 01-1.11 1.79l-1.78.9A2 2 0 005 15.24V16a1 1 0 001 1h12a1 1 0 001-1v-.76a2 2 0 00-1.11-1.79l-1.78-.9A2 2 0 0115 10.76V7a1 1 0 011-1 2 2 0 000-4H8a2 2 0 000 4 1 1 0 011 1z",
    "pin_on": "M12 17v5M9 10.76a2 2 0 01-1.11 1.79l-1.78.9A2 2 0 005 15.24V16a1 1 0 001 1h12a1 1 0 001-1v-.76a2 2 0 00-1.11-1.79l-1.78-.9A2 2 0 0115 10.76V7a1 1 0 011-1 2 2 0 000-4H8a2 2 0 000 4 1 1 0 011 1z",
    "up": "M6 15l6-6 6 6",
    "down": "M6 9l6 6 6-6",
    "more": "M5 12h.01M12 12h.01M19 12h.01",
    "check": "M5 12.5l4.5 4.5L19 7",
    "list": "M10 6h10M10 12h10M10 18h10M3.5 6l1.2 1.2L7 5M3.5 12l1.2 1.2L7 11M3.5 18l1.2 1.2L7 17",
    # 체크리스트: 본문의 둥근 체크 상자처럼 원 3개(첫째는 체크됨) + 줄
    "checklist": ("M2.5 6a3 3 0 106 0 3 3 0 10-6 0M4.1 6.1l1 1 1.7-2.1M2.5 15.5a3 3 0 106 0 3 3 0 10-6 0"
                  "M12 6h9M12 15.5h9"),
    "bullet": "M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01",
    "indent": "M3 5h18M10 10h11M10 15h11M3 19h18M3 9.5l3 2.5-3 2.5",
    "outdent": "M3 5h18M10 10h11M10 15h11M3 19h18M6 9.5l-3 2.5 3 2.5",
    "bell": "M6 9a6 6 0 0112 0v4.5l2 2.5H4l2-2.5zM10 19.5a2 2 0 004 0",
    "lock": "M6 11h12v10H6zM8 11V7a4 4 0 018 0v4",
    "unlock": "M6 11h12v10H6zM8 11V7a4 4 0 017.7-1.5",
    "code": "M8 8l-4 4 4 4M16 8l4 4-4 4M13.5 5l-3 14",
    "copy": "M9 9h11v11H9zM5 15H4V4h11v1",
    "search": "M11 4a7 7 0 100 14 7 7 0 000-14zM20 20l-4-4",
    "folder": "M3 6.5A1.5 1.5 0 014.5 5h4.3l2 2.2h8.7A1.5 1.5 0 0121 8.7v9.8a1.5 1.5 0 01-1.5 1.5h-15A1.5 1.5 0 013 18.5zM3 10h18",
    "star": "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z",
    "trash": "M4 7h16M10 11v6M14 11v6M5 7l1 13h12l1-13M9 7V4h6v3",
    "new": "M12 20h9M16.5 3.5a2.1 2.1 0 013 3L7 19l-4 1 1-4z",
    "sidebar": "M3 5h18v14H3zM9 5v14",
    "gear": ("M12 15a3 3 0 100-6 3 3 0 000 6zM19.4 15a1.7 1.7 0 00.3 1.8l.1.1a2 2 0 11-2.8 2.8l-.1-.1a1.7 1.7 0 00-1.8-.3 "
             "1.7 1.7 0 00-1 1.5V21a2 2 0 11-4 0v-.1a1.7 1.7 0 00-1.1-1.5 1.7 1.7 0 00-1.8.3l-.1.1a2 2 0 11-2.8-2.8l.1-.1"
             "a1.7 1.7 0 00.3-1.8 1.7 1.7 0 00-1.5-1H3a2 2 0 110-4h.1a1.7 1.7 0 001.5-1.1 1.7 1.7 0 00-.3-1.8l-.1-.1a2 2 0 "
             "112.8-2.8l.1.1a1.7 1.7 0 001.8.3H9a1.7 1.7 0 001-1.5V3a2 2 0 114 0v.1a1.7 1.7 0 001 1.5 1.7 1.7 0 001.8-.3l.1-.1"
             "a2 2 0 112.8 2.8l-.1.1a1.7 1.7 0 00-.3 1.8V9a1.7 1.7 0 001.5 1H21a2 2 0 110 4h-.1a1.7 1.7 0 00-1.5 1z"),
    "book": "M4 5a2 2 0 012-2h13v16H6a2 2 0 00-2 2zM4 19V5",
    "person": "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0",
    "clock": "M12 7v5l3 2M12 3a9 9 0 100 18 9 9 0 000-18z",
    "sun": "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4",
    "moon": "M20 14.5A8 8 0 019.5 4 8 8 0 1020 14.5z",
    "minus": "M5 12h14",
    "expand": "M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7",
    "close": "M6 6l12 12M18 6L6 18",
    "plus": "M12 5v14M5 12h14",
    "restore": "M3 12a9 9 0 109-9 9.7 9.7 0 00-6.7 2.7L3 8M3 3v5h5",
    "sort": "M4 6h16M7 12h10M10 18h4",
    "repeat": "M17 2l4 4-4 4M3 11V9a3 3 0 013-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 01-3 3H3",
    "chev_left": "M15 6l-6 6 6 6",
    "chev_right": "M9 6l6 6-6 6",
    "tag": "M20.6 13.4l-7.2 7.2a2 2 0 01-2.8 0L3 13V3h10l7.6 7.6a2 2 0 010 2.8zM7.5 7.5h.01",
    # 창 버튼·메뉴·환경설정·트레이에 쓰는 아이콘
    "cut": "M6 3a3 3 0 100 6 3 3 0 000-6zM6 15a3 3 0 100 6 3 3 0 000-6zM20 4L8.1 15.9M14.5 14.5L20 20M8.1 8.1L12 12",
    "cloud": "M17.5 19H9a7 7 0 116.71-9h1.79a4.5 4.5 0 110 9z",
    "palette": ("M12 2C6.5 2 2 6.5 2 12s4.5 10 10 10c.93 0 1.65-.75 1.65-1.69"
                " 0-.44-.18-.84-.44-1.12-.29-.29-.44-.65-.44-1.13a1.64 1.64 0 011.67-1.67h2a5.5 5.5 0 005.56-5.5C22 6 17.5"
                " 2 12 2zM7.5 11.5h.01M9.5 7.5h.01M14.5 7.5h.01M17.5 11h.01"),
    "keyboard": ("M4 5h16a2 2 0 012 2v10a2 2 0 01-2 2H4a2 2 0 01-2-2V7a2 2 0 012-2zM6 9h.01M10 9h.01M14 9h.01M18 9h.01M8"
                 " 12h.01M12 12h.01M16 12h.01M8 15.5h8"),
    "warning": "M10.3 4.3L2.8 17.3a2 2 0 001.7 3h15a2 2 0 001.7-3L13.7 4.3a2 2 0 00-3.4 0zM12 9.5v4M12 17h.01",
    "note": "M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8zM14 2v6h6M8 13h8M8 17h6",
    "stack": "M3 3h18v4H3zM3 10h18v4H3zM3 17h18v4H3z",
    "grid": "M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z",
    "language": "M12 3a9 9 0 100 18 9 9 0 000-18zM3 12h18M12 3a13 13 0 014 9 13 13 0 01-4 9 13 13 0 01-4-9 13 13 0 014-9z",
    "highlight": "M19 7l-4-4-7 7 4 4zM8 10l-4 4v4h4l4-4M11 21h10",
    "maximize": "M4 4h16v16H4z",
    "unmaximize": "M4 8h12v12H4zM8 8V4h12v12h-4",
    "power": "M12 2v10M18.4 6.6a9 9 0 11-12.8 0",
    "eye": "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7zM12 9a3 3 0 100 6 3 3 0 000-6z",
    "eye_off": ("M10.6 5.1A10 10 0 0112 5c6.5 0 10 7 10 7a13 13 0 01-2.5 3.4M6.6 6.6A13 13 0 002 12s3.5 7 10 7a9.7 9.7 0"
                " 005.4-1.6M9.9 9.9a3 3 0 004.2 4.2M3 3l18 18"),
    "panel_bottom": "M3 5h18v14H3zM3 14h18",
    "save": "M5 3h11l5 5v11a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2zM7 21v-7h10v7M7 3v5h8",
    "opacity": "M12 2.5l5.5 5.5a7.8 7.8 0 11-11 0z",
    "broom": "M14 4l6 6-10 10H8l-5-5zM9 9l6 6M10 20h11",
    "history": "M3 12a9 9 0 109-9 9.7 9.7 0 00-6.7 2.7L3 8M3 3v5h5M12 7v5l3 2",
    "markdown": "M3 18V6l5 6 5-6v12M18 6v12M15 15l3 3 3-3",
}
# 채워서 그리는 아이콘 (켜진 상태)
FILLED = {"pin_on", "star_on"}
PATHS["star_on"] = PATHS["star"]

_cache: Dict[Tuple[str, str, int, float], QIcon] = {}


def split_color(color: str) -> Tuple[str, float]:
    """'#AARRGGBB' · 'rgba(r, g, b, a)' · '#RRGGBB' → ('#rrggbb', 불투명도). SVG 는 앞의 두 꼴을 모릅니다."""
    text = color.strip()
    if text.startswith("rgba"):
        r, g, b, a = (float(v) for v in text[text.index("(") + 1:text.rindex(")")].split(","))
        return QColor(int(r), int(g), int(b)).name(), a
    c = QColor(text)
    return c.name(), c.alphaF()


def _svg(name: str, color: str, size: int = 16) -> bytes:
    d = PATHS.get(name, "")
    hex_color, alpha = split_color(color)
    fill = hex_color if name in FILLED else "none"
    # 작게 그릴수록 선을 굵게: 24칸 격자의 1.8 은 11px 에서 0.8px 이 되어 흐리게 뭉개짐
    base = 2.6 if size <= 12 else 2.2 if size <= 16 else 1.8
    width = f"{base * 1.8:.1f}" if name == "more" else f"{base:.1f}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{d}" fill="{fill}" stroke="{hex_color}" '
            f'opacity="{alpha:.3f}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/></svg>').encode()


def pixmap(name: str, color: str, size: int = 16) -> QPixmap:
    """이름(name)의 아이콘을 color 로, size×size 크기(논리 픽셀)로 그립니다. 고해상도 화면이면 그만큼 촘촘히."""
    app = QGuiApplication.instance()
    screen = QGuiApplication.primaryScreen() if app else None
    scale = max(1.0, float(screen.devicePixelRatio())) if screen else 1.0
    side = max(1, int(round(size * scale)))
    pm = QPixmap(side, side)
    pm.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(_svg(name, color, size)))
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, side, side))
    painter.end()
    pm.setDevicePixelRatio(scale)
    return pm


def icon(name: str, color: str, size: int = 16) -> QIcon:
    """pixmap 을 QIcon 으로. 같은 이름·색·크기는 한 번만 그립니다."""
    screen = QGuiApplication.primaryScreen() if QGuiApplication.instance() else None
    scale = float(screen.devicePixelRatio()) if screen else 1.0
    key = (name, color, size, scale)
    if key not in _cache:
        _cache[key] = QIcon(pixmap(name, color, size))
    return _cache[key]


def img_tag(name: str, color: str, size: int = 11) -> str:
    """글자 사이에 넣는 작은 아이콘 (QLabel 서식 글자용 <img>)."""
    pm = pixmap(name, color, size)
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pm.save(buf, "PNG")
    b64 = bytes(data.toBase64()).decode()
    return f'<img src="data:image/png;base64,{b64}" width="{size}" height="{size}" style="vertical-align:middle">'
