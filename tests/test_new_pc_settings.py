"""새 PC가 이미 쓰던 드라이브에 처음 연결할 때, 다른 기기의 설정을 덮지 않는지 확인합니다."""
import unittest
from unittest import mock

import test_core
from core.sync_worker import SyncWorker


class FirstSyncOfNewPcTest(test_core.SyncManagerTestCase):
    """설정 파일이 없는 새 PC가, 이미 쓰던 드라이브에 처음 연결하는 경우."""

    FILE = "_settings.json"

    def setUp(self) -> None:
        super().setUp()
        self.sm.settings_path.unlink()
        self.sm = test_core.SyncManager(self.drive)

    def sync(self) -> None:
        worker = SyncWorker(self.sm)
        worker.settings_pulled.connect(self.sm.apply_remote_settings)
        worker.run_sync()

    THEIRS = {"updated_at": "2026-01-01T00:00:00", "settings": {"folders": ["업무", "여행"], "app_theme": "dark"}}

    def test_settings_already_on_the_drive_win(self) -> None:
        self.drive.put(self.FILE, self.THEIRS)
        self.sm.save_settings({"folders": ["개인", "업무", "사용 안내"]})     # 첫 실행 때 안내 메모를 만들며 바뀌는 값
        self.sm = test_core.SyncManager(self.drive)                       # 앱을 다시 켠 뒤 주소를 넣은 경우
        self.sync()
        self.assertEqual(self.drive.files[self.FILE][0], self.THEIRS)
        self.assertEqual((self.sm.settings["folders"], self.sm.settings["app_theme"]), (["업무", "여행"], "dark"))
        self.sm.save_settings({"folders": ["여행", "업무"]})                # 그 뒤로 바꾼 것은 전해짐
        self.sync()
        self.assertEqual(self.drive.files[self.FILE][0]["settings"]["folders"], ["여행", "업무"])

    def test_first_pc_ever_uploads_its_settings(self) -> None:
        self.sync()
        self.assertIn("folders", self.drive.files[self.FILE][0]["settings"])
        self.sm.save_settings({"app_theme": "dark"})
        self.sync()
        self.assertEqual(self.drive.files[self.FILE][0]["settings"]["app_theme"], "dark")

    def test_failed_first_sync_does_not_count(self) -> None:
        self.drive.put(self.FILE, self.THEIRS)
        with mock.patch.object(self.drive, "download_file", lambda name: None):
            self.sync()
        self.sync()
        self.assertEqual(self.sm.settings["folders"], ["업무", "여행"])


if __name__ == "__main__":
    unittest.main()
