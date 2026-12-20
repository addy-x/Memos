"""iOS 탐색기 목록의 묶음 제목 (즐겨찾기 · 오늘 · 지난 7일 · 지난 30일 · 월별).

  ──────────────────────────────────────
  지난 7일  12                         ⌄      ← 줄 전체를 누르면 접히고 펼쳐짐
   주말 장보기
   오후 2:14  우유 …

 - SectionHead : 제목 한 줄. 메모 제목(10.5pt)보다 한 단계 큰 굵은 글자, 옆에 개수, 오른쪽에 접기 화살표.
 - SectionList : 묶음을 접고 펼치는 목록. 스크롤하면 지금 묶음의 제목이 위에 붙어 있고, 다음 제목이 밀어냅니다.

접고 펼치는 움직임은 줄 높이를 조금씩 바꾸는 대신, 접기 전과 접은 뒤의 화면을 찍어 그 사이를 그립니다.
메모가 수백 개여도 매 장면마다 줄을 다시 놓지 않으므로 버벅이지 않습니다.
윈도우 설정에서 '애니메이션 효과'를 꺼 두었으면 움직임 없이 바로 바뀝니다.
"""
import ctypes
import sys
from typing import Any, Callable, List, Optional, Set

from PyQt6.QtCore import QEasingCurve, QPoint, QRect, QSize, Qt, QVariantAnimation
from PyQt6.QtGui import QColor, QPainter, QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QWidget

from ui import ios_icons

KIND_ROLE = Qt.ItemDataRole.UserRole + 1         # 묶음 제목 줄이면 "head"
GROUP_ROLE = Qt.ItemDataRole.UserRole + 3        # 그 줄이 든 묶음의 이름
HEAD_H = 44                                      # 누르기 좋은 높이
CHEVRON = 16
FOLD_MS = 240


def motion_allowed() -> bool:
    """윈도우의 '애니메이션 효과'가 켜져 있는지. (알 수 없으면 켜진 것으로)"""
    if sys.platform != "win32":
        return True
    on = ctypes.c_int(1)
    spi_get_client_area_animation = 0x1042
    ok = ctypes.windll.user32.SystemParametersInfoW(spi_get_client_area_animation, 0, ctypes.byref(on), 0)
    return bool(on.value) if ok else True


