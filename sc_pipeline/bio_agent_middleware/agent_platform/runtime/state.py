"""编排状态 schema（对齐 LangGraph 的 TypedDict 约定）。"""
from typing import Any, List, TypedDict


class State(TypedDict):
    objective: str
    plan: List[dict]
    results: List[dict]
    answer: str
