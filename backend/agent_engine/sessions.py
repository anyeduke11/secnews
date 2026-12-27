"""session_key 命名会话层 — 上下文管理要素 (V0.8.11 B1) 的后端侧。

引擎只认 "会话 JSONL 文件" 这一个持久化载体 (``data/agent-sessions/*.jsonl``), 进程重启即丢内存态。
本层在其上加一层稳定标识: **``session_key`` → {role, session_id, session_file}** 索引, 落
``data/agent-engine/session-keys.json``。

解析顺序 (``resolve_session``), 三种模式如实回报:
1. ``live`` — 索引里的 ``session_id`` 在**当前**引擎进程里还活着 (GET 命中) → 直接复用, 零开销;
2. ``resume`` — 会话 JSONL 已落盘 → 带 ``session=<path>`` 重建会话, 上下文由文件续接 (崩溃/重启后);
3. ``create`` — 无索引或文件未落盘 (SDK 缓冲语义: 从未 prompt 过的会话不落盘) → 新建。

多轮上下文由此成立: 同一 ``session_key`` 的第 N 轮落在同一 JSONL 里, 引擎按文件重建历史。
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from .client import AgentEngineClient, EngineClientError
from .config import EngineConfig, load_config
from .skills import compose_system_prompt

log = logging.getLogger(__name__)

MODE_LIVE = "live"
MODE_RESUME = "resume"
MODE_CREATE = "create"


@dataclass(frozen=True)
class SessionEntry:
    key: str
    role: str
    session_id: str
    session_file: str
    updated_at: float

    @property
    def file(self) -> Path:
        return Path(self.session_file)


class SessionKeyIndex:
    """``session_key → SessionEntry`` 的 JSON 索引 (原子写, 0600)。"""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()

    @property
    def path(self) -> Path:
        return self._path

    def _read(self) -> dict[str, dict[str, object]]:
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def get(self, key: str) -> SessionEntry | None:
        data = self._read().get(key)
        if not isinstance(data, dict):
            return None
        try:
            return SessionEntry(**data)  # type: ignore[arg-type]
        except TypeError:
            log.warning("session 索引条目损坏, 忽略: %s", key)
            return None

    def put(self, entry: SessionEntry) -> None:
        with self._lock:
            table = self._read()
            table[entry.key] = asdict(entry)
            self._path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(self._path.parent), prefix=".session-keys.", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(table, fh, ensure_ascii=False, indent=2, sort_keys=True)
                    fh.write("\n")
                os.chmod(tmp, 0o600)
                os.replace(tmp, self._path)
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise

    def remove(self, key: str) -> bool:
        with self._lock:
            table = self._read()
            if key not in table:
                return False
            del table[key]
            self._path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=str(self._path.parent), prefix=".session-keys.", suffix=".tmp")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    json.dump(table, fh, ensure_ascii=False, indent=2, sort_keys=True)
                    fh.write("\n")
                os.chmod(tmp, 0o600)
                os.replace(tmp, self._path)
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
            return True

    def keys(self) -> list[str]:
        return sorted(self._read())


def index_for(cfg: EngineConfig | None = None) -> SessionKeyIndex:
    cfg = load_config() if cfg is None else cfg
    return SessionKeyIndex(cfg.session_index_path)


def _live_session_id(client: AgentEngineClient, entry: SessionEntry | None) -> str | None:
    """索引里的 session 是否还在当前引擎进程内存里。"""
    if entry is None:
        return None
    try:
        got = client.get_session(entry.session_id)
    except EngineClientError as e:
        if e.status_code == 404:
            return None
        raise
    return entry.session_id if got and got.get("id") == entry.session_id else None


def resolve_session(
    client: AgentEngineClient,
    key: str,
    role: str,
    *,
    index: SessionKeyIndex | None = None,
    skill: str | None = None,
    system_prompt: str | None = None,
    cfg: EngineConfig | None = None,
    tools: list[str] | None = None,
) -> dict[str, object]:
    """按 ``session_key`` 取可用会话, 返回 ``{session_id, session_file, mode, key}``。

    ``skill`` 命中后端 skill 文档时, 正文 (叠加 ``AE_SYSTEM_PREFIX``) 随 systemPrompt 注入;
    已有 live/resume 会话同样接受新提示词 (提示词是会话级装配, 不参与上下文续接语义)。

    ``tools`` (v0.11.0 卡 A) 随 create/resume 的建会话请求下发 (``[]`` = 该会话零工具);
    live 复用不重建会话, 工具装配沿用该会话建立时的结果。
    """
    if not key.strip():
        raise ValueError("session_key 不能为空")
    idx = index_for(cfg) if index is None else index
    entry = idx.get(key)
    prompt = system_prompt or compose_system_prompt(skill)

    live = _live_session_id(client, entry)
    if live:
        return {"session_id": live, "session_file": entry.session_file if entry else "", "mode": MODE_LIVE, "key": key}

    resume_file = entry.session_file if entry and Path(entry.session_file).is_file() else None
    if entry and entry.session_file and not resume_file:
        log.info("session_key=%s 的 JSONL 未落盘 (无历史回合), 按新建处理", key)

    created = client.create_session(role, session_file=resume_file, system_prompt=prompt, tools=tools)
    session_id = str(created.get("id") or "")
    session_file = str(created.get("sessionFile") or "")
    idx.put(SessionEntry(key=key, role=role, session_id=session_id,
                         session_file=session_file, updated_at=time.time()))
    return {
        "session_id": session_id,
        "session_file": session_file,
        "mode": MODE_RESUME if resume_file else MODE_CREATE,
        "key": key,
    }


def drop_session(
    client: AgentEngineClient,
    key: str,
    *,
    index: SessionKeyIndex | None = None,
    cfg: EngineConfig | None = None,
) -> bool:
    """删除命名会话 (引擎侧会话 + 索引条目); 索引不存在返回 False。"""
    idx = index_for(cfg) if index is None else index
    entry = idx.get(key)
    if entry is None:
        return False
    try:
        client.delete_session(entry.session_id)
    except EngineClientError as e:
        if e.status_code not in (404, 409):
            raise
        log.warning("session_key=%s 引擎侧删除跳过 (%s)", key, e.status_code)
    return idx.remove(key)


__all__ = [
    "MODE_CREATE",
    "MODE_LIVE",
    "MODE_RESUME",
    "SessionEntry",
    "SessionKeyIndex",
    "drop_session",
    "index_for",
    "resolve_session",
]
