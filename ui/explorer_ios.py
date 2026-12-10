"""iOS 디자인의 메모 탐색기 배치: 폴더 사이드바 · 두 줄 목록 · 미리보기의 3단.

디자인 스타일이 iOS(컬러·흑백)이면
  - 폴더는 환경설정의 폴더 방식과 관계없이 왼쪽 사이드바로 보입니다. (제목 줄의 폴더 버튼으로 여닫기)
  - 목록은 줄마다 두 줄입니다. 윗줄은 제목, 아랫줄은 '언제 고쳤는지 · 본문 첫 줄'. 표의 머리줄과 수정일시 칸은 숨깁니다.
  - 미리보기는 목록 아래가 아니라 오른쪽 칸으로 옮기고, 그 위에 '메모 열기' 버튼을 둡니다.
Modern·Neo 로 돌아가면 원래 배치(미리보기는 목록 아래)로 되돌립니다.

미리보기 칸은 폴더 사이드바처럼 탐색기 '본래 영역' 옆에 덧붙는 영역으로 셉니다. (저장되는 창 크기·글자 크기 계산에서 뺌)
(MemoExplorerWindow 에 섞어 쓰는 부분)
"""
import datetime
from typing import Any, Dict, Optional

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem, QWidget

from ui import modern_style
from utils.text_utils import clean_plain_text

SUBTITLE_ROLE = Qt.ItemDataRole.UserRole + 1      # 목록 줄의 아랫줄 글자
WEEKDAYS = "월화수목금토일"


def when_text(updated_at: str, now: Optional[datetime.datetime] = None) -> str:
    """고친 때를 iOS 메모처럼: 오늘이면 시각, 어제면 '어제', 이번 주면 요일, 그보다 오래되면 날짜."""
    try:
        at = datetime.datetime.fromisoformat(updated_at)
    except (TypeError, ValueError):
        return ""
    now = now or datetime.datetime.now()
    days = (now.date() - at.date()).days
    if days <= 0:
        return f"{at.hour:02d}:{at.minute:02d}"
    if days == 1:
        return "어제"
    if days < 7:
        return WEEKDAYS[at.weekday()] + "요일"
    return f"{at.year % 100:02d}.{at.month:02d}.{at.day:02d}"


def subtitle(m: Dict[str, Any], now: Optional[datetime.datetime] = None) -> str:
    """목록 줄의 아랫줄: '고친 때 · 본문 첫 줄'. 암호 메모는 본문을 드러내지 않습니다."""
    when = when_text(m.get('updated_at', ''), now)
    first = ""
    if not (m.get('is_locked') or m.get('_locked') or m.get('_unreadable')):
        content = m.get('content', '')
        if isinstance(content, str):
            lines = [line.strip() for line in clean_plain_text(content).splitlines() if line.strip()]
            first = lines[0] if lines else ""
    else:
        first = "암호 메모"
    if not first:
        first = "추가 텍스트 없음"
    return f"{when}  {first}" if when else first


