"""예전 암호 방식(v2·v3)의 메모를 새 버전이 최신 방식으로 바꾸는지: 백업, 이어 하기, 다시 돌리기, 동기화, 안내."""
import base64
import copy
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import support
from support import UiTestCase
from PyQt6.QtWidgets import QLabel
from test_core import FakeDrive, SyncManagerTestCase, legacy_v2_payload
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from drive_api import DriveAPI
from core.sync_manager import SyncManager
from core.sync_worker import SyncWorker, shared_part
from utils.crypto_manager import CryptoManager
import utils.crypto_manager as cm


def v3_payload(plain: str, password: str = "pw", iterations: int = 0) -> dict:
    """3 버전: 암호에서 낸 키로 본문을 바로 암호화하던 방식."""
    salt, nonce, rounds = os.urandom(16), os.urandom(12), iterations or cm.MEMO_LOCK_ITERATIONS
    key = CryptoManager.derive_key(password, salt, rounds)
    b64 = lambda b: base64.b64encode(b).decode()
    return {"is_encrypted": True, "version": 3, "iterations": rounds, "salt": b64(salt), "nonce": b64(nonce),
            "ciphertext": b64(AESGCM(key).encrypt(nonce, plain.encode(), None))}


WHEN = "2026-01-01T00:00:00"


