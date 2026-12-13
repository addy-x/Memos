"""iOS 디자인의 접은 메모: 오른쪽 가장자리를 끌어 너비를 바꾸는 얇은 자리.

접은 메모는 낮은 막대라 오른쪽 아래의 크기 조절 손잡이(QSizeGrip)가 펼치기 버튼을 덮습니다.
높이는 정해져 있어 너비만 바꾸면 되므로, 손잡이 대신 눈에 보이지 않는 가장자리를 씁니다.
"""
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget


class RolledEdge(QWidget):
    WIDTH = 6

    def __init__(self, memo_window: QWidget) -> None:
        super().__init__(memo_window)
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        self.setToolTip("끌어서 너비 바꾸기")
        self.hide()

    def place(self) -> None:
        w = self.parentWidget()
        self.setGeometry(w.width() - self.WIDTH, 0, self.WIDTH, w.height())
        self.raise_()

    def mousePressEvent(self, e: Any) -> None:
        handle = self.window().windowHandle()
        if e.button() == Qt.MouseButton.LeftButton and handle is not None:
            handle.startSystemResize(Qt.Edge.RightEdge)
        e.accept()                                       # 메모 끌어 옮기기로 넘어가지 않게
