"""iOS 디자인의 메모 탐색기 화면 (왼쪽에 사이드바, 오른쪽에 목록과 그 아래 미리보기).

  ┌ 창 줄: 고정 · 환경설정 · 라이트/다크 ── (알림 글) ── 미리보기 켜고 끄기 │ ─ □ ✕ ┐
  ├ 사이드바 ─────┬ 목록 ─────────────────────────────────────────┤
  │ [ 찾기       ] │ 전체 메모  메모 128개                    </>  ✎ │
  │ 전체 메모  128 │ [ 검색                                       ] │
  │ 폴더         ⌄ │ (   최근 수정   |     제목     |     폴더     ) │
  │  개인       41 │  주말 장보기                               2/5 │
  │ 태그         ⌄ │  오후 2:14 우유 …                              │
  │  마트        3 ├ 미리보기 ─────────────────────────────────────┤
  │  회의        8 │ 2026년 12월 10일 · 개인   ☆  🔔  ⋯  [메모 열기] │
  │                │ 주말 장보기                                    │
  │ 휴지통       5 │ ◉ 우유 2팩   ○ 두부 · 대파                     │
  └───────────────┴───────────────────────────────────────────────┘

디자인 스타일이 iOS(컬러·흑백)일 때 탐색기의 원래 화면(표·버튼 줄) 대신 이 화면을 보여 줍니다.
목록을 거르고 읽는 일(폴더·검색·휴지통)과 메모에 하는 일(삭제·즐겨찾기·알림·이름 바꾸기 등)은
탐색기(MemoExplorerWindow)의 것을 그대로 부릅니다. 이 파일은 보여 주는 모양과 고르는 방법만 다룹니다.
"""
import datetime
import html
from collections import Counter
from typing import Any, Callable, Dict, List, Optional, Set

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QTextBlockFormat, QTextCursor
from PyQt6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QMenu, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from core import folders, reminders
from ui import checklist, modern_style
from ui.check_marks import CheckEdit
from ui import ios_icons, ios_menu
from ui.ios_sections import SectionList, SectionStyle
from utils.text_utils import clean_plain_text, extract_hashtags

WEEKDAYS = "월화수목금토일"
MEMO_ROLE = Qt.ItemDataRole.UserRole
FOLD_ROLE = Qt.ItemDataRole.UserRole + 2     # 하위 폴더를 접고 펼칠 수 있는 줄


def _clock(at: datetime.datetime) -> str:
    return f"{'오전' if at.hour < 12 else '오후'} {(at.hour % 12) or 12}:{at.minute:02d}"


def _parse(value: str) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.fromisoformat(value) if value else None
    except (TypeError, ValueError):
        return None


def when_short(m: Dict[str, Any], now: datetime.datetime) -> str:
    """목록 줄의 시각: 오늘은 '오후 2:14', 어제는 '어제', 이번 주는 '월요일', 그 전은 '26.11.28'."""
    at = _parse(m.get('updated_at', ''))
    if at is None:
        return ""
    days = (now.date() - at.date()).days
    if days <= 0:
        return _clock(at)
    if days == 1:
        return "어제"
    if days < 7:
        return WEEKDAYS[at.weekday()] + "요일"
    return f"{at.year % 100:02d}.{at.month:02d}.{at.day:02d}"


def group_of(m: Dict[str, Any], now: datetime.datetime) -> str:
    """목록을 묶는 머리말. 즐겨찾기는 맨 위, 나머지는 고친 날짜로."""
    if m.get('is_favorite'):
        return "즐겨찾기"
    at = _parse(m.get('updated_at', ''))
    if at is None:
        return "이전"
    days = (now.date() - at.date()).days
    if days <= 0:
        return "오늘"
    if days == 1:
        return "어제"
    if days < 7:
        return "지난 7일"
    if days < 30:
        return "지난 30일"
    return f"{at.year}년 {at.month}월" if at.year == now.year else f"{at.year}년"


def sealed(m: Dict[str, Any]) -> bool:
    return bool(m.get('is_locked') or m.get('_locked') or m.get('_unreadable'))


def first_lines(m: Dict[str, Any]) -> str:
    """목록 줄의 둘째 줄: 본문 앞부분을 한 줄로. (암호 메모는 '잠긴 메모')"""
    if sealed(m):
        return "잠긴 메모"
    content = m.get('content', '')
    if not isinstance(content, str):
        return ""
    lines = [line.strip().lstrip("☐☑").strip() for line in clean_plain_text(content).splitlines() if line.strip()]
    title = str(m.get('title', '')).strip()
    if lines and lines[0] == title:
        lines = lines[1:]
    return " · ".join(lines[:4]) or "추가 텍스트 없음"


class _Nav(QListWidget):
    """왼쪽 목록. 하위 폴더가 있는 줄의 오른쪽 끝 ⌄ 를 누르면 고르지 않고 접거나 펼치기만 합니다."""

    FOLD_W = 34                   # ⌄ 를 누를 수 있는 너비

    def __init__(self, toggle: Callable[[str], None]) -> None:
        super().__init__()
        self._toggle = toggle
        self._folding = False

    def mousePressEvent(self, event: Any) -> None:
        at = event.position().toPoint()
        item = self.itemAt(at)
        self._folding = bool(event.button() == Qt.MouseButton.LeftButton and item and item.data(FOLD_ROLE)
                             and at.x() >= self.viewport().width() - self.FOLD_W)
        if self._folding:
            self._toggle(item.data(MEMO_ROLE)[len("folder:"):])
        else:
            super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: Any) -> None:
        self.mousePressEvent(event)                                  # 빠르게 두 번 눌러도 접었다 펼치기

    def mouseMoveEvent(self, event: Any) -> None:
        if not self._folding:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: Any) -> None:
        if self._folding:
            self._folding = False
        else:
            super().mouseReleaseEvent(event)


