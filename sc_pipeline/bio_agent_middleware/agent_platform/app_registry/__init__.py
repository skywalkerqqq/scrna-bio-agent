"""app_registry · 应用中台（应用档案注册 + 工具交叉校验 + 热加载）。"""
from .registry import AppRegistry, get_app_registry

__all__ = ["AppRegistry", "get_app_registry"]
