# 개발과 배포

[← README로](../README.md)

- [개발](#-개발) · [폰 화면을 PC에서 미리 보기](#폰-화면을-pc에서-미리-보기) · [관리자 복구 키](#관리자-복구-키-선택)
- [배포 가이드](#-배포-가이드)

---

## 🛠 개발

### 요구 사항

- Windows 10 이상, Python 3 (3.13에서 개발·테스트)
- PyQt6, requests, cryptography (`requirements.txt`)
- 실행 파일을 만들 때만: PyInstaller

소스로 실행하기, 테스트, 실행 파일 만들기는 [배포 가이드](#-배포-가이드)에 있습니다.

### 프로젝트 구조

```text
📦 Memos
 ┣ 📜 README.md                # 소개, 설치, 기본 사용법
 ┣ 📜 CHANGELOG.md             # 버전별 변경 기록
 ┣ 📜 LICENSE                  # GPL-3.0 라이선스
 ┣ 📜 THIRD_PARTY_NOTICES.md   # 함께 쓰는 라이브러리의 라이선스
 ┣ 📜 main.py                  # 진입점, 중복 실행 방지
 ┣ 📜 drive_api.py             # Google Apps Script 통신
 ┣ 📜 requirements.txt         # 필요한 패키지
 ┣ 📂 core
 ┃ ┣ 📜 memo_index.py          # 로컬 색인 (읽어 둔 메모 파일을 파일 하나로 간직해 앱을 빨리 켬)
 ┃ ┣ 📜 error_report.py        # 처리하지 못한 오류의 기록과 보고 메일 (같은 오류는 한 번만, 보내는 수 제한)
 ┃ ┣ 📜 sync_manager.py        # 설정, 메모 파일 입출력, 알림 목록, 동기화 실행
 ┃ ┣ 📜 memo_password.py       # 암호 메모 (걸기·풀기·없애기, 관리자 키로 복구)
 ┃ ┣ 📜 memo_history.py        # 이전 내용 (기록 남기기·보기·되돌리기, 암호 메모의 기록 잠그기)
 ┃ ┣ 📜 memo_upgrade.py        # 예전 암호 방식(v2·v3)의 메모를 최신 방식으로 바꾸기 (원본 백업, 이어 하기, 알리기)
 ┃ ┣ 📜 memo_trash.py          # 휴지통 (보관·복원·비우기, 보관 기간, 드라이브 삭제 대기열)
 ┃ ┣ 📜 sync_worker.py         # 백그라운드 동기화 (증분·충돌·삭제 반영)
 ┃ ┣ 📜 shared_settings.py     # 기기끼리 함께 쓰는 설정 (드라이브의 _settings.json)
 ┃ ┣ 📜 folders.py             # 폴더 규칙 (하위 폴더, 순서, 목록 만들기)
 ┃ ┣ 📜 reminders.py           # 알림 규칙 (반복, 크론식, 미루기)
 ┃ ┣ 📜 guide.py               # 처음 실행 때 만들어 두는 사용 안내 메모
 ┃ ┣ 📜 defaults.py            # 단축키 기본값, 앱 버전
 ┃ ┗ 📜 master_public_key.py   # 관리자 복구용 공개키
 ┣ 📂 ui
 ┃ ┣ 📜 ui_manager.py          # 창 관리, 트레이, 전역 단축키, 아이콘
 ┃ ┣ 📜 memo_window.py         # 메모 창 (창 자체, 단축키, 닫기)
 ┃ ┣ 📜 memo_layout.py         # 메모 창의 화면 만들기 (제목 줄, 서식 줄, 글꼴 줄)
 ┃ ┣ 📜 memo_apply.py          # 메모 창에 내용과 모양 입히기 (본문·색·글꼴·아이콘·자리)
 ┃ ┣ 📜 memo_drag.py           # 메모 창 끌어 옮기기, 가장자리·다른 메모에 붙이기
 ┃ ┣ 📜 memo_code.py           # 코드 메모 (테마 전환, 언어, 자동 정렬)
 ┃ ┣ 📜 memo_markdown.py       # 마크다운 보기 (MD 버튼)
 ┃ ┣ 📜 memo_lock.py           # 메모 창의 암호 잠금 기능
 ┃ ┣ 📜 memo_rollup.py         # 메모 창의 접기·펴기와 자리 잡기
 ┃ ┣ 📜 memo_saving.py         # 메모 창의 자동 저장, 직접 저장, 제목 바꾸기
 ┃ ┣ 📜 memo_find.py           # 메모 창의 찾기·바꾸기 줄
 ┃ ┣ 📜 memo_menu.py           # 메모 창의 우클릭 메뉴, 한영 변환, 전체 복사
 ┃ ┣ 📜 memo_geometry.py       # 메모 창의 위치·크기 규칙 (왼쪽 아래 모서리 기준 접기·펴기, 위치 고정, 잠긴 크기, 모니터 경계)
 ┃ ┣ 📜 memo_format.py         # 메모 창의 서식 기능
 ┃ ┣ 📜 memo_editor.py         # 본문 편집기, 행 번호
 ┃ ┣ 📜 code_highlight.py      # 코드 메모의 문법 강조 (나누기와 정렬 규칙은 utils/code_tools.py)
 ┃ ┣ 📜 memo_explorer.py       # 메모 탐색기 (창 자체, 글자 크기, 단축키)
 ┃ ┣ 📜 explorer_layout.py     # 탐색기의 화면 만들기 (제목 줄, 검색 줄, 목록 표, 미리보기 줄, 버튼 줄)
 ┃ ┣ 📜 explorer_list.py       # 탐색기의 목록 (고르기·정렬·표 채우기, 쪽 넘기기)
 ┃ ┣ 📜 explorer_actions.py    # 탐색기에서 메모에 하는 일 (우클릭 메뉴, 암호, 알림, 이전 내용, 색)
 ┃ ┣ 📜 explorer_folders.py    # 탐색기의 폴더 화면 (탭 줄·사이드바·드롭다운, 폴더 만들기·이름 바꾸기·삭제·순서)
 ┃ ┣ 📜 explorer_panels.py     # 탐색기의 창 크기와 옆에 덧붙는 영역 (폴더 사이드바, 환경설정 패널)
 ┃ ┣ 📜 explorer_preview.py    # 탐색기의 미리보기 (읽기 전용, 본문 복사)
 ┃ ┣ 📜 explorer_selection.py  # 탐색기에서 여러 메모 고르기, 삭제·복원, 휴지통 보기
 ┃ ┣ 📜 settings_window.py     # 환경설정 (창 자체, 값 읽고 쓰기, 저장)
 ┃ ┣ 📜 settings_general.py    # 환경설정의 일반 설정 탭
 ┃ ┣ 📜 settings_sync.py       # 환경설정의 동기화 탭
 ┃ ┣ 📜 settings_theme.py      # 환경설정의 테마·글꼴 탭
 ┃ ┣ 📜 settings_shortcuts.py  # 환경설정의 단축키 탭
 ┃ ┣ 📜 dialogs.py             # 복원 중복 확인 창, 여러 폴더 삭제 창, 이전 내용 창
 ┃ ┣ 📜 themed_dialog.py       # 자체 제목 줄 대화상자와 묻는 함수들 (확인·고르기·입력·색 고르기), 토스트 알림
 ┃ ┣ 📜 overlay.py             # 창 안에서 입력을 받는 가림막 (메모의 암호 입력, 탐색기의 확인·입력), 띄울 자리 정하기
 ┃ ┣ 📜 input_panels.py        # 입력 화면 묶음 (여러 칸 입력, 버튼 고르기, 색 고르기)
 ┃ ┣ 📜 live_settings.py       # 화면 부품이 지금 설정(색 테마 등)을 읽고 기억하는 통로
 ┃ ┣ 📜 side_panel.py          # 메모 옆에 붙어 열리는 패널 (알림 설정, 이전 내용)
 ┃ ┣ 📜 check_marks.py         # 체크 상자 그리기와 조작 (메모 편집기·탐색기 미리보기 공용)
 ┃ ┣ 📜 checklist.py           # 체크리스트 규칙 (☐ / ☑)
 ┃ ┣ 📜 quick_search.py        # 빠른 검색 창
 ┃ ┣ 📜 reminder_ui.py         # 알림 설정 창, 알림 팝업
 ┃ ┣ 📜 reminder_list.py       # 예약된 알림 목록 (미루기·건너뛰기·해제)
 ┃ ┣ 📜 tab_strip.py           # 폴더 탭 줄 (넘치면 < > 로 넘기기, 끌어서 순서 바꾸기)
 ┃ ┣ 📜 screen_bounds.py       # 화면 경계 안에 두기, 가장자리에 붙이기
 ┃ ┣ 📜 wheel_guard.py         # 휠로 옵션이 바뀌지 않게 하는 도우미
 ┃ ┣ 📜 global_hotkeys.py      # Windows 전역 단축키
 ┃ ┣ 📜 modern_style.py        # 디자인 진입점 + Modern 디자인
 ┃ ┣ 📜 neo_style.py           # Neo 디자인
 ┃ ┣ 📜 ios_style.py           # iOS 디자인 (컬러·흑백)
 ┃ ┣ 📜 explorer_ios.py        # iOS 디자인의 탐색기 전환
 ┃ ┣ 📜 ios_menu.py            # iOS 디자인의 메뉴 아이콘 입히기, 글 앞의 이모지 떼기
 ┃ ┣ 📜 format_float.py        # iOS 디자인의 서식 캡슐을 본문 위에 띄우기
 ┃ ┣ 📜 rolled_edge.py         # 접은 메모의 오른쪽 가장자리를 끌어 너비 바꾸기
 ┃ ┣ 📜 ios_explorer_view.py   # iOS 디자인의 탐색기 화면
 ┃ ┣ 📜 app_icon.py            # 색 테마를 따라가는 아이콘 (작업표시줄, 고르면 트레이)
 ┃ ┣ 📜 ios_sections.py        # iOS 탐색기 목록의 묶음 제목 (접기, 위에 붙는 제목)
 ┃ ┗ 📜 themes.py              # 색 테마 팔레트
 ┣ 📂 utils
 ┃ ┣ 📜 code_tools.py          # 코드 나누기(Pygments)와 자동 정렬 규칙
 ┃ ┣ 📜 crypto_manager.py      # 암호 메모 암복호화
 ┃ ┣ 📜 file_utils.py          # 안전한 파일 쓰기, 파일 잠금, id 검증
 ┃ ┣ 📜 markdown_text.py       # 메모 글자를 마크다운 원문으로
 ┃ ┗ 📜 text_utils.py          # 본문 텍스트 추출, 해시태그, 한/영 변환
 ┣ 📂 packaging
 ┃ ┣ 📜 build.py               # 설치 파일 만들기 (PyInstaller)
 ┃ ┣ 📜 setup_main.py          # Memos-Setup.exe 의 시작점 (묻고, 풀고, install.ps1 실행)
 ┃ ┗ 📜 install.ps1            # 설치·덮어 설치·제거 (시작 메뉴, 설치된 앱 목록, 자동 실행과 예전 트레이 항목 정리)
 ┣ 📂 mobile
 ┃ ┣ 📜 Code.gs                # 구글 앱스 스크립트 (동기화 저장소 + 모바일 화면 제공 + 모바일 색인 + 오류 보고 메일)
 ┃ ┗ 📜 Index.html             # 모바일 웹 화면
 ┣ 📂 tools
 ┃ ┣ 📜 generate_master_key.py # 관리자 복구 키 만들기
 ┃ ┣ 📜 mobile_dev_server.py   # 모바일 화면을 PC에서 시험하는 서버
 ┃ ┗ 📜 install_memo_skill.bat # Claude 스킬(memo-app)을 이 PC에 설치
 ┣ 📂 .claude/skills/memo-app   # Claude 스킬: 메모 읽고 쓰기 (SKILL.md, scripts/memos.py)
 ┣ 📂 docs
 ┃ ┣ 📜 GUIDE.md               # 사용 설명서
 ┃ ┣ 📜 SYNC.md                # 동기화와 폰 화면
 ┃ ┣ 📜 MEMO_SKILL.md          # Claude로 메모 다루기
 ┃ ┣ 📜 DEVELOPMENT.md         # 개발과 배포 (이 문서)
 ┃ ┗ 📂 images                 # 문서에 쓰는 화면 그림 (예시 메모)
 ┣ 📂 tests                    # 자동 테스트 (주제별 파일: test_reminders, test_checklist, test_history, test_settings …)
 ┃ ┣ 📜 support.py             # UI 테스트의 공용 준비 (임시 폴더, 대화상자·자동 실행·전역 단축키 대역)
 ┃ ┣ 📜 code_gs_check.js       # Code.gs 를 가짜 드라이브 위에서 돌려 보는 검사 (node)
 ┃ ┣ 📜 phone_unlock_check.js  # PC가 잠근 메모가 모바일 화면의 코드로 열리는지 보는 검사 (node)
 ┃ ┗ 📜 index_html_check.js    # 모바일 화면의 동기화 흐름을 Code.gs 와 맞물려 돌려 보는 검사 (node)
 ┗ 📂 icons                    # 트레이·설치 파일 아이콘(memo.ico)과 SVG 아이콘
```

### 폰 화면을 PC에서 미리 보기

구글에 올리지 않고 PC 브라우저에서 모바일 화면을 시험해 볼 수 있습니다. 견본 메모로 동작하며 실제 메모는 건드리지 않습니다. (견본 암호 메모의 암호는 `1234`)

```bash
python tools/mobile_dev_server.py
```

실행한 뒤 브라우저에서 `http://127.0.0.1:8765`를 엽니다.

### 관리자 복구 키 (선택)

암호를 잊은 메모를 관리자가 열 수 있게 하는 장치입니다. 공개키 방식이라 저장소에 올라가는 것은 공개키뿐이고, 공개키로는 메모를 열 수 없습니다.

```bash
python tools/generate_master_key.py
```

- 공개키는 `core/master_public_key.py`에 기록됩니다. 저장소에 올려도 안전합니다.
- 개인키는 암호로 보호된 `.pem` 파일로 저장소 밖(기본 `~/memoit_master_private_key.pem`)에 만들어집니다. **이 파일은 저장소에 올리지 마세요.** (`*.pem`은 `.gitignore`에 들어 있습니다)
- 키를 만든 뒤에 잠그는 메모부터 복구 대상이 됩니다. 그 전에 잠근 메모는 암호를 한 번 다시 설정해야 합니다.
- 공개키가 앱 안에 들어가야 하므로, 키를 만든 뒤에는 설치 파일을 다시 만들어 설치합니다.
- 복구: 잠긴 메모 우클릭 → `관리자 키로 복구…` → 개인키 파일과 그 암호를 넣고 새 암호를 정합니다.

---

## 📦 배포 가이드

설치 파일(`Memos-Setup.exe`) 하나를 만들어 나눠 주는 방식입니다. 받는 사람은 파이썬을 설치할 필요가 없습니다.
Windows 전용입니다. (전역 단축키·자동 실행·중복 실행 방지가 Windows 기능을 씁니다)

### 1. 준비 (처음 한 번)

```bash
pip install -r requirements.txt
```

```bash
pip install pyinstaller
```

### 2. 배포 전 점검

```bash
python -m unittest discover -s tests
```

모두 통과하는지 확인합니다. 테스트는 임시 폴더를 쓰므로 실제 메모와 설정을 건드리지 않습니다.
모바일 쪽(`mobile/Code.gs`, `mobile/Index.html`)은 Node.js가 설치돼 있으면 구글 서비스를 흉내 낸 환경에서 함께 검사하고, 없으면 그 검사만 건너뜁니다.
이어서 소스로 한 번 실행해 화면을 직접 확인합니다.

```bash
python main.py
```

### 3. 설치 파일 만들기

버전은 `core/defaults.py`의 `APP_VERSION`을 씁니다. 프로젝트 폴더에서 실행합니다.

```bash
python packaging/build.py
```

- 나눠 줄 결과물은 `dist/Memos-Setup.exe` 하나입니다. 앱 전체와 설치 스크립트가 이 안에 들어 있습니다.
- `dist/Memos` 폴더는 설치될 앱 그대로입니다. 설치하지 않고 시험할 때 이 안의 `Memos.exe`를 켭니다.
- `build` 폴더는 만드는 중에 쓰는 임시 폴더라 지워도 됩니다.
- 소스나 아이콘을 바꿨으면 다시 만들어야 반영됩니다.
- 만든 `Memos-Setup.exe`로 설치해 트레이 아이콘이 뜨고 메모가 열리는지 확인한 뒤 배포합니다. 묻지 않고 설치하려면 `Memos-Setup.exe /S`를 씁니다.
- 배포하는 버전은 [Releases](https://github.com/addy-x/Memos/releases)에 `v버전` 태그로 올리고 `Memos-Setup.exe`와, 그 파일 하나만 넣은 `Memos-Setup.zip`을 함께 붙여 둡니다. README의 내려받기 링크가 `releases/latest/download/Memos-Setup.zip`을 가리키므로 ZIP이 없거나 이름이 다르면 링크가 끊깁니다. 그 버전의 바뀐 내용은 [CHANGELOG.md](../CHANGELOG.md)의 해당 절을 그대로 씁니다.

### 4. 나눠 주기

`Memos-Setup.exe`만 전달하면 됩니다. 받는 사람은 [시작하기](../README.md#-시작하기)대로 설치합니다.

### 5. 동기화·모바일 화면 배포

구글 드라이브 동기화와 폰 화면은 구글 앱스 스크립트에 올려서 씁니다. PC 앱과는 따로 배포합니다.

- 처음 설정: [README의 설정 방법](../README.md#설정-방법)
- `mobile/Code.gs`나 `mobile/Index.html`을 고쳤을 때: [다시 배포](SYNC.md#스크립트를-고쳤을-때-다시-배포)

### 배포 체크리스트

- [ ] `core/defaults.py`의 `APP_VERSION`, README의 제목과 달라진 점, CHANGELOG를 같은 버전으로 고쳤는가
- [ ] 테스트가 모두 통과하는가
- [ ] `python main.py`로 실행해 화면을 확인했는가
- [ ] `python packaging/build.py`로 새로 만들었는가
- [ ] 만든 `Memos-Setup.exe`로 덮어 설치해 실행해 봤는가
- [ ] 릴리스에 `Memos-Setup.exe`와 `Memos-Setup.zip`을 둘 다 붙였고, ZIP 안의 파일이 그 exe와 같은가
- [ ] `mobile` 폴더가 바뀌었다면 구글 앱스 스크립트도 새 버전으로 배포했는가
- [ ] 관리자 개인키(`*.pem`)가 저장소나 배포 파일에 들어가지 않았는가
