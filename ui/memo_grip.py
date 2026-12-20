"""메모 창 오른쪽 아래의 크기 조절 손잡이.

Qt 기본 손잡이(QSizeGrip)는 크기 조절을 Windows 에 맡겨서, 창이 작업 표시줄 뒤까지 커질 수 있습니다.
여기서는 끄는 동안의 크기를 직접 정해, 메모가 있는 모니터의 작업 영역(작업 표시줄을 뺀 화면)을 넘지 않게 합니다.
"""
from typing import Any, Optional, Tuple

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtWidgets import QSizeGrip, QWidget


class DragResize:
    """끌기 시작한 지점을 기준으로 메모 창의 크기를 바꿉니다. (MemoGrip 과 RolledEdge 에 섞어 쓰는 부분)"""
    _from: Optional[Tuple[QPoint, int, int]] = None

    def mousePressEvent(self, e: Any) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            w = self.window()
            self._from = (e.globalPosition().toPoint(), w.width(), w.height())
        e.accept()                                       # 메모 끌어 옮기기로 넘어가지 않게

    def mouseMoveEvent(self, e: Any) -> None:
        if self._from is not None and e.buttons() & Qt.MouseButton.LeftButton:
            start, width, height = self._from
            moved = e.globalPosition().toPoint() - start
            self.window().drag_to_size(width + moved.x(), height + moved.y())
        e.accept()

    def mouseReleaseEvent(self, e: Any) -> None:
        if self._from is not None:
            self._from = None
            self.window().save_geometry_soon()
        e.accept()


class MemoGrip(DragResize, QSizeGrip):
    def __init__(self, memo_window: QWidget) -> None:
        super().__init__(memo_window)
