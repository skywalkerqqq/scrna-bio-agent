"""应用档案（对应 ``apps/<domain>/configs/apps/<app_id>.yaml``）。"""
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AppProfile:
    app_id: str
    scope: str = ""
    allowed_intents: list = field(default_factory=list)
    allowed_tools: list = field(default_factory=list)
    knowledge_bases: list = field(default_factory=list)
    model_policy: dict = field(default_factory=dict)
    limits: dict = field(default_factory=dict)
    safety: dict = field(default_factory=dict)
    enabled: bool = True

    @classmethod
    def from_dict(cls, d: dict) -> "AppProfile":
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**known)
