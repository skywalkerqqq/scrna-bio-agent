"""跨层消息契约（轻量版，对应通用 Agent 中台 common/contracts.py 的理念）。

平台层通过统一的事件 schema 把编排过程推给前端 / 调用方，杜绝脏输出。
事件类型与字段保持稳定，是 ``/api/run`` SSE 对外 JSON 契约的来源。
"""
from dataclasses import asdict, dataclass, field
from typing import Any

# 编排过程事件：planner -> executor(工具) -> summarizer -> done
VALID_EVENTS = {"plan", "tool_start", "tool_end", "answer", "done", "error"}


def make_event(type_: str, **payload: Any) -> dict:
    if type_ not in VALID_EVENTS:
        raise ValueError(f"未知事件类型: {type_}")
    ev = {"type": type_}
    ev.update(payload)
    return ev


@dataclass
class ToolResult:
    """工具执行结果的标准封装。"""

    tool: str
    status: str = "ok"  # ok | error
    result: Any = None
    error: str = None

    def to_dict(self) -> dict:
        return asdict(self)
