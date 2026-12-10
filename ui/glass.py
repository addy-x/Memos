"""iOS 디자인의 반투명 유리 창(빠른 검색 등).

Windows 에서는 창 뒤를 흐리게 비추는 아크릴 효과를 켜고, 그 위에 반투명한 색을 칠합니다.
Windows 설정의 '투명 효과'를 끈 사람(투명도 줄이기)에게는 불투명하게 칠해 글자가 또렷하게 보이게 합니다.
"""
import sys
from typing import Any

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen


def transparency_enabled() -> bool:
    """Windows 설정 > 개인 설정 > 색 > '투명 효과'. 읽지 못하면 켜진 것으로 봅니다."""
    if sys.platform != "win32":
        return True
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        value, _ = winreg.QueryValueEx(key, "EnableTransparency")
        winreg.CloseKey(key)
        return bool(value)
    except Exception:
        return True


def enable_blur(widget: Any, dark: bool) -> bool:
    """창 뒤를 흐리게 비추는 아크릴 효과를 켭니다. 켰으면 True. (Windows 10 1803+ / 11, 다른 OS 는 False)"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class ACCENT_POLICY(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                        ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

        class WINCOMPATTRDATA(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]

        hwnd = wintypes.HWND(int(widget.winId()))
        # 아크릴 바탕에 섞을 아주 옅은 색(AABBGGRR). 실제 색은 paint_glass 가 위에 칠합니다.
        tint = 0x10202020 if dark else 0x10F8F8F8
        accent = ACCENT_POLICY(4, 2, tint, 0)            # 4 = ACCENT_ENABLE_ACRYLICBLURBEHIND
        data = WINCOMPATTRDATA(19, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p), ctypes.sizeof(accent))
        ok = bool(ctypes.windll.user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data)))
        # Windows 11: 창 모서리를 시스템이 둥글게 (흐림이 네모 모서리로 새지 않게)
        corner = ctypes.c_int(2)                          # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
        return ok
    except Exception:
        return False


def disable_blur(widget: Any) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        from ctypes import wintypes

        class ACCENT_POLICY(ctypes.Structure):
            _fields_ = [("AccentState", ctypes.c_int), ("AccentFlags", ctypes.c_int),
                        ("GradientColor", ctypes.c_uint), ("AnimationId", ctypes.c_int)]

        class WINCOMPATTRDATA(ctypes.Structure):
            _fields_ = [("Attribute", ctypes.c_int), ("Data", ctypes.c_void_p), ("SizeOfData", ctypes.c_size_t)]

        accent = ACCENT_POLICY(0, 0, 0, 0)
        data = WINCOMPATTRDATA(19, ctypes.cast(ctypes.pointer(accent), ctypes.c_void_p), ctypes.sizeof(accent))
        ctypes.windll.user32.SetWindowCompositionAttribute(wintypes.HWND(int(widget.winId())), ctypes.byref(data))
    except Exception:
        pass


def fill_alpha(blurred: bool, transparent: bool) -> float:
    """유리 바탕색의 불투명도. 흐림이 있으면 많이 비치게, 없으면 살짝만, 투명 효과를 끈 사람은 불투명."""
    if not transparent:
        return 1.0
    return 0.72 if blurred else 0.90


def paint_glass(widget: Any, dark: bool, alpha: float, radius: float = 18) -> None:
    """둥근 유리판: 반투명 바탕 + 위쪽이 조금 밝은 가는 테두리."""
    painter = QPainter(widget)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(widget.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    fill = QColor(30, 30, 32) if dark else QColor(246, 246, 248)
    fill.setAlphaF(alpha)
    painter.fillPath(path, fill)
    edge = QColor(255, 255, 255, 34) if dark else QColor(0, 0, 0, 30)
    painter.setPen(QPen(edge, 1))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)
    painter.end()
