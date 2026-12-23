"""예전 암호 방식으로 저장된 메모를 최신 방식으로 바꾸기.

예전 방식은 두 가지입니다.
 - v2 (2.0.x): 앱 전체 암호로 모든 메모를 암호화하던 방식. 그 열쇠가 소스에 들어 있어 보호가 되지 않으므로 평문으로 바꿉니다.
   숨길 메모에는 사용자가 암호를 새로 겁니다.
 - v3 (그리고 지금보다 약한 키 계산 횟수): 메모 암호로 잠긴 것. 암호를 알아야 바꿀 수 있으므로 원본을 그대로 두고,
   사용자가 암호로 여는 순간 지금 방식(v4)으로 다시 잠급니다. 암호를 저장하거나 우회하지 않습니다.

새 버전을 처음 켤 때 메모·휴지통·변경 기록을 한 번 훑습니다. 설치 프로그램이 하지 않는 것은, 메모 폴더의 위치와 동기화 기록과
파일을 쓰는 규칙을 앱이 알고 있고, 설치 프로그램은 메모를 건드리지 않는다고 약속하기 때문입니다.

지키는 것
 - 바꾸기 전에 원본을 upgrade_backup 폴더에 남깁니다. 남기지 못하면 바꾸지 않습니다.
 - 파일 하나씩 바꿔치기하므로 도중에 꺼져도 각 파일은 예전 것 아니면 새것입니다. 끝까지 돌지 못했으면 다음에 켤 때 이어서 합니다.
   이미 바뀐 것은 건너뛰므로 몇 번을 돌아도 결과가 같습니다.
 - 수정일시를 바꾸지 않습니다. 다른 기기에 더 새로운 내용이 있으면 그것이 이깁니다. 바꾸기 전의 해시를 REFORMATTED_KEY 에
   적어 두어, 동기화가 이것을 사용자가 고친 것으로 보지 않게 합니다. (core/sync_worker.py)

(SyncManager 에 섞어 쓰는 부분)
"""
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.sync_worker import REFORMATTED_KEY, hash_before_reformat, shared_hash
from utils.file_utils import MEMO_IO_LOCK, atomic_write_json, is_safe_memo_id

UPGRADE_FILE = "memo_upgrade.json"
BACKUP_FOLDER = "upgrade_backup"
UPGRADE_VERSION = 1
MEMOS, TRASH, HISTORY = "memos", "trash", "history"
# 예전 방식의 본문은 모두 글자가 아니라 묶음({...})입니다. 이것이 없는 파일은 해석하지 않고 건너뜁니다.
_MARK = b'"content": {'