def draw_chevron(p: QPainter, mark: QPixmap, right: int, middle: float, openness: float) -> None:
    """접기 화살표. openness 1 은 펼침(⌄), 0 은 접힘(›), 그 사이는 돌아가는 중."""
    p.save()
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    p.translate(right - CHEVRON / 2, middle)
    p.rotate(-90 * (1 - openness))
    p.drawPixmap(QPoint(-CHEVRON // 2, -CHEVRON // 2), mark)
    p.restore()


class SectionHead(QWidget):
    """묶음 제목 한 줄. 목록 안의 줄로도, 위에 붙는 줄(stuck)로도 씁니다."""

    PAD = 12                                     # 메모 줄의 안쪽 여백과 같게: 제목이 메모 글자와 한 줄로 맞음

    def __init__(self, style: "SectionStyle", stuck: bool = False) -> None:
        super().__init__()
        self.stuck, self.group = stuck, ""
        self.closed = self.foldable = self.hover = False
        self.show_chevron = True
        # 글자를 큰 화면 배율에서도 그대로 두려고 QLabel 을 씀 (누르는 일은 목록이 받음)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(self.PAD, 1, self.PAD + CHEVRON + 8, 0)
        lay.setSpacing(8)
        self.title, self.count = QLabel(), QLabel()
        for label in (self.title, self.count):
            label.setTextFormat(Qt.TextFormat.PlainText)
            lay.addWidget(label, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addStretch(1)
        self.restyle(style)

    def restyle(self, style: "SectionStyle") -> None:
        self.look = style
        self.title.setStyleSheet(f"color: {style.ink}; font-size: 13pt; font-weight: 700;")
        self.count.setStyleSheet(f"color: {style.muted}; font-size: 10.5pt; font-weight: 500;")
        self.mark = ios_icons.pixmap("down", style.muted, CHEVRON)
        self.update()

    def describe(self, group: str, count: int, closed: bool, foldable: bool) -> None:
        self.group, self.closed, self.foldable = group, closed, foldable
        self.title.setText(group)
        self.count.setText(str(count))
        self.update()

    def set_hover(self, on: bool) -> None:
        if on != self.hover:
            self.hover = on
            self.update()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        if self.stuck:
            p.fillRect(self.rect(), self.look.card)          # 뒤로 지나가는 메모가 비치지 않게
        if self.hover and self.foldable:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.look.hover)
            p.drawRoundedRect(self.rect().adjusted(0, 4, 0, -3), 10, 10)
        # 구분선은 제목 위에. 위에 붙어 있는 동안에는 지나가는 메모와 나뉘게 아래에.
        p.fillRect(QRect(0 if self.stuck else self.PAD, self.height() - 1 if self.stuck else 0,
                         self.width() - (0 if self.stuck else 2 * self.PAD), 1), self.look.line)
        if self.foldable and self.show_chevron:
            draw_chevron(p, self.mark, self.width() - self.PAD, self.height() / 2, 0.0 if self.closed else 1.0)


class SectionStyle:
    """묶음 제목의 색."""

    def __init__(self, ink: str, muted: str, card: str, line: QColor, hover: QColor) -> None:
        self.ink, self.muted, self.card, self.line, self.hover = ink, muted, QColor(card), line, hover

    @classmethod
    def of(cls, ink: str, muted: str, card: str) -> "SectionStyle":
        def faint(alpha: float) -> QColor:
            c = QColor(ink)
            c.setAlphaF(alpha)
            return c
        return cls(ink, muted, card, faint(0.14), faint(0.05))


class _FoldMovie(QWidget):
    """접고 펼치는 동안 목록 위에 덮는 그림. wide(펼친 화면)와 slim(접은 화면) 사이를 그립니다."""

    def __init__(self, parent: QWidget, area: QRect, look: SectionStyle, mark: QPixmap,
                 wide: QPixmap, slim: QPixmap, wide_y: int, slim_y: int, body: int) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.look, self.mark, self.wide, self.slim = look, mark, wide, slim
        self.wide_y, self.slim_y, self.body = wide_y, slim_y, body
        self.openness = 0.0
        self.setGeometry(area)

    def set_openness(self, value: float) -> None:
        self.openness = value
        self.update()

    def _strip(self, p: QPainter, shot: QPixmap, top: int, height: float, at: float) -> None:
        """shot 의 top 부터 height 만큼을 at 높이에 그립니다."""
        p.save()
        p.setClipRect(QRect(0, round(at), self.width(), max(0, round(height))))
        p.drawPixmap(QPoint(0, round(at) - top), shot)
        p.restore()

    def paintEvent(self, event: Any) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), self.look.card)
        head = self.slim_y + (self.wide_y - self.slim_y) * self.openness
        # 제목까지의 윗부분: 제목이 더 아래에 있는 쪽 화면을 써야 위가 비지 않음
        shot, y = (self.slim, self.slim_y) if self.slim_y > self.wide_y else (self.wide, self.wide_y)
        self._strip(p, shot, y - round(head), head + HEAD_H, 0)
        shown = self.body * self.openness
        below = head + HEAD_H
        p.setOpacity(self.openness)
        self._strip(p, self.wide, self.wide_y + HEAD_H, shown, below)
        p.setOpacity(1.0)
        self._strip(p, self.slim, self.slim_y + HEAD_H, self.height() - below - shown, below + shown)
        draw_chevron(p, self.mark, self.width() - SectionHead.PAD, head + HEAD_H / 2, self.openness)


