"""gateway 运行时小工具: provider 名解析与并发信号量 (保持 gateway.py 行数基线)。"""
from __future__ import annotations

from typing import Any

from backend.config.llm_schema import ProviderConfig


def _provider_key(config: Any, cfg: ProviderConfig, provider_name: str | None) -> str:
    """解析稳定 provider 名：显式名 > 配置表反查匹配对象 > cfg.type 兜底。"""
    if provider_name:
        return provider_name
    if config is not None:
        for name, c in config.providers.items():
            if c is cfg:
                return name
    return cfg.type


def _llm_semaphore(cfg: Any, provider_key: str) -> Any:
    from backend.utils.concurrency import get_semaphore

    try:
        mc = int(getattr(cfg, "max_concurrent", 0) or 0)
    except (TypeError, ValueError):
        mc = 0
    return get_semaphore(f"llm:{provider_key}", size=mc if mc >= 1 else None)


__all__ = ["_llm_semaphore", "_provider_key"]