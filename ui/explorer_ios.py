"""디자인 스타일에 따라 메모 탐색기의 화면을 바꿔 끼웁니다.

Modern·Neo: 탐색기 본래 화면(제목 줄·폴더·목록 표·미리보기·버튼 줄).
iOS(컬러·흑백): ui/ios_explorer_view.py 의 화면(사이드바 · 날짜별 목록 · 그 아래 미리보기).

디자인을 바꾸거나 미리보기 칸을 켜고 꺼도 창 크기는 그대로이고, 목록 아래에서 미리보기가 열리고 닫힙니다.
(미리보기를 켜 두었는지는 ios_preview_open, PC마다 기억)
(MemoExplorerWindow 에 섞어 쓰는 부분)
"""
from ui import modern_style


class ExplorerIosMixin:
    """iOS 디자인일 때 3단 화면으로 바꾸기."""

    def is_three_columns(self) -> bool:
        return modern_style.is_ios(self.ui_manager.sync_manager.settings)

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
        self.apply_folder_ui_mode()                       # iOS 에서는 본래의 폴더 사이드바를 숨김
        if three:
            self.ios_view.show_preview(self.ios_preview_open())
            self.ios_view.apply_style()
            self.ios_view.render()

    # ── 미리보기 칸 켜고 끄기 ────────────────────────────────────────────────
    def ios_preview_open(self) -> bool:
        return bool(self.ui_manager.sync_manager.settings.get('ios_preview_open', True))

    def toggle_ios_preview(self) -> None:
        self.ui_manager.sync_manager.save_settings({'ios_preview_open': not self.ios_preview_open()})
        self.ios_view.show_preview(self.ios_preview_open())
        self.ios_view.apply_style()

    def open_previewed_memo(self) -> None:
        """미리보기에 보이는 메모를 메모 창으로 엽니다."""
        if self.ios_view is not None and self.ios_view.isVisibleTo(self):
            self.ios_view.open_memo()
            return
        m = self._preview_memo()
        if m and not self.is_trash_mode and m.get('id'):
            self.ui_manager.show_specific_memo(m['id'])
