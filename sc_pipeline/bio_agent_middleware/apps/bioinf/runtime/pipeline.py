"""生信应用运行时 · graph 工厂与节点（对应通用 Agent 中台 runtime/pipeline.py）。

节点拓扑由本文件决定（平台 runtime 不认识这些节点），通过 ``build_bioinf_graph`` 注入。
标准 ReAct 三节点：planner（分解目标->工具计划）-> executor（按注册表调工具+记审计）
-> summarizer（自然语言结果汇报）。触发词路由属于应用规则，留在应用层。
"""
import json

from langgraph.graph import END, START, StateGraph

from agent_platform.capability.tools.tool_registry import get_tool_registry
from agent_platform.common.contracts import make_event
from agent_platform.common.logging import get_logger
from agent_platform.gateway.model_gateway import ModelGateway
from agent_platform.runtime.state import State

log = get_logger(__name__)

# 应用级触发词路由（规则规划器用）
TOOL_TRIGGERS = {
    "scrna_analysis": [
        "单细胞", "scrna", "scanpy", "umap", "聚类", "cluster",
        "细胞类型", "细胞", "转录组",
    ],
    "knowledge_search": [
        "知识", "文献", "检索", "查一下", "是什么", "中台", "mcp", "rag",
        "怎么做", "方案", "架构", "酶", "代谢", "发酵", "lims", "数据库",
        "工具", "蛋白", "结构", "agent",
    ],
}

# 节点 -> 前端阶段标签（对应 SSE 流式展示）
NODE_STAGES = {
    "planner": "规划",
    "executor": "工具执行",
    "summarizer": "结果汇报",
}


def classify_intent_for_runtime(objective: str) -> str:
    """简单意图分类：返回命中的工具意图（供平台/前端做阶段标签）。"""
    for tool, keys in TOOL_TRIGGERS.items():
        if any(k in objective for k in keys):
            return tool
    return "knowledge_qa"


def _rule_plan(objective: str) -> list:
    plan = []
    for tool, keys in TOOL_TRIGGERS.items():
        if any(k in objective for k in keys):
            args = {"query": objective} if tool == "knowledge_search" else {}
            plan.append({"tool": tool, "args": args})
    if not plan:
        plan.append({"tool": "knowledge_search", "args": {"query": objective}})
    return plan


def build_bioinf_graph(cfg: dict, prov, on_event=None):
    """图工厂：返回编译好的 LangGraph（节点闭包捕获本轮回合的 cfg/prov/on_event）。"""
    gw = ModelGateway(cfg)
    reg = get_tool_registry()
    tools_desc = "\n".join(
        f"- {t['name']}: {t['description']}" for t in reg.describe()
    )

    def planner(state):
        obj = state["objective"]
        plan = gw.plan(obj, tools_desc) if cfg["mode"] == "llm" else None
        if not plan:
            plan = _rule_plan(obj)
        prov.log_meta("plan", plan)
        if on_event:
            on_event(make_event("plan", plan=plan))
        return {"plan": plan}

    def executor(state):
        results = []
        for call in state.get("plan", []):
            tool = reg.get(call.get("tool", ""))
            args = call.get("args", {})
            if not tool:
                results.append(
                    {"tool": call.get("tool"), "status": "error", "error": "unknown tool"}
                )
                prov.log_tool(call.get("tool"), args, None,
                             status="error", error="unknown tool")
                if on_event:
                    on_event(make_event("tool_end", tool=call.get("tool"),
                                       status="error", error="unknown tool"))
                continue
            if on_event:
                on_event(make_event("tool_start", tool=tool.name, args=args))
            try:
                r = tool.func(**args)
                results.append({"tool": tool.name, "status": "ok", "result": r})
                prov.log_tool(tool.name, args, r, status="ok")
                if on_event:
                    on_event(make_event("tool_end", tool=tool.name,
                                       status="ok", result=r))
            except Exception as e:  # noqa: BLE001
                results.append({"tool": tool.name, "status": "error", "error": str(e)})
                prov.log_tool(tool.name, args, None, status="error", error=str(e))
                if on_event:
                    on_event(make_event("tool_end", tool=tool.name,
                                       status="error", error=str(e)))
        return {"results": results}

    def summarizer(state):
        results = state.get("results", [])
        answer = None
        if cfg["mode"] == "llm":
            ctx = json.dumps(results, ensure_ascii=False, default=str)[:4000]
            ans = gw.chat(
                [
                    {"role": "system", "content": "你是生信 Agent 中台的结果汇报助手，用简洁中文总结本次任务执行结果与产物路径。"},
                    {"role": "user", "content": f"用户目标：{state['objective']}\n执行结果：{ctx}"},
                ]
            )
            if ans:
                answer = ans
        if answer is None:
            lines = [f"## 任务执行结果\n> 目标：{state['objective']}\n"]
            for r in results:
                if r["status"] == "ok":
                    res = r.get("result", {})
                    if isinstance(res, dict) and "report" in res:
                        lines.append(
                            f"- 工具 `{r['tool']}` 成功：{res.get('data_mode','')}\n"
                            f"  细胞数 {res.get('n_cells')} · 聚类 {res.get('n_clusters')} · "
                            f"注释类型 {res.get('cell_types')}\n  报告：{res.get('report')}"
                        )
                    elif isinstance(res, dict) and "results" in res:
                        hits = res["results"]
                        lines.append(f"- 工具 `{r['tool']}` 检索到 {len(hits)} 条：")
                        for h in hits:
                            lines.append(
                                f"    · [{h['doc']} | score {h['score']}] {h['snippet'][:110]}..."
                            )
                    else:
                        lines.append(f"- 工具 `{r['tool']}` 成功。")
                else:
                    lines.append(f"- 工具 `{r['tool']}` 失败：{r.get('error')}")
            answer = "\n".join(lines)
        if on_event:
            on_event(make_event("answer", answer=answer))
        return {"answer": answer}

    g = StateGraph(State)
    g.add_node("planner", planner)
    g.add_node("executor", executor)
    g.add_node("summarizer", summarizer)
    g.add_edge(START, "planner")
    g.add_edge("planner", "executor")
    g.add_edge("executor", "summarizer")
    g.add_edge("summarizer", END)
    return g.compile()