class UpgradeCase(SyncManagerTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.base = self.home / ".memoit_custom"
        for folder in (self.memo_dir, self.memo_dir / "trash_bin", self.memo_dir / "history_bin"):
            folder.mkdir(parents=True, exist_ok=True)
        (self.base / "memo_upgrade.json").unlink(missing_ok=True)       # 새 버전을 아직 켠 적이 없음
        self.drive = FakeDrive()

    def write(self, memo_id: str, content, where: str = "", **more) -> bytes:
        path = self.memo_dir / where / f"{memo_id}.json"
        path.write_text(json.dumps({**self._memo(memo_id, content, WHEN), **more}, ensure_ascii=False, indent=2), encoding="utf-8")
        return path.read_bytes()

    def write_history(self, memo_id: str, *contents) -> None:
        (self.memo_dir / "history_bin" / f"{memo_id}.json").write_text(json.dumps(
            [{"saved_at": WHEN, "title": "t", "content": c, "is_locked": isinstance(c, dict)} for c in contents], indent=2), encoding="utf-8")

    def history(self, memo_id: str) -> list:
        return [e["content"] for e in json.loads((self.memo_dir / "history_bin" / f"{memo_id}.json").read_text(encoding="utf-8"))]

    def read(self, memo_id: str, where: str = "") -> dict:
        return json.loads((self.memo_dir / where / f"{memo_id}.json").read_text(encoding="utf-8"))

    def backup(self, kind: str, name: str) -> Path:
        return self.base / "upgrade_backup" / kind / name

    def state(self) -> dict:
        return json.loads((self.base / "memo_upgrade.json").read_text(encoding="utf-8"))

    def start(self) -> SyncManager:
        """앱을 켭니다."""
        self.sm = SyncManager(self.drive)
        return self.sm

    def tree(self) -> dict:
        return {str(p.relative_to(self.home)): p.read_bytes() for p in self.home.rglob("*.json")
                if p.name not in ("settings.json", "settings.backup.json", "memo_index.json")}


class FirstStartTest(UpgradeCase):
    def test_v2_memos_trash_and_history_become_plain_and_originals_are_kept(self) -> None:
        a = self.write("memo-aaaa", legacy_v2_payload("비밀 글"), position_x=10, folder="업무")
        t = self.write("memo-tttt", legacy_v2_payload("버린 글"), "trash_bin", deleted_at="2026-01-05T00:00:00")
        plain = self.write("memo-pppp", "그냥 글")
        self.write_history("memo-aaaa", legacy_v2_payload("옛 글"), "평문 기록")
        self.start()
        now = self.read("memo-aaaa")
        self.assertEqual((now["content"], now["updated_at"], now["position_x"], now["folder"]), ("비밀 글", WHEN, 10, "업무"))
        self.assertNotIn("meta_updated_at", now)
        self.assertEqual((self.read("memo-tttt", "trash_bin")["content"], self.read("memo-tttt", "trash_bin")["deleted_at"]),
                         ("버린 글", "2026-01-05T00:00:00"))
        self.assertEqual(self.history("memo-aaaa"), ["옛 글", "평문 기록"])
        self.assertEqual(self.backup("memos", "memo-aaaa.json").read_bytes(), a)
        self.assertEqual(self.backup("trash", "memo-tttt.json").read_bytes(), t)
        self.assertEqual(len(json.loads(self.backup("history", "memo-aaaa.json").read_text(encoding="utf-8"))), 1)
        self.assertEqual((self.memo_dir / "memo-pppp.json").read_bytes(), plain)
        self.assertFalse(self.backup("memos", "memo-pppp.json").exists())
        self.assertTrue(self.state()["done"])

    def test_running_again_changes_nothing(self) -> None:
        self.write("memo-aaaa", legacy_v2_payload("비밀 글"))
        self.write("memo-vvvv", v3_payload("잠긴 글"), is_locked=True)
        self.write_history("memo-aaaa", legacy_v2_payload("옛 글"))
        self.start().load_local_memos()
        before = self.tree()
        self.start().load_local_memos()
        self.assertEqual(self.tree(), before)
        (self.base / "memo_upgrade.json").unlink()                      # 끝낸 기록까지 잃어도
        self.start().load_local_memos()
        self.assertEqual(self.tree(), before)

    def test_interrupted_run_is_finished_next_time(self) -> None:
        originals = {f"memo-aaa{i}": self.write(f"memo-aaa{i}", legacy_v2_payload(f"글 {i}")) for i in range(4)}
        import core.memo_upgrade as mu
        real, calls = mu.atomic_write_json, []

        def power_off(path, obj):
            calls.append(path)
            if len(calls) == 3:
                raise KeyboardInterrupt                                 # 세 번째 메모를 바꿔치기하기 직전에 꺼짐
            real(path, obj)

        with mock.patch.object(mu, "atomic_write_json", power_off), self.assertRaises(KeyboardInterrupt):
            self.start()
        kinds = [isinstance(self.read(m)["content"], dict) for m in originals]
        self.assertEqual(kinds, [False, False, True, True])
        self.start()
        for i, (memo_id, raw) in enumerate(originals.items()):
            self.assertEqual(self.read(memo_id)["content"], f"글 {i}")
            self.assertEqual([p.read_bytes() for p in (self.base / "upgrade_backup" / "memos").glob(f"{memo_id}*")], [raw])

    def test_one_failure_leaves_that_memo_alone_and_is_retried(self) -> None:
        a = self.write("memo-aaaa", legacy_v2_payload("글 a"))
        self.write("memo-bbbb", legacy_v2_payload("글 b"))
        real = SyncManager._keep_original

        def no_room(sm, kind, name, raw):
            if name == "memo-aaaa.json":
                raise OSError("디스크 공간 없음")
            real(sm, kind, name, raw)

        with mock.patch.object(SyncManager, "_keep_original", no_room):
            sm = self.start()
            self.assertEqual((self.memo_dir / "memo-aaaa.json").read_bytes(), a)
            self.assertEqual(self.read("memo-bbbb")["content"], "글 b")
            self.assertFalse(self.state()["done"])
            self.assertIn("바꾸지 못한 파일 1개", sm.take_upgrade_notice())
        self.start()
        self.assertEqual(self.read("memo-aaaa")["content"], "글 a")
        self.assertTrue(self.state()["done"])

    def test_damaged_memos_keep_their_bytes(self) -> None:
        broken = legacy_v2_payload("x")
        broken["enc_dek_master"] = base64.b64encode(b"garbage" * 8).decode()
        raw = self.write("memo-aaaa", broken)
        odd = self.write("memo-bbbb", {"무엇인지": "모름"})
        sm = self.start()
        self.assertTrue(all(m.get("_unreadable") for m in sm.load_local_memos()))
        self.assertEqual((self.memo_dir / "memo-aaaa.json").read_bytes(), raw)
        self.assertEqual((self.memo_dir / "memo-bbbb.json").read_bytes(), odd)
        self.assertEqual(sm.old_format_left()["unreadable"], ["memo-aaaa"])


class UnlockTest(UpgradeCase):
    def test_v3_is_left_alone_until_opened_with_the_password(self) -> None:
        raw = self.write("memo-vvvv", v3_payload("잠긴 글"), is_locked=True)
        self.write("memo-wwww", v3_payload("휴지통 글"), "trash_bin", is_locked=True)
        self.write_history("memo-vvvv", v3_payload("잠긴 옛 글"), v3_payload("다른 암호", "old"), legacy_v2_payload("더 옛 글"))
        sm = self.start()
        sm.load_local_memos()
        self.assertEqual((self.memo_dir / "memo-vvvv.json").read_bytes(), raw)
        self.assertEqual(sm.old_format_left(), {"locked": ["memo-vvvv"], "trash": ["memo-wwww"], "unreadable": []})
        self.assertNotIn("더 옛 글", str(self.history("memo-vvvv")))      # 암호 메모의 기록을 평문으로 풀어 놓지 않음

        self.assertIsNone(sm.unlock_memo("memo-vvvv", "틀린 암호"))
        self.assertEqual((self.memo_dir / "memo-vvvv.json").read_bytes(), raw)

        self.assertEqual(sm.unlock_memo("memo-vvvv", "pw"), "잠긴 글")
        now = self.read("memo-vvvv")
        self.assertEqual((now["content"]["version"], now["content"]["iterations"], now["is_locked"], now["updated_at"]),
                         (4, cm.MEMO_LOCK_ITERATIONS, True, WHEN))
        self.assertEqual(self.backup("memos", "memo-vvvv.json").read_bytes(), raw)
        self.assertEqual(sm.old_format_left()["locked"], [])
        self.assertEqual([c["version"] for c in self.history("memo-vvvv")], [4, 3, 4])
        self.assertEqual(sm.read_history_text("memo-vvvv", 0), "잠긴 옛 글")
        self.assertEqual(sm.read_history_text("memo-vvvv", 2), "더 옛 글")
        self.assertEqual(sm.read_history_text("memo-vvvv", 1, "old"), "다른 암호")

        sm = self.start()                                               # 다시 켜도 같은 암호로 열림
        self.assertEqual(sm.unlock_memo("memo-vvvv", "pw"), "잠긴 글")

    def test_failed_reseal_still_opens_and_keeps_the_original(self) -> None:
        raw = self.write("memo-vvvv", v3_payload("잠긴 글", iterations=700), is_locked=True)
        sm = self.start()
        with mock.patch.object(SyncManager, "_keep_original", side_effect=OSError("공간 없음")):
            self.assertEqual(sm.unlock_memo("memo-vvvv", "pw"), "잠긴 글")
        self.assertEqual((self.memo_dir / "memo-vvvv.json").read_bytes(), raw)
        memo = sm.load_local_memos()[0]
        memo["content"] = "고친 글"
        self.assertTrue(sm.save_memo_locally(memo))                     # 이 키로 저장해도 같은 암호로 열려야 함
        self.assertEqual(self.start().unlock_memo("memo-vvvv", "pw"), "고친 글")

    @unittest.skipUnless(shutil.which("node"), "node 가 없어 건너뜀")
    def test_upgraded_memo_opens_on_the_phone_and_comes_back(self) -> None:
        self.write("memo-vvvv", v3_payload("잠긴 글 ✓"), is_locked=True)
        with mock.patch.object(cm, "MEMO_LOCK_ITERATIONS", 600000):      # 실제로 쓰는 횟수로
            self.assertEqual(self.start().unlock_memo("memo-vvvv", "pw"), "잠긴 글 ✓")
        memo = self.read("memo-vvvv")
        self.assertEqual(memo["content"]["iterations"], 600000)
        tests = Path(__file__).resolve().parent
        done = subprocess.run([shutil.which("node"), str(tests / "phone_unlock_check.js"), str(tests.parent / "mobile" / "Index.html")],
                              input=json.dumps({"payload": memo["content"], "password": "pw"}), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stderr)
        phone = json.loads(done.stdout)
        self.assertEqual(phone["plain"], "잠긴 글 ✓")
        self.write("memo-vvvv", phone["resealed"], is_locked=True)
        self.assertEqual(self.start().unlock_memo("memo-vvvv", "pw"), "폰에서 고침")

    def test_password_is_not_written_anywhere(self) -> None:
        self.write("memo-vvvv", v3_payload("잠긴 글", "아주 비밀스러운 암호"), is_locked=True)
        self.start().unlock_memo("memo-vvvv", "아주 비밀스러운 암호")
        for path in self.home.rglob("*"):
            if path.is_file():
                text = path.read_bytes().decode("utf-8", "replace")
                self.assertNotIn("아주 비밀스러운 암호", text)
                self.assertNotIn("잠긴 글", text)

    def test_originals_go_away_with_a_new_password_or_final_deletion(self) -> None:
        for memo_id in ("memo-aaaa", "memo-bbbb"):
            self.write(memo_id, legacy_v2_payload("비밀 글"))
        sm = self.start()
        memo = next(m for m in sm.load_local_memos() if m["id"] == "memo-aaaa")
        self.assertTrue(sm.set_memo_password(memo, "새 암호"))
        self.assertFalse(self.backup("memos", "memo-aaaa.json").exists())
        sm.delete_memo_locally("memo-bbbb")
        self.assertTrue(self.backup("memos", "memo-bbbb.json").exists())
        sm.empty_trash_locally()
        self.assertFalse(self.backup("memos", "memo-bbbb.json").exists())


class SyncAfterUpgradeTest(UpgradeCase):
    NAME = "memo-aaaa.json"

    def sync(self) -> SyncWorker:
        worker = SyncWorker(self.sm)
        worker.pulled.connect(self.sm.on_memos_pulled)
        worker.removed.connect(self.sm.on_memos_removed)
        worker.run_sync()
        return worker

    def synced_before_upgrade(self, content) -> dict:
        """예전 버전이 올려 두고 동기화 기록까지 남긴 상태에서 새 버전을 켭니다."""
        self.write("memo-aaaa", content, is_locked=isinstance(content, dict) and content["version"] == 3)
        with mock.patch.object(SyncManager, "upgrade_old_memos"):
            self.start()
        self.sync()
        self.assertEqual(self.drive.files[self.NAME][0]["content"], content)
        return copy.deepcopy(self.drive.files[self.NAME][0])

    def titles(self) -> list:
        return sorted(m["title"] for m in self.sm.load_local_memos())

    def test_converted_memo_is_uploaded(self) -> None:
        self.synced_before_upgrade(legacy_v2_payload("비밀 글"))
        self.start()
        self.sync()
        self.assertEqual(self.drive.files[self.NAME][0]["content"], "비밀 글")
        self.assertNotIn("reformatted", self.drive.files[self.NAME][0])
        self.assertEqual(self.titles(), ["memo-aaaa"])

    def test_newer_edit_elsewhere_wins_without_a_copy(self) -> None:
        theirs = self.synced_before_upgrade(legacy_v2_payload("비밀 글"))
        self.drive.put(self.NAME, {**theirs, "content": "폰에서 고친 새 글", "updated_at": "2026-02-01T00:00:00"})
        self.start()
        self.sync()
        self.assertEqual(self.drive.files[self.NAME][0]["content"], "폰에서 고친 새 글")
        self.assertEqual([m["content"] for m in self.sm.load_local_memos()], ["폰에서 고친 새 글"])

    def test_edit_after_the_upgrade_still_makes_a_copy(self) -> None:
        theirs = self.synced_before_upgrade(legacy_v2_payload("비밀 글"))
        self.start()
        memo = self.sm.load_local_memos()[0]
        self.sm.save_memo_locally({**memo, "content": "PC에서 고친 글", "updated_at": "2026-02-02T00:00:00"})
        self.drive.put(self.NAME, {**theirs, "content": "폰에서 고친 글", "updated_at": "2026-02-01T00:00:00"})
        self.sync()
        self.assertEqual(sorted(m["content"] for m in self.sm.load_local_memos()), ["PC에서 고친 글", "폰에서 고친 글"])

    def test_memo_deleted_elsewhere_is_not_brought_back(self) -> None:
        self.synced_before_upgrade(legacy_v2_payload("비밀 글"))
        self.drive.files.pop(self.NAME)
        self.start()
        self.sync()
        self.assertEqual((self.titles(), list(self.drive.files)), ([], ["_settings.json"]))

    def test_other_pc_converted_first(self) -> None:
        theirs = self.synced_before_upgrade(v3_payload("잠긴 글"))
        crypto = CryptoManager()
        salt = crypto.new_salt()
        other = crypto.encrypt_locked("잠긴 글", crypto.derive_key("pw", salt), salt)
        self.drive.put(self.NAME, {**theirs, "content": other})          # 같은 판본, 다른 PC가 바꾼 v4
        self.start()
        self.assertEqual(self.sm.unlock_memo("memo-aaaa", "pw"), "잠긴 글")    # 이 PC도 바꿨지만 아직 올리지 않음
        self.sync()
        self.assertEqual(self.titles(), ["memo-aaaa"])                   # 사본이 생기지 않음
        self.assertEqual(self.drive.files[self.NAME][0]["content"], other)
        self.assertEqual(self.read("memo-aaaa")["content"], other)

    def test_v2_arriving_from_an_older_pc_is_converted_too(self) -> None:
        self.start()
        self.drive.put(self.NAME, self._memo("memo-aaaa", legacy_v2_payload("옛 PC의 글"), WHEN))
        self.sync()
        self.assertEqual([m["content"] for m in self.sm.load_local_memos()], ["옛 PC의 글"])
        self.assertTrue(self.backup("memos", self.NAME).exists())
        self.sync()
        self.assertEqual(self.drive.files[self.NAME][0]["content"], "옛 PC의 글")

    def test_restored_from_trash_after_the_upgrade(self) -> None:
        theirs = self.synced_before_upgrade(legacy_v2_payload("비밀 글"))
        self.sm.move_to_trash("memo-aaaa")
        self.start()
        self.assertTrue(self.sm.restore_memo_locally("memo-aaaa"))
        self.assertIn(self.NAME, self.drive.files)
        (self.base / "sync_state.json").unlink()
        self.sync()
        self.assertEqual(self.titles(), ["memo-aaaa"])
        self.assertEqual(self.drive.files[self.NAME][0]["content"], "비밀 글")


class NoticeTest(UiTestCase):
    def restart(self) -> None:
        (self.home / ".memoit_custom" / "memo_upgrade.json").unlink(missing_ok=True)
        self.sm = support.smm.SyncManager(DriveAPI())
        self.ui = support.uim.UIManager(self.sm)
        self.addCleanup(self.ui.tray_icon.hide)

    def put(self, memo_id: str, title: str, content) -> None:
        (self.memo_dir / f"{memo_id}.json").write_text(json.dumps(
            {"id": memo_id, "title": title, "content": content, "updated_at": WHEN, "is_visible": False,
             "is_locked": content["version"] == 3}, ensure_ascii=False, indent=2), encoding="utf-8")

    def test_told_once_with_the_number_left(self) -> None:
        self.put("memo-v2v2", "통장 메모", legacy_v2_payload("글"))
        self.put("memo-v3v3", "일기", v3_payload("일기 글"))
        self.put("memo-v3v4", "편지", v3_payload("편지 글"))
        self.restart()
        said = self.sm.take_upgrade_notice()
        for words in ("암호화가 풀린 메모 1개", "통장 메모", "암호로 한 번 열어야 하는 메모 2개", "일기", "upgrade_backup"):
            self.assertIn(words, said)
        self.assertEqual(self.sm.take_upgrade_notice(), "")

        w = self.open_window("memo-v3v3")
        self.assertIsNone(w.try_unlock("pw"))
        w.finish_unlock()
        self.assertIn("남은 메모 1개", w.toast_label.text())
        self.assertEqual(w.text_edit.toPlainText(), "일기 글")
        self.assertEqual(self.disk("memo-v3v3")["content"]["version"], 4)

    def test_report_fits_and_settings_show_what_is_left(self) -> None:
        for i in range(9):
            self.put(f"memo-v3v{i}", "아주 긴 제목 " * 10, v3_payload("글"))
            self.put(f"memo-v2v{i}", f"제목 {i}", legacy_v2_payload("글"))
        self.restart()
        shown, clipped = [], []
        real = support.themed_dialog.ThemedDialog

        class Shown(real):
            def exec(self) -> int:
                self.show()
                support.app.processEvents()
                shown.append((self.width(), self.height()))
                note = max(self.findChildren(QLabel), key=lambda x: len(x.text()))
                clipped.append(note.height() < note.heightForWidth(note.width()))
                self.grab().save(os.environ.get("MEMOS_TEST_SHOT", "")) if os.environ.get("MEMOS_TEST_SHOT") else None
                self.close()
                return 0

        with mock.patch.object(support.themed_dialog, "choose", self.real_choose), \
                mock.patch.object(support.themed_dialog, "ThemedDialog", Shown):
            self.ui.show_upgrade_report(self.sm.upgrade_report())
        self.assertEqual(len(shown), 1)
        self.assertLess(shown[0][0], 640)
        self.assertEqual(clipped, [False])
        self.assertLess(shown[0][1], 720)                                # 노트북 화면(1366x768)에 들어감
        settings = support.sw.SettingsWindow(self.sm)
        self.addCleanup(settings.close)
        self.assertFalse(settings.old_format_row.isHidden())
        self.assertIn("9개", settings.old_format_label.text())

    def test_nothing_to_say_when_there_was_nothing_old(self) -> None:
        self.restart()
        self.assertEqual(self.sm.take_upgrade_notice(), "")
        self.assertFalse((self.home / ".memoit_custom" / "upgrade_backup").exists())


del UpgradeCase, SyncManagerTestCase, UiTestCase

if __name__ == "__main__":
    unittest.main()
