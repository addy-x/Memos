import json
import hashlib
from datetime import datetime
from typing import Any, List, Dict, Optional
from pathlib import Path
from PyQt6.QtCore import pyqtSignal, QObject
from utils.file_utils import MEMO_IO_LOCK, atomic_write_json, is_safe_memo_id
from core import shared_settings


# 이 PC에서만 의미가 있는 값. 드라이브에 올리지 않고, 내려받을 때도 이 PC의 값을 그대로 둡니다.
# (창을 옮기거나 접는 것만으로 업로드가 일어나거나, 다른 PC의 창 배치를 덮어쓰는 일을 막습니다)
# 알림(reminder)도 여기에 듭니다: 알림은 건 PC에서만 울리며, 걸거나 미루거나 울려서 넘어가도 동기화가 일어나지 않습니다.
# restored_from 은 휴지통에서 되살린 메모가 지워지기 전에 어떤 내용이었는지의 해시입니다. (아래 _pull 에서 씀)
DEVICE_ONLY_KEYS = frozenset({"position_x", "position_y", "width", "height", "is_visible", "is_rolled_up", "reminder",
                              "restored_from", "reformatted"})
DEVICE_ONLY_PREFIXES = ("rolled_", "unrolled_")
# 내용은 그대로 두고 암호 방식만 바꾼 메모에 남기는 값: [바꾸기 전의 해시, 바꾼 뒤의 해시] (core/memo_upgrade.py)
REFORMATTED_KEY = "reformatted"
# sync_state.json 형식 버전. 2: 해시를 '공유 부분'만으로 계산
STATE_VERSION = 2


def is_device_key(key: Any) -> bool:
    key = str(key)
    return key in DEVICE_ONLY_KEYS or key.startswith(DEVICE_ONLY_PREFIXES)


def shared_part(memo: Dict[str, Any]) -> Dict[str, Any]:
    """기기 간에 공유하는 부분 (본문·제목·색 등)."""
    return {k: v for k, v in memo.items() if not is_device_key(k)}


def device_part(memo: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in memo.items() if is_device_key(k)}


def shared_hash(memo: Dict[str, Any]) -> str:
    """공유하는 부분만의 해시. 창 위치처럼 이 PC에만 속한 값이 바뀌어도 달라지지 않습니다."""
    canonical = json.dumps(shared_part(memo), ensure_ascii=False, sort_keys=True)
    return hashlib.sha1(canonical.encode("utf-8")).hexdigest()


def hash_before_reformat(memo: Dict[str, Any], file_hash: str) -> str:
    """암호 방식만 바뀌고 그 뒤로 고치지 않은 메모면 바뀌기 전의 해시, 아니면 file_hash 그대로."""
    marks = memo.get(REFORMATTED_KEY)
    return str(marks[0]) if isinstance(marks, list) and len(marks) == 2 and marks[1] == file_hash else file_hash


def version_dt(memo: Dict[str, Any]) -> datetime:
    """어느 쪽이 더 최신인지 비교할 때 쓰는 시각.

    updated_at 은 본문·제목을 고친 시각(화면의 '수정일시')이고, meta_updated_at 은 폴더·즐겨찾기처럼
    속성만 바꾼 시각입니다. 속성만 바꿔도 다른 기기에 전해져야 하므로 둘 중 늦은 쪽으로 비교합니다.
    """
    return max(_parse_dt(memo.get('updated_at', '')), _parse_dt(memo.get('meta_updated_at', '')))


def _parse_dt(value: str) -> datetime:
    try:
        return datetime.fromisoformat(value) if value else datetime.min
    except Exception:
        return datetime.min


# 동기화 한 바퀴가 어떻게 끝났는지. (받는 쪽이 안내 문구를 뜯어보지 않고 이것으로 판단)
SYNC_CHANGED = "changed"            # 가져오거나 올린 메모가 있음
SYNC_UNCHANGED = "unchanged"        # 끝까지 돌았지만 바뀐 것이 없음
SYNC_NOT_DONE = ""                  # 돌지 못했거나 오류로 끝남
SYNC_OFFLINE = "offline"            # 드라이브에 닿지 못함 (인터넷이 끊겼거나, 주소가 틀렸거나 비어 있음)


