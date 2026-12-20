"""Memos-Setup.exe 의 시작점: 담아 온 앱을 풀고 install.ps1 로 설치합니다.

  Memos-Setup.exe       묻고 설치한 뒤, 켤지 묻습니다
  Memos-Setup.exe /S    묻지 않고 설치만 합니다 (종료 코드 0: 성공, 2: Memos 가 켜져 있음, 1: 그 밖의 실패)
"""
import ctypes
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from core.defaults import APP_VERSION

HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
TARGET = Path(os.environ["LOCALAPPDATA"]) / "Programs" / "Memos"
SYSTEM = Path(os.environ["SystemRoot"])
OK_CANCEL, YES_NO, RETRY_CANCEL = 0x1, 0x4, 0x5
ERROR, WARNING, INFO, FOREGROUND = 0x10, 0x30, 0x40, 0x10000
PRESSED_OK, PRESSED_RETRY, PRESSED_YES = 1, 4, 6
STILL_RUNNING = 2


def ask(text: str, kind: int) -> int:
    return ctypes.windll.user32.MessageBoxW(None, text, f"Memos {APP_VERSION} 설치", kind | FOREGROUND)


def install(source: str) -> "subprocess.CompletedProcess[bytes]":
    return subprocess.run(
        [str(SYSTEM / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"), "-NoProfile",
         "-ExecutionPolicy", "Bypass", "-File", str(HERE / "install.ps1"), "-Source", source],
        capture_output=True, stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)


def main() -> int:
    quiet = any(a.lower() in ("/s", "/silent") for a in sys.argv[1:])
    if not quiet and ask(f"Memos {APP_VERSION}을 설치할까요? 10초쯤 걸려요.\n\n"
                         f"설치 위치: {TARGET}\n"
                         "쓰던 메모와 설정은 그대로 남아요.", OK_CANCEL | INFO) != PRESSED_OK:
        return 1
    # 단일 exe 가 쓰는 DLL 폴더를 자식 프로세스가 물려받지 않게
    ctypes.windll.kernel32.SetDllDirectoryW(None)
    with tempfile.TemporaryDirectory(prefix="memos-setup-") as folder:
        with zipfile.ZipFile(HERE / "payload.zip") as z:
            z.extractall(folder)
        while True:
            done = install(folder)
            if done.returncode != STILL_RUNNING or quiet:
                break
            if ask("Memos가 켜져 있어서 바꿀 수 없어요.\n\n화면 오른쪽 아래 트레이의 Memos 아이콘을 "
                   "우클릭해 '종료'를 누른 뒤 [다시 시도]를 눌러 주세요.", RETRY_CANCEL | WARNING) != PRESSED_RETRY:
                break
    if quiet or done.returncode == STILL_RUNNING:
        return done.returncode
    if done.returncode:
        ask("설치하지 못했어요. 쓰던 Memos는 그대로 있어요.\n\n" + done.stderr.decode("mbcs", "replace").strip()[:600], ERROR)
        return done.returncode
    if ask("설치가 끝났어요. 시작 메뉴에서 'Memos'로 찾을 수 있어요.\n\n지금 켤까요?", YES_NO | INFO) == PRESSED_YES:
        # 윈도우 탐색기를 거쳐 켜서, 설치 프로그램의 환경을 물려받지 않게
        subprocess.Popen([str(SYSTEM / "explorer.exe"), str(TARGET / "Memos.exe")])
    return 0


if __name__ == "__main__":
    sys.exit(main())
