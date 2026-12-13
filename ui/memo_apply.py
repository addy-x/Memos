"""메모 창에 메모의 내용과 모양 입히기: 본문·제목·색·글꼴·줄 배경·행 번호, 메모 색 바꾸기.

(MemoWindow 에 섞어 쓰는 부분)
"""
import re

from core import reminders
from ui.memo_editor import CodeHighlighter
from ui import ios_menu, modern_style
from ui import memo_geometry
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPixmap, QTextCursor
from utils.text_utils import is_html_content


class MemoApplyMixin:
    """메모 창에 내용과 모양 입히기."""

    def toggle_line_numbers(self) -> None:
        self.memo_data['show_line_numbers'] = not self.memo_data.get('show_line_numbers', False)
        self.text_edit.update_line_number_area()
        self.save_callback(self.memo_data)

    def toggle_line_bg(self) -> None:
        self.memo_data['show_line_bg'] = not self.memo_data.get('show_line_bg', False)
        self.text_edit.viewport().update()
        self.save_callback(self.memo_data)

    def apply_line_bg_style(self) -> None:
        """본문 편집기의 글자색·글꼴·스크롤바."""
        is_dark_bg = self.is_dark_bg()
        text_color = "#F2F2F7" if is_dark_bg else "#1C1C1E"
        font_fam = modern_style.MONO_FONT                 # 앱 글꼴
        self.text_edit.setStyleSheet(
            f"QTextEdit {{ border:none; background: transparent; color:{text_color}; "
            f"font-family: {font_fam}; font-size: {self.memo_data.get('font_size', 11)}pt; }}"
            + modern_style.scrollbars(is_dark_bg)
        )

    def _title_color_stylesheet(self, font_size_pt: float = 12.0) -> str:
        """현재 메모 테마 팔레트 기준으로 title_edit에 적용할 stylesheet를 반환합니다.

        코드 메모는 accent 색상, 일반 메모는 text 색상을 사용합니다.
        """
        pal = self._memo_theme_palette()
        title_color = pal['accent'] if self.memo_data.get('is_code_memo', False) else pal['text']
        if self.is_ios_look() and not self._is_rolled_up:
            font_size_pt = round(font_size_pt * 1.25, 1)       # iOS: 메모 맨 위의 큰 제목
        return (
            f"border:none; background:transparent; color:{title_color}; "
            f"font-weight:bold; font-size:{font_size_pt}pt; font-family:{modern_style.UI_FONT};"
        )

    def is_ios_look(self) -> bool:
        """iOS 디자인(컬러·흑백)인지."""
        return modern_style.is_ios(self.memo_window_get_settings())

    def apply_style_chrome(self) -> None:
        """디자인에 따라 제목 줄 버튼과 서식 줄 모양을 바꿉니다.
        iOS: 최대화는 ⋯ 메뉴 안으로, 닫기는 맨 오른쪽에. 서식 줄은 여백을 둔 캡슐. 접으면 모서리가 거의 각진 얇은 막대."""
        ios = self.is_ios_look()
        rolled = self._is_rolled_up
        capsule = ios and rolled
        self.btn_close.setVisible(not capsule)
        self.btn_max.setVisible(not ios and not rolled)
        # 접은 메모는 제목·진행·자물쇠·알림과 펼치기 버튼만. 메뉴는 제목을 오른쪽 클릭해 엽니다.
        self.btn_more.setVisible(ios and not rolled)
        self.btn_pin.setVisible(not capsule)
        self.lbl_alarm.setVisible(capsule and bool(reminders.normalize(self.memo_data.get('reminder'))))
        self.lbl_alarm.setToolTip("알림: " + reminders.describe(self.memo_data.get('reminder')))
        if ios:
            radius = self.ROLLED_RADIUS if capsule else 16       # 여러 개를 쌓아도 한 묶음의 목록처럼 보이게
            self.bg.setStyleSheet(re.sub(r"border-radius: \d+px", f"border-radius: {radius}px", self.bg.styleSheet()))
        self.fmt_bar.setContentsMargins(*((7, 5, 7, 5) if ios else (0, 4, 0, 0)))
        if not ios:
            self.fmt_widget.setStyleSheet("")
        self._place_title(ios and not rolled)
        self._shape_format_bar(ios)
        self._capsule_marks(capsule)
        if ios:
            self._ios_icons()
        if hasattr(self, 'refresh_progress'):
            self.refresh_progress()                      # 진행 표시도 디자인·접힘에 맞게
        if not rolled:                                   # 접은 메모의 제목 크기는 접기 쪽에서 정합니다.
            self.title_edit.setStyleSheet(self._title_color_stylesheet(12.0))

    NARROW_WIDTH = 400                    # 이보다 좁은 iOS 메모는 시각을 빼고 날짜만
    ROLLED_RADIUS = 4                     # iOS 접은 메모의 모서리
    ROLLED_STRIPE = 3                     # iOS 접은 메모 왼쪽의 메모 색 띠 너비

    # iOS 서식 캡슐에 남기는 버튼 (나머지는 숨기고 단축키·⋯ 메뉴로)
    IOS_HIDDEN_FORMAT = ("btn_num", "btn_outdent", "btn_bold", "btn_italic", "btn_underline", "btn_strike", "btn_reminder")

    def _place_title(self, below: bool) -> None:
        """iOS 펼친 메모: 제목 줄에는 '폴더 · 시각'을 두고 제목은 그 아래 줄에 크게. 그 밖에는 제목 줄 안에."""
        in_row = self.title_row.indexOf(self.title_edit) >= 0
        if below and in_row:
            self.title_row.removeWidget(self.title_edit)
            self.bg_layout.insertWidget(1, self.title_edit)
            self.title_row.insertStretch(self.title_row.indexOf(self.lbl_dot) + 1, 1)
        elif not below and not in_row:
            self.bg_layout.removeWidget(self.title_edit)
            stretch = self.title_row.indexOf(self.lbl_dot) + 1
            self.title_row.takeAt(stretch)               # 위에서 넣은 빈 칸
            self.title_row.insertWidget(stretch, self.title_edit, 1)
        self.lbl_meta.setVisible(below)
        if below:
            pal = self._memo_theme_palette()
            self.lbl_meta.setText(self._meta_text())
            self.lbl_meta.setStyleSheet(f"color: {modern_style.ios_muted(pal['text'], self.is_dark_bg())}; font-size: 8.5pt; "
                                        f"font-family: {modern_style.UI_FONT};")

    def is_narrow(self) -> bool:
        """제목 줄에 버튼과 '폴더 · 시각'이 다 들어가지 않는 너비인지."""
        return self.width() < self.NARROW_WIDTH

    def _meta_text(self) -> str:
        """'개인 · 오늘 오후 2:14 · 🔔 토 10:00'"""
        import datetime
        parts = [self.memo_data.get('folder', '') or "미분류"]
        try:
            at = datetime.datetime.fromisoformat(self.memo_data.get('updated_at', ''))
            days = (datetime.date.today() - at.date()).days
            day = "오늘" if days <= 0 else "어제" if days == 1 else f"{at.month}월 {at.day}일"
            clock = f" {'오전' if at.hour < 12 else '오후'} {(at.hour % 12) or 12}:{at.minute:02d}"
            parts.append(day + ("" if self.is_narrow() else clock))     # 좁으면 글자 중간이 잘리는 대신 시각을 뺌
        except (TypeError, ValueError):
            pass
        esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        parts = [esc(p) for p in parts]
        rem = reminders.describe(self.memo_data.get('reminder'))
        if rem:
            from ui import ios_icons
            color = QColor(self._memo_theme_palette()['text'])
            color.setAlphaF(0.55)
            parts.append(ios_icons.img_tag("bell", color.name(QColor.NameFormat.HexArgb), 11) + "&nbsp;" + esc(rem))
        return "&nbsp;·&nbsp;".join(parts)

    def _shape_format_bar(self, ios: bool) -> None:
        """iOS: 서식 줄을 가운데 떠 있는 작은 캡슐로(버튼 몇 개만). 그 밖에는 원래 줄."""
        rolled = self._is_rolled_up
        for name in self.IOS_HIDDEN_FORMAT:
            if name == "btn_reminder":
                continue                                  # 알림 표시는 refresh_reminder_badge 가 정함
            getattr(self, name).setVisible(not ios)
        if ios:
            self.btn_reminder.hide()
        for b in (self.btn_fmt_bell, self.btn_fmt_lock, self.btn_fmt_more, self.fmt_sep):
            b.setVisible(ios and not rolled)
        # 캡슐 안 버튼은 시안처럼 큼직한 원(34), 그 밖에는 원래 크기
        for b in (self.btn_bullet, self.btn_check, self.btn_indent, self.btn_fmt_bell, self.btn_fmt_lock, self.btn_fmt_more):
            if ios:
                b.setFixedSize(34, 34)
            elif b in (self.btn_fmt_bell, self.btn_fmt_lock, self.btn_fmt_more):
                b.setFixedSize(30, 28)
            else:
                b.setFixedSize(24, 24)
        if ios:
            self.btn_toggle_sub_fmt.setFixedSize(38, 34)
        else:
            self.btn_toggle_sub_fmt.setMinimumWidth(0)
            self.btn_toggle_sub_fmt.setMaximumWidth(16777215)
            self.btn_toggle_sub_fmt.setFixedHeight(24)
        self.fmt_bar.setSpacing(2 if ios else 4)
        aa = self.btn_toggle_sub_fmt
        if ios and self.fmt_bar.indexOf(aa) != 0:          # 시안 순서: Aa · 체크 · 글머리 · 들여쓰기 | 알림 · 잠금 · ⋯
            self._aa_index = self.fmt_bar.indexOf(aa)
            self.fmt_bar.removeWidget(aa)
            self.fmt_bar.insertWidget(0, aa)
            self.fmt_bar.removeWidget(self.btn_check)
            self.fmt_bar.insertWidget(1, self.btn_check)
        elif not ios and getattr(self, '_aa_index', None) is not None:
            self.fmt_bar.removeWidget(aa)
            self.fmt_bar.insertWidget(self._aa_index, aa)
            self.fmt_bar.removeWidget(self.btn_check)
            self.fmt_bar.insertWidget(self.fmt_bar.indexOf(self.btn_num) + 1, self.btn_check)
            self._aa_index = None
            aa.setText("Aa ▾" if not self.sub_fmt_widget.isVisible() else "Aa ▴")
            self.lbl_alarm.setPixmap(QPixmap())
            self.lbl_alarm.setText("⏰")
        layout = self.content_container.layout()
        # 그림자는 담긴 칸 밖으로 못 나가 아래쪽이 잘려 보이므로, iOS 에서는 캡슐 아래에 그림자 자리를 둠
        layout.setContentsMargins(0, 0, 0, 14 if ios and not rolled else 0)
        if ios:
            self.fmt_widget.setFixedWidth(self.fmt_widget.sizeHint().width())
            layout.setAlignment(self.fmt_widget, Qt.AlignmentFlag.AlignHCenter)
            if self.fmt_widget.graphicsEffect() is None:
                from PyQt6.QtWidgets import QGraphicsDropShadowEffect
                shadow = QGraphicsDropShadowEffect(self.fmt_widget)
                shadow.setBlurRadius(22)
                shadow.setOffset(0, 2)
                shadow.setColor(QColor(0, 0, 0, 34))
                self.fmt_widget.setGraphicsEffect(shadow)
        else:
            self.fmt_widget.setMinimumWidth(0)
            self.fmt_widget.setMaximumWidth(16777215)
            layout.setAlignment(self.fmt_widget, Qt.AlignmentFlag(0))
            self.fmt_widget.setGraphicsEffect(None)

    def _capsule_marks(self, capsule: bool) -> None:
        """iOS 접은 메모: 왼쪽에 메모 색의 얇은 세로 띠, 크기 조절은 손잡이 대신 오른쪽 가장자리."""
        self.lbl_dot.setVisible(capsule)
        self.grip.setVisible(not capsule)                # 낮은 막대에서는 손잡이가 펼치기 버튼을 덮음
        self.rolled_edge.setVisible(capsule)
        if capsule:
            c = QColor(self.stored_bg_color())
            h, s, v, _ = c.getHsvF()
            dot = QColor.fromHsvF(max(h, 0.0), 0.75 if s > 0.05 else 0.0, 0.85 if s > 0.05 else 0.55)
            self.lbl_dot.setFixedSize(self.ROLLED_STRIPE, max(14, self.height() - 18))
            self.lbl_dot.setStyleSheet(f"background: {dot.name()}; border-radius: 1px;")
            self.rolled_edge.place()
        elif not self.is_ios_look():
            self._apply_icons(self.memo_data.get('is_pinned', False), self.memo_data.get('is_code_memo', False),
                              self.is_dark_bg(), self._is_rolled_up)

    def _ios_icons(self) -> None:
        """iOS 디자인: 시안의 가는 선 아이콘(고정·접기/펴기·⋯, 서식 캡슐의 버튼들)."""
        from ui import ios_icons, ios_style
        from PyQt6.QtCore import QSize
        ink = QColor("#FFFFFF" if self.is_dark_bg() else "#1C1C1E")
        soft = QColor(ink)
        soft.setAlphaF(0.66)
        soft_name, ink_name = soft.name(QColor.NameFormat.HexArgb), ink.name()
        pinned = bool(self.memo_data.get('is_pinned', False))
        rolled = self._is_rolled_up
        pairs = [(self.btn_pin, "pin_on" if pinned else "pin", ink_name if pinned else soft_name, 15),
                 (self.btn_min, "down" if rolled else "up", soft_name, 15),
                 (self.btn_more, "more", soft_name, 15), (self.btn_close, "close", soft_name, 14),
                 (self.btn_bullet, "bullet", ink_name, 18), (self.btn_check, "checklist", ink_name, 18),
                 (self.btn_indent, "indent", ink_name, 18), (self.btn_fmt_bell, "bell", ink_name, 18),
                 (self.btn_fmt_lock, "lock", ink_name, 18), (self.btn_fmt_more, "more", ink_name, 18)]
        for btn, name, color, size in pairs:
            btn.setText("")
            btn.setIcon(ios_icons.icon(name, color, size))
            btn.setIconSize(QSize(size, size))
        ios_style.fold_button(self, rolled)
        self.btn_toggle_sub_fmt.setText("Aa")
        self.lbl_alarm.setText("")
        self.lbl_alarm.setPixmap(ios_icons.pixmap("bell", soft_name, 14))

    def show_lock_menu(self) -> None:
        """서식 캡슐의 자물쇠: 암호 걸기·잠그기·바꾸기 메뉴."""
        from PyQt6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.setStyleSheet(modern_style.menu_qss(self.memo_window_get_settings()))
        self._add_lock_actions(menu)
        ios_menu.dress(menu, self.memo_window_get_settings())
        menu.exec(self.btn_fmt_lock.mapToGlobal(QPoint(0, -menu.sizeHint().height() - 4)))

    def apply_look(self) -> None:
        """색·고정·테마·설정처럼 모양만 바뀌었을 때 부릅니다. 본문은 다시 채우지 않습니다.

        본문을 다시 채우면 커서가 맨 앞으로 가고 스크롤과 실행 취소 기록이 사라지므로,
        내용이 달라진 것이 아닐 때는 이쪽을 씁니다.
        """
        self.apply_data(refill=False)

    def apply_data(self, refill: bool = True) -> None:
        """memo_data 를 창에 반영합니다. refill 이 꺼져 있으면 본문은 그대로 두고 모양만 맞춥니다."""
        if getattr(self, '_is_applying_data', False):
            return
        self._is_applying_data = True
        try:
            # 아래에서 memo_data['content']로 편집기를 다시 채우므로, 자동 저장 대기 중인 입력을 먼저 반영해 둡니다.
            was_modified = hasattr(self, 'text_edit') and self._auto_save_timer.isActive() \
                and self.text_edit.document().isModified()
            if self._auto_save_timer.isActive() and hasattr(self, 'text_edit'):
                self.memo_data['content'] = self.current_content()
            self._apply_data_internal(refill)
            modern_style.apply_memo(self)
            self.apply_style_chrome()
            self.refresh_markdown_view()
            # 화면을 다시 채우는 것은 수정이 아닙니다. 저장을 기다리던 입력이 있었을 때만 '고침' 표시를 유지합니다.
            if refill:
                self.text_edit.document().setModified(bool(was_modified))
        finally:
            self._is_applying_data = False

    def _apply_data_internal(self, refill: bool = True) -> None:
        is_pinned = self.memo_data.get('is_pinned', False)
        self._apply_window_flags(is_pinned)

        is_code_memo = self.memo_data.get('is_code_memo', False)
        is_dark = self.is_dark_bg()
        rolled = self._is_rolled_up
        self._apply_icons(is_pinned, is_code_memo, is_dark, rolled)

        self.btn_min.setToolTip("펼치기 (Ctrl+M)" if rolled else "접기 (Ctrl+M)")
        self.btn_max.setVisible(not rolled and not self.is_ios_look())
        for code_only in (self.btn_format_code, self.btn_code_theme, self.code_lang_box, self.btn_lang_icon):
            code_only.setVisible(is_code_memo and not rolled)
        self.title_edit.setStyleSheet(self._title_color_stylesheet(12.0))

        if is_code_memo:
            self._apply_code_look()
        else:
            self._recolor_default_text(is_dark)

        font_family = self.memo_data.get(
            'font_family',
            self.memo_window_get_settings().get('default_font_family', 'D2Coding')
        )
        font = QFont(font_family, self.memo_data.get('font_size', 11))
        self.text_edit.setFont(font)

        self.title_edit.setText(self.memo_data.get('title',''))
        self.title_edit.setCursorPosition(0)
        self.title_edit.deselect()
        self.refresh_reminder_badge()
        self.refresh_progress()
        self.text_edit.refresh_check_marks()

        self._is_updating_from_explorer = True
        if refill:
            cnt = str(self.memo_data.get('content',''))
            self.text_edit.setHtml(cnt) if is_html_content(cnt) else self.text_edit.setPlainText(cnt)

        # 📌 불투명도 100% 기본값 적용 (사용자가 변경한 opacity 설정 유지)
        target_opacity = float(self.memo_data.get('opacity', 1.0))
        self.setWindowOpacity(target_opacity)

        self.apply_line_bg_style()
        self.text_edit.update_line_number_area()
        self._apply_seal_state()

        self._is_updating_from_explorer = False
        self._apply_place()

    def _apply_window_flags(self, is_pinned: bool) -> None:
        """창 종류와 '항상 위' 고정. 달라졌을 때만 바꿉니다. (바꾸면 창이 숨겨지므로 보이던 창은 다시 보임)"""
        target_flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if is_pinned:
            target_flags |= Qt.WindowType.WindowStaysOnTopHint

        current_flags = self.windowFlags()
        if (current_flags & (Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)) != target_flags:
            was_visible = self.isVisible()
            self.setWindowFlags(target_flags)
            if was_visible:
                self.show()

    def _apply_icons(self, is_pinned: bool, is_code_memo: bool, is_dark: bool, rolled: bool) -> None:
        """아이콘 (바탕 밝기에 맞춘 색). 버튼·바탕의 모양은 apply_data() 끝에서 디자인 스타일이 입힙니다."""
        if getattr(self, 'ui_manager', None) and hasattr(self.ui_manager, 'get_theme_icon'):
            icon = self.ui_manager.get_theme_icon
            ink = "#FFFFFF" if is_dark else "#1C1C1E"
            self.btn_pin.setIcon(icon("pin_icon_True.svg" if is_pinned else "pin_icon_False.svg", is_dark, override_color=ink))
            self.btn_min.setIcon(icon("maximize.svg" if rolled else "rollup.svg", is_dark, override_color=ink))
            self.btn_max.setIcon(icon("maximize.svg", is_dark, override_color=ink))
            self.btn_close.setIcon(icon("close.svg", is_dark, override_color="#FF453A"))
            self.s_prev_btn.setIcon(icon("arrow left.svg", is_dark, override_color=ink))
            self.s_next_btn.setIcon(icon("arrow right.svg", is_dark, override_color=ink))
            self.btn_format_code.setIcon(icon("restart-icon.svg", is_dark))
            self.btn_bullet.setIcon(icon("bullet_icon_177745.svg", is_dark))
            self.btn_num.setIcon(icon("list_numbers_icon_172368.svg", is_dark))
            self.btn_indent.setIcon(icon("들여쓰기.svg", is_dark))
            self.btn_check.setIcon(modern_style.checkbox_icon(ink))
            self.btn_outdent.setIcon(icon("내어쓰기.svg", is_dark))
            if is_code_memo:
                code_is_dark = self.memo_data.get('code_theme', 'dark') == "dark"
                self.btn_code_theme.setIcon(icon("litemode.svg" if code_is_dark else "darkmod.svg", is_dark))
                self.btn_lang_icon.setIcon(icon("language.svg", is_dark, override_color="#FFFFFF" if is_dark else "#000000"))

    def _apply_code_look(self) -> None:
        """코드 메모: 테마 버튼 글자, 고른 언어, 구문 강조."""
        code_theme = self.memo_data.get('code_theme', 'dark')
        lang = self.memo_data.get('code_lang', 'JSON')
        self.btn_code_theme.setText(" 라이트" if code_theme == "dark" else " 다크")
        self.code_lang_box.blockSignals(True)
        self.code_lang_box.setCurrentText(lang)
        self.code_lang_box.blockSignals(False)
        self.highlighter = CodeHighlighter(self.text_edit.document(), lang, code_theme)
        self.highlighter.rehighlight()

    def _recolor_default_text(self, is_dark: bool) -> None:
        """바탕 밝기가 바뀌면 기본 글자색으로 쓴 글자만 새 기본색으로 바꿉니다. (직접 고른 색은 유지)"""
        text_c = self._memo_theme_palette()['text']
        old_colors = ["#000000", "#1C1C1E", "#333333"] if is_dark else ["#FFFFFF", "#F2F2F7", "#CCCCCC"]
        doc = self.text_edit.document()
        for i in range(doc.blockCount()):
            block = doc.findBlockByNumber(i)
            it = block.begin()
            while not it.atEnd():
                frag = it.fragment()
                fmt = frag.charFormat()
                if fmt.foreground().color().name().upper() in old_colors:
                    fmt.setForeground(QColor(text_c))
                    cursor = QTextCursor(block)
                    cursor.setPosition(frag.position())
                    cursor.setPosition(frag.position() + frag.length(), QTextCursor.MoveMode.KeepAnchor)
                    cursor.mergeCharFormat(fmt)
                it += 1

    def _apply_seal_state(self) -> None:
        """잠긴(또는 읽을 수 없는) 메모는 편집을 막고 안내 문구를 보여줍니다."""
        self.text_edit.setReadOnly(self.is_sealed())
        if self.memo_data.get('_locked'):
            self.text_edit.setPlaceholderText("")          # 잠긴 메모는 가림막이 본문 자리를 덮고 안내합니다.
        elif self.memo_data.get('_unreadable'):
            self.text_edit.setPlaceholderText(
                ios_menu.tidy("⚠ 본문을 복호화할 수 없는 메모입니다. (원본은 그대로 보존됩니다)"))
        else:
            self.text_edit.setPlaceholderText("")
        self.lock_overlay.refresh()
        self.refresh_lock_badge()

    def _apply_place(self) -> None:
        """창의 자리와 크기, 접힌 상태."""
        is_rolled = getattr(self, '_is_rolled_up', False) or self.memo_data.get('is_rolled_up', False)
        was_rolled = getattr(self, '_is_rolled_up', False)
        rolled_h = self._get_rolled_height()            # settings의 default_rolled_height를 우선 적용
        if is_rolled:
            self.memo_data['rolled_height'] = rolled_h
        # 이미 보이는 창은 지금 자리를 지키고, 숨어 있던 창은 고정해 둔 자리나 마지막 자리로 갑니다. (잠긴 메모는 암호 입력용 크기로)
        x, y, target_w, target_h = memo_geometry.show_target(
            self.memo_data, is_rolled, self.isVisible(), (self.x(), self.y()), rolled_h, self._pinned(is_rolled),
            getattr(self, '_normal_height', 300))
        x, y = self._clamp_to_screen(self._screen_area_for(x, y, target_w, target_h), x, y, target_w, target_h)
        self._apply_fold_state(is_rolled, x, y, target_w, target_h)

    def change_color(self, c: str) -> None:
        self.memo_data['bg_color'] = c
        self.apply_look()
        self.show()
        if hasattr(self, 'bg'):
            self.bg.style().unpolish(self.bg)
            self.bg.style().polish(self.bg)
            self.bg.update()
            self.bg.repaint()
        self.update()
        self.repaint()
        self.text_edit.viewport().update()
        self.text_edit.viewport().repaint()
        self.save_callback(self.memo_data)
        if getattr(self, 'ui_manager', None) and self.ui_manager.explorer_window and self.ui_manager.explorer_window.isVisible():
            self.ui_manager.explorer_window.update_table()
