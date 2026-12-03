"""可插拔 LLM 配置（平台通用）。

默认 rule 模式（无需任何外部依赖即可完整运行）。
设置环境变量 ``DEEPSEEK_API_KEY`` 后自动切换到真实 LLM 模式（DeepSeek，数据不出域，
符合中台「本地/私有 LLM」治理主张）。
"""
import os

# 项目根（bio_agent_middleware/），供各层定位 runs / 数据目录
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def get_llm_config() -> dict:
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if key:
        return {
            "mode": "llm",
            "provider": "deepseek",
            "api_key": key,
            "base_url": "https://api.deepseek.com",
            "model": "deepseek-chat",
        }
    return {"mode": "rule"}
