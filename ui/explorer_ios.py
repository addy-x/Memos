"""디자인 스타일에 따라 메모 탐색기의 화면을 바꿔 끼웁니다.

Modern·Neo: 탐색기 본래 화면(제목 줄·폴더·목록 표·미리보기·버튼 줄).
iOS(컬러·흑백): ui/ios_explorer_view.py 의 3단 화면(사이드바 · 날짜별 목록 · 미리보기).

3단 화면은 본래 화면보다 넓어야 하므로, 폴더 사이드바처럼 그만큼을 '덧붙는 너비'(_preview_extra)로 셉니다.
그래서 저장되는 창 크기와 글자 크기 계산은 디자인을 바꿔도 그대로입니다.
미리보기 칸을 숨기면 덧붙는 너비가 0 이 되어 창이 그만큼 좁아집니다. (ios_preview_open, PC마다 기억)
(MemoExplorerWindow 에 섞어 쓰는 부분)
"""
from ui import modern_style


class ExplorerIosMixin:
    """iOS 디자인일 때 3단 화면으로 바꾸기."""

    IOS_EXTRA_WIDTH = 420                 # 3단 화면이 본래 화면보다 더 쓰는 너비

    def is_three_columns(self) -> bool:
        return modern_style.is_ios(self.ui_manager.sync_manager.settings)

    def preview_extra(self) -> int:
        """3단 화면 때문에 덧붙인 너비. (Modern·Neo 는 0)"""
        return getattr(self, '_preview_extra', 0)

    def apply_explorer_arrangement(self) -> None:
        """디자인 스타일에 맞는 화면을 보여 줍니다. 이미 그 화면이면 아무것도 하지 않습니다."""
        three = self.is_three_columns()
        if three == self._three_columns:
            return
        self._three_columns = three
        if three and self.ios_view is None:
            from ui.ios_explorer_view import IosExplorerView
            self.ios_view = IosExplorerView(self)
            outer = self.bg.layout()
            outer.insertWidget(outer.indexOf(self.classic_box) + 1, self.ios_view, 1)
        self.classic_box.setVisible(not three)
        if self.ios_view is not None:
            self.ios_view.setVisible(three)
        # 3단 화면은 창 가장자리까지 채우고(사이드바 바탕이 모서리에 닿음), 본래 화면은 안쪽 여백을 둡니다.
        self.bg.layout().setContentsMargins(*((0, 0, 0, 0) if three else (20, 20, 20, 20)))
        self.apply_folder_ui_mode()                       # iOS 에서는 본래의 폴더 사이드바를 숨김 (덧붙는 너비를 바꾸기 전에)
        self._fit_ios_preview()
        if three:
            self.ios_view.apply_style()
            self.ios_view.render()

    # ── 미리보기 칸 켜고 끄기 ────────────────────────────────────────────────
    def ios_preview_open(self) -> bool:
        return bool(self.ui_manager.sync_manager.settings.get('ios_preview_open', True))

    def toggle_ios_preview(self) -> None:
        self.ui_manager.sync_manager.save_settings({'ios_preview_open': not self.ios_preview_open()})
        self._fit_ios_preview()
        self.ios_view.apply_style()

    def _fit_ios_preview(self) -> None:
        """미리보기 칸을 설정대로 보이거나 숨기고, 창 너비를 그만큼 바꿉니다."""
        opening = self._three_columns and self.ios_preview_open()
        if self._three_columns:
            self.ios_view.show_preview(opening)
        extra = self.IOS_EXTRA_WIDTH if opening else 0
        delta = extra - self.preview_extra()
        self._preview_extra = extra                       # 먼저 바꿔 두어야 최소 크기·본래 너비 계산이 맞음
        if self.isMaximized():                            # 최대화 중에는 못 바꾸므로, 복원할 때 한꺼번에
            self._late_width += delta
        else:
            self._grow_sideways(delta, to_left=False, stay_on_screen=True)

    def _apply_late_width(self) -> None:
        """최대화한 동안 미뤄 둔 너비 변화를 복원한 창에 반영합니다."""
        if self._late_width and not self.isMaximized() and not self.isMinimized():
            delta, self._late_width = self._late_width, 0
            # 이때는 창이 아직 최대화한 크기일 수 있어, 기억해 둔 본래 크기에서 시작합니다.
            start = self._normal_geometry or self.normalGeometry()
            self._grow_sideways(delta, to_left=False, stay_on_screen=True, start=start)

    def open_previewed_memo(self) -> None:
        """미리보기에 보이는 메모를 메모 창으로 엽니다."""
        if self.ios_view is not None and self.ios_view.isVisibleTo(self):
            self.ios_view.open_memo()
            return
        m = self._preview_memo()
        if m and not self.is_trash_mode and m.get('id'):
            self.ui_manager.show_specific_memo(m['id'])
