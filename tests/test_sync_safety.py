"""동기화가 다른 기기의 내용을 덮거나 잃어버리지 않는지, 가짜 드라이브로 확인합니다."""
import json
import unittest
from unittest import mock

import test_core
from core.sync_worker import SyncWorker


class SyncSafetyCase(test_core.SyncManagerTestCase):
    MEMO, NAME = "memo-aaaa", "memo-aaaa.json"

    def remote(self, name: str = NAME) -> dict:
        return self.drive.files[name][0]

    def remote_contents(self) -> list:
        return sorted(str(m.get("content")) for m, _ in self.drive.files.values() if "content" in m)

    def edit_here(self, text: str, at: str) -> None:
        self.sm.save_memo_locally(self._memo(self.MEMO, text, at))

    def edit_there(self, text: str, at: str) -> None:
        self.drive.put(self.NAME, self._memo(self.MEMO, text, at))

    def synced(self, text: str = "처음 글") -> None:
        self.edit_here(text, "2026-01-01T00:00:00")
        self._sync()


class FailedDownloadTest(SyncSafetyCase):
    def test_edit_here_is_not_uploaded_over_an_edit_we_could_not_download(self) -> None:
        self.synced()
        self.edit_there("폰에서 고친 글", "2026-02-01T00:00:00")
        self.edit_here("PC에서 고친 글", "2026-02-02T00:00:00")
        with mock.patch.object(self.drive, "download_file", lambda name: None):
            worker = self._sync()
        self.assertEqual(self.remote()["content"], "폰에서 고친 글")
        self.assertIn(self.MEMO, worker.unsent_ids)
        self._sync()                                                    # 연결이 돌아오면 양쪽 다 남음
        self.assertEqual(self._contents(), sorted(["PC에서 고친 글", "폰에서 고친 글"]))
        self.assertEqual(self.remote()["content"], "PC에서 고친 글")

    def test_broken_file_on_the_drive_does_not_block_uploads_forever(self) -> None:
        self.synced()
        self.edit_here("PC에서 고친 글", "2026-02-02T00:00:00")
        self.drive.put(self.NAME, {})                                   # 받기는 했지만 메모가 아닌 파일
        self._sync()
        self.assertEqual(self.remote()["content"], "PC에서 고친 글")

    def test_drive_api_tells_a_broken_file_from_a_failed_download(self) -> None:
        from drive_api import DriveAPI
        api = DriveAPI()
        api.set_web_app_url("https://example.invalid/exec")
        for body, expected in (({"content": "{깨진"}, {}), ({"content": "[1]"}, {}), ({}, None), ({"content": '{"id": "a"}'}, {"id": "a"})):
            api._session = mock.Mock(get=lambda *a, **k: mock.Mock(status_code=200, json=lambda: body))
            self.assertEqual(api.download_file("a.json"), expected)


class PhoneSavesMeanwhileTest(SyncSafetyCase):
    """PC가 파일 목록을 받은 뒤, 올리기 직전에 폰이 저장하는 경우."""

    def _phone_saves_just_before_upload(self, name: str, memo: dict) -> None:
        def save(filename: str) -> None:
            if filename == name:
                self.drive.before_upload = None
                self.drive.put(name, memo)
        self.drive.before_upload = save

    def test_phone_edit_is_not_overwritten(self) -> None:
        self.synced()
        self.edit_here("PC에서 고친 글", "2026-02-02T00:00:00")
        self._phone_saves_just_before_upload(self.NAME, self._memo(self.MEMO, "폰에서 고친 글", "2026-02-01T00:00:00"))
        worker = self._sync()
        self.assertEqual(self.remote()["content"], "폰에서 고친 글")
        self.assertIn(self.MEMO, worker.unsent_ids)
        self._sync()
        self.assertEqual(self._contents(), sorted(["PC에서 고친 글", "폰에서 고친 글"]))
        self.assertEqual(self.remote_contents(), sorted(["PC에서 고친 글", "폰에서 고친 글"]))

    def test_folder_added_on_the_phone_is_not_overwritten(self) -> None:
        self._sync()
        self.sm.save_settings({"app_theme": "dark"})
        theirs = json.loads(json.dumps(self.remote("_settings.json")))
        theirs["updated_at"] = "2099-01-01T00:00:00"
        theirs["settings"]["folders"] = ["폰에서 만든 폴더"]
        self._phone_saves_just_before_upload("_settings.json", theirs)
        self._sync()
        self.assertEqual(self.remote("_settings.json")["settings"]["folders"], ["폰에서 만든 폴더"])

    def test_ordinary_uploads_still_go_through(self) -> None:
        self.synced()
        for i in range(2, 5):
            self.edit_here(f"글 {i}", f"2026-02-0{i}T00:00:00")
            self.assertEqual(self._sync().unsent_ids, set())
            self.assertEqual(self.remote()["content"], f"글 {i}")

    def test_old_script_without_times_still_gets_uploads(self) -> None:
        listing = self.drive.list_files
        self.drive.list_files = lambda: [{"name": f["name"]} for f in listing()]
        self.synced()
        self.edit_here("PC에서 고친 글", "2026-02-02T00:00:00")
        self._sync()
        self.assertEqual(self.remote()["content"], "PC에서 고친 글")

    def test_the_expected_time_is_sent_to_the_script(self) -> None:
        from drive_api import DriveAPI
        api = DriveAPI()
        api.set_web_app_url("https://example.invalid/exec")
        for answer, ok in (("Success", True), ("Conflict", False), ("Busy", False)):
            post = mock.Mock(return_value=mock.Mock(status_code=200, text=answer))
            api._session = mock.Mock(post=post)
            self.assertEqual(api.upload_file("a.json", {"id": "a"}, if_updated=123), ok)
            self.assertEqual(json.loads(post.call_args.kwargs["data"])["ifUpdated"], 123)
        api.upload_file("a.json", {"id": "a"})
        self.assertNotIn("ifUpdated", json.loads(post.call_args.kwargs["data"]))


if __name__ == "__main__":
    unittest.main()
