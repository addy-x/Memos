"""설치판: 실행 중인 앱에 보내는 신호(보이기·끝내기), 설치 스크립트가 앱과 같은 이름을 쓰는지."""
import time
import unittest
from pathlib import Path
from unittest import mock

from support import app

from PyQt6.QtNetwork import QLocalSocket

import main
from core import sync_manager

SCRIPT = (Path(__file__).resolve().parent.parent / "packaging" / "install.ps1")


class InstallerTest(unittest.TestCase):
    def send(self, message: bytes) -> list:
        calls = []
        with mock.patch.object(main, "IPC_NAME", "MemosTest_IPC"):
            server = main.start_ipc_server(lambda: calls.append("show"), lambda: calls.append("quit"))
            try:
                sock = QLocalSocket()
                sock.connectToServer("MemosTest_IPC")
                self.assertTrue(sock.waitForConnected(1000))
                if message:
                    sock.write(message)
                    sock.waitForBytesWritten(500)
                end = time.monotonic() + 3
                while not calls and time.monotonic() < end:
                    app.processEvents()
            finally:
                server.close()
        return calls

    def test_running_app_shows_or_quits_by_message(self) -> None:
        self.assertEqual(self.send(b"show"), ["show"])
        self.assertEqual(self.send(b"quit"), ["quit"])
        self.assertEqual(self.send(b""), ["show"])                # 아무 말이 없으면 예전처럼 보이기

    def test_script_uses_the_same_names_as_the_app(self) -> None:
        raw = SCRIPT.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))           # BOM 이 없으면 Windows PowerShell 이 한글을 깨뜨림
        text = raw.decode("utf-8-sig")
        self.assertIn(f"'{sync_manager.AUTO_START_APP_NAME}'", text)
        self.assertIn(sync_manager.AUTO_START_KEY_PATH, text)
        self.assertIn(f"'{main.IPC_NAME}'", text)
        self.assertIn(main.MUTEX_NAME, text)
        self.assertNotIn("Stop-Process", text)                     # 저장하지 않은 글을 잃지 않게 강제로 끄지 않음


if __name__ == "__main__":
    unittest.main()
