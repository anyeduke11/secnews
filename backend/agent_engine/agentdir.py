"""agentDir 物料化 — 把 D1=a 出站网关写进 pi 的 ``models.json`` / ``settings.json``。

D1=a 裁决要求引擎的模型调用先经本机 hotspot 网关 (``backend/api/agent_engine_gateway_api.py``),
再由 ai_hub 单出口路由到真实 provider。pi SDK 1.7.0 实测 (DEV-0425 复核):

- ``createAgentSession({agentDir})`` 时 ``modelsPath=<agentDir>/models.json``、
  ``authPath=<agentDir>/auth.json``, ``SettingsManager.create(cwd, agentDir)`` 读
  ``<agentDir>/settings.json`` —— 三个文件都在 agentDir 下, 与 ``~/.pi/agent`` 隔离。
- 模型解析顺序: ``settings.defaultProvider/defaultModel`` 命中即用, 否则才 fallback 到
  首个可用模型。因此必须同时写 provider 与 settings, 才能确定性锁定网关模型。
- 自定义 provider 至少需 ``baseUrl`` + ``api`` + ``apiKey``/``oauth`` 之一才算 "已配置"。

``apiKey`` 写占位符而非真实凭据: 网关只监听回环, 不校验 ``Authorization``; 真实密钥仍由
ai_hub 从 env 读取, 任何密钥都不落在 agentDir。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import EngineConfig
from .tools_registry import write_registry

PROVIDER_ID = "hotspot"
MODEL_ID = "hotspot-chat"
API_KEY_PLACEHOLDER = "loopback"
CONTEXT_WINDOW = 128_000
MAX_TOKENS = 8_192


def models_payload(cfg: EngineConfig) -> dict[str, Any]:
    """models.json: 单 provider hotspot, baseUrl 指向出站网关, OpenAI 兼容协议。"""
    return {
        "providers": {
            PROVIDER_ID: {
                "name": "Hotspot ai_hub gateway",
                "baseUrl": cfg.gateway_url,
                "api": "openai-completions",
                "apiKey": API_KEY_PLACEHOLDER,
                "models": [
                    {
                        "id": MODEL_ID,
                        "name": MODEL_ID,
                        "contextWindow": CONTEXT_WINDOW,
                        "maxTokens": MAX_TOKENS,
                    }
                ],
            }
        }
    }


def settings_payload() -> dict[str, Any]:
    """settings.json: 锁定默认模型, 避免 pi 回退到其它可用 provider。"""
    return {"defaultProvider": PROVIDER_ID, "defaultModel": MODEL_ID}


def _write_if_changed(path: Path, payload: dict[str, Any]) -> Path:
    """幂等写入: 内容一致不重写, 避免每次启动都改 mtime。"""
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        return path
    path.write_text(text, encoding="utf-8")
    return path


def ensure_agent_dir(cfg: EngineConfig) -> Path:
    """物化 agentDir (models.json / settings.json / builtin_fetch 端点白名单); 返回目录。"""
    cfg.agent_dir.mkdir(parents=True, exist_ok=True)
    _write_if_changed(cfg.agent_dir / "models.json", models_payload(cfg))
    _write_if_changed(cfg.agent_dir / "settings.json", settings_payload())
    # registry 默认落在 agentDir 内 (cfg.tool_registry_path), 引擎经同名 env 读取
    write_registry(cfg.tool_registry_path)
    return cfg.agent_dir


__all__ = [
    "API_KEY_PLACEHOLDER",
    "CONTEXT_WINDOW",
    "MAX_TOKENS",
    "MODEL_ID",
    "PROVIDER_ID",
    "ensure_agent_dir",
    "models_payload",
    "settings_payload",
]