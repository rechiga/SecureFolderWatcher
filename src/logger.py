# logger.py
import json
import os
import hashlib
from datetime import datetime
from typing import Optional


class SecureLogger:
    """
    1行1JSONでログを保存し、SHA-256で改ざん検知できるようにする。
    各ログは前のログのhash（prev_hash）を含めてhashを計算するため、
    途中改ざんに強い（ハッシュチェーン）。
    """

    def __init__(self, log_path: str):
        self.log_path = log_path
        os.makedirs(os.path.dirname(log_path), exist_ok=True)

    def _sha256(self, text: str) -> str:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def _get_last_hash(self) -> str:
        """
        最終行のhashを返す。ログがない場合はGENESISを返す。
        """
        if not os.path.exists(self.log_path):
            return "GENESIS"

        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                last_line = None
                for line in f:
                    if line.strip():
                        last_line = line
                if not last_line:
                    return "GENESIS"
                obj = json.loads(last_line)
                return obj.get("hash", "GENESIS")
        except Exception:
            # 壊れていたらGENESIS扱い（ここはGUIで警告しても良い）
            return "GENESIS"

    def write_log(self, event: str, meta: Optional[dict] = None) -> dict:
        """
        ログを書き込む。
        event: 例 "File created: E:\\Important\\a.txt"
        meta: 任意の追加情報（例 {"ip":"...", "severity":2}）
        """
        prev_hash = self._get_last_hash()

        entry = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "event": event,
            "meta": meta or {},
            "prev_hash": prev_hash,
        }

        # ハッシュ対象は「hash以外」
        payload = json.dumps(entry, ensure_ascii=False, sort_keys=True)
        entry_hash = self._sha256(payload)
        entry["hash"] = entry_hash

        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

        return entry

    def verify(self) -> tuple[bool, str]:
        """
        ログ全体の整合性を検証する。
        戻り値: (OKか, メッセージ)
        """
        if not os.path.exists(self.log_path):
            return True, "log file not found (no logs yet)"

        prev_hash = "GENESIS"
        line_no = 0

        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                for line in f:
                    line_no += 1
                    line = line.strip()
                    if not line:
                        continue

                    obj = json.loads(line)

                    # prev_hash がつながっているか
                    if obj.get("prev_hash") != prev_hash:
                        return False, f"tamper detected: prev_hash mismatch at line {line_no}"

                    saved_hash = obj.get("hash", "")
                    # hash以外で再計算
                    obj_for_hash = dict(obj)
                    obj_for_hash.pop("hash", None)
                    payload = json.dumps(obj_for_hash, ensure_ascii=False, sort_keys=True)
                    calc_hash = self._sha256(payload)

                    if saved_hash != calc_hash:
                        return False, f"tamper detected: hash mismatch at line {line_no}"

                    prev_hash = saved_hash

            return True, "log integrity OK"

        except Exception as e:
            return False, f"verify error at line {line_no}: {e}"
