"""agentDir 物料化 — 把 D1=a 出站网关写进 pi 的 ``models.json`` / ``settings.json``。

D1=a 裁决要求引擎的模型调用先经本机 hotspot 网关 (``backend/api/agent_engine_gateway_api.py``),
再由 ai_hub 单出口路由到真实 provider。pi SDK 1.7.0 实测 (DEV-0425 复核):

- ``createAgentSession({agentDir})`` 时 ``modelsPath=<agentDir>/models.json``、
  ``authPath=<agentDir>/auth.json``, ``SettingsManager.create(cwd, agentDir)`` 读
  ``<agentDir>/settings.json`` —— 三个文件都在 agentDir 下, 与 ``~/.pi/agent`` 隔离。
- 模型解析顺序: ``settings.defaultProvider/defaultModel`` 命中即用, 否则才 fallback 到
  首个可用模型。因此必须同时写 provider 与 settings, 才能确定性锁定网关模型。
- 自定义 provider 至少需 ``baseUrl`` + ``api`` + ``apiKey``/``oauth`` 之一才算 "已配置"。

``apiKey`` 物化后端 token 三态已解析值 (v0.9.0 B-4 DEV-0518 方案 α): 默认 token
启用后出站网关路由由 TokenAuthMiddleware 把守, pi SDK 原生发 ``Authorization:
Bearer <apiKey>`` 即可通行, 引擎零 TS 改动; 显式关闭态 (env="") 回落占位符。
真实 provider 密钥仍由 ai_hub 从 env 读取, 上游密钥不落在 agentDir (本地回环
凭据除外, data/ 不入库)。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .config import EngineConfig
from .tools_registry import write_registry
from .write_ops_registry import write_ops_enabled, write_ops_file

PROVIDER_ID = "hotspot"
MODEL_ID = "hotspot-chat"
API_KEY_PLACEHOLDER = "loopback"
CONTEXT_WINDOW = 128_000
MAX_TOKENS = 8_192
# B4 快照: 变更前的完整内容落盘才可「还原」(PI_SCOPE §4 验收项), 仅存 sha256 不够;
# 超过本上限的文件只存摘要 + 拒绝放行由引擎侧审计标注, 不静默截断成不可还原。
SNAPSHOT_MAX_BYTES = 2 * 1024 * 1024


def _gateway_api_key() -> str:
    """B-4 (DEV-0518): 出站网关凭据 = 后端 token 三态已解析值; 关闭态回占位符。

    延迟 import: 避免 agent_engine ↔ api 模块加载环, 且 agentdir 单独可测。
    """
    from backend.api.api_token import resolve_api_token

    return resolve_api_token() or API_KEY_PLACEHOLDER


def models_payload(cfg: EngineConfig) -> dict[str, Any]:
    """models.json: 单 provider hotspot, baseUrl 指向出站网关, OpenAI 兼容协议。"""
    return {
        "providers": {
            PROVIDER_ID: {
                "name": "Hotspot ai_hub gateway",
                "baseUrl": cfg.gateway_url,
                "api": "openai-completions",
                # B-4 方案 α: 默认 token 启用时物化真实回环凭据, 关闭态保持占位符
                "apiKey": _gateway_api_key(),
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
    """幂等写入: 内容一致不重写 (mtime 幂等); 物化文件恒 0600。

    0600 是 agentDir 产物纪律 (models.json 含回环 apiKey): 既有文件可能是旧
    umask (0644) 建的 — 幂等短路分支也要纠正权限, 否则旧盘权限永远漂着。
    """
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if path.is_file() and path.read_text(encoding="utf-8") == text:
        os.chmod(path, 0o600)
        return path
    path.write_text(text, encoding="utf-8")
    os.chmod(path, 0o600)
    return path


def ensure_agent_dir(cfg: EngineConfig) -> Path:
    """物化 agentDir (models.json / settings.json / 端点白名单 / 写回白名单 / B1~B4 策略); 返回目录。"""
    cfg.agent_dir.mkdir(parents=True, exist_ok=True)
    _write_if_changed(cfg.agent_dir / "models.json", models_payload(cfg))
    _write_if_changed(cfg.agent_dir / "settings.json", settings_payload())
    # registry 默认落在 agentDir 内 (cfg.tool_registry_path), 引擎经同名 env 读取
    write_registry(cfg.tool_registry_path)
    # FR-9 写回白名单: 默认关不物化; 关闭时清残留 —— 开关翻转后引擎不得读到旧名单
    # (引擎侧 read 缺失即零写回工具, fail-closed 与 AGENT_ENGINE_TOOLS=none 同纪律)
    if write_ops_enabled():
        write_ops_file(cfg.write_ops_path)
    else:
        cfg.write_ops_path.unlink(missing_ok=True)
    write_tool_policy(cfg)
    return cfg.agent_dir


def tool_policy_payload(cfg: EngineConfig) -> dict[str, Any]:
    """B1~B4 策略: 目录 allowlist + 命令黑名单 + 审计/快照落点, 权威源在本仓 Python。

    - `allowedPaths` 空 = 引擎一个目录都不能读写 (fail-closed, 删 env 即回滚);
    - `commandDeny` 直接取自 `services.command_guard.exec_deny_policy_payload()`,
      引擎侧不再抄一份名单 (两侧分词实现不同, 名单必须同源);
    - `repoRoot` / `protectedPaths` 让引擎能校验会话 cwd (§0 隐患①: 原先缺省落到
      `process.cwd()` = 引擎自己的 TS 源码树)。
    """
    from backend.services.command_guard import exec_deny_policy_payload

    root = cfg.session_cwd
    protected = [str(root / "backend"), str(root / "agent-engine")]
    allowed = [str(p) for p in cfg.allowed_paths]
    # 显式剔除与受保护源码树重叠的 env 项并留痕 (不静默): 引擎侧仍会二次拒绝
    kept = [p for p in allowed if not any(p == q or p.startswith(q.rstrip("/") + "/") for q in protected)]
    return {
        "version": 1,
        "repoRoot": str(root),
        "allowedPaths": kept,
        "rejectedAllowedPaths": [p for p in allowed if p not in kept],
        "protectedPaths": protected,
        "sessionsDir": str(cfg.sessions_dir),
        "auditLog": str(cfg.audit_log),
        "snapshotsDir": str(cfg.snapshots_dir),
        "snapshotMaxBytes": SNAPSHOT_MAX_BYTES,
        "commandDeny": exec_deny_policy_payload(),
    }


def write_tool_policy(cfg: EngineConfig) -> Path:
    """物化策略文件 (引擎只读); 与 registry 同一幂等写口径。"""
    path = cfg.tool_policy_path
    path.parent.mkdir(parents=True, exist_ok=True)
    return _write_if_changed(path, tool_policy_payload(cfg))


__all__ = [
    "API_KEY_PLACEHOLDER",
    "CONTEXT_WINDOW",
    "MAX_TOKENS",
    "MODEL_ID",
    "PROVIDER_ID",
    "SNAPSHOT_MAX_BYTES",
    "ensure_agent_dir",
    "models_payload",
    "settings_payload",
    "tool_policy_payload",
    "write_tool_policy",
]