class TwoLineDelegate(QStyledItemDelegate):
    """'구분 / 제목' 칸을 두 줄로 그립니다. 아랫줄 글자(SUBTITLE_ROLE)가 없는 줄은 원래대로 그립니다."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Any) -> None:
        sub = index.data(SUBTITLE_ROLE)
        if not sub:
            super().paint(painter, option, index)
            return
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        title, icon = opt.text, opt.icon
        opt.text, opt.icon = "", type(opt.icon)()
        style = opt.widget.style() if opt.widget else None
        if style:
            style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)   # 선택 바탕만
        painter.save()
        rect = option.rect.adjusted(6, 0, -6, 0)
        x = rect.left()
        if not icon.isNull():
            side = 18
            icon.paint(painter, QRect(x, rect.center().y() - side // 2, side, side))
            x += side + 8
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        ink = opt.palette.highlightedText().color() if selected else opt.palette.text().color()
        muted = QColor(ink)
        muted.setAlphaF(0.55)
        half = rect.height() // 2
        title_font = QFont(opt.font)
        title_font.setBold(True)
        painter.setFont(title_font)
        painter.setPen(ink)
        width = rect.right() - x
        top = QRect(x, rect.top() + 4, width, half - 2)
        painter.drawText(top, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom),
                         painter.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight, width))
        sub_font = QFont(opt.font)
        sub_font.setPointSizeF(max(7.0, opt.font.pointSizeF() * 0.86))
        painter.setFont(sub_font)
        painter.setPen(muted)
        bottom = QRect(x, rect.top() + half + 2, width, half - 6)
        painter.drawText(bottom, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop),
                         painter.fontMetrics().elidedText(sub, Qt.TextElideMode.ElideRight, width))
        painter.restore()


class ExplorerIosMixin:
    """iOS 디자인일 때의 3단 배치."""

    PREVIEW_COLUMN_WIDTH = 340             # 오른쪽 미리보기 칸의 너비

    def is_three_columns(self) -> bool:
        return modern_style.is_ios(self.ui_manager.sync_manager.settings)

    def row_height(self) -> int:
        """목록 한 줄의 높이. iOS 는 두 줄이라 더 높습니다."""
        if self.is_three_columns():
            return max(52, int(self.ui_font_pt * 4.8))
        return max(38, int(self.ui_font_pt * 3.2))

    def preview_extra(self) -> int:
        """오른쪽 미리보기 칸으로 덧붙인 너비. (3단이 아니면 0)"""
        return getattr(self, '_preview_extra', 0)

    def apply_explorer_arrangement(self) -> None:
        """디자인 스타일에 맞게 미리보기 자리(아래 / 오른쪽 칸)와 목록 모양을 바꿉니다. 이미 그 배치면 아무것도 하지 않습니다."""
        three = self.is_three_columns()
        if three == getattr(self, '_three_columns', False):
            return
        self._three_columns = three
        box, outer, main = self.preview_box, self.bg.layout(), self._main_col
        if three:
            main.removeWidget(box)
            at = next(i for i in range(outer.count()) if outer.itemAt(i).layout() is main)
            outer.insertWidget(at + 1, box)
            box.setFixedWidth(self.PREVIEW_COLUMN_WIDTH)
        else:
            outer.removeWidget(box)
            box.setMinimumWidth(0)
            box.setMaximumWidth(16777215)
            main.insertWidget(self._preview_index, box, 1)
        self._show_preview(True if three else bool(self.ui_manager.sync_manager.settings.get('explorer_preview_open', True)))
        self._list_filler.setVisible(three)               # 3단에서는 목록 아래 남는 높이를 받아 버튼 줄을 바닥에 붙임
        self.btn_preview_fold.setEnabled(not three)
        self.btn_open_memo.setVisible(three)
        self.table.horizontalHeader().setVisible(not three)
        self.table.setColumnHidden(3, three)              # 수정일시는 아랫줄에
        extra = self.PREVIEW_COLUMN_WIDTH + self.SIDEBAR_GAP if three else 0
        delta = extra - self.preview_extra()
        self._preview_extra = extra
        self._grow_sideways(delta, to_left=False, stay_on_screen=True)
        self.apply_folder_ui_mode()
        self.shortcut_font_refresh()
        self.update_table()

    def open_previewed_memo(self) -> None:
        """미리보기에 보이는 메모를 메모 창으로 엽니다. (휴지통에서는 열지 않음)"""
        m = self._preview_memo()
        if m and not self.is_trash_mode and m.get('id'):
            self.ui_manager.show_specific_memo(m['id'])

    def style_ios_columns(self) -> None:
        """3단 배치에서 미리보기 칸과 '메모 열기' 버튼의 모양."""
        if not getattr(self, '_three_columns', False):
            self.btn_open_memo.setStyleSheet("")
            return
        c = modern_style.app_colors(self.ui_manager.sync_manager.settings)
        self.btn_open_memo.setStyleSheet(
            f"QPushButton {{ background: {c['strong']}; color: {c['on_strong']}; border: none; border-radius: 12px; "
            f"padding: 2px 12px; font-weight: 700; font-family: {modern_style.UI_FONT}; }} "
            f"QPushButton:hover {{ background: {modern_style.rgba(c['strong'], 0.85)}; }}")


def make_list_filler() -> QWidget:
    """3단 배치에서 목록 아래 남는 높이를 받는 빈 칸."""
    from PyQt6.QtWidgets import QSizePolicy
    filler = QWidget()
    filler.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
    filler.hide()
    return filler
