"""빠른 검색 창. 전역 단축키로 띄워 글자를 치는 대로 메모를 찾고, Enter 로 바로 엽니다."""
from typing import Any, Dict, List

import html
import re

from PyQt6.QtCore import QEvent, QSize, Qt
from PyQt6.QtGui import QColor, QCursor, QGuiApplication, QIcon
from PyQt6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from core import folders, reminders
from ui import checklist, glass, ios_icons, modern_style
from utils.text_utils import clean_plain_text

IOS_TILE = {"check": "#FFCC00", "code": "#8E8E93", "lock": "#8E8E93", "memo": "#34C759"}     # 결과 줄 왼쪽 색 타일
NEW_MEMO = "__new_memo__"                       # '빠른 동작: 이 제목으로 새 메모' 줄의 표시
ROW_H, HEAD_H = 52, 30


class _IosRow(QWidget):
    """iOS 디자인의 결과 한 줄: 색 타일 아이콘 · 제목 / 알림 + 본문(맞는 글자 강조) · 오른쪽에 폴더."""

    def __init__(self, memo: Dict[str, Any], snippet: str, query: str, pal: Dict[str, str], mono: bool) -> None:
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.memo, self.snippet, self.query, self.pal, self.mono = memo, snippet, query, pal, mono
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 12, 6)
        lay.setSpacing(10)
        self.tile = QLabel()
        self.tile.setFixedSize(30, 30)
        self.tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.tile)
        col = QVBoxLayout()
        col.setSpacing(1)
        self.title = QLabel()
        self.sub = QLabel()
        for label in (self.title, self.sub):
            label.setTextFormat(Qt.TextFormat.RichText)
            label.setMinimumWidth(0)
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            col.addWidget(label)
        lay.addLayout(col, 1)
        self.folder = QLabel()
        lay.addWidget(self.folder)
        self.set_selected(False)

    def _kind(self) -> str:
        m = self.memo
        if m.get("is_locked") or m.get("_locked"):
            return "lock"
        if m.get("is_code_memo"):
            return "code"
        return "check" if checklist.has_boxes(str(m.get("content", ""))) else "memo"

    def _mark(self, text: str, on: bool) -> str:
        """맞는 글자를 노란 바탕(흑백·고른 줄은 굵은 밑줄)으로."""
        out = html.escape(text)
        for w in sorted({w for w in self.query.split() if w}, key=len, reverse=True):
            if self.mono:
                style = "font-weight:800; text-decoration:underline;"
            elif on:                                    # 강조색 줄 위에서는 옅은 흰 바탕 (시안처럼)
                style = "background-color: rgba(255, 255, 255, 0.30); font-weight:700;"
            else:
                style = "background-color: rgba(255, 204, 0, 0.55);"
            out = re.sub(re.escape(html.escape(w)), lambda mt: f"<span style='{style}'>{mt.group(0)}</span>", out, flags=re.I)
        return out

    def set_selected(self, on: bool) -> None:
        pal, m = self.pal, self.memo
        text = pal['highlight_text'] if on and not self.mono else (pal['bg'] if on else pal['text'])
        dark = QColor(pal['bg']).lightness() < 128
        # 고른 줄(진한 파랑) 위에서는 보조 글자도 거의 흰색으로 (0.72 는 2.8:1 로 기준 미달이었음)
        muted = modern_style.rgba(text, 0.88) if on else modern_style.ios_muted(text, dark)
        kind = self._kind()
        if self.mono:
            tile_bg, tile_ink = (modern_style.rgba(text, 0.18), text)
        else:
            tile_bg, tile_ink = IOS_TILE[kind], ("#1C1C1E" if kind == "check" else "#FFFFFF")
        icon = {"check": "checklist", "code": "code", "lock": "lock", "memo": "bullet"}[kind]
        self.tile.setPixmap(ios_icons.pixmap(icon, tile_ink, 17))
        self.tile.setStyleSheet(f"background: {tile_bg}; border-radius: 8px;")
        title = str(m.get("title", "")).strip() or "(제목 없음)"
        self.title.setText(self._mark(title, on))
        self.title.setStyleSheet(f"color: {text}; font-size: 10.5pt; font-weight: 700; background: transparent;")
        rem = reminders.describe(m.get("reminder")) if m.get("reminder") else ""
        bell = (ios_icons.img_tag("bell", muted, 11) + "&nbsp;" + html.escape(rem) + "&nbsp;·&nbsp;") if rem else ""
        lock = ios_icons.img_tag("lock", muted, 11) + "&nbsp;" if kind == "lock" else ""
        self.sub.setText(bell + lock + self._mark(self.snippet, on))
        self.sub.setStyleSheet(f"color: {muted}; font-size: 9pt; background: transparent;")
        self.folder.setText(html.escape(folders.folder_of(m)))
        self.folder.setStyleSheet(f"color: {muted}; font-size: 8.5pt; background: transparent;")


