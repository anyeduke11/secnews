"""引擎控制面 HTTP 客户端 — 对齐 agent-engine B1 六端点契约。

``GET /health`` 免鉴权; 其余端点需 ``Authorization: Bearer <AGENT_ENGINE_TOKEN>``。
错误统一抛 :class:`EngineClientError` (带引擎 HTTP 状态码与 ``detail.message``),
上层据此区分 404 / 409 / 502-503, 不吞错也不伪造成功。
"""
from __future__ import annotations

from typing import Any

import httpx

from .config import EngineConfig, load_config


class EngineClientError(RuntimeError):
    """引擎调用失败; ``status_code`` 为 None 表示网络层不可达。"""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def _detail(resp: httpx.Response) -> str:
    """从 ``{detail: {message}}`` / ``{detail: str}`` / 纯文本提取可读错误。"""
    try:
        data = resp.json()
    except ValueError:
        return f"HTTP {resp.status_code}: {resp.text[:200]}"
    if isinstance(data, dict):
        detail = data.get("detail")
        if isinstance(detail, dict) and detail.get("message"):
            return str(detail["message"])
        if isinstance(detail, str) and detail:
            return detail
        if data.get("message"):
            return str(data["message"])
    return f"HTTP {resp.status_code}: {str(data)[:200]}"


class AgentEngineClient:
    """同步控制面客户端 (调用方负责移出事件循环, 见 api 层 asyncio.to_thread)。"""

    def __init__(
        self,
        *,
        base_url: str,
        token: str = "",
        timeout: float = 30.0,
        session_cwd: str | None = None,
    ) -> None:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self._http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, headers=headers)
        # B1/§2: 会话 cwd 由后端显式下发 (缺省则引擎回落 repoRoot),
        # 不再让引擎 spawn cwd (= agent-engine/ 源码树) 兼作会话工作目录。
        self._session_cwd = session_cwd

    def __enter__(self) -> AgentEngineClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    # ------------------------------------------------------------------
    def _request(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        try:
            resp = self._http.request(method, path, json=body)
        except httpx.HTTPError as e:
            raise EngineClientError(f"引擎不可达 ({self._http.base_url}): {e}") from e
        if resp.status_code >= 400:
            raise EngineClientError(_detail(resp), status_code=resp.status_code)
        if resp.status_code == 204 or not resp.content:
            return None
        try:
            return resp.json()
        except ValueError as e:
            raise EngineClientError(f"引擎返回非 JSON: {resp.text[:200]}") from e

    # ------------------------------------------------------------------
    def health_check(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def create_session(
        self,
        role: str,
        *,
        session_file: str | None = None,
        system_prompt: str | None = None,
        cwd: str | None = None,
        tools: list[str] | None = None,
    ) -> dict[str, Any]:
        """建会话。``session_file`` = 既有 JSONL 路径 → 引擎续接上下文 (多轮/崩溃重建);
        ``system_prompt`` = 后端组装的前缀+skill 正文。两者缺省即不发送 (旧调用语义不变)。

        ``cwd`` 缺省取客户端的 ``session_cwd`` (= 仓库根); 引擎侧再按 B1 校验,
        落在 backend/ 或 agent-engine/ 源码树内会被 400 拒绝。

        ``tools`` (v0.11.0 卡 A) = 按会话收窄工具装配: 省略即沿用引擎级白名单 (旧语义);
        ``[]`` = 本会话零工具 (纯文本提取/质检等不需要工具的会话)。仅显式给出才进请求体。
        """
        body: dict[str, Any] = {"role": role}
        effective_cwd = cwd or self._session_cwd
        if effective_cwd:
            body["cwd"] = effective_cwd
        if session_file:
            body["session"] = session_file
        if system_prompt:
            body["systemPrompt"] = system_prompt
        if tools is not None:
            body["tools"] = tools
        return self._request("POST", "/v1/sessions", body)

    def list_sessions(self) -> dict[str, Any]:
        return self._request("GET", "/v1/sessions")

    def get_session(self, session_id: str) -> dict[str, Any]:
        return self._request("GET", f"/v1/sessions/{session_id}")

    def send_prompt(self, session_id: str, text: str) -> dict[str, Any]:
        return self._request("POST", f"/v1/sessions/{session_id}/prompt", {"text": text})

    def delete_session(self, session_id: str) -> None:
        self._request("DELETE", f"/v1/sessions/{session_id}")

    # ------------------------------------------------------------------
    # session_key 命名会话 (B1: 多轮上下文复用; 实现在 sessions.py, 此处只是消费入口)
    def use_session(
        self,
        key: str,
        role: str,
        *,
        skill: str | None = None,
        system_prompt: str | None = None,
        tools: list[str] | None = None,
    ) -> dict[str, Any]:
        """按 ``session_key`` 取会话: live 复用 → resume 续接 → create 新建。

        ``tools`` 透传 ``resolve_session`` (仅 create/resume 重建时进引擎请求体; 见 create_session)。
        """
        from .sessions import resolve_session  # 延迟导入: sessions 依赖本模块

        return resolve_session(self, key, role, skill=skill, system_prompt=system_prompt, tools=tools)


def client_from_config(cfg: EngineConfig | None = None) -> AgentEngineClient:
    cfg = load_config() if cfg is None else cfg
    return AgentEngineClient(base_url=cfg.base_url, token=cfg.token, session_cwd=str(cfg.session_cwd))


__all__ = ["AgentEngineClient", "EngineClientError", "client_from_config"]
