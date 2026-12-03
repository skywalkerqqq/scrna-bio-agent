"""编排运行时（agent_platform 通用）。

对应通用 Agent 中台 runtime/orchestrator.py 的 ``configure_runtime``：平台只收「图工厂」
与「节点阶段标签」，应用的节点拓扑由应用自己注入（graph 注入，依赖倒置点之一）。
平台完全不认识 planner/executor 这些节点，只负责装配、执行、流式事件派发。
"""
from typing import Any, Callable, Optional

from agent_platform.common.logging import get_logger

log = get_logger(__name__)

_RUNTIME: dict = {}


def configure_runtime(
    *,
    graph_factory: Callable[..., Any],
    node_stages: Optional[dict] = None,
    intent_classifier: Optional[Callable[[str], str]] = None,
) -> None:
    """装配运行时。graph_factory 签名：``(cfg, prov, on_event) -> compiled_graph``。"""
    _RUNTIME["graph_factory"] = graph_factory
    _RUNTIME["node_stages"] = node_stages or {}
    _RUNTIME["intent_classifier"] = intent_classifier
    log.info("运行时已配置：graph_factory=%s", getattr(graph_factory, "__name__", "anon"))


def is_runtime_configured() -> bool:
    return bool(_RUNTIME.get("graph_factory"))


def get_runtime() -> dict:
    return _RUNTIME


def run_agent(
    objective: str, cfg: dict, prov, on_event: Optional[Callable[[dict], None]] = None
) -> dict:
    """执行一个目标：构建图 -> 注入 initialState -> LangGraph invoke。"""
    gf = _RUNTIME.get("graph_factory")
    if gf is None:
        raise RuntimeError("运行时未配置：请先调用 install() 装配应用")
    graph = gf(cfg=cfg, prov=prov, on_event=on_event)
    init = {"objective": objective, "plan": [], "results": [], "answer": ""}
    return graph.invoke(init)
