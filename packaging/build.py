"""설치 파일 dist/Memos-Setup.exe 를 만듭니다. (PyInstaller)

  python -m pip install -r requirements.txt pyinstaller
  python packaging/build.py

 1. dist/Memos/            앱 (폴더째. 켤 때마다 압축을 풀지 않아 단일 exe 보다 빨리 켜짐)
 2. dist/Memos-Setup.exe   위 폴더와 install.ps1 을 담은 설치 파일. 나눠 줄 때는 이것 하나만
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "packaging"
sys.path.insert(0, str(ROOT))

import PyInstaller.__main__  # noqa: E402

from core.defaults import APP_VERSION  # noqa: E402

BUILD, DIST = ROOT / "build", ROOT / "dist"
ICON = ROOT / "icons" / "memo.ico"

VERSION_INFO = """VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
  kids=[StringFileInfo([StringTable('041204B0', [
          StringStruct('FileDescription', '{d}'), StringStruct('ProductName', 'Memos'),
          StringStruct('OriginalFilename', '{n}.exe'),
          StringStruct('FileVersion', '{v}'), StringStruct('ProductVersion', '{v}')])]),
        VarFileInfo([VarStruct('Translation', [0x412, 1200])])])
"""


def bundle(script: Path, name: str, description: str, *options: str) -> None:
    info = BUILD / f"{name}-version.txt"
    parts = tuple(map(int, APP_VERSION.split("."))) + (0,)
    info.write_text(VERSION_INFO.format(t=parts, n=name, d=description, v=APP_VERSION), encoding="utf-8")
    PyInstaller.__main__.run([
        str(script), "--name", name, "--noconfirm", "--clean", "--windowed",
        "--icon", str(ICON), "--version-file", str(info), "--paths", str(ROOT),
        "--distpath", str(DIST), "--workpath", str(BUILD), "--specpath", str(BUILD), *options])


def main() -> None:
    BUILD.mkdir(exist_ok=True)
    bundle(ROOT / "main.py", "Memos", "Memos", "--onedir", "--add-data", f"{ROOT / 'icons'};icons",
           "--exclude-module", "PIL")         # Pygments 의 그림 출력에만 쓰임. 앱은 쓰지 않음
    payload = shutil.make_archive(str(BUILD / "payload"), "zip", DIST / "Memos")
    bundle(HERE / "setup_main.py", "Memos-Setup", "Memos 설치", "--onefile",
           "--add-data", f"{payload};.", "--add-data", f"{HERE / 'install.ps1'};.")


if __name__ == "__main__":
    main()
