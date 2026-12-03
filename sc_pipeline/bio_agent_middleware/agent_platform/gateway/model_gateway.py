"""模型中台（agent_platform 通用）。

封装「可插拔 LLM」：DeepSeek 优先，调用失败自动降级为 ``None``（由调用方回退规则）。
对应通用 Agent 中台 gateway/model_gateway.py 的能力抽象，但只接 OpenAI 兼容端点，保持轻量。
"""
import json
import re

import requests

from agent_platform.common.logging import get_logger

log = get_logger(__name__)


class ModelGateway:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.mode = cfg.get("mode", "rule")

    def chat(self, messages: list, temperature: float = 0.2) -> str | None:
        if self.mode != "llm":
            return None
        try:
            resp = requests.post(
                self.cfg["base_url"] + "/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.cfg['api_key']}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.cfg["model"],
                    "messages": messages,
                    "temperature": temperature,
                },
                timeout=60,
            )
            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]
        except Exception as e:  # noqa: BLE001
            log.warning("LLM 调用失败，降级 rule：%s", e)
            return None

    def plan(self, objective: str, tools_desc: str) -> list | None:
        """让 LLM 从工具列表里挑出本次目标要调用的工具，返回 JSON 计划。"""
        system = (
            "你是生物信息+AI Agent 中台的规划器。根据用户目标，从下列工具中选择需要调用的工具，"
            "以 JSON 数组返回，每个元素格式为 {\"tool\":\"工具名\",\"args\":{参数}}。"
            "只返回 JSON 数组，不要任何解释文字。\n可用工具：\n"
            + tools_desc
        )
        out = self.chat(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": f"目标：{objective}"},
            ]
        )
        if not out:
            return None
        m = re.search(r"\[.*\]", out, re.S)
        if not m:
            return None
        try:
            plan = json.loads(m.group(0))
        except Exception:
            return None
        return plan if isinstance(plan, list) else None