class _Row(QWidget):
    """목록의 메모 한 줄: 제목(+표시) · 진행 / 시각 + 본문 앞부분 / 폴더 · 알림."""

    def __init__(self, m: Dict[str, Any], now: datetime.datetime, colors: Dict[str, Any]) -> None:
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        ink, muted = colors["ink"], modern_style.rgba(colors["ink"], 0.55)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(6)
        title = str(m.get('title', '')).strip() or "(제목 없음)"
        marks = (" " + ios_icons.img_tag("code", muted, 12) if m.get('is_code_memo') else "") + \
                (" " + ios_icons.img_tag("lock", muted, 12) if sealed(m) else "")
        t = QLabel(_esc(title) + marks)
        t.setTextFormat(Qt.TextFormat.RichText)
        t.setStyleSheet(f"color: {ink}; font-weight: 700; font-size: 10.5pt;")
        top.addWidget(t, 1)
        content = m.get('content', '')
        if isinstance(content, str) and not sealed(m) and checklist.has_boxes(content):
            done, total = checklist.progress(clean_plain_text(content))
            label = f"{done}/{total}" if total else ""
            if label:
                p = QLabel(label)
                p.setObjectName("Pill")                  # 둥근 알약: 모양은 화면 스타일시트(QLabel#Pill)
                p.setFixedHeight(20)
                top.addWidget(p, 0, Qt.AlignmentFlag.AlignVCenter)
        lay.addLayout(top)
        when = when_short(m, now)
        second = QLabel(f"<b>{when}</b>&nbsp;&nbsp;<span style='color:{muted}'>{_esc(first_lines(m))}</span>")
        second.setStyleSheet(f"color: {ink}; font-size: 9pt;")
        second.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(second)
        bits = []
        folder = folders.folder_of(m)
        bits.append(ios_icons.img_tag("folder", muted, 11) + "&nbsp;" + _esc(folder or "미분류"))
        rem = reminders.describe(m.get('reminder'))
        if rem:
            bits.append(ios_icons.img_tag("bell", muted, 11) + "&nbsp;" + _esc(rem))
        third = QLabel("&nbsp;·&nbsp;".join(bits))
        third.setTextFormat(Qt.TextFormat.RichText)
        third.setStyleSheet(f"color: {muted}; font-size: 8.5pt;")
        lay.addWidget(third)
        for label in (t, second, third):                 # 긴 글은 칸 너비에서 잘림 (진행 표시는 그대로)
            label.setMinimumWidth(0)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class _Chips(QWidget):
    """미리보기 아래의 태그 칩들. 자리가 모자라면 다음 줄로 넘깁니다. (칩 모양은 화면 스타일시트의 QLabel#Chip)"""

    CHIP_H, GAP = 22, 6

    def __init__(self) -> None:
        super().__init__()
        self.chips: List[QLabel] = []

    def set_tags(self, tags: List[str]) -> None:
        for chip in self.chips:
            chip.hide()
            chip.deleteLater()
        self.chips = []
        for tag in tags:
            chip = QLabel("#" + tag, self)
            chip.setObjectName("Chip")
            chip.show()
            self.chips.append(chip)
        self.setVisible(bool(tags))
        self._flow()

    def _flow(self) -> None:
        x = y = 0
        for chip in self.chips:
            chip.ensurePolished()
            w = min(chip.sizeHint().width(), self.width())
            if x and x + w > self.width():
                x, y = 0, y + self.CHIP_H + self.GAP
            chip.setGeometry(x, y, w, self.CHIP_H)
            x += w + self.GAP
        self.setFixedHeight(y + self.CHIP_H)

    def resizeEvent(self, e: Any) -> None:
        super().resizeEvent(e)
        self._flow()