class SyncWorker(QObject):
    # (성공했는지, 사용자에게 보여 줄 문구, 위의 결과 값)
    finished = pyqtSignal(bool, str, str)
    # 원격 내용으로 로컬 파일이 교체된 메모 id 목록 (열려 있는 창 갱신용)
    pulled = pyqtSignal(list)
    # 다른 기기에서 삭제되어 로컬 휴지통으로 옮긴 메모 id 목록
    removed = pyqtSignal(list)
    # 드라이브에 있는 공유 설정이 이 PC 것보다 최신일 때: 받은 내용 그대로
    settings_pulled = pyqtSignal(dict)

    def __init__(self, sync_manager: Any) -> None:
        super().__init__()
        self.sm = sync_manager
        # 메모별 마지막 동기화 지점. {memo_id: {"hash": 공유 부분의 해시, "remote": 원격 수정시각}}
        # "_url" 키에는 이 상태가 어느 GAS 주소 기준인지 기록합니다.
        self.state_path: Path = self.sm.base_path / "sync_state.json"
        self.state: Dict[str, Dict[str, Any]] = {}
        # 올릴 후보. None 이면 모든 메모 파일을 훑고, 집합이면 그 id 의 파일만 읽습니다.
        self.push_ids: Optional[set] = None
        # 올리려 했지만 실패한 메모 id (다음 동기화에서 다시 시도)
        self.unsent_ids: set = set()
        # 이번에는 올리면 안 되는 메모 id. 드라이브에 이 PC가 아직 받지 못한 내용이 있어, 올리면 그것을 덮게 됩니다.
        self._held_ids: set = set()
        # 이번에 받은 드라이브 목록. {파일 이름: 수정시각}  (같은 이름이 둘이면 어느 쪽인지 알 수 없으므로 None)
        self._listed: Optional[Dict[str, Any]] = None
        # True 면 바뀐 것이 없을 때 화면에 알리지 않습니다. (뒤에서 도는 확인용)
        self.quiet: bool = False

    def execute(self) -> None:
        try:
            self.run_sync()
        except Exception as e:
            error_msg = f"동기화 치명적 오류: {str(e)}"
            self.sm.log_error(error_msg, e)
            self.finished.emit(False, error_msg, SYNC_NOT_DONE)

    # ── 동기화 상태 ──────────────────────────────────────────────────────────
    def _load_state(self) -> None:
        try:
            with open(self.state_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            self.state = loaded if isinstance(loaded, dict) else {}
        except Exception:
            self.state = {}
        # 동기화 대상 드라이브가 바뀌면 이전 기록은 의미가 없습니다. (새 드라이브에 없다고 삭제로 오인하면 안 됨)
        # 기록 형식이 바뀐 경우(해시 계산 방식 변경)에도 처음부터 다시 맞춥니다. 그동안은 삭제 반영만 한 번 쉬어 갑니다.
        url = self.sm.drive_api.web_app_url or ""
        if self.state.get("_url") != url or self.state.get("_v") != STATE_VERSION:
            self.state = {"_url": url, "_v": STATE_VERSION}

    def _save_state(self) -> None:
        try:
            atomic_write_json(self.state_path, self.state)
        except Exception as e:
            self.sm.log_error(f"동기화 상태 저장 실패: {e}", e)

    def _read_local(self, path: Path) -> Optional[tuple]:
        """(메모 dict, 공유 부분의 해시)를 반환합니다. 읽을 수 없으면 None."""
        try:
            with MEMO_IO_LOCK:
                raw = path.read_bytes()
            memo = json.loads(raw.decode("utf-8"))
            if isinstance(memo, dict):
                return memo, shared_hash(memo)
        except Exception as e:
            self.sm.log_error(f"동기화 파일 읽기 실패 ({path.name}): {e}", e)
        return None

    def _write_local(self, memo_id: str, memo: Dict[str, Any]) -> str:
        path = self.sm.local_path / f"{memo_id}.json"
        with MEMO_IO_LOCK:
            atomic_write_json(path, memo)
            self.sm.forget_cached_file(memo_id)
        return shared_hash(memo)

    def _same_content(self, a: Dict[str, Any], b: Dict[str, Any]) -> bool:
        return a.get("content") == b.get("content")

    def _old_format(self, memo: Dict[str, Any]) -> bool:
        content = memo.get("content")
        return self.sm.crypto.needs_upgrade(content) or self.sm.crypto.is_legacy_payload(content)

    def _keep_conflict_copy(self, local_memo: Dict[str, Any]) -> None:
        """양쪽에서 모두 수정된 메모는 밀려나는 쪽을 별도 메모로 남겨 덮어쓰기로 사라지지 않게 합니다."""
        copy_id = self.sm.keep_conflict_copy(local_memo)
        if self.push_ids is not None:
            self.push_ids.add(copy_id)              # 바뀐 메모만 올리는 동기화에서도 이 사본은 함께 올립니다.

    # ── 실행 단위 ────────────────────────────────────────────────────────────
    def run_sync(self) -> None:
        if not self._check_available():
            return
        self._load_state()
        self._flush_pending_deletes()
        files = self.sm.drive_api.list_files()
        if files is None:
            # 목록조차 받지 못했으면 올리기도 될 리 없습니다. 성공으로 알리지 않고, 올릴 것은 다음에 다시 시도합니다.
            self._save_state()
            self.finished.emit(False, "드라이브에 연결하지 못했습니다. 인터넷 연결, 동기화 주소, 접근 암호를 확인하세요.", SYNC_OFFLINE)
            return
        self._note_listing(files)
        pulled = self._pull(files)
        pushed = self._push()
        self._sync_settings(files)
        self._save_state()
        if pulled or pushed:
            self.finished.emit(True, f"동기화 완료 (가져오기 {pulled}개 / 업로드 {pushed}개)", SYNC_CHANGED)
        else:
            self.finished.emit(True, "동기화 완료 (변경사항 없음)", SYNC_UNCHANGED)

    def _note_listing(self, files: List[Dict[str, Any]]) -> None:
        self._listed = {}
        for f in files:
            name = str(f.get("name", ""))
            self._listed[name] = None if name in self._listed else f.get("updated")

    def _upload(self, name: str, content: Dict[str, Any]) -> bool:
        """드라이브의 파일이 이번 목록에서 본 그대로일 때만 올립니다.

        목록을 받은 뒤 폰이나 다른 PC가 먼저 저장했으면 스크립트가 받지 않으므로, 다음 동기화에서 받아 견준 뒤 올립니다.
        수정시각을 알려 주지 않는 예전 스크립트에는 조건 없이 올립니다. (목록에 없던 파일은 0: 아직 없어야 함)
        """
        return self.sm.drive_api.upload_file(name, content, if_updated=None if self._listed is None else self._listed.get(name, 0))

    def _check_available(self) -> bool:
        if not self.sm.drive_api.is_available():
            self.finished.emit(False, "환경설정에서 GAS URL을 먼저 입력해주세요.", SYNC_OFFLINE)
            return False
        return True

    def _flush_pending_deletes(self) -> None:
        """로컬에서 지운 메모를 드라이브 휴지통으로 옮깁니다. 실패한 것은 대기열에 남아 다음 주기에 재시도됩니다."""
        for memo_id in self.sm.get_pending_deletes():
            if self.sm.drive_api.delete_file(f"{memo_id}.json"):
                self.sm.remove_pending_delete(memo_id)
                self.state.pop(memo_id, None)

    def _apply_remote_deletions(self, remote_ids: set, pending: set) -> None:
        """이전에 동기화했던 메모가 원격 목록에서 사라졌으면 다른 기기에서 삭제된 것이므로 로컬 휴지통으로 옮깁니다."""
        candidates: List[str] = []
        local_count = 0
        for f in list(self.sm.local_path.glob("*.json")):
            if "trash_bin" not in str(f):
                local_count += 1
        for memo_id, entry in list(self.state.items()):
            if memo_id.startswith("_") or memo_id in remote_ids or memo_id in pending:
                continue
            if not isinstance(entry, dict) or not entry.get("hash"):
                # 원격에도 로컬에도 없는 메모의 기록은 더 볼 일이 없으므로 지웁니다. (기록 파일이 계속 커지는 것 방지)
                if not (self.sm.local_path / f"{memo_id}.json").exists():
                    self.state.pop(memo_id, None)
                continue
            local_file = self.sm.local_path / f"{memo_id}.json"
            local = self._read_local(local_file) if local_file.exists() else None
            if not local or entry["hash"] not in (local[1], hash_before_reformat(*local)):
                # 로컬에 없거나, 마지막 동기화 이후 이 PC에서 수정됨 → 기록만 지워 새 메모로 다시 올라가게 함
                self.state.pop(memo_id, None)
                continue
            if self.sm.is_being_edited(memo_id):
                self.unsent_ids.add(memo_id)        # 입력 중인 글이 사라지지 않게, 저장된 뒤의 동기화에서 다시 봅니다.
                continue
            candidates.append(memo_id)

        if not candidates:
            return
        # 안전장치: 한 번에 절반 넘게 사라졌다면 드라이브 쪽 문제일 가능성이 높으므로 건드리지 않습니다.
        if len(candidates) > max(3, local_count // 2):
            self.sm.log_error(f"원격에서 사라진 메모가 {len(candidates)}개로 너무 많아 삭제 반영을 건너뜀")
            return
        for memo_id in candidates:
            # 여기는 동기화 스레드입니다. 파일만 옮기고, 알림 목록·암호 키 정리는 removed 신호를 받는 주 스레드가 합니다.
            self.sm.move_to_trash(memo_id)
            self.state.pop(memo_id, None)
        self.removed.emit(candidates)

    def _push(self) -> int:
        """마지막 동기화 이후 파일이 바뀐 메모만 올립니다.

        push_ids 가 주어지면 그 메모 파일만 읽습니다. (바뀐 것이 없는데 모든 파일을 읽고 해시를 내는 낭비를 피함)
        """
        count = 0
        if self.push_ids is None:
            candidates = [f for f in self.sm.local_path.glob("*.json") if "trash_bin" not in str(f)]
        else:
            candidates = [self.sm.local_path / f"{memo_id}.json" for memo_id in sorted(self.push_ids)
                          if is_safe_memo_id(memo_id)]
            candidates = [f for f in candidates if f.exists()]
        for f in candidates:
            local = self._read_local(f)
            if not local:
                continue
            memo_data, file_hash = local
            memo_id = memo_data.get('id')
            if not is_safe_memo_id(memo_id) or memo_id.startswith("_"):
                continue
            entry = self.state.setdefault(memo_id, {})
            if entry.get("hash") == file_hash:
                continue
            if memo_id in self._held_ids:
                self.unsent_ids.add(memo_id)
                continue
            if self._upload(f"{memo_id}.json", shared_part(memo_data)):
                entry["hash"] = file_hash
                # 업로드로 원격 수정시각이 바뀌었으므로 다음 pull에서 한 번 다시 확인합니다.
                entry.pop("remote", None)
                count += 1
            else:
                self.unsent_ids.add(memo_id)
        return count

    def _sync_settings(self, files: Optional[List[Dict[str, Any]]]) -> None:
        """공유 설정 파일(_settings.json)을 주고받습니다. 더 나중에 바꾼 쪽의 설정이 남습니다."""
        if files is None:
            return
        name = shared_settings.SETTINGS_FILE
        listed = next((f for f in files if f.get("name") == name), None)
        entry = self.state.setdefault("_settings", {})
        local_stamp = str(self.sm.settings.get(shared_settings.STAMP_KEY, ""))
        never_synced = bool(self.sm.settings.get(shared_settings.NEW_PC_KEY))

        if listed is not None:
            marker = listed.get("updated")
            if marker is None or entry.get("remote") != marker or never_synced:
                remote = self.sm.drive_api.download_file(name)
                if not isinstance(remote, dict):
                    return                      # 받지 못함: 다음 주기에 다시
                entry["remote"] = marker
                # 내용이 깨진 파일은 없는 것으로 보고, 아래에서 이 PC의 설정으로 다시 올립니다.
                remote_stamp = str(remote.get("updated_at", "")) if shared_settings.from_remote(remote) else ""
                entry["seen"] = remote_stamp
                if remote_stamp > local_stamp or (never_synced and remote_stamp):
                    self.settings_pulled.emit(remote)
                    return
            # 드라이브의 것이 이 PC 것과 같거나 더 최신이면 올릴 필요 없음
            if str(entry.get("seen", "")) >= local_stamp:
                return

        if not local_stamp:
            return
        payload = {"updated_at": local_stamp, "settings": shared_settings.shared_subset(self.sm.settings)}
        if self._upload(name, payload):
            entry["seen"] = local_stamp
            self.sm.settings.pop(shared_settings.NEW_PC_KEY, None)      # 이제 드라이브의 설정은 이 PC가 올린 것
            entry.pop("remote", None)           # 올린 뒤 원격 수정시각이 바뀌므로 다음에 한 번 다시 확인

    def _pull(self, files: Optional[List[Dict[str, Any]]]) -> int:
        """원격 목록의 수정시각이 지난번과 달라진 파일만 받아, 로컬보다 최신이면 반영합니다."""
        pulled_ids: List[str] = []
        new_ids: List[str] = []
        kept_copies = 0
        if files is None:
            # 목록 조회 실패: 받을 것도, 삭제로 판단할 것도 없음
            return 0

        pending = set(self.sm.get_pending_deletes())
        remote_ids = {f.get("name", "")[:-5] for f in files if str(f.get("name", "")).endswith(".json")}
        self._apply_remote_deletions(remote_ids, pending)

        for f in files:
            name = f.get("name")
            if not name or not name.endswith(".json") or name.startswith("_"):
                continue                        # '_'로 시작하는 것은 메모가 아니라 공유 설정 같은 부속 파일
            if name[:-5] in pending:
                # 이 PC에서 지웠지만 아직 드라이브에서 못 지운 메모: 다시 내려받지 않음
                continue
            # 구버전 GAS 스크립트는 updated를 주지 않습니다. 그 경우 매번 내려받아 비교합니다.
            remote_marker = f.get("updated")
            listed_id = name[:-5]
            local_file = self.sm.local_path / f"{listed_id}.json"
            entry = self.state.get(listed_id, {})
            if remote_marker is not None and entry.get("remote") == remote_marker and local_file.exists():
                continue

            data_json = self.sm.drive_api.download_file(name)
            if data_json is None:
                # 받지 못했습니다. 무엇이 들어 있는지 모르는 채로 이 PC의 것을 올리면 그 내용을 덮으므로, 다음에 다시 봅니다.
                self._held_ids.add(listed_id)
                continue
            # 받은 id는 파일 이름이 되므로, 경로를 벗어날 수 있는 값이면 버립니다.
            if not isinstance(data_json, dict) or not is_safe_memo_id(data_json.get('id')):
                continue
            try:
                memo_id = data_json['id']
                local_file = self.sm.local_path / f"{memo_id}.json"
                entry = self.state.setdefault(memo_id, {})
                # 비교와 교체 사이에 UI 저장이 끼어들지 않도록 한 구간으로 묶습니다.
                with MEMO_IO_LOCK:
                    if self.sm.is_being_edited(memo_id):
                        self.unsent_ids.add(memo_id)
                        self._held_ids.add(memo_id)
                        continue
                    if memo_id in self.sm.get_pending_deletes():
                        continue                # 목록을 훑는 사이에 이 PC에서 지운 메모
                    # 이 PC의 휴지통에 있지만 드라이브에는 살아 있으면, 다른 기기에서 되살리거나 고친 것입니다.
                    self.sm.drop_from_trash(memo_id, data_json)
                    local = self._read_local(local_file) if local_file.exists() else None

                    if local:
                        local_memo, local_hash = local
                        remote_dt = version_dt(data_json)
                        local_dt = version_dt(local_memo)
                        # 마지막 동기화 뒤로 이 PC에서는 고친 것이 없는지. (암호 방식만 바뀐 것은 고친 것이 아님)
                        unchanged_here = bool(entry.get("hash")) and entry["hash"] in (local_hash, hash_before_reformat(local_memo, local_hash))
                        # 같은 판본을 다른 기기가 먼저 새 방식으로 바꿔 올렸으면 그것을 씁니다. (서로 바꿔 올리며 사본을 만들지 않게)
                        take_reformatted = (remote_dt == local_dt and unchanged_here and shared_hash(data_json) != entry["hash"]
                                            and not self._old_format(data_json)
                                            and (self._old_format(local_memo) or local_hash != entry["hash"]))
                        if remote_dt <= local_dt and not take_reformatted:
                            if remote_marker is not None:
                                entry["remote"] = remote_marker
                            if remote_dt == local_dt and not entry.get("hash") and self._same_content(local_memo, data_json):
                                # 같은 판본이 이미 원격에 있으므로 다시 올리지 않습니다.
                                entry["hash"] = local_hash
                            # 마지막 동기화 뒤로 양쪽에서 모두 고쳤고 이 PC의 것이 더 나중인 경우:
                            # 곧 이 PC의 내용이 올라가 드라이브의 것을 덮으므로, 드라이브의 것을 사본으로 남깁니다.
                            # 휴지통에서 되살린 메모는 동기화 기록이 지워져 있으므로, 지워지기 전의 내용과 견줍니다.
                            synced, remote_hash = entry.get("hash") or local_memo.get("restored_from"), shared_hash(data_json)
                            if (synced and local_hash != synced and remote_hash != synced
                                    and entry.get("kept") != remote_hash
                                    and not self._same_content(local_memo, data_json)):
                                self._keep_conflict_copy(data_json)
                                entry["kept"] = remote_hash      # 올리기에 실패해 다음에 또 보더라도 사본은 한 번만
                                kept_copies += 1
                            continue
                        locally_changed = bool(entry.get("hash")) and not unchanged_here
                        if locally_changed and not self._same_content(local_memo, data_json):
                            self._keep_conflict_copy(local_memo)

                    if local and (local[0].get("content") != data_json.get("content")
                                  or local[0].get("title") != data_json.get("title")):
                        # 받은 내용으로 덮어쓰기 전에 이 PC의 내용을 변경 기록에 남겨, 필요하면 되돌릴 수 있게 합니다.
                        self.sm.snapshot_before_overwrite(memo_id, local[0], "다른 기기의 내용을 받기 전")
                    # 창 위치·크기·표시 여부는 이 PC의 값을 유지합니다. 처음 받는 메모는 숨긴 채로 둡니다.
                    merged = {**shared_part(data_json), **(device_part(local[0]) if local else {"is_visible": False})}
                    merged.pop(REFORMATTED_KEY, None)
                    entry["hash"] = self._write_local(memo_id, merged)
                if remote_marker is not None:
                    entry["remote"] = remote_marker
                pulled_ids.append(memo_id)
                if local:
                    # 열려 있는 창은 나머지를 다 받기 전에 바로 새 내용으로 바꿉니다. (그사이 옛 내용이 저장되지 않게)
                    self.pulled.emit([memo_id])
                else:
                    new_ids.append(memo_id)
            except Exception as e:
                self._held_ids.add(listed_id)
                self.sm.log_error(f"Pull 처리 중 에러 ({name}): {e}", e)

        if new_ids:
            self.pulled.emit(new_ids)
        return len(pulled_ids) + kept_copies
