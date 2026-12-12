"""AI 出口 → proxy_config 的桥 (DEV-0532)。

为什么单独成文件: ``gateway.py`` 已登记在 ``test_large_file_guard`` 的
LARGE_FILE_BASELINE (只减不增), 而这段逻辑被 gateway 与 service 两处共用,
放在任一文件里都会重复或撑大既有基线。抽成独立模块后:
- 两个调用方各减一行内联实现 (只剩 import + 调用);
- 语义单点: 采集侧与 AI 侧的代理判定不会再各自漂移。

行为: 命中 ``no_proxy`` (国内模型 / 本地 ollama) 或 mode=off / 熔断中 → None
(httpx 直连); 其余返回代理 URL。任何异常都按直连处理 —— 代理配置坏掉不应该
让 AI 调用整体失败。
"""
from __future__ import annotations


def proxy_for(url: str) -> str | None:
    """按 proxy_config 决定该出站 URL 是否走代理 (None = 直连)。"""
    try:
        from backend.proxy_config import get_proxy_url, should_use_proxy

        if not should_use_proxy(url):
            return None
        return get_proxy_url(url)
    except Exception:
        return None


__all__ = ["proxy_for"]
