"""治理层 · Provenance（可追溯性，agent_platform 通用）。

报告强调：Agent 不替代流程引擎与专家判定，每次工具调用、参数、输入哈希、输出哈希、
状态都必须不可变记录，否则比传统 pipeline 还难复现。本模块落地这一点，对应通用 Agent 中台
observability/audit.py 的 append-only 审计理念。
"""
import hashlib
import json
import os
from datetime import datetime

from agent_platform.common.config import PROJECT_ROOT

RUNS_DIR = os.path.join(PROJECT_ROOT, "runs")


def _hash(obj) -> str:
    try:
        payload = json.dumps(obj, sort_keys=True, default=str, ensure_ascii=False)
    except Exception:
        payload = str(obj)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


class Provenance:
    """把每次工具调用写成不可变 JSONL 审计日志。"""

    def __init__(self):
        os.makedirs(RUNS_DIR, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = os.path.join(RUNS_DIR, f"provenance_{ts}.jsonl")
        self.records: list[dict] = []

    def log_tool(self, tool_name, args, result, status="ok", error=None):
        rec = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "kind": "tool_call",
            "tool": tool_name,
            "args": args,
            "args_hash": _hash(args),
            "result_hash": _hash(result),
            "status": status,
            "error": error,
        }
        self._append(rec)
        return rec

    def log_meta(self, key, value):
        rec = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "kind": "meta",
            "key": key,
            "value": value,
        }
        self._append(rec)
        return rec

    def _append(self, rec):
        self.records.append(rec)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def summary(self):
        return {"path": self.path, "records": len(self.records)}
