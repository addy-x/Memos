"""설정 파일을 읽지 못했을 때 원래 설정(동기화 주소 등)을 잃지 않는지 확인합니다."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_core import FakeDrive
from core import shared_settings
from core.sync_manager import SyncManager

URL = "https://script.google.com/macros/s/AAA/exec"


class SettingsRecoveryTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        patcher = mock.patch.object(Path, "home", return_value=self.home)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.base = self.home / ".memoit_custom"
        self.base.mkdir()
        self.path = self.base / "settings.json"
        self.memos = self.home / "내 메모"
        self.path.write_text(json.dumps({"drive_folder_id": URL, "drive_access_token": "t", "use_sync": True, "app_theme": "dark",
                                         "local_memo_path": str(self.memos)}, ensure_ascii=False), encoding="utf-8")

    def broken_copies(self) -> list:
        return [p.read_text(encoding="utf-8") for p in self.base.glob("settings.broken-*.json")]

    def test_broken_file_is_restored_from_the_last_good_copy(self) -> None:
        SyncManager(FakeDrive())                                    # 한 번은 제대로 읽음
        text = self.path.read_text(encoding="utf-8")
        self.path.write_text(text[:40], encoding="utf-8")           # 쓰다 만 파일
        sm = SyncManager(FakeDrive())
        self.assertEqual(sm.settings["drive_folder_id"], URL)
        self.assertEqual(sm.local_path, self.memos)
        sm.save_settings({"explorer_folder": "업무"})
        saved = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual((saved["drive_folder_id"], saved["explorer_folder"]), (URL, "업무"))
        self.assertEqual(self.broken_copies(), [text[:40]])
        self.assertTrue(sm.settings_notice)

    def test_without_a_good_copy_the_broken_file_is_kept(self) -> None:
        broken = self.path.read_text(encoding="utf-8")[:-1]
        self.path.write_text(broken, encoding="utf-8")
        sm = SyncManager(FakeDrive())
        sm.save_settings({"explorer_folder": "업무"})
        self.assertEqual(self.broken_copies(), [broken])
        self.assertIn(URL, self.broken_copies()[0])
        self.assertTrue(sm.settings_notice)
        # 기본값으로 켜졌으므로, 다시 동기화를 켜도 다른 기기의 설정을 덮지 않는다.
        self.assertTrue(sm.settings.get(shared_settings.NEW_PC_KEY))

    def test_file_that_stays_unreadable_is_never_overwritten(self) -> None:
        original = self.path.read_bytes()
        real_open = open

        def locked(file, *args, **kwargs):
            if Path(str(file)) == self.path:
                raise PermissionError("다른 프로그램이 잡고 있음")
            return real_open(file, *args, **kwargs)

        with mock.patch("builtins.open", locked), mock.patch("time.sleep"):
            sm = SyncManager(FakeDrive())
            sm.save_settings({"explorer_folder": "업무"})
        self.assertEqual(self.path.read_bytes(), original)

    def test_file_locked_for_a_moment_is_read_again(self) -> None:
        real_open, tries = open, []

        def busy(file, *args, **kwargs):
            if Path(str(file)) == self.path and len(tries) < 2:
                tries.append(1)
                raise PermissionError("백신이 검사 중")
            return real_open(file, *args, **kwargs)

        with mock.patch("builtins.open", busy), mock.patch("time.sleep"):
            sm = SyncManager(FakeDrive())
        self.assertEqual(sm.settings["drive_folder_id"], URL)
        self.assertFalse(sm.settings_notice)
        self.assertEqual(self.broken_copies(), [])


if __name__ == "__main__":
    unittest.main()
