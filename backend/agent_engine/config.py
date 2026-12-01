"""引擎配置派生 — 与 ``agent-engine/src/config.ts`` 单一事实源对齐。

- 端口默认 3211 (``AGENT_ENGINE_PORT`` 可覆盖), 只监听 127.0.0.1
- token 只从 env ``AGENT_ENGINE_TOKEN`` 读取 (密钥不落 SQLite; 四域删除后
  凭据策略为 env-only), 缺失即 fail-closed 拒绝启动
- 会话落盘目录经 ``AGENT_ENGINE_SESSIONS_DIR`` 传给引擎 (默认派生 ``<repo>/data/agent-sessions/``);
  agentDir 经 ``AGENT_ENGINE_AGENT_DIR`` 传给引擎 (默认派生 ``<repo>/data/agent-engine/agent/``),
  其内 ``models.json``/``settings.json`` 由 ``agentdir.ensure_agent_dir`` 物料化, 把模型能力
  指向本机出站网关 (D1=a), 引擎不直连 provider。
  pi SDK 1.6.0/1.7.0 实测 ``SessionManager.create(cwd, sessionsDir)`` 重定向有效 (B2 记录的风险①
  为误诊, DEV-0423 复现翻案); 落盘为 SDK 缓冲语义 —— 首个 message 条目 (prompt 回合) flush 时文件
  才创建, 创建瞬间仅返回预期路径。回放路径以引擎响应 ``sessionFile`` 字段为准 (B3 起透传)。
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .tools_registry import REGISTRY_FILENAME

DEFAULT_PORT = 3211
HOST = "127.0.0.1"
TOKEN_ENV = "AGENT_ENGINE_TOKEN"
PORT_ENV = "AGENT_ENGINE_PORT"
SESSIONS_DIR_ENV = "AGENT_ENGINE_SESSIONS_DIR"
AGENT_DIR_ENV = "AGENT_ENGINE_AGENT_DIR"
GATEWAY_URL_ENV = "AGENT_ENGINE_GATEWAY_URL"
TOOL_REGISTRY_ENV = "AGENT_ENGINE_TOOL_REGISTRY"
BACKEND_BASE_URL_ENV = "AGENT_ENGINE_BACKEND_BASE_URL"
AUDIT_LOG_ENV = "AGENT_ENGINE_AUDIT_LOG"
SESSION_INDEX_ENV = "AGENT_ENGINE_SESSION_INDEX"
# 系统提示词前缀 (B1 四要素之"系统提示词"): 与 skill 正文一起组装成会话 systemPrompt
SYSTEM_PREFIX_ENV = "AE_SYSTEM_PREFIX"
# 出站网关默认地址: 本机 FastAPI 回环 + 网关路由前缀 (backend/api/agent_engine_gateway_api.py)
DEFAULT_GATEWAY_URL = "http://127.0.0.1:8000/api/agent-engine/v1"
# builtin_fetch 取数基址 (R3: 回环限定, 引擎侧 INTERNAL_HOSTS 二次把关)
DEFAULT_BACKEND_BASE_URL = "http://127.0.0.1:8000"


def repo_root() -> Path:
    """仓库根 (backend/agent_engine/config.py 上溯两级)。"""
    return Path(__file__).resolve().parents[2]


def engine_dir() -> Path:
    return repo_root() / "agent-engine"


@dataclass(frozen=True)
class EngineConfig:
    host: str
    port: int
    token: str
    sessions_dir: Path
    agent_dir: Path
    gateway_url: str
    entry: Path
    cwd: Path
    #: builtin_fetch 取数基址 (本机回环 API)
    backend_base_url: str
    #: 下列三项是 env 原值 (空 = 跟随 agent_dir 派生), 见同名 property
    tool_registry_env: str
    audit_log_env: str
    session_index_env: str

    # registry / 审计 / 会话索引默认都落在 agentDir 及其上层 data 目录内, 因此按
    # agent_dir 派生而非在 load_config 里算死 —— `dataclasses.replace(cfg, agent_dir=…)`
    # 是本模块测试的常规写法, 派生值若固化成字段会残留生产路径 (写盘越界)。
    @property
    def tool_registry_path(self) -> Path:
        """builtin_fetch 端点白名单文件 (ensure_agent_dir 物化; 引擎经 env 读取)。"""
        return Path(self.tool_registry_env) if self.tool_registry_env \
            else self.agent_dir / REGISTRY_FILENAME

    @property
    def audit_log(self) -> Path:
        """取数 / 出站审计 JSONL (与 outbound 网关同一通道)。"""
        return Path(self.audit_log_env) if self.audit_log_env \
            else self.agent_dir.parent / "gateway-audit.jsonl"

    @property
    def session_index_path(self) -> Path:
        """session_key → 会话索引 (named session 落盘)。"""
        return Path(self.session_index_env) if self.session_index_env \
            else self.agent_dir.parent / "session-keys.json"

    @property
    def token_configured(self) -> bool:
        return bool(self.token)

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"


def _port(env: dict[str, str]) -> int:
    raw = (env.get(PORT_ENV) or "").strip()
    if not raw:
        return DEFAULT_PORT
    try:
        port = int(raw)
    except ValueError as exc:
        raise ValueError(f"{PORT_ENV} 必须是整数端口, 收到 {raw!r}") from exc
    if not 0 < port < 65536:
        raise ValueError(f"{PORT_ENV} 越界 (1-65535), 收到 {raw!r}")
    return port


def load_config(environ: dict[str, str] | None = None) -> EngineConfig:
    env = os.environ if environ is None else environ
    sessions_raw = (env.get(SESSIONS_DIR_ENV) or "").strip()
    sessions_dir = Path(sessions_raw) if sessions_raw else repo_root() / "data" / "agent-sessions"
    agent_raw = (env.get(AGENT_DIR_ENV) or "").strip()
    agent_dir = Path(agent_raw) if agent_raw else repo_root() / "data" / "agent-engine" / "agent"
    gateway_url = (env.get(GATEWAY_URL_ENV) or "").strip() or DEFAULT_GATEWAY_URL
    engine = engine_dir()
    return EngineConfig(
        host=HOST,
        port=_port(env),
        token=(env.get(TOKEN_ENV) or "").strip(),
        sessions_dir=sessions_dir,
        agent_dir=agent_dir,
        gateway_url=gateway_url,
        entry=engine / "dist" / "main.js",
        cwd=engine,
        backend_base_url=(env.get(BACKEND_BASE_URL_ENV) or "").strip() or DEFAULT_BACKEND_BASE_URL,
        tool_registry_env=(env.get(TOOL_REGISTRY_ENV) or "").strip(),
        audit_log_env=(env.get(AUDIT_LOG_ENV) or "").strip(),
        session_index_env=(env.get(SESSION_INDEX_ENV) or "").strip(),
    )


__all__ = [
    "AGENT_DIR_ENV",
    "AUDIT_LOG_ENV",
    "BACKEND_BASE_URL_ENV",
    "DEFAULT_BACKEND_BASE_URL",
    "DEFAULT_GATEWAY_URL",
    "DEFAULT_PORT",
    "GATEWAY_URL_ENV",
    "SESSION_INDEX_ENV",
    "SYSTEM_PREFIX_ENV",
    "TOOL_REGISTRY_ENV",
    "EngineConfig",
    "engine_dir",
    "load_config",
    "repo_root",
]
