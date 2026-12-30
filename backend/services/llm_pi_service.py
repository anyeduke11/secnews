"""pi CLI 真实 LLM 适配层 (v0.8.12)。

背景: v0.8.12 要求「资讯 → 知识 → 行动指南」全链路由 AI 自主推进。线上
``agent_engine`` 因 ``AGENT_ENGINE_TOKEN`` 缺失 fail-closed, ``ai_hub`` 上游
(agnes 401 / sensenova 429) 不可用, 当前唯一可用的真实 LLM 通道是本地 ``pi``
CLI。本模块把 pi 子进程封装成统一的 ``call(prompt) -> str`` 接口, 供工作台
自动推进器与消融实验注入使用。

边界 (owner 裁决):
- **不改 ai_hub 内部** (``gateway._try_order`` / ``service._resolve_provider`` 红线)。
- 本模块是编排层的旁路通道, 不替代 ai_hub; 调用方决定是否使用。
- 串行执行 (全局锁) + 超时 + 调用计数; 失败 fail-loud 抛异常, 由调用方决策。

v0.11.0 FR-11 (D13 已决=b, 2026-12-12): 旁路保留但**出站边界等效**——
prompt 在 spawn 前经 ``outbound.prepare`` (GW-2 脱敏 + GW-3 凭据自动 RED
拒发, 与网关同判定源), 响应回水合 (GW-2 对称), 审计落 gateway-audit.jsonl
(event=agent_engine.pi_bypass, GW-4 同通道)。编排层退役 (c) 列 v1.0.0 后
方向; 豁免登记见 :data:`BYPASS_EXEMPTION` (运行层出站 100% 过等效检查,
本模块为在册豁免项, 逐条可查)。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from typing import Any

from backend.agent_engine.tlp_profile import profile_tlp_preference
from backend.logging_config import logger

_BIN = os.environ.get("HOTSPOT_PI_BIN", "pi")
_DEFAULT_TIMEOUT = float(os.environ.get("HOTSPOT_PI_TIMEOUT", "180"))
_THINKING = os.environ.get("HOTSPOT_PI_THINKING", "off")

_LOCK = threading.Lock()
_state = {"calls": 0, "failures": 0, "last_error": ""}

# FR-11 (D13=b) 显式豁免登记: 在册旁路逐条可查, 守卫测试钉结构。
# 新增编排层直调通道必须在此加条, 否则 test_fr11 红。
BYPASS_EXEMPTION: dict[str, str] = {
    "module": "backend.services.llm_pi_service",
    "kind": "pi_cli_subprocess",
    "decided": "D13=b (2026-12-12, v0.11.0 PRD §10)",
    "reason": "v0.8.12 ai_hub 上游不可用时唯一真实 LLM 通道; owner 裁决保留",
    "equivalence": "outbound.prepare/rehydrate/append_audit 等效 GW-2/3/4",
    "direction": "v1.0.0 起评估退役编排层并入 ai_hub (D13=c)",
}


def _record_usage(
    *,
    ok: bool,
    latency_ms: float,
    prompt: str,
    response: str | None = None,
    error: str | None = None,
) -> None:
    """v0.10.0 FR-6: pi 旁路记账（provider=pi），失败只 log 不阻塞主链。

    - ``cost_usd=0.0``: 本地 CLI 无计费, 不得按云端默认费率估算;
    - 同时写 ProviderHealth: pi 必须出现在健康面板（此前旁路永远不可见）;
    - 两段各自 try/except: 记账失败不能连带跳过健康记录。
    """
    try:
        from backend.services.ai_hub.usage import record_llm_call

        record_llm_call(
            provider="pi",
            model=_resolve_model() or _BIN,
            task="pi_bypass",
            prompt=prompt,
            response=response,
            cost_usd=0.0,
            latency_ms=latency_ms,
            ok=ok,
            error=error,
            scene="pi_bypass",
            config_source="pi_cli",
            key_source="none",
        )
    except Exception:
        logger.debug("llm_pi usage record failed", exc_info=True)
    try:
        from backend.services.ai_hub.provider_health import get_provider_health

        get_provider_health().record("pi", ok)
    except Exception:
        logger.debug("llm_pi provider health record failed", exc_info=True)


class PiUnavailable(RuntimeError):
    """pi CLI 不可用或调用失败。"""


def available() -> bool:
    """pi 可执行文件是否在 PATH 中。"""
    return shutil.which(_BIN) is not None


def call_count() -> dict[str, Any]:
    """累计调用/失败计数 (供实验报告统计真实 LLM 调用量) + FR-11 豁免在册项。"""
    return dict(_state, exemptions=[BYPASS_EXEMPTION["module"]])


def _resolve_model() -> str:
    """pi 使用哪个模型: env ``HOTSPOT_PI_MODEL`` > ``config/llm.yaml`` ``pi.models.score`` > 空串。

    v0.11.0 P0-4: 此前 argv 不带 ``--model``, pi 永远用 ``~/.pi/agent/settings.json``
    里的默认模型 (agnes-3.0-flash), 而该上游 TCP 443 不可达 → 每次都卡到超时。
    空串表示保持旧行为 (不下传 ``--model``)。

    配置读取失败不抛异常: 本模块是降级通道, 读不到配置就退化为旧行为。
    """
    env = os.environ.get("HOTSPOT_PI_MODEL", "").strip()
    if env:
        return env
    try:
        from backend.config.llm_schema import load_llm_config

        cfg = load_llm_config()
        if cfg is None:
            return ""
        provider = cfg.providers.get("pi")
        return (provider.models.score or "").strip() if provider else ""
    except Exception:
        logger.debug("llm_pi model resolve failed", exc_info=True)
        return ""


def call(prompt: str, *, timeout: float | None = None) -> str:
    """调用 pi 生成文本。串行执行, 失败抛 :class:`PiUnavailable`。

    v0.10.0 FR-6: 每次调用（成功/失败）都写 ``llm_usage_log``（provider=pi），
    与 ai_hub 同口径记账 —— 旁路不再是无账黑洞；记账失败只 debug, 不阻塞主链。

    v0.11.0 FR-11 (D13=b): spawn 前经 ``outbound.prepare`` 等效检查 ——
    GW-2 令牌化后送 pi (原 prompt 不出本机), GW-3 凭据命中自动 RED 拒发,
    GW-4 审计落 gateway-audit.jsonl (event=agent_engine.pi_bypass)。
    """
    if not prompt or not prompt.strip():
        raise PiUnavailable("空 prompt")
    if not available():
        raise PiUnavailable(f"pi 不可执行: {_BIN}")

    # ---- FR-11 等效出站边界 (与 agent-engine 网关同一判定源) ----
    from backend.agent_engine import outbound

    started0 = time.monotonic()
    try:
        # v0.11.0 (item 37): 与 ai_hub 出站同一判定源 —— 补读活跃画像 TLP 偏好
        # (profile_tlp_preference 读取失败内部兜底返 None, 此处不吞异常)。
        prepared = outbound.prepare(
            [{"role": "user", "content": prompt}], None,
            tlp_preference=profile_tlp_preference(),
        )
    except outbound.OutboundBlocked as exc:
        _state["failures"] += 1
        _state["last_error"] = f"tlp_blocked: {exc}"
        # 被拒 prompt 含凭据: 原文不落任何账本 (记账与审计均只落指纹)
        _record_usage(ok=False, latency_ms=0.0, prompt="", error="tlp_blocked")
        _bypass_audit(prepared=None, exc=exc, ok=False, started=started0)
        raise PiUnavailable(f"pi 旁路拒发 (等效 GW-3): {exc}") from None
    except ValueError as exc:  # GW-2 规则损坏 → fail-closed, 同网关 422 语义
        _state["failures"] += 1
        _state["last_error"] = f"redaction_rules: {exc}"
        _record_usage(ok=False, latency_ms=0.0, prompt="", error="rules_invalid")
        raise PiUnavailable(f"pi 旁路等效检查失败 (规则损坏): {exc}") from None
    safe_prompt = prepared.messages[0]["content"]
    if not isinstance(safe_prompt, str):  # 单串消息恒为 str; 防御性回退
        safe_prompt = prompt

    argv = [_BIN, "-p", "--mode", "text", "--no-tools", "--thinking", _THINKING]
    model = _resolve_model()
    if model:
        argv += ["--model", model]
    argv.append(safe_prompt)
    to = _DEFAULT_TIMEOUT if timeout is None else timeout
    started = time.monotonic()

    def _elapsed() -> float:
        return round((time.monotonic() - started) * 1000, 1)

    def _fail(err_tag: str, exc_msg: str, *, latency_ms: float | None = None) -> PiUnavailable:
        """err_tag=账本/审计错误码 (v0.10.0 既有英文语义, 钉值测试依赖);
        exc_msg=面向调用方的中文异常文案。"""
        _state["failures"] += 1
        _state["last_error"] = err_tag
        _record_usage(ok=False,
                      latency_ms=latency_ms if latency_ms is not None else _elapsed(),
                      prompt=safe_prompt, error=err_tag)
        _bypass_audit(prepared=prepared, exc=None, ok=False, started=started0, error=err_tag)
        return PiUnavailable(exc_msg)

    with _LOCK:
        _state["calls"] += 1
        try:
            proc = subprocess.run(
                argv, capture_output=True, text=True, timeout=to, check=False,
            )
        except subprocess.TimeoutExpired:
            raise _fail(f"timeout {to}s", f"pi 超时 {to}s",
                        latency_ms=round(to * 1000, 1)) from None
        except OSError as e:
            raise _fail(str(e), f"pi 启动失败: {e}") from None

        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "").strip()[:300]
            raise _fail(f"exit {proc.returncode}: {err}",
                        f"pi 退出码 {proc.returncode}: {err}")

    out = (proc.stdout or "").strip()
    if not out:
        raise _fail("empty stdout", "pi 返回空")
    _record_usage(ok=True, latency_ms=_elapsed(), prompt=safe_prompt, response=out)
    _bypass_audit(prepared=prepared, exc=None, ok=True, started=started0)
    logger.debug(f"llm_pi call ok: {len(out)} chars")
    # GW-2 对称: 回显占位符还原 (凭据类本就拒发, 无泄漏面)
    return outbound.rehydrate(out, prepared.mapping)


def _bypass_audit(
    *,
    prepared: Any,
    exc: Exception | None,
    ok: bool,
    started: float,
    error: str | None = None,
) -> None:
    """FR-11 GW-4 等效审计: 与网关同文件同 schema, event=pi_bypass 区分来源。

    写失败仅 warning (append_audit 自身 fail-loud 语义), 不拖垮主链。
    """
    from backend.agent_engine import outbound

    blocked = isinstance(exc, outbound.OutboundBlocked)
    outbound.append_audit({
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "event": "agent_engine.pi_bypass",
        "prompt_sha256": (exc.prompt_sha256 if blocked and exc.prompt_sha256  # type: ignore[attr-defined]
                          else prepared.prompt_sha256 if prepared is not None else ""),
        "redaction_kinds": list(prepared.kinds) if prepared is not None else [],
        "redactions": prepared.redactions if prepared is not None else 0,
        "tlp": "RED" if blocked else (prepared.tlp if prepared is not None else "AMBER"),
        "tlp_source": (exc.source if blocked  # type: ignore[attr-defined]
                       else prepared.tlp_source if prepared is not None else "default"),
        "route": "pi_cli",
        "task": "pi_bypass",
        "model_requested": _resolve_model() or _BIN,
        "stream": False, "max_tokens": None, "tools": 0,
        "tokens": {"in": None, "out": None},
        "ok": ok,
        "error": "blocked" if blocked else error,
        "duration_ms": round((time.monotonic() - started) * 1000, 1),
    })


def parse_json(text: str) -> dict[str, Any] | None:
    """从模型输出剥离 ``` 围栏并取首个平衡 ``{...}``; 失败返回 None。"""
    if not text:
        return None
    cleaned = text.strip()
    if cleaned.startswith("```"):
        # 去掉首行围栏标记
        nl = cleaned.find("\n")
        if nl >= 0:
            cleaned = cleaned[nl + 1:]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
    start = cleaned.find("{")
    if start < 0:
        return None
    depth = 0
    in_str = False
    escaped = False
    for idx in range(start, len(cleaned)):
        ch = cleaned[idx]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(cleaned[start: idx + 1])
                except json.JSONDecodeError:
                    return None
    return None


def call_json(prompt: str, *, timeout: float | None = None) -> dict[str, Any] | None:
    """调用 pi 并解析为 JSON 对象; 解析失败返回 None (保留原始输出计数)。"""
    return parse_json(call(prompt, timeout=timeout))