class _IosActionRow(QWidget):
    """'빠른 동작' 한 줄: 연필 아이콘 · ''계란' 제목으로 새 메모'."""

    def __init__(self, query: str, pal: Dict[str, str], mono: bool) -> None:
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.query, self.pal, self.mono = query, pal, mono
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 12, 6)
        lay.setSpacing(10)
        self.tile = QLabel()
        self.tile.setFixedSize(30, 30)
        self.tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.tile)
        self.label = QLabel()
        self.label.setTextFormat(Qt.TextFormat.RichText)
        self.label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lay.addWidget(self.label, 1)
        self.set_selected(False)

    def set_selected(self, on: bool) -> None:
        pal = self.pal
        text = pal['highlight_text'] if on and not self.mono else (pal['bg'] if on else pal['text'])
        ink = text if (on or self.mono) else (modern_style.IOS_ICON_YELLOW_DARK if QColor(pal['bg']).lightness() < 128 else modern_style.IOS_ICON_YELLOW)
        self.tile.setPixmap(ios_icons.pixmap("new", ink, 18))
        self.tile.setStyleSheet(f"background: {modern_style.rgba(text, 0.10)}; border-radius: 8px;")
        q = html.escape(self.query.strip())
        self.label.setText(f"<b>'{q}'</b> 제목으로 새 메모")
        self.label.setStyleSheet(f"color: {text}; font-size: 10.5pt; background: transparent;")


def _section_label(text: str, pal: Dict[str, str]) -> QLabel:
    label = QLabel(text)
    dark = QColor(pal['bg']).lightness() < 128
    label.setStyleSheet(f"color: {modern_style.ios_muted(pal['text'], dark, faint=True)}; font-size: 8.5pt; font-weight: 600;"
                        f" background: transparent; padding: 8px 0 0 10px;")
    return label


