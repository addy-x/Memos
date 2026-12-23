"""메모 창에서 바꾼 색·고정·투명도·줄 번호가 다른 기기에 전해지고, 나중에 되돌아오지 않는지 확인합니다."""
import unittest

from support import UiTestCase
from core.sync_worker import SyncWorker, version_dt
from test_core import FakeDrive


class WindowPropertyTest(UiTestCase):
    MEMO, NAME = "memo-0001", "memo-0001.json"

    def setUp(self) -> None:
        super().setUp()
        self.drive = self.sm.drive_api = FakeDrive()
        self.sync()
        self.w = self.open_window(self.MEMO)

    def sync(self) -> None:
        worker = SyncWorker(self.sm)
        worker.pulled.connect(self.sm.on_memos_pulled)
        worker.run_sync()

    def _opacity(self) -> None:
        self.w._update_opacity(60)
        self.w._wheel_save_timer.stop()
        self.w._wheel_save_timer.timeout.emit()

    CHANGES = (("bg_color", "#FCE7F3", lambda t: t.w.change_color("#FCE7F3")),
               ("is_pinned", True, lambda t: t.w.toggle_pin()),
               ("show_line_numbers", True, lambda t: t.w.toggle_line_numbers()),
               ("show_line_bg", True, lambda t: t.w.toggle_line_bg()),
               ("opacity", 0.6, _opacity))

    def test_each_change_is_newer_than_what_other_devices_have(self) -> None:
        for key, value, change in self.CHANGES:
            with self.subTest(key):
                theirs = version_dt(self.drive.files[self.NAME][0])
                modified = self.disk(self.MEMO)["updated_at"]
                change(self)
                self.assertEqual(self.disk(self.MEMO)[key], value)
                self.assertGreater(version_dt(self.disk(self.MEMO)), theirs)
                self.assertEqual(self.disk(self.MEMO)["updated_at"], modified)      # 본문을 고친 것은 아님
                self.sync()
                self.assertEqual(self.drive.files[self.NAME][0][key], value)

    def test_change_survives_an_older_edit_arriving_from_elsewhere(self) -> None:
        """PC에서 색을 바꾼 뒤에, 그보다 먼저 폰에서 고친 속성이 도착해도 PC의 색이 남습니다."""
        self.drive.put(self.NAME, dict(self.drive.files[self.NAME][0], bg_color="#E0F2FE", meta_updated_at="2026-02-01T00:00:00"))
        self.w.change_color("#FCE7F3")
        self.sync()
        self.assertEqual(self.disk(self.MEMO)["bg_color"], "#FCE7F3")
        self.assertEqual(self.drive.files[self.NAME][0]["bg_color"], "#FCE7F3")

    def test_moving_the_window_is_not_a_change(self) -> None:
        self.w.move(self.w.x() + 40, self.w.y() + 40)
        self.w.remember_geometry()
        self.w.save_callback(self.w.memo_data)
        self.assertNotIn("meta_updated_at", self.disk(self.MEMO))


if __name__ == "__main__":
    unittest.main()
