"""Agent × 生信 中台 · CLI 统一入口。

用法：
    python main.py "分析单细胞测序数据"
    python main.py "检索合成生物学中台架构怎么做"
    DEEPSEEK_API_KEY=<your-api-key> python main.py "..."   # 启用真实 LLM 模式

无需任何 API key 即可完整运行（默认 rule 模式）。每次执行都会写出 provenance 审计日志。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from agent_platform.runtime.orchestrator import run_agent
from agent_platform.common.config import get_llm_config
from agent_platform.observability.audit import Provenance
from apps.bioinf.app import install

USAGE = (
    "用法：python main.py \"<自然语言目标>\"\n"
    "示例：\n"
    "  python main.py \"分析单细胞测序数据\"\n"
    "  python main.py \"检索合成生物学中台架构怎么做\"\n"
    "  set DEEPSEEK_API_KEY=<your-api-key> 后运行可启用真实 LLM 模式"
)


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(USAGE)
        return
    objective = sys.argv[1].strip()
    if not objective:
        print(USAGE)
        return

    install()  # 装配生信应用（幂等）：注册工具 / 应用档案 / 运行时 graph
    cfg = get_llm_config()
    prov = Provenance()
    prov.log_meta("llm_mode", cfg["mode"])
    prov.log_meta("objective", objective)

    out = run_agent(objective, cfg, prov)

    print("=" * 60)
    print(f"中台运行模式：{cfg['mode']}")
    print("=" * 60)
    print(out["answer"])
    s = prov.summary()
    print("\n" + "=" * 60)
    print(f"治理审计：provenance 日志 {s['path']}（{s['records']} 条不可变记录）")
    print("=" * 60)


if __name__ == "__main__":
    main()
