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
import posixpath
from dataclasses import dataclass
from pathlib import Path

from .tools_registry import REGISTRY_FILENAME
from .write_ops_registry import WRITE_OPS_ENV, WRITE_OPS_FILENAME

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
# B1 目录 allowlist (v0.9.0 V2): 逗号分隔的**仓库相对**目录, 引擎侧路径型工具
# 只有落在其中才放行。默认空 = 一个目录都不放开 (fail-closed, 与 TOKEN/TOOLS 同构:
# 删 env 即回到「引擎无文件写能力」)。首发目录清单待 owner 确认, 见
# docs/v0.9.0/V0.9.0_PI_SCOPE.md §3。
ALLOWED_PATHS_ENV = "AGENT_ENGINE_ALLOWED_PATHS"
# B1/B2/B4 策略物化文件 (agentdir.ensure_agent_dir 写, 引擎只读)
TOOL_POLICY_ENV = "AGENT_ENGINE_TOOL_POLICY"
#: 出站网关默认地址: 本机 FastAPI 回环 + 网关路由前缀 (backend/api/agent_engine_gateway_api.py)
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
    #: B1 目录 allowlist env 原值 (空 = 不放开任何目录), 见 allowed_paths property
    allowed_paths_env: str
    #: B1/B2/B4 策略物化文件 env 原值 (空 = 跟随 agent_dir 派生)
    tool_policy_env: str
    #: 下列三项是 env 原值 (空 = 跟随 agent_dir 派生), 见同名 property
    tool_registry_env: str
    #: FR-9 写回白名单文件 env 原值 (空 = 跟随 agent_dir 派生), 见 write_ops_path
    write_ops_env: str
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
    def write_ops_path(self) -> Path:
        """FR-9 builtin_act 写回白名单文件 (仅显式开启时物化; 引擎经 env 读取)。"""
        return Path(self.write_ops_env) if self.write_ops_env \
            else self.agent_dir / WRITE_OPS_FILENAME

    @property
    def tool_policy_path(self) -> Path:
        """B1/B2/B4 策略文件 (ensure_agent_dir 物化; 引擎经同名 env 读取)。"""
        return Path(self.tool_policy_env) if self.tool_policy_env \
            else self.agent_dir / "tool-policy.json"

    @property
    def snapshots_dir(self) -> Path:
        """B4 写操作前快照目录 (可还原: 存变更前的完整内容 + 摘要)。"""
        return self.agent_dir.parent / "tool-snapshots"

    @property
    def allowed_paths(self) -> tuple[Path, ...]:
        """B1: env 解析成**绝对路径**元组; 空 = 引擎无任何目录读写许可 (fail-closed)。

        相对项按仓库根锚定; 绝对项原样采用。`..`/`.` 先归一再 realpath, 让 env 里
        写 `workspace/../workspace` 与写 `workspace` 等价, 但 `workspace/..` 归一后
        = 仓库根 (等于放开全仓), 这类项由 `_anchor_allowed_path` 拒绝。
        """
        return tuple(
            p for p in (_anchor_allowed_path(item) for item in _split_csv(self.allowed_paths_env))
            if p is not None
        )

    @property
    def session_cwd(self) -> Path:
        """会话工作目录 (PI_SCOPE §0 隐患① 的修复点)。

        原实现把 spawn cwd 兼作会话 cwd (``cwd=engine_dir()``), 于是「客户端不传
        cwd」会静默落到引擎自己的 TS 源码树上。现改为: 会话 cwd 恒由后端显式下发
        = 仓库根, spawn cwd 仍为 engine_dir (node 模块解析需要), 两者分离;
        引擎侧再按 resolveSessionCwd 校验 (仓库根内 + 不在源码树)。
        """
        return repo_root()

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


def _split_csv(raw: str) -> list[str]:
    return [item.strip() for item in (raw or "").split(",") if item.strip()]


def _anchor_allowed_path(item: str) -> Path | None:
    """B1 单项解析: 相对项锚到仓库根; 越出仓库根的项丢弃 (不静默 —— 由调用方计数披露)。

    归一顺序: posixpath.normpath 处理 `..`/`.` → 绝对化 (纯词法) → 检查仍在仓库根内。
    **刻意不 resolve()**: 与 `backend/config/__init__.py::_anchor_to_repo_root` 同一
    取向 (仓库根可能被软链指向, resolve 后与 repo_root() 字面不一致); 符号链接逃逸
    由引擎侧在**工具调用时** realpath 判定 (B1 的防逃逸点必须贴着真实路径, env 里
    解析一次会被事后换链绕过)。
    """
    root = repo_root()
    raw = item.replace("\\", "/")
    candidate = Path(posixpath.normpath(raw))
    absolute = candidate if candidate.is_absolute() else root / candidate
    absolute = Path(os.path.abspath(str(absolute)))
    try:
        rel = absolute.relative_to(root)
    except ValueError:
        return None
    # 仓库根本身作为允许项 = 放开全仓, 与 §3「backend/ 与 agent-engine/ 源码树不放」冲突
    if not str(rel) or str(rel) == ".":
        return None
    return absolute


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
        # spawn cwd: node 需要在 agent-engine/ 下解析 dist 与依赖;
        # **会话 cwd 另走 cfg.session_cwd** (PI_SCOPE §0 隐患①, 勿混用)
        cwd=engine,
        backend_base_url=(env.get(BACKEND_BASE_URL_ENV) or "").strip() or DEFAULT_BACKEND_BASE_URL,
        allowed_paths_env=(env.get(ALLOWED_PATHS_ENV) or "").strip(),
        tool_policy_env=(env.get(TOOL_POLICY_ENV) or "").strip(),
        tool_registry_env=(env.get(TOOL_REGISTRY_ENV) or "").strip(),
        write_ops_env=(env.get(WRITE_OPS_ENV) or "").strip(),
        audit_log_env=(env.get(AUDIT_LOG_ENV) or "").strip(),
        session_index_env=(env.get(SESSION_INDEX_ENV) or "").strip(),
    )


__all__ = [
    "AGENT_DIR_ENV",
    "ALLOWED_PATHS_ENV",
    "AUDIT_LOG_ENV",
    "BACKEND_BASE_URL_ENV",
    "DEFAULT_BACKEND_BASE_URL",
    "DEFAULT_GATEWAY_URL",
    "DEFAULT_PORT",
    "GATEWAY_URL_ENV",
    "SESSION_INDEX_ENV",
    "SYSTEM_PREFIX_ENV",
    "TOOL_POLICY_ENV",
    "TOOL_REGISTRY_ENV",
    "EngineConfig",
    "engine_dir",
    "load_config",
    "repo_root",
]
