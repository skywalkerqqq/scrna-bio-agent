"""生信能力 · 业务工具（注册到平台工具中台）。

工具中台只提供机制；本文件提供**生信业务工具**的具体实现与声明，由
``apps.bioinf.app.install()`` 在装配期注册进去。这样「平台层不含生信词典」这一契约才成立。
"""
from agent_platform.capability.rag.retriever import KnowledgeBase
from agent_platform.capability.tools.tool_registry import ToolSpec, get_tool_registry
from agent_platform.common.logging import get_logger

from .scanpy_tool import run_scrna

log = get_logger(__name__)

_kb = KnowledgeBase()


BIOINF_TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="scrna_analysis",
        description=(
            "对单细胞 RNA-seq 数据进行标准分析：QC、归一化、高变基因、PCA、"
            "leiden 聚类、UMAP、wilcoxon marker 基因、基于 PBMC marker 自动注释；"
            "输出 h5ad、UMAP 图、marker 表与 HTML 报告。"
        ),
        permission="read-only",
        args_schema={
            "type": "object",
            "properties": {
                "output_dir": {
                    "type": "string",
                    "description": "结果输出目录（可选，默认自动生成）",
                }
            },
            "required": [],
        },
        func=lambda **a: run_scrna(a.get("output_dir")),
    ),
    ToolSpec(
        name="knowledge_search",
        description=(
            "在中台知识库中检索合成生物学 / 生信 / Agent 中台相关资料，"
            "返回最相关片段（来源文档、相似度、摘要）。"
        ),
        permission="read-only",
        args_schema={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "检索问题"},
                "top_k": {
                    "type": "integer",
                    "description": "返回条数（默认 3）",
                },
            },
            "required": ["query"],
        },
        func=lambda **a: {
            "query": a.get("query"),
            "results": _kb.search(a.get("query"), int(a.get("top_k", 3))),
        },
    ),
]


def register_bioinf_tools() -> list[str]:
    """把生信工具注册进平台工具中台；返回注册后的全量工具名。"""
    reg = get_tool_registry()
    reg.register_all(BIOINF_TOOLS)
    names = reg.names()
    log.info("生信工具已注册：%s", ", ".join(sorted(t.name for t in BIOINF_TOOLS)))
    return names
