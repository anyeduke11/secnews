"""出站网关边界策略 — GW-2 脱敏令牌化 / GW-3 TLP 硬路由 / GW-4 审计脱敏。

D1=a 裁决: 引擎的模型调用必须经本机网关, 网关在此承担三道边界:

- **GW-2**: 按 ``backend/config/redaction_rules.toml`` (可用 env ``AGENT_ENGINE_REDACTION_RULES``
  覆盖路径) 把邮箱/私网 IP/内部域名/凭据令牌替换为 ``__PII_<NAME>_<n>__`` 占位符后再出站;
  ``rehydrate=true`` 的类别在模型回显时还原原文, ``rehydrate=false`` (凭据) 永不还原。
- **GW-3**: 请求可带 ``tlp`` 标签 (RED/AMBER/GREEN/CLEAR/WHITE, 大小写不敏感);
  ``TLP:RED`` 一律拒绝出站 (fail-closed, 不调 ai_hub), 未知标签拒绝 (不静默降级)。
  v0.11.0 FR-10 分级来源实接 (PRODUCT_DESIGN §4.3, 未标注不再恒落 AMBER):
  ① 无显式标签但内容命中**凭据类**规则 (``rehydrate=false``) → 自动判 RED 拒发
  (含凭据内容不出机, 令牌化也不行 —— 占位符本身泄漏"存在凭据"事实);
  ② 显式声明 GREEN 且零内部类别命中 → GREEN 放行 (公开源资讯); 声明 GREEN 但命中
  内部类别 (email/私网/内部域) → **降回 AMBER** (防错报, 不升不拒);
  ③ 其余未标注 → AMBER (既有默认, 不放松)。审计除 ``tlp`` 另落 ``tlp_source``
  (explicit/auto_red_credentials/declared_green_verified/declared_green_downgraded/
  default) 使真实分级可查。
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
    tlp_source: str = "default"  # FR-10: 分级来源可查 (见模块 docstring GW-3)
    started: float = field(default_factory=time.monotonic)


class OutboundBlocked(Exception):
    """GW-3: TLP:RED 禁止出站 (fail-closed)。

    FR-10: 拒发也要留痕 —— 携带定级上下文 (source/prompt_sha256), 供网关写
    ok=False 审计行, 使审计 tlp 覆盖 100% 含被拒请求。"""

    def __init__(self, message: str, *, source: str = "explicit",
                 prompt_sha256: str = "") -> None:
        super().__init__(message)
        self.source = source
        self.prompt_sha256 = prompt_sha256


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


def _credential_names(rules: tuple[Rule, ...]) -> frozenset[str]:
    """RED 判定源 = 规则派生而非硬编码: rehydrate=False 类别 (凭据, 永不还原)。"""
    return frozenset(r.name for r in rules if not r.rehydrate)


def resolve_level(
    explicit: str | None,
    kinds: tuple[str, ...],
    rules: tuple[Rule, ...],
    tlp_preference: str | None = None,
) -> tuple[str, str]:
    """FR-10 分级来源实接 → (level, tlp_source)。

    ``explicit`` 为已归一化标签或 None (请求未带)；``tlp_preference`` 为
    profile 偏好（未归一化）。判定序（v0.11.0 P1-5）:
    1. 凭据类命中 → 强制 RED（任何偏好/显式都不可降级）；
    2. explicit 与 preference 同时存在 → 取更严级别（RED 最严，WHITE 最宽）；
    3. 只有其一 → 取该值（GREEN 声明命中内部类别仍降 AMBER）；
    4. 都没有 → 默认 AMBER。
    """
    hit = set(kinds)
    if _credential_names(rules) & hit:
        return "RED", "auto_red_credentials"
    pref = normalize_tlp(tlp_preference) if tlp_preference and tlp_preference.strip() else None
    level = explicit
    source = "explicit" if explicit is not None else "default"
    if level is not None and pref is not None:
        level = _stricter(level, pref)
        source = "explicit+profile" if level == explicit else "profile"
    elif level is None and pref is not None:
        level, source = pref, "profile"
    if level is None:
        return TLP_DEFAULT, "default"
    if level == "GREEN":
        internal = {r.name for r in rules if r.rehydrate} & hit
        if internal:
            return "AMBER", "declared_green_downgraded"
        return "GREEN", "declared_green_verified" if source in ("explicit", "default", "profile") else source
    return level, source


def _stricter(a: str, b: str) -> str:
    """取更严的 TLP 级别（RED 最严 → WHITE 最宽）。"""
    order = {name: i for i, name in enumerate(TLP_LEVELS)}
    return a if order.get(a, 2) <= order.get(b, 2) else b


def prepare(
    messages: list[dict[str, Any]],
    tlp: str | None,
    *,
    tlp_preference: str | None = None,
) -> PreparedOutbound:
    """GW-2/GW-3 出站前处理。RED → OutboundBlocked; 未知标签/规则损坏 → ValueError。

    FR-10: 未标注不再恒 AMBER —— 先令牌化取 kinds, 再按 resolve_level 定级;
    凭据类命中自动 RED 拒发, 显式 GREEN 声明按内部命中情况校正。
    """
    level_in = normalize_tlp(tlp) if tlp is not None and tlp.strip() else None
    pref = normalize_tlp(tlp_preference) if tlp_preference and tlp_preference.strip() else None
    if level_in == "RED" or pref == "RED":  # 显式/偏好 RED 无需令牌化即拒
        raise OutboundBlocked(
            "TLP:RED 内容禁止出站 (GW-3 fail-closed)",
            source="explicit" if level_in == "RED" else "profile",
            prompt_sha256=prompt_fingerprint(messages))
    rules = load_rules()
    counters: dict[str, int] = {}
    mapping: dict[str, str] = {}
    kinds: list[str] = []
    tokenized: list[dict[str, Any]] = []
    total = 0
    for msg in messages:
        swapped, hits = _tokenize_content(msg.get("content"), rules, counters, mapping, kinds)
        new_msg = {**msg, "content": swapped}
        calls = msg.get("tool_calls")
        if isinstance(calls, list):
            new_calls: list[Any] = []
            for call in calls:
                if not isinstance(call, dict):
                    new_calls.append(call)
                    continue
                fn = call.get("function")
                if not isinstance(fn, dict):
                    new_calls.append(call)
                    continue
                raw_args = fn.get("arguments")
                if isinstance(raw_args, str):
                    swapped_args, arg_hits = _tokenize_text(
                        raw_args, rules, counters, mapping, kinds
                    )
                    hits += arg_hits
                    new_calls.append({**call, "function": {**fn, "arguments": swapped_args}})
                elif isinstance(raw_args, (dict, list)):
                    # B-v0110-P1：OpenAI 兼容结构可用对象承载 arguments；
                    # 透明脱敏每个字符串并保持 JSON 结构（键名不动）。
                    swapped_obj, arg_hits = _tokenize_json_value(
                        raw_args, rules, counters, mapping, kinds
                    )
                    hits += arg_hits
                    new_calls.append({**call, "function": {**fn, "arguments": swapped_obj}})
                else:
                    # 非常规/未知 arguments 形态 fail-closed：不可安全脱敏则不猜，拒发。
                    raise OutboundBlocked(
                        "tool_calls[].function.arguments 类型不受支持，按 GW-3 fail-closed 拒发",
                        source="unsupported_tool_arguments",
                    )
            new_msg["tool_calls"] = new_calls
        tokenized.append(new_msg)
        total += hits
    level, source = resolve_level(level_in, tuple(kinds), rules, tlp_preference=pref)
    if level == "RED":
        raise OutboundBlocked(
            f"内容命中凭据类脱敏规则 ({source}), 按 GW-3 判 RED 禁止出站 (fail-closed)",
            source=source, prompt_sha256=prompt_fingerprint(messages))
    return PreparedOutbound(
        messages=tokenized,
        mapping=mapping,
        kinds=tuple(kinds),
        redactions=total,
        tlp=level,
        tlp_source=source,
        prompt_sha256=prompt_fingerprint(messages),
    )


def rehydrate(text: str, mapping: dict[str, str]) -> str:
    """把模型回显的占位符还原为原文 (仅 rehydrate=true 的类别进 mapping)。"""
    for token, original in sorted(mapping.items(), key=lambda kv: len(kv[0]), reverse=True):
        text = text.replace(token, original)
    return text


def _tokenize_json_value(
    value: Any,
    rules: tuple[Rule, ...],
    counters: dict[str, int],
    mapping: dict[str, str],
    kinds: list[str],
) -> tuple[Any, int]:
    """对 tool_calls 结构参数做递归字符串脱敏（dict 键名保持不变）。"""
    if isinstance(value, str):
        return _tokenize_text(value, rules, counters, mapping, kinds)
    if isinstance(value, list):
        total = 0
        out_list: list[Any] = []
        for item in value:
            swapped, hits = _tokenize_json_value(item, rules, counters, mapping, kinds)
            out_list.append(swapped)
            total += hits
        return out_list, total
    if isinstance(value, dict):
        total = 0
        out_dict: dict[Any, Any] = {}
        for key, item in value.items():
            swapped, hits = _tokenize_json_value(item, rules, counters, mapping, kinds)
            out_dict[key] = swapped
            total += hits
        return out_dict, total
    return value, 0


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
            "tlp_source": prepared.tlp_source,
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
    "resolve_level",
]
