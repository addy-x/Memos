"""메모 창에 입력하는 동안 다른 기기의 수정·삭제가 도착해도 어느 쪽 글도 사라지지 않는지 확인합니다."""
import json
import unittest

from support import UiTestCase
from core.sync_worker import SyncWorker
from test_core import FakeDrive


class TypingDuringSyncTest(UiTestCase):
    MEMO = "memo-0001"
    NAME = "memo-0001.json"

    def setUp(self) -> None:
        super().setUp()
        self.drive = FakeDrive()
        self.sm.drive_api = self.drive
        self.sync()                                      # 양쪽이 같은 상태에서 시작

    def worker(self, push_ids=None) -> SyncWorker:
        worker = SyncWorker(self.sm)
        worker.push_ids = push_ids
        worker.pulled.connect(self.sm.on_memos_pulled)
        worker.removed.connect(self.sm.on_memos_removed)
        return worker

    def sync(self) -> SyncWorker:
        worker = self.worker()
        worker.run_sync()
        return worker

    def edit_on_phone(self, text: str, updated_at: str = "2026-03-01T00:00:00") -> None:
        memo = dict(self.drive.files[self.NAME][0], content=text, updated_at=updated_at)
        self.drive.put(self.NAME, memo)

    def plain_texts(self) -> list:
        return [m["content"] for m in self.sm.load_local_memos()]

    def typed(self, text: str):
        w = self.open_window(self.MEMO)
        w.text_edit.setPlainText(text)
        w.text_edit.document().setModified(True)
        w.update_content()
        self.assertTrue(w._auto_save_timer.isActive())
        return w

    def test_phone_edit_survives_as_a_copy_while_typing_here(self) -> None:
        w = self.typed("PC에서 쓰는 중")
        self.edit_on_phone("폰에서 고친 글")
        first = self.sync()
        self.assertEqual(w.text_edit.toPlainText(), "PC에서 쓰는 중")        # 입력 중인 화면은 그대로
        self.assertEqual(self.drive.files[self.NAME][0]["content"], "폰에서 고친 글")
        self.assertIn(self.MEMO, first.unsent_ids)                          # 다음 동기화에서 다시 봄

        self.assertTrue(w.flush_auto_save())
        self.sync()
        self.assertIn("PC에서 쓰는 중", self.drive.files[self.NAME][0]["content"])
        self.assertIn("폰에서 고친 글", self.plain_texts())
        copies = [m for m, _ in self.drive.files.values() if str(m.get("title", "")).endswith("(충돌 사본)")]
        self.assertEqual([m["content"] for m in copies], ["폰에서 고친 글"])
        self.sync()
        self.assertEqual(self.plain_texts().count("폰에서 고친 글"), 1)       # 사본은 한 번만

    def test_phone_edit_is_shown_when_the_input_came_to_nothing(self) -> None:
        w = self.typed("잠깐")
        self.edit_on_phone("폰에서 고친 글")
        self.sync()
        w._auto_save_timer.stop()                                           # 되돌려서 저장할 것이 없어진 경우
        w._dirty_since = None
        self.sync()
        self.assertEqual(w.text_edit.toPlainText(), "폰에서 고친 글")

    def test_input_that_starts_just_after_the_file_was_replaced(self) -> None:
        w = self.open_window(self.MEMO)
        self.edit_on_phone("폰에서 고친 글")
        worker = SyncWorker(self.sm)                                        # 신호가 도착하기 전에 입력이 시작됨
        worker.run_sync()
        w.text_edit.setPlainText("PC에서 쓰는 중")
        w.update_content()
        self.sm.on_memos_pulled([self.MEMO])
        w.flush_auto_save()
        self.assertIn("폰에서 고친 글", self.plain_texts())
        self.assertTrue(any("PC에서 쓰는 중" in t for t in self.plain_texts()))

    def test_memo_deleted_elsewhere_keeps_the_text_being_typed(self) -> None:
        w = self.typed("지워진 메모에 쓰던 글")
        self.drive.files.pop(self.NAME)
        self.sync()
        self.assertIn(self.MEMO, self.ui.memo_windows)
        w.flush_auto_save()
        self.sync()
        self.assertIn("지워진 메모에 쓰던 글", self.disk(self.MEMO)["content"])
        self.assertIn("지워진 메모에 쓰던 글", self.drive.files[self.NAME][0]["content"])

    def test_input_that_starts_just_after_the_memo_was_removed(self) -> None:
        w = self.open_window(self.MEMO)
        self.drive.files.pop(self.NAME)
        SyncWorker(self.sm).run_sync()                                      # 휴지통으로 옮겨졌지만 창은 아직 모름
        w.text_edit.setPlainText("지워진 메모에 쓰던 글")
        w.update_content()
        self.sm.on_memos_removed([self.MEMO])
        self.assertIn("지워진 메모에 쓰던 글", self.disk(self.MEMO)["content"])
        self.assertTrue(any("지워진 메모에 쓰던 글" in t for t in self.plain_texts()))

    def test_memo_deleted_elsewhere_closes_when_nothing_is_being_typed(self) -> None:
        self.open_window(self.MEMO)
        self.drive.files.pop(self.NAME)
        self.sync()
        self.assertNotIn(self.MEMO, self.ui.memo_windows)
        self.assertFalse((self.memo_dir / self.NAME).exists())

    def test_replaced_memo_is_reported_before_the_rest_is_downloaded(self) -> None:
        """받을 것이 많아도 열린 창은 바로 새 내용이 됩니다. (그사이 창의 옛 내용이 저장되지 않게)"""
        w = self.open_window(self.MEMO)
        self.edit_on_phone("폰에서 고친 글")
        self.drive.put("memo-zzzz.json", {"id": "memo-zzzz", "title": "z", "content": "z", "updated_at": "2026-03-01T00:00:00"})
        seen, download = [], self.drive.download_file

        def spying(name):
            seen.append((name, w.text_edit.toPlainText()))
            return download(name)

        self.drive.download_file = spying
        self.sync()
        self.assertEqual(dict(seen)["memo-zzzz.json"], "폰에서 고친 글")


if __name__ == "__main__":
    unittest.main()