class SectionList(QListWidget):
    """묶음을 접고 펼 수 있는 목록. 접은 묶음의 이름을 기억하는 일은 on_fold 를 받는 쪽이 합니다."""

    def __init__(self, on_fold: Callable[[str, bool], None]) -> None:
        super().__init__()
        self._on_fold = on_fold
        self.look = SectionStyle.of("#000000", "#666666", "#FFFFFF")
        self.closed: Set[str] = set()
        self.foldable = True
        self._heads: List[QListWidgetItem] = []
        self._pressed: Optional[str] = None
        self._movie: Optional[_FoldMovie] = None
        self._anim: Optional[QVariantAnimation] = None
        self.setResizeMode(QListWidget.ResizeMode.Adjust)     # 폭이 바뀌면 줄과 제목도 바로 맞춤 (안 하면 오른쪽이 잘림)
        self.setMouseTracking(True)
        self.stuck = SectionHead(self.look, stuck=True)
        self.stuck.setParent(self)               # viewport 의 자식이면 스크롤할 때 함께 밀려 올라감
        self.stuck.hide()
        self.verticalScrollBar().valueChanged.connect(lambda _: self._place_stuck())
        self.verticalScrollBar().rangeChanged.connect(lambda *_: self._place_stuck())

    # ── 채우기 ───────────────────────────────────────────────────────────────
    def restyle(self, look: SectionStyle) -> None:
        self.stop_motion()
        self.look = look
        self.stuck.restyle(look)
        for item in self._heads:
            self._head(item).restyle(look)

    def start(self, closed: Set[str], foldable: bool) -> None:
        """새로 채우기 전에 비웁니다. foldable 이 아니면(검색 중) 접은 묶음도 모두 펼쳐 보입니다."""
        self.stop_motion()
        self.clear()
        self._heads = []
        self._pressed = None
        self.foldable = foldable
        self.closed = set(closed) if foldable else set()

    def add_head(self, group: str, count: int) -> None:
        item = QListWidgetItem()
        item.setFlags(Qt.ItemFlag.NoItemFlags)                # 고를 수 없고, 방향키로도 건너뜀
        item.setData(KIND_ROLE, "head")
        item.setData(GROUP_ROLE, group)
        item.setSizeHint(QSize(0, HEAD_H))
        self.addItem(item)
        head = SectionHead(self.look)
        head.describe(group, count, group in self.closed, self.foldable)
        self.setItemWidget(item, head)
        self._heads.append(item)
        self._speak(item)

    def add_row(self, item: QListWidgetItem, row: QWidget, group: Optional[str]) -> None:
        item.setData(GROUP_ROLE, group)
        self.addItem(item)
        self.setItemWidget(item, row)
        item.setHidden(group in self.closed)

    def _head(self, item: QListWidgetItem) -> SectionHead:
        return self.itemWidget(item)

    def _speak(self, item: QListWidgetItem) -> None:
        """화면 읽기 프로그램이 읽을 글."""
        head = self._head(item)
        state = "" if not self.foldable else ", 접힘" if head.closed else ", 펼쳐짐"
        item.setData(Qt.ItemDataRole.AccessibleTextRole, f"{head.group}, 메모 {head.count.text()}개{state}")

    # ── 접고 펼치기 ──────────────────────────────────────────────────────────
    def toggle(self, group: str) -> None:
        item = next((h for h in self._heads if h.data(GROUP_ROLE) == group), None)
        if item is None or not self.foldable:
            return
        self.stop_motion()
        closing = group not in self.closed
        animate = self.isVisible() and motion_allowed()
        before, before_y, body_end = self._shot(item) if animate else (None, 0, 0)
        top = self.visualItemRect(item).top()

        (self.closed.add if closing else self.closed.discard)(group)
        for i in range(self.row(item) + 1, self.count()):
            row = self.item(i)
            if row.data(GROUP_ROLE) != group:
                break
            row.setHidden(closing)
        head = self._head(item)
        head.describe(group, int(head.count.text()), closing, True)
        self._speak(item)
        self.doItemsLayout()
        if closing and top < 0:                  # 위에 붙은 제목을 눌러 접으면 그 제목이 맨 위에 남게
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() + self.visualItemRect(item).top())
        self._place_stuck()
        self._on_fold(group, closing)
        if not animate:
            return
        after, after_y, after_end = self._shot(item)
        wide, slim = (before, after) if closing else (after, before)
        wide_y, slim_y = (before_y, after_y) if closing else (after_y, before_y)
        end = body_end if closing else after_end
        height = self.viewport().height()
        body = max(0, min(end, height) - wide_y - HEAD_H)
        self._movie = _FoldMovie(self, self.viewport().geometry(), self.look, head.mark, wide, slim, wide_y, slim_y, body)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(FOLD_MS)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.setStartValue(1.0 if closing else 0.0)
        self._anim.setEndValue(0.0 if closing else 1.0)
        self._anim.valueChanged.connect(self._movie.set_openness)
        self._anim.finished.connect(self.stop_motion)
        self._movie.set_openness(self._anim.startValue())
        self._movie.show()
        self._movie.raise_()
        self._anim.start()

    def stop_motion(self) -> None:
        """움직이는 중이면 바로 끝난 모습으로."""
        anim, movie, self._anim, self._movie = self._anim, self._movie, None, None
        if anim is not None:
            anim.stop()
            anim.deleteLater()
        if movie is not None:
            movie.hide()
            movie.deleteLater()

    def _shot(self, item: QListWidgetItem) -> tuple:
        """지금 화면 그림, 그 안에서 제목의 높이, 묶음의 마지막 줄이 끝나는 높이. (돌아가는 화살표는 빼고 찍음)"""
        head, group = self._head(item), item.data(GROUP_ROLE)
        y = self.visualItemRect(item).top()
        if self.stuck.isVisible() and self.stuck.group == group:
            y = self.stuck.y()
        end = y + HEAD_H
        for i in range(self.row(item) + 1, self.count()):
            if self.item(i).data(GROUP_ROLE) != group:
                break
            if not self.item(i).isHidden():
                end = self.visualItemRect(self.item(i)).bottom() + 1
        shown = [head] + ([self.stuck] if self.stuck.group == group else [])
        for h in shown:
            h.show_chevron = False
        shot = self.grab(self.viewport().geometry())
        for h in shown:
            h.show_chevron = True
        return shot, y, end

    # ── 위에 붙는 제목 ───────────────────────────────────────────────────────
    def _place_stuck(self) -> None:
        """맨 위를 지나간 마지막 제목을 위에 붙입니다. 다음 제목이 올라오면 그만큼 밀려 올라갑니다."""
        current = following = None
        for item in self._heads:
            top = self.visualItemRect(item).top()
            if top < 0:
                current = item
            else:
                following = top
                break
        if current is None:
            self.stuck.hide()
            return
        head = self._head(current)
        self.stuck.describe(head.group, int(head.count.text()), head.closed, head.foldable)
        area = self.viewport().geometry()
        y = min(0, following - HEAD_H) if following is not None else 0
        self.stuck.setGeometry(area.x(), area.y() + y, area.width(), HEAD_H)
        self.stuck.show()

    def resizeEvent(self, event: Any) -> None:
        self.stop_motion()
        super().resizeEvent(event)
        self._place_stuck()

    def scrollTo(self, index: Any, hint: Any = QListWidget.ScrollHint.EnsureVisible) -> None:
        """방향키로 올라갈 때 고른 메모가 위에 붙은 제목 뒤에 숨지 않게."""
        super().scrollTo(index, hint)
        top = self.visualRect(index).top()
        if self._heads and not self.isRowHidden(index.row()) and 0 <= top < HEAD_H:
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() - (HEAD_H - top))

    # ── 누르기 ───────────────────────────────────────────────────────────────
    def group_at(self, pos: QPoint) -> Optional[str]:
        """그 자리에 있는 묶음 제목의 이름. 제목이 아니면 None."""
        if self.stuck.isVisible() and pos.y() < self.stuck.geometry().bottom() + 1 - self.viewport().y():
            return self.stuck.group
        item = self.itemAt(pos)
        return item.data(GROUP_ROLE) if item is not None and item.data(KIND_ROLE) == "head" else None

    def mousePressEvent(self, event: Any) -> None:
        self._pressed = self.group_at(event.position().toPoint())
        if self._pressed is None:
            super().mousePressEvent(event)

    def mouseReleaseEvent(self, event: Any) -> None:
        pressed, self._pressed = self._pressed, None
        if pressed is None:
            super().mouseReleaseEvent(event)
        elif event.button() == Qt.MouseButton.LeftButton and self.group_at(event.position().toPoint()) == pressed:
            self.toggle(pressed)

    def mouseDoubleClickEvent(self, event: Any) -> None:
        self._pressed = self.group_at(event.position().toPoint())        # 빠르게 두 번 누르면 접었다 펼치기
        if self._pressed is None:
            super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event: Any) -> None:
        if self._pressed is None:
            self._hover(self.group_at(event.position().toPoint()))
            super().mouseMoveEvent(event)

    def leaveEvent(self, event: Any) -> None:
        self._hover(None)
        super().leaveEvent(event)

    def _hover(self, group: Optional[str]) -> None:
        for item in self._heads:
            self._head(item).set_hover(item.data(GROUP_ROLE) == group)
        self.stuck.set_hover(self.stuck.group == group)
        if group is not None and self.foldable:
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.viewport().unsetCursor()

    def keyPressEvent(self, event: Any) -> None:
        """← 는 고른 메모의 묶음을 접고 → 는 펼칩니다. 접힌 묶음에서 ↑↓ 는 바깥의 가까운 메모로 갑니다."""
        item, key = self.currentItem(), event.key()
        group = item.data(GROUP_ROLE) if item is not None else None
        if group and key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            if (key == Qt.Key.Key_Left) != (group in self.closed):
                self.toggle(group)
            return
        if item is not None and item.isHidden() and key in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            step = 1 if key == Qt.Key.Key_Down else -1
            i = self.row(item) + step
            while 0 <= i < self.count():
                other = self.item(i)
                if not other.isHidden() and other.data(KIND_ROLE) != "head":
                    self.setCurrentItem(other)
                    break
                i += step
            return
        super().keyPressEvent(event)
