"""应用中台：应用档案注册 + 工具交叉校验 + 热加载。

扫描 ``apps/<domain>/configs/apps/*.yaml``，把每个 YAML 加载为 ``AppProfile``。
装配期 ``bind_tools`` 会校验应用声明的工具是否都已注册——这就是通用 Agent 中台强调的
「能力交叉校验」，防止应用档案与真实工具脱节。
"""
from __future__ import annotations

import glob
import os

import yaml

from agent_platform.common.config import PROJECT_ROOT
from agent_platform.common.logging import get_logger
from .profile import AppProfile

log = get_logger(__name__)

APPS_GLOB = os.path.join(PROJECT_ROOT, "apps", "*", "configs", "apps", "*.yaml")


class AppRegistry:
    def __init__(self):
        self._apps: dict[str, AppProfile] = {}

    def reload(self) -> None:
        self._apps = {}
        for p in sorted(glob.glob(APPS_GLOB)):
            try:
                with open(p, encoding="utf-8") as f:
                    d = yaml.safe_load(f) or {}
                prof = AppProfile.from_dict(d)
                self._apps[prof.app_id] = prof
            except Exception as e:  # noqa: BLE001
                log.warning("加载应用档案失败 %s: %s", p, e)
        log.info("应用注册表已加载：%s", list(self._apps.keys()))

    def bind_tools(self, tool_names: list[str]) -> None:
        for app in self._apps.values():
            missing = [t for t in app.allowed_tools if t not in tool_names]
            if missing:
                log.warning("应用 %s 声明了未注册工具：%s", app.app_id, missing)

    def list_apps(self) -> list[AppProfile]:
        return list(self._apps.values())

    def get(self, app_id: str) -> AppProfile | None:
        return self._apps.get(app_id)


_REGISTRY = AppRegistry()


def get_app_registry() -> AppRegistry:
    return _REGISTRY
