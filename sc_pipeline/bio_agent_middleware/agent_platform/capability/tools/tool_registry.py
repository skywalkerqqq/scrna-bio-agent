"""工具中台（agent_platform 通用）。

只提供「注册机制」，不认识任何业务工具；业务工具由 ``apps/<domain>`` 在装配期
通过 ``ToolSpec`` 声明并 ``register_all`` 注册进来——这就是通用 Agent 中台强调的「工具注入」
依赖倒置点。对应 ``apps/medical/capabilities/tools/medical_tools.py`` 的写法。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class ToolSpec:
    """一个工具的标准声明（对齐通用 Agent 中台 ToolSpec）。"""

    name: str
    description: str
    func: Callable
    permission: str = "read-only"  # read-only | write | admin
    args_schema: dict = field(default_factory=dict)  # JSON Schema


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def register_all(self, specs: list[ToolSpec]) -> None:
        for s in specs:
            self.register(s)

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def list_specs(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def describe(self) -> list[dict]:
        """对外（前端 / LLM 规划器）的工具自描述。"""
        return [
            {
                "name": s.name,
                "description": s.description,
                "permission": s.permission,
                "args_schema": s.args_schema,
            }
            for s in self._tools.values()
        ]


_REGISTRY = ToolRegistry()


def get_tool_registry() -> ToolRegistry:
    return _REGISTRY
