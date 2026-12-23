"""앱이 켜져 있는 동안 메모 스킬이 파일에 적은 알림을 앱이 알아채는지 확인합니다."""
import datetime
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from support import UiTestCase, app

SCRIPT = Path(__file__).resolve().parent.parent / ".claude" / "skills" / "memo-app" / "scripts" / "memos.py"


class OutsideReminderTest(UiTestCase):
    MEMO = "memo-0001"

    def setUp(self) -> None:
        super().setUp()
        self.ui.look_for_outside_changes()
        app.processEvents()

    def skill(self, *args: str) -> None:
        env = {**os.environ, "MEMOS_HOME": str(self.home / ".memoit_custom"), "MEMOS_DIR": str(self.memo_dir), "PYTHONUTF8": "1"}
        done = subprocess.run([sys.executable, str(SCRIPT), *args], env=env, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stderr)

    def tick(self) -> None:
        self.assertTrue(self.ui._outside_timer.isActive())
        self.ui._outside_timer.timeout.emit()
        app.processEvents()

    def test_reminder_set_by_the_skill_is_scheduled_and_rings(self) -> None:
        self.assertFalse(self.ui._reminder_timer.isActive())
        self.skill("remind", self.MEMO, "--at", "+30m")
        self.tick()
        self.assertIn(self.MEMO, self.sm.reminders)
        self.assertTrue(self.ui._reminder_timer.isActive())
        self.assertLess(self.ui._reminder_timer.remainingTime(), 31 * 60 * 1000)

        self.sm.reminders[self.MEMO]["at"] = (datetime.datetime.now() - datetime.timedelta(seconds=1)).isoformat()
        self.ui.check_reminders()
        self.assertEqual(len(self.ui._reminder_popups), 1)
        self.ui._reminder_popups[0].close()

    def test_open_window_learns_it_too_and_does_not_erase_it(self) -> None:
        w = self.open_window(self.MEMO)
        self.skill("remind", self.MEMO, "--at", "+30m")
        self.tick()
        self.assertEqual(w.memo_data["reminder"], self.sm.reminders[self.MEMO])
        w.save_callback(w.memo_data)                         # 창을 옮기는 등으로 저장돼도
        self.assertIn("reminder", self.disk(self.MEMO))
        self.skill("remind", self.MEMO, "--off")
        self.tick()
        self.assertNotIn("reminder", w.memo_data)
        self.assertFalse(self.ui._reminder_timer.isActive())

    def test_nothing_is_read_while_nothing_changes(self) -> None:
        self.tick()
        reads = []
        real = self.sm.load_local_memos
        self.sm.load_local_memos = lambda: reads.append(1) or real()
        self.tick()
        self.assertEqual(reads, [])
        path = self.memo_dir / f"{self.MEMO}.json"
        memo = json.loads(path.read_text(encoding="utf-8"))
        memo["title"] = "바깥에서"
        self.sm.save_memo_locally(memo)
        self.tick()
        self.assertEqual(reads, [1])


if __name__ == "__main__":
    unittest.main()
