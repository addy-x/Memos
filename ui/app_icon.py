"""색 테마를 따라가는 앱 아이콘. 작업표시줄과 Alt+Tab 에 쓰고, 환경설정에서 고르면 트레이에도 씁니다.

바탕은 테마의 카드 색(라이트는 흰색, 다크는 검정 계열), 메모장은 테마의 강조색입니다.
작은 크기에서도 알아보게 글자 없이 채운 도형 몇 개로만 그립니다. 트레이의 기본 아이콘은 icons/memo.ico 입니다.
"""
from typing import Any, Dict

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from ui import modern_style
from ui.themes import app_palette

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)      # 작업표시줄은 화면 배율에 따라 24~48 을 씀


def draw(size: int, tile: str, mark: str, dark: bool) -> QPixmap:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    def box(x: float, y: float, w: float, h: float, radius: float) -> None:
        """32칸 모눈의 네모. 가장자리가 흐려지지 않게 실제 픽셀에 맞춥니다."""
        u = size / 32
        left, top, right, bottom = round(x * u), round(y * u), round((x + w) * u), round((y + h) * u)
        p.drawRoundedRect(QRectF(left, top, max(1, right - left), max(1, bottom - top)), radius * u, radius * u)

    edge = max(1.0, size / 64)
    p.setPen(QPen(QColor(255, 255, 255, 56) if dark else QColor(0, 0, 0, 36), edge))
    p.setBrush(QColor(tile))
    half = edge / 2
    p.drawRoundedRect(QRectF(half, half, size - edge, size - edge), size * 0.225, size * 0.225)

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(mark))
    box(7, 8, 18, 18, 3.5)                          # 종이
    p.setBrush(QColor(tile))
    for x in (10, 18):
        box(x, 4, 4, 8, 2)                          # 고리 둘레의 틈
    box(11, 15, 10, 2, 1)                           # 글 두 줄
    box(11, 20, 10, 2, 1)
    p.setBrush(QColor(mark))
    for x in (11, 19):
        box(x, 5, 2, 6, 1)                          # 고리
    p.end()
    return pix


def for_settings(settings: Dict[str, Any]) -> QIcon:
    pal, dark = app_palette(settings)
    mark = modern_style.app_colors(settings)
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(draw(size, pal["card"], mark["ink"] if mark["neo"] else mark["accent_icon"], dark))
    return icon
