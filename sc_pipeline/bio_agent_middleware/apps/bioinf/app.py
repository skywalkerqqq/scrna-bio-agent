"""生信应用 · 装配入口（AppSpec）。

一个应用要接入平台，只需在这里做四件事（本文件即为「中台接入范式」的样板）：
1. **注册业务工具** → 工具中台；
2. **注册应用档案** → 应用中台（``configs/apps/bioinf.yaml``，此处做工具交叉校验）；
3. **托管流水线** → 运行时的 graph 工厂 + 步骤标签 + 意图分类器（graph 注入）。

其他领域接入只需复制这套三步，平台侧零改动。
"""
from agent_platform.app_registry import get_app_registry
from agent_platform.common.logging import get_logger
from agent_platform.runtime.orchestrator import configure_runtime, is_runtime_configured

from .capabilities.tools.bioinf_tools import register_bioinf_tools
from .runtime.pipeline import NODE_STAGES, build_bioinf_graph, classify_intent_for_runtime

log = get_logger(__name__)
APP_ID = "bioinf"


def install(force: bool = False) -> None:
    """装配生信应用（幂等）。服务启动 / CLI / 脚本入口都应先调用它。"""
    if is_runtime_configured() and not force:
        return

    # 1) 业务工具 → 工具中台
    names = register_bioinf_tools()

    # 2) 应用档案 → 应用中台（工具清单变化后重新交叉校验）
    registry = get_app_registry()
    registry.reload()
    registry.bind_tools(names)

    # 3) 流水线 → 运行时（graph 注入 + 阶段标签 + 意图分类）
    configure_runtime(
        graph_factory=build_bioinf_graph,
        node_stages=NODE_STAGES,
        intent_classifier=classify_intent_for_runtime,
    )
    log.info(
        "生信应用装配完成：apps=%s tools=%d",
        [a.app_id for a in registry.list_apps()],
        len(names),
    )
