"""숨겨 둔 탐색기가 들고 있던 옛 목록으로 메모를 덮어쓰지 않는지 확인합니다. (화면 없이 offscreen 으로 실행)"""
import unittest

import support
from support import UiTestCase


class StaleExplorerTest(UiTestCase):
    """탐색기 목록을 그린 뒤 다른 곳(메모 창·동기화·메모 스킬)에서 고친 메모."""

    MEMO = "memo-0001"

    def _edit_elsewhere(self) -> None:
        memo = self.disk(self.MEMO)
        memo.update(content="나중에 고친 글", updated_at="2026-02-01T00:00:00")
        self.assertTrue(self.sm.save_memo_locally(memo))

    def _stale_memo(self, ex) -> dict:
        return ex.table.item(self.row_of(ex, self.MEMO), 2).data(support.Qt.ItemDataRole.UserRole)

    def test_changing_a_property_from_an_old_list_keeps_the_newer_text(self) -> None:
        ex = self.explorer()
        for change in (lambda m: ex.toggle_fav(m), lambda m: ex.change_memo_color(m, "#FEF9C3"),
                       lambda m: ex.toggle_protect(m), lambda m: ex._move_to_folder(m, "업무")):
            stale = self._stale_memo(ex)
            self._edit_elsewhere()
            change(stale)
            self.assertEqual(self.disk(self.MEMO)["content"], "나중에 고친 글")
            self.assertEqual(self.disk(self.MEMO)["updated_at"], "2026-02-01T00:00:00")
            memo = self.disk(self.MEMO)
            memo["content"] = "옛 글"
            self.sm.save_memo_locally(memo)
            ex.refresh()
        saved = self.disk(self.MEMO)
        self.assertEqual((saved["is_favorite"], saved["bg_color"], saved["is_protected"], saved["folder"]),
                         (True, "#FEF9C3", True, "업무"))

    def test_setting_a_reminder_from_an_old_list_keeps_the_newer_text(self) -> None:
        ex = self.explorer()
        stale = self._stale_memo(ex)
        self._edit_elsewhere()
        import ui.explorer_actions as actions
        with support.mock.patch.object(actions, "ask_reminder", lambda *a, **k: (True, {"at": "2099-01-01T09:00:00"})):
            ex.edit_reminder(stale)
        self.assertEqual(self.disk(self.MEMO)["content"], "나중에 고친 글")
        self.assertEqual(self.disk(self.MEMO)["reminder"]["at"][:16], "2099-01-01T09:00")

    def test_a_memo_deleted_meanwhile_does_not_come_back(self) -> None:
        ex = self.explorer()
        stale = self._stale_memo(ex)
        self.sm.delete_memo_locally(self.MEMO)
        ex.toggle_fav(stale)
        self.assertFalse((self.memo_dir / f"{self.MEMO}.json").exists())

    def test_reopening_the_hidden_explorer_shows_the_current_list(self) -> None:
        ex = self.explorer()
        ex.hide()
        self._edit_elsewhere()
        self.explorer()
        self.assertEqual(self._stale_memo(ex)["content"], "나중에 고친 글")


if __name__ == "__main__":
    unittest.main()
