"""동기화 중에 누른 동기화 버튼이 전체를 다시 훑는지 확인합니다."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_core import FakeDrive
from core.sync_manager import SyncManager


class SyncButtonTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher = mock.patch.object(Path, "home", return_value=Path(tmp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_sync_button_pressed_during_a_sync_scans_everything(self) -> None:
        sm = SyncManager(FakeDrive())
        sm.settings["use_sync"] = True
        workers = []
        with mock.patch.object(sm, "_start_worker", workers.append):
            sm._full_scan_pending = False
            sm._start_sync()                                        # 바뀐 것만 보는 동기화가 도는 중에
            self.assertEqual(workers[-1].push_ids, set())
            sm.sync_all()                                           # 동기화 버튼
            self.assertEqual(len(workers), 1)
            sm._on_sync_cycle_done(True, "")
            sm._start_sync()
            self.assertIsNone(workers[-1].push_ids)
            self.assertFalse(workers[-1].quiet)
            sm._on_sync_cycle_done(False, "")                       # 전체를 훑다가 실패하면 다음에도 전체
            sm._start_sync()
            self.assertIsNone(workers[-1].push_ids)
            sm._on_sync_cycle_done(True, "")
            sm._start_sync()
            self.assertEqual(workers[-1].push_ids, set())


if __name__ == "__main__":
    unittest.main()
