"""出站网关边界策略 — GW-2 脱敏令牌化 / GW-3 TLP 硬路由 / GW-4 审计脱敏。

D1=a 裁决: 引擎的模型调用必须经本机网关, 网关在此承担三道边界:

- **GW-2**: 按 ``backend/config/redaction_rules.toml`` (可用 env ``AGENT_ENGINE_REDACTION_RULES``
  覆盖路径) 把邮箱/私网 IP/内部域名/凭据令牌替换为 ``__PII_<NAME>_<n>__`` 占位符后再出站;
  ``rehydrate=true`` 的类别在模型回显时还原原文, ``rehydrate=false`` (凭据) 永不还原。
- **GW-3**: 请求可带 ``tlp`` 标签 (RED/AMBER/GREEN/CLEAR/WHITE, 大小写不敏感);
  ``TLP:RED`` 一律拒绝出站 (fail-closed, 不调 ai_hub), 未标注按 AMBER 处理;
  未知标签拒绝 (不静默降级)。真实 TLP 标签在 P1/P2 情报层接线, 本批只固化机制。
- **GW-4**: 审计只写 ``prompt_sha256`` / 脱敏类别 / 路由原因 / token 用量 /
  耗时 / 结果, **不落原始 prompt 或响应原文**。审计落 ``data/agent-engine/gateway-audit.jsonl``
  (env ``AGENT_ENGINE_AUDIT_LOG`` 可覆盖), 文件权限 0600; 写失败记 warning 不阻断请求
  (审计通道异常须显眼, 但不以可用性为代价 —— fail-loud 而非 fail-closed)。

规则/regex 配置损坏时 fail-closed: ``load_rules`` 抛 ``ValueError`` → 请求 500。
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomllib

from backend.agent_engine.config import repo_root

log = logging.getLogger("hotspot.agent_engine.outbound")

RULES_ENV = "AGENT_ENGINE_REDACTION_RULES"
AUDIT_ENV = "AGENT_ENGINE_AUDIT_LOG"
DEFAULT_RULES_PATH = repo_root() / "backend" / "config" / "redaction_rules.toml"
AUDIT_RELATIVE = Path("data") / "agent-engine" / "gateway-audit.jsonl"

TLP_LEVELS = ("RED", "AMBER", "GREEN", "CLEAR", "WHITE")
TLP_DEFAULT = "AMBER"
PLACEHOLDER = "__PII_{name}_{n}__"

# 规则文件缺失时的内置兜底 (与 backend/config/redaction_rules.toml 同源, 顺序一致)
_FALLBACK_RULES: tuple[tuple[str, str, str, bool], ...] = (
    ("email", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "", True),
    (
        "private_ip",
        r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b",
        "",
        True,
    ),
    (
        "internal_host",
        r"\b[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)*\.(?:internal|corp|local|lan|intranet)\b",
        "i",
        True,
    ),
    ("bearer_token", r"\bBearer\s+[A-Za-z0-9._~+/=-]{16,}", "", False),
)


@dataclass(frozen=True)
class Rule:
    name: str
    pattern: re.Pattern[str]
    rehydrate: bool


@dataclass
class PreparedOutbound:
    """一次模型调用的出站态: 已令牌化消息 + 还原映射 + 审计元数据 (无原文)。"""

    messages: list[dict[str, Any]]
    mapping: dict[str, str]
    kinds: tuple[str, ...]
    redactions: int
    tlp: str
    prompt_sha256: str
    started: float = field(default_factory=time.monotonic)


class OutboundBlocked(Exception):
    """GW-3: TLP:RED 禁止出站 (fail-closed)。"""


def _rules_path() -> Path:
    raw = (os.environ.get(RULES_ENV) or "").strip()
    return Path(raw) if raw else DEFAULT_RULES_PATH


def _compile(name: str, pattern: str, flags: str) -> re.Pattern[str]:
    re_flags = re.IGNORECASE if "i" in flags.lower() else 0
    try:
        return re.compile(pattern, re_flags)
    except re.error as exc:
        raise ValueError(f"脱敏规则 {name!r} 正则无效: {exc}") from exc


def load_rules(path: Path | None = None) -> tuple[Rule, ...]:
    """读取规则文件; 文件缺失回退内置规则, 解析/编译失败 raise ValueError (fail-closed)。"""
    target = path or _rules_path()
    if not target.is_file():
        return tuple(Rule(n, _compile(n, p, f), r) for n, p, f, r in _FALLBACK_RULES)
    try:
        data = tomllib.loads(target.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"脱敏规则文件读取失败: {target} ({exc})") from exc
    items = data.get("rules") or []
    if not isinstance(items, list) or not items:
        raise ValueError(f"脱敏规则文件无有效 rules 条目: {target}")
    rules: list[Rule] = []
    for item in items:
        name = str(item.get("name") or "").strip()
        pattern = item.get("pattern")
        if not name or not isinstance(pattern, str) or not pattern:
            raise ValueError(f"脱敏规则条目缺 name/pattern: {item!r}")
        rules.append(Rule(name, _compile(name, pattern, str(item.get("flags") or "")),
                          bool(item.get("rehydrate", True))))
    return tuple(rules)


def _tokenize_text(
    text: str,
    rules: tuple[Rule, ...],
    counters: dict[str, int],
    mapping: dict[str, str],
    kinds: list[str],
) -> tuple[str, int]:
    hits = 0

    def _swap(match: re.Match[str], rule: Rule) -> str:
        nonlocal hits
        counters[rule.name] = counters.get(rule.name, 0) + 1
        token = PLACEHOLDER.format(name=rule.name.upper(), n=counters[rule.name])
        if rule.rehydrate:
            mapping[token] = match.group(0)
        if rule.name not in kinds:
            kinds.append(rule.name)
        hits += 1
        return token

    for rule in rules:
        text = rule.pattern.sub(lambda m, r=rule: _swap(m, r), text)
    return text, hits


def _tokenize_content(
    content: Any,
    rules: tuple[Rule, ...],
    counters: dict[str, int],
    mapping: dict[str, str],
    kinds: list[str],
) -> tuple[Any, int]:
    if isinstance(content, str):
        return _tokenize_text(content, rules, counters, mapping, kinds)
    if isinstance(content, list):
        total = 0
        parts: list[Any] = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                swapped, hits = _tokenize_text(part["text"], rules, counters, mapping, kinds)
                parts.append({**part, "text": swapped})
                total += hits
            else:
                parts.append(part)
        return parts, total
    return content, 0


def prompt_fingerprint(messages: list[dict[str, Any]]) -> str:
    """审计用指纹: 规范化 JSON 的 sha256 (不可逆, 不落原文)。"""
    try:
        canonical = json.dumps(messages, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        canonical = repr(messages)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def normalize_tlp(raw: str | None) -> str:
    """None/空 → AMBER; 已知值归一化; 未知标签 raise ValueError (不静默降级)。"""
    if raw is None or not raw.strip():
        return TLP_DEFAULT
    level = raw.strip().upper()
    if level not in TLP_LEVELS:
        raise ValueError(f"未知 TLP 标签 {raw!r}, 允许 {', '.join(TLP_LEVELS)}")
    return level


def prepare(messages: list[dict[str, Any]], tlp: str | None) -> PreparedOutbound:
    """GW-2/GW-3 出站前处理。RED → OutboundBlocked; 未知标签/规则损坏 → ValueError。"""
    level = normalize_tlp(tlp)
    if level == "RED":
        raise OutboundBlocked("TLP:RED 内容禁止出站 (GW-3 fail-closed)")
    rules = load_rules()
    counters: dict[str, int] = {}
    mapping: dict[str, str] = {}
    kinds: list[str] = []
    tokenized: list[dict[str, Any]] = []
    total = 0
    for msg in messages:
        swapped, hits = _tokenize_content(msg.get("content"), rules, counters, mapping, kinds)
        tokenized.append({**msg, "content": swapped})
        total += hits
    return PreparedOutbound(
        messages=tokenized,
        mapping=mapping,
        kinds=tuple(kinds),
        redactions=total,
        tlp=level,
        prompt_sha256=prompt_fingerprint(messages),
    )


def rehydrate(text: str, mapping: dict[str, str]) -> str:
    """把模型回显的占位符还原为原文 (仅 rehydrate=true 的类别进 mapping)。"""
    for token, original in sorted(mapping.items(), key=lambda kv: len(kv[0]), reverse=True):
        text = text.replace(token, original)
    return text


def _audit_path() -> Path:
    raw = (os.environ.get(AUDIT_ENV) or "").strip()
    return Path(raw) if raw else repo_root() / AUDIT_RELATIVE


def classify_failure(text: str) -> tuple[int, str, str] | None:
    """识别 ai_hub 失败态 → (HTTP 状态码, 应答消息, status_code); 正常回答返回 None。

    失败态是 ``{"status_code": ..., "error": ...}`` JSON 字符串; 空文本同样 fail-closed。
    """
    if not text or not text.strip():
        return 503, "ai_hub 返回空文本 (fail-closed)", "empty"
    stripped = text.strip()
    if not (stripped.startswith("{") and stripped.endswith("}")):
        return None
    try:
        data = json.loads(stripped)
    except ValueError:
        return None
    if not (isinstance(data, dict) and "status_code" in data and "error" in data):
        return None
    code = str(data.get("status_code"))
    message = str(data.get("error") or code)
    return (504 if code == "timeout" else 503), message, code


def append_audit(record: dict[str, Any]) -> None:
    """GW-4: 追加一行 JSON 审计; 0600 新建; 失败记 warning 不阻断请求。"""
    target = _audit_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(target, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as exc:  # 审计通道异常须可见, 但不拖垮模型调用
        log.warning("gateway audit write failed: %s (%s)", target, exc)


def record_call(
    prepared: PreparedOutbound,
    *,
    model: str | None,
    stream: bool,
    max_tokens: int | None,
    ok: bool,
    error: str | None = None,
    tools: int = 0,
) -> None:
    """GW-4 调用留痕 —— 只有哈希/类别/路由原因/用量, 无 prompt 原文。"""
    append_audit(
        {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "event": "agent_engine.gateway.chat",
            "prompt_sha256": prepared.prompt_sha256,
            "redaction_kinds": list(prepared.kinds),
            "redactions": prepared.redactions,
            "tlp": prepared.tlp,
            "route": "ai_hub.chat",
            "task": "chat",
            "model_requested": model,
            "stream": stream,
            "max_tokens": max_tokens,
            "tools": tools,  # C6: 工具声明数 (不记工具名/参数)
            "tokens": {"in": None, "out": None},  # ai_hub 非流式不回用量, 未知记 null
            "ok": ok,
            "error": error,
            "duration_ms": round((time.monotonic() - prepared.started) * 1000, 1),
        }
    )


__all__ = [
    "AUDIT_ENV",
    "DEFAULT_RULES_PATH",
    "RULES_ENV",
    "TLP_DEFAULT",
    "TLP_LEVELS",
    "OutboundBlocked",
    "PreparedOutbound",
    "append_audit",
    "classify_failure",
    "load_rules",
    "normalize_tlp",
    "prepare",
    "prompt_fingerprint",
    "record_call",
    "rehydrate",
]