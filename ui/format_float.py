"""iOS 디자인: 서식 캡슐을 본문 위에 띄웁니다.

배치에 한 줄로 끼워 두면 캡슐 양옆이 못 쓰는 자리가 되므로, 배치에서 빼서 본문 아래쪽에 얹습니다.
본문은 메모 끝까지 쓰고, 글은 캡슐 뒤로 지나갑니다. 마지막 줄까지 내리면 캡슐 위로 올라오도록 글 끝에 빈 자리를 둡니다.
글꼴 줄·찾기 줄이 열려 있을 때는 그 줄이 덮이지 않게 캡슐 자리를 비웁니다.
(MemoWindow 에 섞어 쓰는 부분)
"""
from PyQt6.QtCore import QEvent
from PyQt6.QtWidgets import QApplication, QPushButton


class FormatFloatMixin:
    """서식 캡슐 띄우기."""

    FLOAT_BOTTOM = 12                     # 캡슐 아래 빈 틈 (그림자가 잘리지 않을 만큼)
    FLOAT_ABOVE = 6                       # 캡슐과 그 위 글·줄 사이

    def _float_format_bar(self, floating: bool) -> None:
        """캡슐을 본문 위로 띄우거나(iOS), 본래의 줄로 되돌립니다(Modern·Neo)."""
        layout = self.content_container.layout()
        in_layout = layout.indexOf(self.fmt_widget) >= 0
        if floating and in_layout:
            layout.removeWidget(self.fmt_widget)
            for widget in (self.fmt_widget, self.sub_fmt_widget, self.search_bar, self.content_container):
                widget.installEventFilter(self)          # 두 번 걸어도 한 번만 걸림
            for button in self.fmt_widget.findChildren(QPushButton):
                button.installEventFilter(self)
        elif not floating and not in_layout:
            layout.addWidget(self.fmt_widget)
        self._format_floating = floating
        # 잠긴 메모는 본문 자리 전체가 암호 칸이라, 겹치지 않게 캡슐을 숨깁니다. (마크다운 보기도 서식 줄을 숨김)
        self.fmt_widget.setVisible(not self._markdown_on and not (floating and self.is_sealed()))
        self.text_edit.set_bottom_room(self._float_space() if floating else 0)
        layout.setContentsMargins(0, 0, 0, 0)
        self._place_format_bar()

    def _float_space(self) -> int:
        """본문 아래쪽에서 캡슐이 차지하는 높이."""
        return self.fmt_widget.sizeHint().height() + self.FLOAT_BOTTOM + self.FLOAT_ABOVE

    def _place_format_bar(self) -> None:
        if not getattr(self, '_format_floating', False):
            return
        box, bar = self.content_container, self.fmt_widget
        row_open = not (self.sub_fmt_widget.isHidden() and self.search_bar.isHidden())
        box.layout().setContentsMargins(0, 0, 0, self._float_space() if row_open else 0)
        bar.resize(bar.width(), bar.sizeHint().height())
        bar.move(max(0, (box.width() - bar.width()) // 2), box.height() - bar.height() - self.FLOAT_BOTTOM)
        bar.raise_()

    def format_bar_cover(self) -> int:
        """본문 보이는 자리의 아래쪽을 캡슐이 덮은 높이. (안 덮었으면 0)"""
        if not getattr(self, '_format_floating', False) or self.fmt_widget.isHidden():
            return 0
        view = self.text_edit.viewport()
        bottom = view.mapTo(self.content_container, view.rect().bottomLeft()).y() + 1
        return max(0, bottom - self.fmt_widget.y() + self.FLOAT_ABOVE)

    def _watch_format_bar(self, obj: object, event: QEvent) -> bool:
        """창의 eventFilter 에서 부릅니다. 크기나 글꼴·찾기 줄이 바뀌면 자리를 다시 잡고, 캡슐 위의 휠은 본문에 넘깁니다."""
        if not getattr(self, '_format_floating', False):
            return False
        kind = event.type()
        if (obj is self.content_container and kind == QEvent.Type.Resize) or (
                obj in (self.sub_fmt_widget, self.search_bar)
                and kind in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent)):
            self._place_format_bar()
        elif kind == QEvent.Type.Wheel and (obj is self.fmt_widget or self.fmt_widget.isAncestorOf(obj)):
            QApplication.sendEvent(self.text_edit.viewport(), event)
            return True
        return False