class IosExplorerView(QFrame):
    """탐색기 안에 들어가는 iOS 화면."""

    SIDEBAR_W = 230
    LIST_MIN_H, PREVIEW_MIN_H = 200, 155      # 낮은 창에서 목록(머리·검색·정렬)과 미리보기가 적어도 갖는 높이
    STRIP_H = 40

    def __init__(self, ex: Any) -> None:
        super().__init__()
        self.ex = ex
        self.setObjectName("IosExplorer")
        self.scope = "all"            # all / fav / reminder / tag
        self.tag = ""
        self._tag_cache: Dict[str, List[str]] = {}       # 본문 → 태그. 본문이 그대로면 다시 찾지 않음
        self.sort = "updated"         # updated / title / folder
        self.memo: Optional[Dict[str, Any]] = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_strip())
        columns = QHBoxLayout()
        columns.setSpacing(0)
        self.list_col, self.preview_col = self._build_list(), self._build_preview()
        columns.addWidget(self._build_sidebar())
        right = QVBoxLayout()                            # 목록 아래에서 미리보기가 열림: 사이드바와 목록의 자리·너비는 그대로
        right.setSpacing(0)
        right.addWidget(self.list_col, 1)
        right.addWidget(self.preview_col)
        columns.addLayout(right, 1)
        outer.addLayout(columns, 1)

    # ── 만들기 ───────────────────────────────────────────────────────────────
    def _small(self, text: str, tip: str, slot: Any, name: str = "Round") -> QPushButton:
        b = QPushButton(text)
        b.setObjectName(name)
        b.setToolTip(tip)
        b.setFixedSize(30, 30)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _build_strip(self) -> QWidget:
        """창 맨 위의 얇은 줄. 빈 곳을 끌면 창이 움직이고, 두 번 누르면 최대화합니다."""
        strip = QFrame()
        strip.setObjectName("IosStrip")
        strip.setFixedHeight(self.STRIP_H)
        lay = QHBoxLayout(strip)
        lay.setContentsMargins(10, 0, 8, 0)
        lay.setSpacing(2)
        ex = self.ex
        self.btn_pin = self._small("", "항상 위에 고정", ex.toggle_explorer_pin, "Strip")
        self.btn_gear = self._small("", "환경설정 (다시 누르면 닫힘)", ex.ui_manager.toggle_settings, "Strip")
        self.btn_theme = self._small("", "다크 모드로", ex.toggle_app_theme, "Strip")
        self.notice = QLabel("")                         # 탐색기의 알림 글(토스트)이 잠깐 나오는 자리
        self.notice.setObjectName("Muted")
        self.notice.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.notice.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.btn_preview = self._small("", "미리보기 숨기기", ex.toggle_ios_preview, "Strip")
        self.btn_win_min = self._small("", "최소화", ex.showMinimized, "Strip")
        self.btn_win_max = self._small("", "최대화", ex.toggle_maximize, "Strip")
        self.btn_win_close = self._small("", "닫기", ex.close, "Strip")
        lay.addWidget(self.btn_pin)
        lay.addWidget(self.btn_gear)
        lay.addWidget(self.btn_theme)
        lay.addWidget(self.notice, 1)
        lay.addWidget(self.btn_preview)
        lay.addSpacing(10)
        for b in (self.btn_win_min, self.btn_win_max, self.btn_win_close):
            lay.addWidget(b)
        return strip

    def mouseDoubleClickEvent(self, e: Any) -> None:
        if e.button() == Qt.MouseButton.LeftButton and e.position().y() < self.STRIP_H:
            self.ex.toggle_maximize()
            return
        super().mouseDoubleClickEvent(e)

    def show_preview(self, opening: bool) -> None:
        """미리보기 칸을 보이거나 숨깁니다. 창 크기는 그대로이고, 숨기면 목록이 그 자리까지 길어집니다."""
        self.preview_col.setVisible(opening)
        self._fit_preview()
        self.btn_preview.setToolTip("미리보기 숨기기" if opening else "미리보기 보기")
        if opening and self.list.currentItem() is not None:         # 줄어든 목록에서도 고른 메모가 보이게
            self.layout().activate()
            self.list.scrollToItem(self.list.currentItem())

    def _fit_preview(self) -> None:
        """미리보기의 높이: 목록과 나눠 쓰는 높이의 42%. 낮은 창에서는 목록의 머리 부분부터 지킵니다."""
        room = self.height() - self.STRIP_H
        self.preview_col.setFixedHeight(max(self.PREVIEW_MIN_H, min(room * 42 // 100, room - self.LIST_MIN_H)))

    def minimumSizeHint(self) -> QSize:
        """미리보기를 켜고 꺼도 창의 최소 크기가 달라지지 않게, 창이 정한 최소 크기(MIN_WIDTH·MIN_HEIGHT)에 맡깁니다."""
        return QSize(0, 0)

    def resizeEvent(self, e: Any) -> None:
        super().resizeEvent(e)
        self._fit_preview()

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("IosSidebar")
        side.setFixedWidth(self.SIDEBAR_W)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(14, 14, 10, 14)
        lay.setSpacing(6)
        self.nav_search = QLineEdit()
        self.nav_search.setObjectName("IosSearch")
        self.nav_search.setPlaceholderText("폴더·태그 찾기")
        self.nav_search_icon = self.nav_search.addAction(QIcon(), QLineEdit.ActionPosition.LeadingPosition)
        self.nav_search.setClearButtonEnabled(True)
        self.nav_search.textChanged.connect(lambda: self._refill_nav())
        self.nav_search.returnPressed.connect(self._pick_first_found)
        lay.addWidget(self.nav_search)
        self.nav = _Nav(self._toggle_folder)
        self.nav.setObjectName("IosNav")
        self.nav.setResizeMode(QListWidget.ResizeMode.Adjust)        # 창이 뜨기 전 너비로 남아 개수와 ⌄ 가 잘리지 않게
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.itemClicked.connect(self._on_nav)
        self.nav.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.nav.customContextMenuRequested.connect(self._nav_menu)
        lay.addWidget(self.nav, 1)
        self.btn_trash = QPushButton("")
        self.btn_trash.setObjectName("NavRow")
        self.btn_trash.setIconSize(QSize(16, 16))
        self.btn_trash.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_trash.clicked.connect(self._toggle_trash)
        lay.addWidget(self.btn_trash)
        return side

    def _build_list(self) -> QWidget:
        col = QFrame()
        col.setObjectName("IosListCol")
        lay = QVBoxLayout(col)
        lay.setContentsMargins(16, 10, 16, 10)
        lay.setSpacing(8)
        top = QHBoxLayout()                              # 제목 · 개수 · 새 메모 버튼을 한 줄에
        top.setSpacing(8)
        self.heading = QLabel("")
        self.heading.setObjectName("Heading")
        self.heading.setMinimumWidth(1)                  # 긴 폴더 이름은 버튼을 밀지 않고 잘림
        top.addWidget(self.heading)
        self.count = QLabel("")
        self.count.setObjectName("Muted")
        self.count.setContentsMargins(0, 6, 0, 0)        # 큰 제목의 글자 밑줄에 맞춤
        top.addWidget(self.count)
        top.addStretch(1)
        self.btn_code = self._small("", "새 코드 메모", self.ex.ui_manager.create_code_memo)
        self.btn_new = self._small("", "새 메모", self.ex.ui_manager.create_empty_memo)
        top.addWidget(self.btn_code)
        top.addWidget(self.btn_new)
        lay.addLayout(top)
        self.search = QLineEdit()
        self.search.setObjectName("IosSearch")
        self.search.setPlaceholderText("검색")
        self.search_icon = self.search.addAction(QIcon(), QLineEdit.ActionPosition.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.ex.s_in.setText)        # 탐색기의 검색(제목·내용)을 그대로 씀
        lay.addWidget(self.search)
        seg = QFrame()
        seg.setObjectName("Segment")
        seg_l = QHBoxLayout(seg)
        seg_l.setContentsMargins(2, 2, 2, 2)
        seg_l.setSpacing(2)
        self.sort_group = QButtonGroup(self)
        for key, text in (("updated", "최근 수정"), ("title", "제목"), ("folder", "폴더")):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setChecked(key == self.sort)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda checked, k=key: self._set_sort(k))
            self.sort_group.addButton(b)
            seg_l.addWidget(b)
        lay.addWidget(seg)
        self.list = SectionList(self._remember_fold)
        self.list.setObjectName("IosList")
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.list.currentItemChanged.connect(lambda cur, prev: self._show(cur))
        self.list.itemDoubleClicked.connect(lambda item: self.open_memo())
        self.list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._row_menu)
        self.list.setMinimumHeight(40)                   # 낮은 창에서는 목록·본문 칸부터 줄임 (둘 다 스크롤됨)
        lay.addWidget(self.list, 1)
        return col

    def _build_preview(self) -> QWidget:
        col = QFrame()
        col.setObjectName("IosPreviewCol")
        lay = QVBoxLayout(col)
        lay.setContentsMargins(28, 12, 16, 14)
        lay.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(8)
        self.meta = QLabel("")
        self.meta.setObjectName("Muted")
        self.meta.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        top.addWidget(self.meta, 1)
        self.btn_fav = self._small("", "즐겨찾기", lambda: self._act(self.ex.toggle_fav))
        self.btn_bell = self._small("", "알림", lambda: self._act(self.ex.edit_reminder))
        self.btn_more = self._small("", "더 보기", self._more_menu)
        self.btn_open = QPushButton("메모 열기")
        self.btn_open.setObjectName("Primary")
        self.btn_open.setFixedHeight(30)
        self.btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open.clicked.connect(self.open_memo)
        for b in (self.btn_fav, self.btn_bell, self.btn_more, self.btn_open):
            top.addWidget(b)
        lay.addLayout(top)
        self.title = QLabel("")
        self.title.setObjectName("BigTitle")
        self.title.setWordWrap(True)
        lay.addWidget(self.title)
        self.body = CheckEdit(lambda: modern_style.check_colors(modern_style.app_colors(self.ex.ui_manager.sync_manager.settings)))
        self.body.setObjectName("IosBody")
        self.body.setReadOnly(True)
        self.body.setFrameShape(QFrame.Shape.NoFrame)
        self.body.setMinimumHeight(24)
        lay.addWidget(self.body, 1)
        self.tags = _Chips()
        lay.addWidget(self.tags)
        return col

    # ── 채우기 ───────────────────────────────────────────────────────────────
    def render(self) -> None:
        """탐색기가 목록을 다시 읽었을 때마다 부릅니다. 사이드바 개수·목록·미리보기를 다시 그립니다."""
        ex = self.ex
        sm = ex.ui_manager.sync_manager
        settings = sm.settings
        colors = modern_style.app_colors(settings)
        everything = sm.load_local_memos()
        self._fill_nav(everything)
        memos = self._scoped(list(ex.filtered_memos))
        title = ("휴지통" if ex.is_trash_mode else {"fav": "즐겨찾기", "reminder": "알림 예정"}.get(self.scope)
                 or (self.tag if self.scope == "tag" else ex._folder_title(ex.current_folder)))
        self.heading.setText(title)
        self.count.setText(f"메모 {len(memos)}개")
        keep = self.memo.get('id') if self.memo else None
        now = datetime.datetime.now()
        self.list.blockSignals(True)
        self.list.start(self._closed_groups(), foldable=not self.search.text().strip())   # 찾는 동안에는 접어 둔 것도 펼쳐 보임
        current = None
        last_group = None
        grouped = self.sort == "updated"
        sizes = Counter(group_of(m, now) for m in memos) if grouped else Counter()
        for m in self._sorted(memos):
            group = group_of(m, now) if grouped else None
            if group and group != last_group:
                self.list.add_head(group, sizes[group])
                last_group = group
            item = QListWidgetItem()
            item.setData(MEMO_ROLE, m)
            row = _Row(m, now, colors)
            item.setSizeHint(QSize(0, row.sizeHint().height() + 4))
            self.list.add_row(item, row, group)
            if m.get('id') == keep:
                current = item
        self.list.blockSignals(False)
        if current is None:
            rows = [self.list.item(i) for i in range(self.list.count()) if self.list.item(i).data(MEMO_ROLE)]
            current = next((row for row in rows if not row.isHidden()), rows[0] if rows else None)
        if current is not None:
            self.list.setCurrentItem(current)
        self._show(current)
        self.btn_open.setText("복구" if ex.is_trash_mode else "메모 열기")

    def _fill_nav(self, everything: List[Dict[str, Any]]) -> None:
        ex = self.ex
        names = folders.all_folders(ex._saved_folders(), everything)
        counts = folders.counts(everything)
        scrolled = self.nav.verticalScrollBar().value()
        self.nav.clear()

        ink = modern_style.app_colors(ex.ui_manager.sync_manager.settings)["ink"]

        settings = ex.ui_manager.sync_manager.settings
        tint = ink if modern_style.app_colors(settings)["neo"] else modern_style.app_colors(settings)['accent_icon']

        muted = modern_style.ios_muted(ink, modern_style.app_palette(settings)[1])
        parents = Counter(path.rsplit(folders.SEP, 1)[0] for path in names if folders.SEP in path)      # 폴더마다 바로 아래 하위 폴더 수
        nested = bool(parents)

        def add(text: str, count: Any, key: str, indent: int = 0, icon: str = "", fold: Optional[bool] = None,
                inside: int = 0) -> None:
            """한 줄. fold: 하위 폴더가 접혀 있으면 True, 펼쳐져 있으면 False, 없으면 None. inside: 이름 옆에 지수처럼 적을 하위 폴더 수."""
            item = QListWidgetItem()
            item.setData(MEMO_ROLE, key)
            item.setData(FOLD_ROLE, fold is not None)
            row = QWidget()
            row.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            row_l = QHBoxLayout(row)
            row_l.setContentsMargins(10 + 16 * indent, 0, 10, 0)
            if icon:
                pic = QLabel()
                pic.setPixmap(ios_icons.pixmap(icon, tint, 17))
                pic.setFixedWidth(22)
                row_l.addWidget(pic)
            name = QLabel(text)
            name.setTextFormat(Qt.TextFormat.PlainText)
            if inside:
                name.setTextFormat(Qt.TextFormat.RichText)
                name.setText(f'{html.escape(text)}<span style="vertical-align: super; color: {muted};">&#8201;{inside}</span>')
                item.setToolTip(f"하위 폴더 {inside}개")
            name.setStyleSheet(f"color: {ink}; font-size: 10pt;")
            name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)     # 긴 이름이 개수를 밀어내지 않게
            row_l.addWidget(name, 1)
            if count != "":
                num = QLabel(str(count))
                num.setStyleSheet(f"color: {modern_style.ios_muted(ink, modern_style.app_palette(self.ex.ui_manager.sync_manager.settings)[1], faint=True)}; font-size: 9.5pt;")
                row_l.addWidget(num)
            if nested:                                               # ⌄ 자리는 모든 줄에 두어 개수가 한 줄로 맞게
                mark = QLabel()
                mark.setFixedWidth(14)
                if fold is not None:
                    mark.setPixmap(ios_icons.pixmap("chev_right" if fold else "down", muted, 14))
                row_l.addWidget(mark)
            item.setSizeHint(QSize(0, 34))
            self.nav.addItem(item)
            self.nav.setItemWidget(item, row)
            if key == self._nav_key():
                self.nav.setCurrentItem(item)

        wanted = self.nav_search.text().strip().casefold()   # 찾는 글자. '#' 으로 시작하면 태그에서만 찾음
        folded = [] if wanted else self._folded()            # 찾는 동안에는 접어 둔 것도 펼쳐 보임

        def section(text: str, count: int) -> bool:
            """누르면 접히고 펼쳐지는 묶음 제목. 펼쳐져 있으면 True. (접으면 몇 개인지 보여 줌)"""
            closed = text in folded
            item = QListWidgetItem()
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)                 # 누를 수만 있고 고른 것으로 표시되지 않음
            item.setData(MEMO_ROLE, "fold:" + text)
            item.setToolTip(f"{text} {'펼치기' if closed else '접기'}")
            row = QWidget()
            row.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            row_l = QHBoxLayout(row)
            row_l.setContentsMargins(10, 0, 10, 0)
            name = QLabel(f"{text}  {count}" if closed else text)
            name.setStyleSheet(f"color: {muted}; font-size: 9pt;")
            row_l.addWidget(name, 1)
            mark = QLabel()
            mark.setPixmap(ios_icons.pixmap("chev_right" if closed else "down", muted, 14))
            row_l.addWidget(mark)
            item.setSizeHint(QSize(0, 34))
            self.nav.addItem(item)
            self.nav.setItemWidget(item, row)
            return not closed

        tags = Counter(t for m in everything for t in set(self._tags_of(m)))
        alive = {m.get('content') for m in everything if isinstance(m.get('content'), str)}
        self._tag_cache = {text: found for text, found in self._tag_cache.items() if text in alive}
        if wanted:
            hits = [] if wanted.startswith("#") else [f for f in names if wanted in f.casefold()]
            tag_hits = [t for t in sorted(tags) if wanted.lstrip("#") in t.casefold()]
            if hits and section("폴더", len(hits)):
                for path in hits:
                    add(path, counts.get(path, 0), "folder:" + path, icon="folder")      # 어디 있는 폴더인지 온전한 이름으로
            if tag_hits and section("태그", len(tag_hits)):
                for tag in tag_hits:
                    add(tag, tags[tag], "tag:#" + tag, icon="tag")
            if not hits and not tag_hits:
                none = QListWidgetItem("맞는 폴더나 태그가 없어요")
                none.setFlags(Qt.ItemFlag.NoItemFlags)
                none.setSizeHint(QSize(0, 34))
                self.nav.addItem(none)
            self._show_trash_button(tint)
            return
        add("전체 메모", len(everything), "all", icon="folder")
        add("즐겨찾기", sum(1 for m in everything if m.get('is_favorite')), "fav", icon="star")
        add("알림 예정", sum(1 for m in everything if reminders.normalize(m.get('reminder'))), "reminder", icon="bell")
        if section("폴더", len(names)):
            closed = self._closed_folders()
            for path in names:
                if any(path != up and folders.contains(up, path) for up in closed):
                    continue
                add(folders.leaf(path), counts.get(path, 0), "folder:" + path, indent=folders.depth(path), icon="folder",
                    fold=path in closed if path in parents else None, inside=parents[path])
            add("미분류", counts.get(folders.UNFILED, sum(1 for m in everything if not folders.folder_of(m))),
                "folder:" + folders.UNFILED, icon="folder")
            add("새 폴더…", "", "new", icon="plus")
        if tags and section("태그", len(tags)):
            for tag in sorted(tags):
                add(tag, tags[tag], "tag:#" + tag, icon="tag")
        self.nav.doItemsLayout()
        self.nav.verticalScrollBar().setValue(scrolled)         # 다시 그려도 보던 자리 그대로
        self._show_trash_button(tint)

    def _show_trash_button(self, tint: str) -> None:
        ex = self.ex
        trash = len(ex.ui_manager.sync_manager.load_trash_memos())
        self.btn_trash.setIcon(ios_icons.icon("restore" if ex.is_trash_mode else "trash", tint, 16))
        self.btn_trash.setText(f"  {'목록으로 돌아가기' if ex.is_trash_mode else '휴지통'}\t{trash if not ex.is_trash_mode else ''}")

    def _folded(self) -> List[str]:
        """접어 둔 묶음 제목들 ('폴더', '태그'). PC마다 기억합니다."""
        saved = self.ex.ui_manager.sync_manager.settings.get('ios_nav_folded')
        return list(saved) if isinstance(saved, list) else []

    def _toggle_fold(self, name: str) -> None:
        folded = self._folded()
        sm = self.ex.ui_manager.sync_manager
        sm.save_settings({'ios_nav_folded': [n for n in folded if n != name] if name in folded else folded + [name]})
        self._refill_nav()

    def _list_key(self) -> str:
        """접은 묶음을 따로 기억하는 단위: 폴더마다, 태그·즐겨찾기·알림 예정·휴지통마다."""
        return "trash" if self.ex.is_trash_mode else self._nav_key()

    def _closed_groups(self) -> Set[str]:
        """지금 보는 폴더의 목록에서 접어 둔 묶음들 ('지난 7일' 등). PC마다 기억합니다."""
        saved = self.ex.ui_manager.sync_manager.settings.get('ios_list_folded')
        groups = saved.get(self._list_key()) if isinstance(saved, dict) else None
        return {g for g in groups if isinstance(g, str)} if isinstance(groups, list) else set()

    def _remember_fold(self, group: str, closed: bool) -> None:
        sm = self.ex.ui_manager.sync_manager
        saved = sm.settings.get('ios_list_folded')
        folded = dict(saved) if isinstance(saved, dict) else {}
        groups = self._closed_groups()
        (groups.add if closed else groups.discard)(group)
        folded[self._list_key()] = sorted(groups)
        if not groups:
            del folded[self._list_key()]
        sm.save_settings({'ios_list_folded': folded})

    def _closed_folders(self) -> List[str]:
        """하위 폴더를 접어 둔 폴더들. 지금 고른 폴더가 그 안에 있으면 보이도록 펼친 것으로 칩니다. (PC마다 기억)"""
        saved = self.ex.ui_manager.sync_manager.settings.get('ios_folders_folded')
        current = self.ex.current_folder
        return [f for f in saved if isinstance(f, str) and f and not (f != current and folders.contains(f, current))] \
            if isinstance(saved, list) else []

    def _toggle_folder(self, path: str) -> None:
        """폴더의 하위 폴더를 접거나 펼칩니다. 고른 폴더가 접혀 들어가면 접은 폴더를 대신 고릅니다."""
        sm = self.ex.ui_manager.sync_manager
        closing = path not in self._closed_folders()
        saved = sm.settings.get('ios_folders_folded')
        others = [f for f in saved if f != path] if isinstance(saved, list) else []
        sm.save_settings({'ios_folders_folded': others + [path] if closing else others})
        current = self.ex.current_folder
        if closing and current != path and folders.contains(path, current):
            self.ex.select_folder(path)
        else:
            self._refill_nav()

    def _refill_nav(self) -> None:
        self._fill_nav(self.ex.ui_manager.sync_manager.load_local_memos())

    def _pick_first_found(self) -> None:
        """찾는 칸에서 Enter: 맨 위에 나온 폴더나 태그를 고릅니다."""
        for i in range(self.nav.count()):
            if str(self.nav.item(i).data(MEMO_ROLE) or "").startswith(("folder:", "tag:")):
                self._on_nav(self.nav.item(i))
                return

    def _tags_of(self, m: Dict[str, Any]) -> List[str]:
        """메모의 태그. 암호 메모와 코드 메모('#include' 같은 것)에서는 찾지 않습니다."""
        content = m.get('content', '')
        if sealed(m) or m.get('is_code_memo') or not isinstance(content, str):
            return []
        if content not in self._tag_cache:
            self._tag_cache[content] = extract_hashtags(clean_plain_text(content))
        return self._tag_cache[content]

    def _nav_key(self) -> str:
        if self.ex.is_trash_mode:
            return ""
        if self.scope == "tag":
            return "tag:" + self.tag
        if self.scope in ("fav", "reminder"):
            return self.scope
        cur = self.ex.current_folder
        return "all" if cur == folders.ALL else "folder:" + cur

    def _scoped(self, memos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if self.ex.is_trash_mode:
            return memos
        if self.scope == "fav":
            return [m for m in memos if m.get('is_favorite')]
        if self.scope == "reminder":
            return [m for m in memos if reminders.normalize(m.get('reminder'))]
        if self.scope == "tag":
            return [m for m in memos if self.tag[1:] in self._tags_of(m)]
        return memos

    def _sorted(self, memos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if self.sort == "title":
            return sorted(memos, key=lambda m: str(m.get('title', '')).lower())
        if self.sort == "folder":
            return sorted(memos, key=lambda m: (folders.folder_of(m) or "~", str(m.get('title', '')).lower()))
        return sorted(memos, key=lambda m: (bool(m.get('is_favorite')), m.get('updated_at', '')), reverse=True)

    def _show(self, item: Optional[QListWidgetItem]) -> None:
        """고른 메모를 오른쪽 미리보기에 보여 줍니다."""
        m = item.data(MEMO_ROLE) if item is not None else None
        self.memo = m if isinstance(m, dict) else None
        has = self.memo is not None
        for b in (self.btn_fav, self.btn_bell, self.btn_more, self.btn_open):
            b.setEnabled(has)
        self.btn_fav.setVisible(not self.ex.is_trash_mode)
        self.btn_bell.setVisible(not self.ex.is_trash_mode)
        if not has:
            self.meta.setText("")
            self.title.setText("")
            self.body.clear()
            self.tags.set_tags([])
            return
        m = self.memo
        at = _parse(m.get('updated_at', ''))
        when = f"{at.year}년 {at.month}월 {at.day}일 {_clock(at)}" if at else ""
        self.meta.setText("  ·  ".join(p for p in (when, folders.folder_of(m) or "미분류") if p))
        self.title.setText(str(m.get('title', '')).strip() or "(제목 없음)")
        self.btn_fav.setProperty("fav", bool(m.get('is_favorite')))
        self._apply_icons(*self._ink())
        if m.get('_unreadable'):
            text = "본문을 복호화할 수 없는 메모입니다."
        elif sealed(m):
            text = "암호 메모입니다. 메모를 열어 암호를 입력하면 볼 수 있습니다."
        else:
            content = m.get('content', '')
            w = self.ex.ui_manager.memo_windows.get(m.get('id', ''))
            if w and not w.is_sealed():
                content = w.memo_data.get('content', content)
            text = clean_plain_text(content)
            # 태그만 있는 줄은 아래 태그 칩으로 보여 주므로 본문에서는 뺍니다.
            lines = text.split("\n")
            kept = [ln for ln in lines if not (ln.strip() and all(w.startswith("#") and len(w) > 1 for w in ln.split()))]
            text = "\n".join(kept).rstrip()
        self.body.setPlainText(text)
        self._space_lines()
        tags = sorted(set(self._tags_of(m)))
        self.tags.set_tags(tags)
        # 탐색기의 미리보기 기능(복사 등)도 이 메모를 가리키게
        self.ex._previewed_id = m.get('id')

    def _space_lines(self) -> None:
        """시안처럼 줄 사이를 넉넉히 띄웁니다. (읽기 전용 미리보기라 메모 내용에는 영향 없음)"""
        cursor = QTextCursor(self.body.document())
        cursor.select(QTextCursor.SelectionType.Document)
        fmt = QTextBlockFormat()
        fmt.setLineHeight(165, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cursor.mergeBlockFormat(fmt)
        self.body.check_marks.refresh()

    def _ink(self) -> tuple:
        settings = self.ex.ui_manager.sync_manager.settings
        return modern_style.app_palette(settings)[1], modern_style.app_colors(settings)["ink"]

    # ── 고르기 ───────────────────────────────────────────────────────────────
    def _on_nav(self, item: QListWidgetItem) -> None:
        key = item.data(MEMO_ROLE) or ""
        if not key:
            return
        if key.startswith("fold:"):
            self._toggle_fold(key[len("fold:"):])
            return
        if self.ex.is_trash_mode:
            self._toggle_trash()
        if key == "new":
            self.ex._on_folder_data("/new")
            return
        if key in ("all", "fav", "reminder"):
            self.scope = key
            self.ex.select_folder(folders.ALL)
        elif key.startswith("tag:"):                             # 태그는 폴더를 가리지 않고 모두 (옆의 개수와 같게)
            self.scope, self.tag = "tag", key[len("tag:"):]
            self.ex.select_folder(folders.ALL)
        elif key.startswith("folder:"):
            self.scope = "all"
            self.ex.select_folder(key[len("folder:"):])          # 고르면 탐색기가 목록을 다시 읽고 render 를 부름

    def _nav_menu(self, pos: Any) -> None:
        """폴더를 오른쪽 클릭: 이름 바꾸기·삭제 (탐색기의 폴더 관리 그대로)."""
        item = self.nav.itemAt(pos)
        key = item.data(MEMO_ROLE) if item else ""
        if not key or not key.startswith("folder:") or key == "folder:" + folders.UNFILED:
            return
        self.ex.select_folder(key[len("folder:"):])
        menu = QMenu(self)
        menu.setStyleSheet(modern_style.menu_qss(self.ex.ui_manager.sync_manager.settings))
        menu.addAction("이름 바꾸기…").triggered.connect(lambda: self.ex._on_folder_data("/rename"))
        menu.addAction("폴더 삭제…").triggered.connect(lambda: self.ex._on_folder_data("/delete"))
        ios_menu.dress(menu, self.ex.ui_manager.sync_manager.settings)
        menu.exec(self.nav.viewport().mapToGlobal(pos))

    def _set_sort(self, key: str) -> None:
        self.sort = key
        self.render()

    def _toggle_trash(self) -> None:
        self.ex.t_btn.setChecked(not self.ex.is_trash_mode)
        self.ex.toggle_trash()

    # ── 메모에 하는 일 ───────────────────────────────────────────────────────
    def _act(self, func: Any) -> None:
        if self.memo:
            func(self.memo)

    def open_memo(self) -> None:
        """미리보기의 메모를 엽니다. 휴지통에서는 되살립니다."""
        if not self.memo or not self.memo.get('id'):
            return
        if self.ex.is_trash_mode:
            self.restore(self.memo)
        else:
            self.ex.ui_manager.show_specific_memo(self.memo['id'])

    def restore(self, m: Dict[str, Any]) -> None:
        sm = self.ex.ui_manager.sync_manager
        if any(x.get('id') == m.get('id') for x in sm.load_local_memos()):
            from ui import themed_dialog
            if not themed_dialog.confirm(self.ex, "복구", "같은 메모가 목록에 있습니다. 휴지통의 내용으로 바꿀까요?", ok_text="바꾸기"):
                return
        sm.restore_memo_locally(m['id'])
        self.ex.refresh()

    def _memo_menu(self, m: Dict[str, Any]) -> QMenu:
        ex = self.ex
        menu = QMenu(self)
        menu.setStyleSheet(modern_style.menu_qss(ex.ui_manager.sync_manager.settings))
        if ex.is_trash_mode:
            menu.addAction("복구").triggered.connect(lambda: self.restore(m))
            menu.addAction("휴지통 비우기…").triggered.connect(ex.empty_trash)
            return ios_menu.dress(menu, ex.ui_manager.sync_manager.settings)
        menu.addAction("메모 열기").triggered.connect(lambda: ex.ui_manager.show_specific_memo(m.get('id')))
        menu.addAction("제목 바꾸기…").triggered.connect(lambda: ex.rename_memo(m))
        menu.addAction("즐겨찾기 해제" if m.get('is_favorite') else "즐겨찾기").triggered.connect(lambda: ex.toggle_fav(m))
        menu.addAction("삭제 방지 해제" if m.get('is_protected') else "삭제 방지").triggered.connect(lambda: ex.toggle_protect(m))
        ex._add_lock_menu(menu, m)
        menu.addSeparator()
        menu.addAction("알림…").triggered.connect(lambda: ex.edit_reminder(m))
        menu.addAction("이전 내용 보기…").triggered.connect(lambda: ex.show_history(m))
        ex._add_folder_menu(menu, m)
        colors = menu.addMenu("메모 색")
        for n, c in {"다크그레이": "#2E3440", "하늘색": "#E0F2FE", "연두색": "#DCFCE7", "노란색": "#FEF9C3", "분홍색": "#FCE7F3", "흰색": "#FFFFFF"}.items():
            act = colors.addAction(n)
            act.setData(c)                       # iOS 디자인에서 동그란 색 견본으로
            act.triggered.connect(lambda checked, code=c: ex.change_memo_color(m, code))
        menu.addAction("본문 복사").triggered.connect(lambda: ex.copy_memo_text(m))
        menu.addAction("크기와 위치 초기화").triggered.connect(lambda: ex.ui_manager.reset_memo_place(m.get('id')))
        menu.addSeparator()
        menu.addAction("메모 정렬: 접은 메모").triggered.connect(ex.ui_manager.arrange_rolled_up_memos)
        menu.addAction("메모 정렬: 펼친 메모").triggered.connect(ex.ui_manager.arrange_memos)
        menu.addAction("동기화").triggered.connect(ex.ui_manager.sync_manager.sync_all)
        menu.addSeparator()
        menu.addAction("삭제 (휴지통)").triggered.connect(lambda: ex.delete_single_memo(m))
        return ios_menu.dress(menu, ex.ui_manager.sync_manager.settings)

    def _row_menu(self, pos: Any) -> None:
        item = self.list.itemAt(pos)
        m = item.data(MEMO_ROLE) if item else None
        if isinstance(m, dict):
            self.list.setCurrentItem(item)
            self._memo_menu(m).exec(self.list.viewport().mapToGlobal(pos))

    def _more_menu(self) -> None:
        if self.memo:
            self._memo_menu(self.memo).exec(self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft()))

    # ── 모양 ─────────────────────────────────────────────────────────────────
    def _apply_icons(self, dark: bool, ink: str) -> None:
        """원 버튼에 시안의 가는 선 아이콘을 입힙니다. (컬러 이모지는 흑백 디자인에서 튀므로 쓰지 않음)"""
        settings = self.ex.ui_manager.sync_manager.settings
        mono = modern_style.app_colors(settings)["neo"]
        soft = QColor(ink)
        soft.setAlphaF(0.7)
        soft_name = soft.name(QColor.NameFormat.HexArgb)
        tint = ink if mono else modern_style.app_colors(settings)['accent_icon']
        pinned = bool(getattr(self.ex, 'is_pinned', False))
        fav = self.btn_fav.property("fav") is True
        pairs = ((self.btn_pin, "pin_on" if pinned else "pin", ink if pinned else soft_name),
                 (self.btn_preview, "panel_bottom", soft_name), (self.btn_gear, "gear", soft_name),
                 (self.btn_theme, "sun" if dark else "moon", soft_name),      # 누르면 바뀔 모드의 그림
                 (self.btn_code, "code", tint), (self.btn_new, "new", tint),
                 (self.btn_fav, "star_on" if fav else "star", tint if fav else soft_name),
                 (self.btn_bell, "bell", soft_name), (self.btn_more, "more", soft_name),
                 (self.btn_win_min, "minus", soft_name), (self.btn_win_max, "unmaximize" if self.ex.isMaximized() else "maximize", soft_name),
                 (self.btn_win_close, "close", soft_name))
        for btn, name, color in pairs:
            btn.setText("")
            btn.setIcon(ios_icons.icon(name, color, 16))
            btn.setIconSize(QSize(16, 16))
        self.btn_win_max.setToolTip("복원" if self.ex.isMaximized() else "최대화")
        self.btn_theme.setToolTip("라이트 모드로" if dark else "다크 모드로")
        for action in (self.search_icon, self.nav_search_icon):
            action.setIcon(ios_icons.icon("search", soft_name, 15))

    def apply_style(self) -> None:
        settings = self.ex.ui_manager.sync_manager.settings
        pal, dark = modern_style.app_palette(settings)
        c = modern_style.app_colors(settings)
        ink, mono = c["ink"], c["neo"]
        self._apply_icons(dark, ink)
        muted = modern_style.ios_muted(ink, dark)
        side_bg = pal['bg']                              # 사이드바는 창 바탕색, 목록·미리보기는 카드색
        pick = modern_style.rgba(ink, 0.10) if mono else modern_style.rgba(c['accent'], 0.28 if not dark else 0.22)
        hover = modern_style.rgba(ink, 0.05)
        line = modern_style.rgba(ink, 0.10)
        font = modern_style.UI_FONT
        card = pal['card']
        # 미리보기를 숨기면 목록이 창의 아래쪽 끝이 됨
        list_edge = f"border-bottom: 1px solid {line};" if self.ex.ios_preview_open() else "border-bottom-right-radius: 14px;"
        chip = modern_style.rgba(ink, 0.10) if mono else modern_style.rgba(c['accent'], 0.40)
        self.setStyleSheet(f"""
            QFrame#IosExplorer {{ background: transparent; }}
            QFrame#IosExplorer QLabel {{ color: {ink}; font-family: {font}; background: transparent; }}
            QFrame#IosSidebar {{ background: {side_bg}; border-right: 1px solid {line};
                border-bottom-left-radius: 14px; }}
            QFrame#IosStrip {{ background: {side_bg}; border-bottom: 1px solid {line};
                border-top-left-radius: 14px; border-top-right-radius: 14px; }}
            QPushButton#Strip {{ background: transparent; border: none; border-radius: 7px; }}
            QPushButton#Strip:hover {{ background: {modern_style.rgba(ink, 0.10)}; }}
            QFrame#IosListCol {{ background: {card}; {list_edge} }}
            QFrame#IosPreviewCol {{ background: {card}; border-bottom-right-radius: 14px; }}
            QPushButton#Round {{ background: {modern_style.rgba(ink, 0.07)}; color: {ink}; border: none; border-radius: 15px;
                font-size: 11pt; font-family: {font}; }}
            QPushButton#Round:hover {{ background: {modern_style.rgba(ink, 0.14)}; }}
            QPushButton#Round:disabled {{ color: {modern_style.rgba(ink, 0.3)}; }}
            QPushButton#Primary {{ background: {c['strong']}; color: {c['on_strong']}; border: none; border-radius: 15px;
                padding: 0 16px; font-weight: 700; font-size: 10pt; font-family: {font}; }}
            QPushButton#Primary:disabled {{ background: {modern_style.rgba(ink, 0.15)}; }}
            QListWidget#IosNav, QListWidget#IosList {{ background: transparent; border: none; outline: none; color: {ink};
                font-family: {font}; font-size: 10pt; }}
            QListWidget#IosNav::item {{ border-radius: 9px; margin: 1px 0; }}
            QListWidget#IosNav::item:selected {{ background: {pick}; color: {ink}; }}
            QListWidget#IosNav::item:hover:!selected {{ background: {hover}; }}
            QListWidget#IosNav::item:disabled {{ color: {muted}; font-size: 9pt; padding: 10px 6px 0 6px; }}
            QListWidget#IosList::item {{ border-radius: 12px; margin: 1px 0; }}
            QListWidget#IosList::item:selected {{ background: {pick}; }}
            QListWidget#IosList::item:hover:!selected {{ background: {hover}; }}
            QLabel#Heading {{ font-size: 19pt; font-weight: 800; }}
            QFrame#IosExplorer QLabel#Pill {{ background: {chip}; border-radius: 10px; padding: 0 8px;
                font-size: 8.5pt; font-weight: 700; }}
            QFrame#IosExplorer QLabel#Chip {{ background: {chip}; border-radius: 11px; padding: 0 9px;
                font-size: 9pt; font-weight: 700; }}
            QLabel#BigTitle {{ font-size: 20pt; font-weight: 800; }}
            QLabel#Muted {{ color: {muted}; font-size: 9pt; }}
            QLineEdit#IosSearch {{ background: {modern_style.rgba(ink, 0.07)}; border: none; border-radius: 10px; padding: 7px 10px;
                color: {ink}; font-family: {font}; font-size: 10pt; }}
            QFrame#Segment {{ background: {modern_style.rgba(ink, 0.07)}; border-radius: 9px; }}
            QFrame#Segment QPushButton {{ background: transparent; border: none; border-radius: 7px; padding: 5px 0;
                color: {ink}; font-family: {font}; font-size: 9pt; font-weight: 600; }}
            QFrame#Segment QPushButton:checked {{ background: {pal['card'] if not dark else modern_style.rgba(ink, 0.18)}; }}
            QPushButton#NavRow {{ background: transparent; border: none; text-align: left; padding: 8px; border-radius: 9px;
                color: {ink}; font-family: {font}; font-size: 10pt; }}
            QPushButton#NavRow:hover {{ background: {hover}; }}
            QTextEdit#IosBody {{ background: transparent; border: none; color: {ink}; font-family: {font}; font-size: 12pt; }}
            {modern_style.scrollbars(dark)}
        """)
        self.list.restyle(SectionStyle.of(ink, muted, card))
        self.body.check_marks.refresh()