class QuickSearch(QWidget):
    MAX_RESULTS = 30

    def __init__(self, ui_manager: Any) -> None:
        super().__init__()
        self.ui_manager = ui_manager
        self._memos: List[Dict[str, Any]] = []
        self._texts: Dict[str, str] = {}
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setObjectName("QuickSearch")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        # iOS: 창 바탕을 직접 반투명 유리로 칠합니다 (그 밖의 디자인은 스타일시트가 불투명하게 칠함)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._glass_alpha = 1.0
        self._glass_dark = False
        self.setFixedWidth(560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 12)
        layout.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText("메모 찾기 — 제목이나 내용의 일부를 입력하세요")
        self.input.textChanged.connect(self.refresh_results)
        self.input.installEventFilter(self)
        self.search_icon = self.input.addAction(QIcon(), QLineEdit.ActionPosition.LeadingPosition)
        layout.addWidget(self.input)
        self.section = QLabel("")                      # iOS: '메모 3개' 머리글
        self.section.setProperty("role", "hint")
        self.section.hide()
        layout.addWidget(self.section)
        self.results = QListWidget()
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.itemActivated.connect(lambda item: self.open_item(item))
        self.results.itemClicked.connect(lambda item: self.open_item(item))
        self.results.currentRowChanged.connect(self._restyle_rows)
        layout.addWidget(self.results)
        self.foot_line = QFrame()                       # iOS: 아래 키 안내 위의 가는 선
        self.foot_line.setFixedHeight(1)
        self.foot_line.hide()
        layout.addWidget(self.foot_line)
        self.hint = QLabel("↑↓ 고르기 · Enter 열기 · Esc 닫기")
        layout.addWidget(self.hint)

    # ── 띄우기 ───────────────────────────────────────────────────────────────
    def toggle(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.popup()

    def popup(self) -> None:
        """메모를 한 번 읽어 두고, 마우스가 있는 화면의 위쪽 가운데에 띄웁니다."""
        sm = self.ui_manager.sync_manager
        self._memos = sm.load_local_memos()
        self._texts = {}
        self.setStyleSheet(modern_style.popup_qss(sm.settings))
        ios = modern_style.is_ios(sm.settings)
        pal, _ = modern_style.app_palette(sm.settings)
        self.search_icon.setIcon(ios_icons.icon("search", modern_style.rgba(pal['text'], 0.55), 18) if ios else QIcon())
        self.search_icon.setVisible(ios)
        self.hint.setTextFormat(Qt.TextFormat.RichText if ios else Qt.TextFormat.PlainText)
        modern_style.round_window(self, sm.settings)
        self._setup_glass(ios)
        self.input.clear()
        self.refresh_results()
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            self.move(area.left() + (area.width() - self.width()) // 2, area.top() + area.height() // 5)
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()

    def _setup_glass(self, ios: bool) -> None:
        """iOS: 창 뒤가 흐리게 비치는 유리(Windows 아크릴). 투명 효과를 끈 사람에게는 불투명하게."""
        settings = self.ui_manager.sync_manager.settings
        pal, dark = modern_style.app_palette(settings)
        self._glass_dark = dark
        self.foot_line.setVisible(ios)
        self.foot_line.setStyleSheet(f"background: {modern_style.rgba(pal['text'], 0.10)}; border: none;")
        if not ios:
            glass.disable_blur(self)
            self._glass_alpha = 1.0
            return
        transparent = glass.transparency_enabled()
        blurred = transparent and glass.enable_blur(self, dark)
        if not blurred:
            glass.disable_blur(self)
        self._glass_alpha = glass.fill_alpha(blurred, transparent)
        self.update()

    def paintEvent(self, event: Any) -> None:
        if self._ios():
            glass.paint_glass(self, self._glass_dark, self._glass_alpha)
            return
        super().paintEvent(event)

    # ── 찾기 ─────────────────────────────────────────────────────────────────
    def _text_of(self, memo: Dict[str, Any]) -> str:
        memo_id = memo.get("id", "")
        if memo_id not in self._texts:
            # 암호 메모는 지금 열려 있더라도 내용으로 찾거나 보여 주지 않습니다. (알림 창·탐색기 진행 표시와 같은 기준)
            sealed = memo.get("is_locked") or memo.get("_locked") or memo.get("_unreadable")
            self._texts[memo_id] = "" if sealed else clean_plain_text(memo.get("content", ""))
        return self._texts[memo_id]

    def search(self, query: str) -> List[Dict[str, Any]]:
        """제목이 맞는 메모를 먼저, 그다음 내용이 맞는 메모를 최근 수정 순으로 돌려줍니다. 낱말을 띄어 쓰면 모두 들어 있어야 합니다."""
        words = [w for w in query.lower().split() if w]
        recent = sorted(self._memos, key=lambda m: str(m.get("updated_at", "")), reverse=True)
        if not words:
            return recent[:self.MAX_RESULTS]
        in_title, in_body = [], []
        for memo in recent:
            title = str(memo.get("title", "")).lower()
            body = self._text_of(memo).lower()
            folder = folders.folder_of(memo).lower()
            if all(w in title for w in words):
                in_title.append(memo)
            elif all(w in title or w in body or w in folder for w in words):
                in_body.append(memo)
        return (in_title + in_body)[:self.MAX_RESULTS]

    def _snippet(self, memo: Dict[str, Any], query: str) -> str:
        if memo.get("is_locked") or memo.get("_locked"):
            return "암호 메모" if self._ios() else "🔒 암호 메모"
        if self._ios():                                  # 줄은 ' · ' 로 잇고 체크 상자 글자(☐/☑)는 뺌
            lines = [ln.strip().lstrip(checklist.UNCHECKED + checklist.CHECKED + "•-* ").strip()
                     for ln in self._text_of(memo).splitlines()]
            text = " · ".join(ln for ln in lines if ln)
            words = [w for w in query.lower().split() if w]
            at = min([text.lower().find(w) for w in words if w in text.lower()] or [0])
            start = max(0, at - 20)
            return ("…" if start else "") + text[start:start + 90]
        text = " ".join(self._text_of(memo).split())
        words = [w for w in query.lower().split() if w]
        at = min([text.lower().find(w) for w in words if w in text.lower()] or [0])
        start = max(0, at - 20)
        return ("…" if start else "") + text[start:start + 90]

    def _ios(self) -> bool:
        return modern_style.is_ios(self.ui_manager.sync_manager.settings)

    def refresh_results(self) -> None:
        query = self.input.text()
        self.results.clear()
        ios = self._ios()
        self.section.setVisible(ios)
        if ios:
            settings = self.ui_manager.sync_manager.settings
            pal, _ = modern_style.app_palette(settings)
            mono = modern_style.app_colors(settings)["neo"]
            found = self.search(query)
            self.section.setText(f"메모 {len(found)}개")
            for memo in found:
                snippet = self._snippet(memo, query)
                item = QListWidgetItem("")
                item.setData(Qt.ItemDataRole.UserRole, memo.get("id"))
                item.setData(Qt.ItemDataRole.AccessibleTextRole, str(memo.get("title", "")) + " " + snippet)
                item.setSizeHint(QSize(0, ROW_H))
                self.results.addItem(item)
                self.results.setItemWidget(item, _IosRow(memo, snippet, query, pal, mono))
            if query.strip():                            # 빠른 동작: 찾는 글자를 제목으로 새 메모
                head = QListWidgetItem("")
                head.setFlags(Qt.ItemFlag.NoItemFlags)
                head.setSizeHint(QSize(0, HEAD_H))
                self.results.addItem(head)
                self.results.setItemWidget(head, _section_label("빠른 동작", pal))
                item = QListWidgetItem("")
                item.setData(Qt.ItemDataRole.UserRole, NEW_MEMO)
                item.setData(Qt.ItemDataRole.AccessibleTextRole, f"'{query.strip()}' 제목으로 새 메모")
                item.setSizeHint(QSize(0, ROW_H))
                self.results.addItem(item)
                self.results.setItemWidget(item, _IosActionRow(query, pal, mono))
            self._finish_results()
            return
        for memo in self.search(query):
            details = [p for p in (
                "📁 " + folders.folder_of(memo) if folders.folder_of(memo) else "",
                "⏰ " + reminders.describe(memo.get("reminder")) if memo.get("reminder") else "",
                self._snippet(memo, query),
            ) if p]
            mark = "{ } " if memo.get("is_code_memo") else ""
            item = QListWidgetItem(mark + (str(memo.get("title", "")) or "(제목 없음)") + "\n" + "  ·  ".join(details))
            item.setData(Qt.ItemDataRole.UserRole, memo.get("id"))
            self.results.addItem(item)
        self._finish_results()

    def _finish_results(self) -> None:
        if self.results.count():
            self.results.setCurrentRow(0)
        heights = [self.results.item(i).sizeHint().height() or ROW_H for i in range(self.results.count())]
        self.results.setFixedHeight(max(ROW_H, sum(heights[:8])) + 6)
        self.results.setVisible(self.results.count() > 0)
        if self._ios():
            self.hint.setText(self._keycaps() if self.results.count() else "맞는 메모가 없습니다")
        else:
            self.hint.setText("↑↓ 고르기 · Enter 열기 · Esc 닫기" if self.results.count() else "맞는 메모가 없습니다")
        self.adjustSize()

    def _keycaps(self) -> str:
        """아래 줄 도움말: 'Enter 열기  ↑↓ 이동  Esc 닫기' (키 이름은 옅은 바탕)"""
        pal, _ = modern_style.app_palette(self.ui_manager.sync_manager.settings)
        cap = f"background-color: {modern_style.rgba(pal['text'], 0.10)}; font-weight: 700;"
        return "&nbsp;&nbsp;&nbsp;".join(f"<span style='{cap}'>&nbsp;{k}&nbsp;</span>&nbsp;{v}"
                                          for k, v in (("Enter", "열기"), ("↑↓", "이동"), ("Esc", "닫기")))

    def _restyle_rows(self, row: int) -> None:
        for i in range(self.results.count()):
            w = self.results.itemWidget(self.results.item(i))
            if isinstance(w, (_IosRow, _IosActionRow)):
                w.set_selected(i == row)

    # ── 고르기 ───────────────────────────────────────────────────────────────
    def open_item(self, item: Any = None) -> None:
        item = item or self.results.currentItem()
        if item is None:
            return
        memo_id = item.data(Qt.ItemDataRole.UserRole)
        if not memo_id and not (item.flags() & Qt.ItemFlag.ItemIsSelectable):
            return                                       # '빠른 동작' 같은 머리글 줄
        self.hide()
        if memo_id == NEW_MEMO:
            self.ui_manager.create_empty_memo(title=self.input.text())
            return
        if memo_id:
            self.ui_manager.show_specific_memo(memo_id)

    def move_selection(self, step: int) -> None:
        count = self.results.count()
        row = self.results.currentRow()
        for _ in range(count):                           # 머리글 줄은 건너뜀
            row = (row + step) % count
            if self.results.item(row).flags() & Qt.ItemFlag.ItemIsSelectable:
                self.results.setCurrentRow(row)
                return

    def eventFilter(self, obj: Any, event: Any) -> bool:
        if obj is self.input and event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                self.move_selection(1 if key == Qt.Key.Key_Down else -1)
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.open_item()
                return True
            if key == Qt.Key.Key_Escape:
                self.hide()
                return True
        return False

    def resizeEvent(self, event: Any) -> None:
        modern_style.round_window(self, self.ui_manager.sync_manager.settings)
        super().resizeEvent(event)

    def changeEvent(self, event: Any) -> None:
        # 다른 창을 누르면 닫습니다.
        if event.type() == QEvent.Type.ActivationChange and self.isVisible() and not self.isActiveWindow():
            self.hide()
        super().changeEvent(event)