class MemoUpgradeMixin:
    """SyncManager 의 예전 암호 방식 바꾸기."""

    @property
    def upgrade_backup_path(self) -> Path:
        return self.base_path / BACKUP_FOLDER

    # ── 처음 켤 때 한 번 ──────────────────────────────────────────────────────
    def upgrade_old_memos(self) -> None:
        """이 메모 폴더를 아직 훑지 않았으면 예전 방식의 메모를 찾아 바꿉니다."""
        try:
            state = self._read_upgrade_state()
            if state.get("done"):
                return
            failed = 0
            for kind, folder in ((MEMOS, self.local_path), (TRASH, self.trash_path)):
                for path in self._suspects(folder):
                    failed += self.upgrade_memo_file(path, kind) is False
            for path in self._suspects(self.history_path):
                failed += self._upgrade_history(path.stem) is False
            state.update(done=not failed, failed=failed)
            self._write_upgrade_state(state)
        except Exception as e:                      # 바꾸지 못해도 앱은 켜져야 합니다. 다음에 켤 때 다시 합니다.
            self.log_error(f"예전 암호 방식 바꾸기 중단: {e}", e)

    def _read_upgrade_state(self) -> Dict[str, Any]:
        fresh = {"v": UPGRADE_VERSION, "folder": str(self.local_path), "done": False, "failed": 0, "told": None}
        try:
            with open(self.base_path / UPGRADE_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
            return state if state.get("v") == UPGRADE_VERSION and state.get("folder") == fresh["folder"] else fresh
        except Exception:
            return fresh

    def _write_upgrade_state(self, state: Dict[str, Any]) -> None:
        atomic_write_json(self.base_path / UPGRADE_FILE, state)

    @staticmethod
    def _suspects(folder: Path) -> List[Path]:
        """본문이 글자가 아닌 것이 들어 있는 파일들. (대부분은 앞의 검사에서 걸러져 해석하지 않음)"""
        out = []
        for path in sorted(folder.glob("*.json")) if folder.exists() else []:
            try:
                if _MARK in path.read_bytes().replace(b'"content":{', _MARK):
                    out.append(path)
            except OSError:
                continue
        return out

    # ── 하나씩 바꾸기 ─────────────────────────────────────────────────────────
    def _opened_without_password(self, content: Any) -> Optional[str]:
        """암호 없이 풀 수 있는 예전 방식의 본문이면 그 평문. 아니면(최신 방식, 암호가 필요함, 손상) None."""
        if self.crypto.is_legacy_payload(content):
            try:
                return self.crypto.decrypt_legacy(content)
            except ValueError:
                return None
        if isinstance(content, dict) and not content.get("is_encrypted") and isinstance(content.get("content"), str):
            return content["content"]
        return None

    def upgrade_memo_file(self, path: Path, kind: str = MEMOS) -> Optional[bool]:
        """암호 없이 바꿀 수 있는 메모 파일이면 평문으로 바꿉니다. → 바꿨으면 True, 바꿀 것이 없으면 None, 실패하면 False (원본 유지)"""
        try:
            with MEMO_IO_LOCK:
                raw = path.read_bytes()
                memo = json.loads(raw.decode("utf-8"))
                plain = self._opened_without_password(memo.get("content")) if isinstance(memo, dict) else None
                if plain is None:
                    return None
                self._replace_content(path, kind, raw, memo, plain)
            return True
        except Exception as e:
            self.log_error(f"예전 방식의 메모를 바꾸지 못함 ({path.name}): {e}", e)
            return False

    def _replace_content(self, path: Path, kind: str, raw: bytes, memo: Dict[str, Any], content: Any) -> None:
        """원본(raw)을 남긴 뒤 본문만 바꿔 씁니다. 수정일시와 나머지는 그대로입니다. (MEMO_IO_LOCK 안에서 부름)"""
        memo_id = memo.get("id")
        self._keep_original(kind, f"{memo_id}.json" if is_safe_memo_id(memo_id) else path.name, raw)
        # 휴지통에서만 쓰는 deleted_at 은 되살릴 때 빠지므로 해시에 넣지 않습니다.
        alive = lambda m: shared_hash({k: v for k, v in m.items() if k != "deleted_at"})
        before = hash_before_reformat(memo, alive(memo))
        new = {**memo, "content": content}
        if "is_locked" in memo or isinstance(content, dict):
            new["is_locked"] = isinstance(content, dict)
        new.setdefault("id", path.stem)
        new[REFORMATTED_KEY] = [before, alive(new)]
        atomic_write_json(path, new)
        if kind == MEMOS:
            self.forget_cached_file(path.stem)
            self._shared_hashes[new["id"]] = new[REFORMATTED_KEY][1]
            self.mark_dirty(new["id"])

    def _keep_original(self, kind: str, name: str, raw: bytes) -> None:
        """원본을 upgrade_backup/<종류>/<파일 이름> 에 남깁니다. 다른 내용이 이미 있으면 번호를 붙입니다. 남기지 못하면 예외."""
        folder = self.upgrade_backup_path / kind
        folder.mkdir(parents=True, exist_ok=True)
        path, number = folder / name, 1
        while path.exists():
            if path.read_bytes() == raw:
                return
            number += 1
            path = folder / f"{name[:-5]}.{number}.json"
        tmp = path.with_name(path.name + ".tmp")
        with open(tmp, "wb") as f:
            f.write(raw)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        os.replace(tmp, path)
        if path.read_bytes() != raw:
            raise OSError(f"원본을 제대로 남기지 못했습니다: {path}")

    def drop_upgrade_backup(self, memo_id: str) -> None:
        """이 메모의 예전 원본을 지웁니다. (새 암호를 걸었거나 완전히 지운 메모의 내용이 여기에 남지 않게)"""
        for kind in (MEMOS, TRASH, HISTORY):
            folder = self.upgrade_backup_path / kind
            if not is_safe_memo_id(memo_id) or not folder.exists():
                continue
            for path in [folder / f"{memo_id}.json", *folder.glob(f"{memo_id}.*.json")]:
                try:
                    path.unlink()
                except FileNotFoundError:
                    pass
                except OSError as e:
                    self.log_error(f"예전 원본을 지우지 못함 ({path.name}): {e}", e)

    def _upgrade_history(self, memo_id: str, password: str = "") -> Optional[bool]:
        """이전 내용에 남은 예전 방식을 바꿉니다. → upgrade_memo_file 과 같음

        암호 메모의 기록은 메모가 열려 있을 때 그 메모의 암호로 잠급니다. 잠겨 있으면 열 때까지 그대로 둡니다.
        password 를 주면 그 암호로 열리는 v3 기록도 바꿉니다.
        """
        holder = self._memo_keys.get(memo_id)
        keys: Dict[Tuple[Any, Any], bytes] = {}         # 같은 암호로 잠긴 기록끼리는 키를 한 번만 계산
        try:
            with MEMO_IO_LOCK:
                current = self._read_raw_content(memo_id)
                if current is None:                      # 휴지통에 있는 메모의 기록
                    try:
                        current = json.loads((self.trash_path / f"{memo_id}.json").read_text(encoding="utf-8")).get("content")
                    except Exception:
                        current = None
                if self.crypto.is_locked_payload(current) and not holder:
                    return None
                entries = self._read_history(memo_id)
                originals = []
                for entry in entries:
                    content = entry.get("content")
                    plain = self._opened_without_password(content)
                    if plain is None and holder and password and self.crypto.needs_upgrade(content):
                        try:
                            mark = (content.get("salt"), content.get("iterations"))
                            if mark not in keys:
                                keys[mark] = self.crypto.key_for_payload(content, password)
                            plain = self.crypto.decrypt_locked(content, keys[mark])
                        except (ValueError, KeyError):
                            continue                     # 그때는 다른 암호였던 기록
                    if plain is None:
                        continue
                    originals.append(dict(entry))
                    entry["content"] = self.crypto.encrypt_locked(plain, *holder) if holder else plain
                    entry["is_locked"] = bool(holder)
                if not originals:
                    return None
                self._keep_original(HISTORY, f"{memo_id}.json", json.dumps(originals, ensure_ascii=False, indent=2).encode("utf-8"))
                atomic_write_json(self._history_file(memo_id), entries)
            return True
        except Exception as e:
            self.log_error(f"예전 방식의 변경 기록을 바꾸지 못함 ({memo_id}): {e}", e)
            return False

    # ── 암호로 열 때 ──────────────────────────────────────────────────────────
    def _upgrade_unlocked_memo(self, memo_id: str, payload: Dict[str, Any], plain: str, password: str) -> bool:
        """방금 암호로 연 예전 방식의 메모를 같은 암호의 지금 방식으로 다시 잠급니다. 실패하면 원본 그대로 두고 False."""
        try:
            salt = self.crypto.new_salt()
            key = self.crypto.derive_key(password, salt)
            sealed = self.crypto.encrypt_locked(plain, key, salt)
            if self.crypto.decrypt_locked(sealed, self.crypto.key_for_payload(sealed, password)) != plain:
                raise ValueError("다시 잠근 내용이 원래와 다릅니다.")
            path = self.local_path / f"{memo_id}.json"
            with MEMO_IO_LOCK:
                raw = path.read_bytes()
                memo = json.loads(raw.decode("utf-8"))
                if memo.get("content") != payload:
                    return False                         # 그사이 동기화가 다른 내용으로 바꿈: 다음에 열 때
                self._replace_content(path, MEMOS, raw, memo, sealed)
                self._memo_keys[memo_id] = (key, salt)
            return True
        except Exception as e:
            self.log_error(f"암호 메모를 새 방식으로 바꾸지 못함 ({memo_id}): {e}", e)
            return False

    # ── 알리기 ────────────────────────────────────────────────────────────────
    def old_format_left(self) -> Dict[str, List[str]]:
        """아직 예전 방식인 메모의 제목. {"locked": 암호로 열면 바뀌는 것, "trash": 그중 휴지통에 있는 것, "unreadable": 풀 수 없는 것}"""
        left: Dict[str, List[str]] = {"locked": [], "trash": [], "unreadable": []}
        with MEMO_IO_LOCK:
            for place, memos in (("locked", self._sealed_here()), ("trash", self._parsed(self._suspects(self.trash_path)))):
                for memo in memos:
                    content, title = memo.get("content"), str(memo.get("title", "")) or "제목 없음"
                    if self.crypto.needs_upgrade(content):
                        left[place].append(title)
                    elif self.crypto.is_legacy_payload(content) and self._opened_without_password(content) is None:
                        left["unreadable"].append(title)
        return left

    @staticmethod
    def _parsed(paths: List[Path]) -> List[Dict[str, Any]]:
        out = []
        for path in paths:
            try:
                memo = json.loads(path.read_bytes().decode("utf-8"))
            except Exception:
                continue
            if isinstance(memo, dict):
                out.append(memo)
        return out

    def _sealed_here(self) -> List[Dict[str, Any]]:
        """메모 폴더에서 본문이 글자가 아닌 메모. 앱이 읽어 둔 것이 지금 파일과 같으면 파일을 다시 읽지 않습니다."""
        out, unread = [], []
        with os.scandir(self.local_path) as listing:
            for entry in listing:
                if not entry.name.endswith(".json") or not entry.is_file():
                    continue
                status, kept = entry.stat(), self._file_cache.get(entry.name)
                if kept is None or kept[0] != (status.st_mtime_ns, status.st_size):
                    unread.append(Path(entry.path))
                elif isinstance(kept[1], dict) and isinstance(kept[1].get("content"), dict):
                    out.append(kept[1])
        return out + [m for m in self._parsed(unread) if isinstance(m.get("content"), dict)]

    def _opened_titles(self) -> List[str]:
        """평문으로 바뀐 메모의 제목. (남겨 둔 원본 가운데 v2 인 것. 그 뒤에 지웠거나 암호를 건 메모는 원본도 없으므로 빠짐)"""
        titles = []
        for kind, folder in ((MEMOS, self.local_path), (TRASH, self.trash_path)):
            for path in sorted((self.upgrade_backup_path / kind).glob("*.json")):
                try:
                    old = json.loads(path.read_bytes().decode("utf-8"))
                    if self.crypto.is_legacy_payload(old.get("content")) and path.name.count(".") == 1:      # 번호가 붙은 것은 같은 메모
                        titles.append(str(old.get("title", "")) or "제목 없음")
                except Exception:
                    continue
        return titles

    def upgrade_report(self) -> str:
        """무엇이 바뀌었고 무엇이 남았는지 사용자에게 보여 줄 말. 알릴 것이 없으면 빈 글자."""
        def names(titles: List[str]) -> str:
            shown = "\n".join(f"  · {t[:40]}" for t in titles[:6])
            return shown + (f"\n  · 외 {len(titles) - 6}개" if len(titles) > 6 else "")

        opened, left, failed = self._opened_titles(), self.old_format_left(), self._read_upgrade_state().get("failed", 0)
        parts = []
        if opened:
            parts.append(f"암호화가 풀린 메모 {len(opened)}개\n예전 방식은 더는 안전하지 않아 일반 메모로 바꿨어요. "
                         f"숨길 메모에는 암호를 새로 걸어 주세요.\n{names(opened)}")
        if left["locked"]:
            parts.append(f"암호로 한 번 열어야 하는 메모 {len(left['locked'])}개\n"
                         f"메모를 열고 암호를 넣으면 새 방식으로 바뀌어요. 암호는 그대로예요.\n{names(left['locked'])}")
        if left["trash"]:
            parts.append(f"휴지통에 있는 예전 방식의 암호 메모 {len(left['trash'])}개\n복원해서 암호로 열면 바뀌어요.\n{names(left['trash'])}")
        if left["unreadable"]:
            parts.append(f"내용을 풀 수 없는 메모 {len(left['unreadable'])}개\n원본을 그대로 두었어요.\n{names(left['unreadable'])}")
        if failed:
            parts.append(f"바꾸지 못한 파일 {failed}개\n원본을 그대로 두었고, 다음에 켤 때 다시 바꿔요.")
        if parts and self.upgrade_backup_path.exists():
            parts.append(f"바꾸기 전의 원본은 여기에 있어요.\n{self.upgrade_backup_path}")
        return "\n\n".join(parts)

    def take_upgrade_notice(self) -> str:
        """처음 켠 뒤 한 번 보여 줄 말. 이미 알렸으면 빈 글자. (못 바꾼 수가 달라졌을 때만 다시 알림)"""
        state = self._read_upgrade_state()
        if state.get("told") == [state.get("done"), state.get("failed")]:
            return ""
        report = self.upgrade_report()
        state["told"] = [state.get("done"), state.get("failed")]
        try:
            self._write_upgrade_state(state)
        except Exception as e:
            self.log_error(f"바꾼 기록 저장 실패: {e}", e)
        return report
