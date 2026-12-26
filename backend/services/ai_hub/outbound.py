"""v0.11.0 P1-1 (F-04): ai_hub 出站等效边界 — 与 agent_engine 网关同一判定源。

目的：D18 后 pi 是活跃 fallback。pi 分支（chat/generate）在 spawn 前先经
``agent_engine.outbound.prepare``（GW-2 脱敏 + GW-3 RED 拒发），回显经
``rehydrate``，并落审计（仅指纹/类别，不落原文）。非 pi 分支保持原样，
不改 ``_try_order`` / ``_resolve_provider``。
"""
from __future__ import annotations

import time
from typing import Any

from backend.agent_engine import outbound
from backend.agent_engine.tlp_profile import profile_tlp_preference

_UNSET = object()


class PiOutboundBlocked(RuntimeError):
    """pi 出站被 TLP/脱敏 fail-closed 拒绝（调用方不得继续 spawn）。"""


def prepared_from_agent_engine(prepared: outbound.PreparedOutbound) -> outbound.PreparedOutbound:
    """返回同一 PreparedOutbound（类型标注 + 单一类型入口）。"""
    return prepared


def prepare_messages(
    messages: list[dict[str, Any]],
    *,
    tlp: str | None = None,
    tlp_preference: str | object | None = _UNSET,
) -> outbound.PreparedOutbound:
    """对 chat 消息做 GW-2/GW-3 预处理；失败转 PiOutboundBlocked。"""
    try:
        # 默认读取当前活跃组织画像的 TLP 偏好（P1-5），显式 tlp 与之取更严。
        pref = profile_tlp_preference() if tlp_preference is _UNSET else tlp_preference
        return outbound.prepare(messages, tlp, tlp_preference=pref)
    except outbound.OutboundBlocked as exc:
        _audit(prepared=None, ok=False, error="tlp_blocked", exc=exc)
        raise PiOutboundBlocked(str(exc)) from None
    except ValueError as exc:
        _audit(prepared=None, ok=False, error="outbound_invalid")
        raise PiOutboundBlocked(f"出站规则/标签非法: {exc}") from None


def prepare_prompt(
    prompt: str,
    *,
    tlp: str | None = None,
    tlp_preference: str | object | None = _UNSET,
) -> outbound.PreparedOutbound:
    """对单 prompt 做同样预处理。"""
    return prepare_messages(
        [{"role": "user", "content": prompt}], tlp=tlp, tlp_preference=tlp_preference
    )


def messages_after(
    prepared: outbound.PreparedOutbound,
    messages: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """返回脱敏后的 messages（保持 PreparedOutbound 映射可回水合）。"""
    return prepared.messages


def rehydrate_text(prepared: outbound.PreparedOutbound, text: str) -> str:
    return outbound.rehydrate(text, prepared.mapping)


def _audit(
    *,
    prepared: outbound.PreparedOutbound | None,
    ok: bool,
    error: str | None = None,
    exc: Exception | None = None,
) -> None:
    """GW-4 同文件同源审计；只落指纹/类别/级别，不落原文。"""
    record: dict[str, Any] = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "event": "ai_hub.pi_outbound",
        "prompt_sha256": (
            getattr(exc, "prompt_sha256", "") if exc is not None
            else prepared.prompt_sha256 if prepared is not None else ""
        ),
        "redaction_kinds": list(prepared.kinds) if prepared is not None else [],
        "redactions": prepared.redactions if prepared is not None else 0,
        "tlp": (
            "RED" if (exc is not None and getattr(exc, "source", "") == "explicit")
            else prepared.tlp if prepared is not None
            else "RED" if exc is not None else outbound.TLP_DEFAULT
        ),
        "tlp_source": (
            getattr(exc, "source", "invalid") if exc is not None
            else prepared.tlp_source if prepared is not None else "hidden"
        ),
        "ok": ok,
        "error": error,
    }
    outbound.append_audit(record)


def record_result(prepared: outbound.PreparedOutbound, *, ok: bool, error: str | None = None) -> None:
    _audit(prepared=prepared, ok=ok, error=error)


async def call_pi_print(
    messages_or_prompt: Any,
    model: str,
    timeout_seconds: int,
    *,
    messages: list[dict[str, Any]] | None = None,
    compile_prompt: Any | None = None,
) -> str:
    """v0.11.0 P1-1 (F-04): pi 出站统一入口 — GW-2/3 prepare + rehydrate + 审计。

    ``messages`` 给定 → chat 形态（profile TLP 默认 + prompt 序列化）；
    否则 ``messages_or_prompt`` 为单 prompt。任何异常均先记录失败审计再上抛，
    由调用方既有 fallback 健康窗口记账。
    """
    import asyncio

    from backend.services.ai_hub.pi_transport import run_pi_print, serialize_messages_to_prompt

    if messages is not None:
        prepared = prepare_messages(messages)
    else:
        prompt = str(messages_or_prompt or "")
        prepared = prepare_prompt(prompt)
    try:
        if messages is not None:
            compiler = compile_prompt or serialize_messages_to_prompt
            safe_prompt = compiler(prepared.messages)
        else:
            safe_prompt = prepared.messages[0]["content"]
        raw_result = await asyncio.to_thread(
            run_pi_print, safe_prompt, model, timeout_seconds
        )
        record_result(prepared, ok=True)
        return rehydrate_text(prepared, raw_result)
    except Exception as exc:
        record_result(prepared, ok=False, error=type(exc).__name__)
        raise


__all__ = [
    "PiOutboundBlocked",
    "call_pi_print",
    "messages_after",
    "prepare_messages",
    "prepare_prompt",
    "profile_tlp_preference",
    "record_result",
    "rehydrate_text",
]
