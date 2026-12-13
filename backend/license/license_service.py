"""v0.11.0 FR-16 — 许可与试用机制 (D11=a Ed25519 本地校验, D12=a+b 三态).

状态存储: settings KV 单键 ``license.v1`` (先例 llm_degraded_mode — 运行时
可变状态, 不塞 feature_gates.toml, 不建新表)。记录::

    {trial_started_at, license, activated_at, machine_id, max_seen}

三态口径 (诚实, 可解释):
- trial   : 首启起 14 天全功能 (PRD b); 懒起算 — 首次读取状态即持久化
- active  : Ed25519 签名的离线激活码校验通过 (签名 + 机器绑定 + 有效期)
- expired : 试用耗尽且无有效 license; 或 license 过期; 或**时钟回拨**超宽限
            (回拨时不猜哪边时间真 — 锁付费面并提示校准系统时钟, license
            校验通过后重新计时)

付费面锁定见 gate.LicenseGateMiddleware (D12 切分表「行」域前缀)。
「行」链自动 tick 不经 HTTP API, 属后台调度 — trial/expired 均不中断
自动供给 (免费层可继续看研判), 锁定的是人工触发的执行链写面。
"""
from __future__ import annotations

import base64
import hashlib
import json
import subprocess
import time
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.logging_config import logger
from backend.repository.settings_repo import SettingsRepository


def _repo() -> SettingsRepository:
    """每调用实例化 (stateless DAO 先例 main.py:88)。"""
    return SettingsRepository()

LICENSE_KEY = "license.v1"
LICENSE_PRODUCT = "hotspot"
TRIAL_DAYS = 14
# 回拨宽限: NTP 抖动/夏令时级别的容忍, 超过即视为不可信时钟
ROLLBACK_GRACE_SEC = 300

# 验签公钥 (Ed25519, base64)。正式对已由 scripts/license_issue.py keygen 生成
# (2026-12-13, DEV-0564) —— 私钥 ~/.hotspot-license/ed25519.pem 离线保管不进
# 仓库 (PRD 红线); 轮换 = keygen --force 后替换本常量并作废旧激活码。
PUBLIC_KEY_B64 = "OD/QH81b0nl6Z0E0Ty3OmmxaMqwKru6QTsyjV3mE9IU="
_DEV_KEYPAIR_NOTICE = "license public key not configured (dev mode: activation unavailable)"

_MACHINE_CACHE_KEY = "license.machine_id"


def _now() -> datetime:
    """monkeypatch 位 (先例 proxy_config._now)。"""
    return datetime.now(timezone.utc)


def _canonical(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _parse_iso(value: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(value)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _read() -> dict[str, Any]:
    rec = _repo().get(LICENSE_KEY)
    return rec if isinstance(rec, dict) else {}


def _write(rec: dict[str, Any]) -> None:
    _repo().set(LICENSE_KEY, rec)


def machine_id() -> str:
    """本机指纹: 首次计算后固化进 settings (跨平台迁移不漂移, 诚实声明)。

    macOS: ioreg IOPlatformUUID; Linux: /etc/machine-id; 失败 → sha256
    (hostname+boot-id 级兜底, 记 warning — 单机「君子锁」强度, D11=a 已认)。
    """
    cached = _repo().get(_MACHINE_CACHE_KEY)
    if isinstance(cached, str) and cached:
        return cached
    mid = ""
    try:
        out = subprocess.run(
            ["ioreg", "-rd1", "-c", "IOPlatformExpertDevice"],
            capture_output=True, text=True, timeout=5, check=False,
        ).stdout
        for line in out.splitlines():
            if "IOPlatformUUID" in line:
                mid = line.split('"')[3]
                break
    except (OSError, subprocess.SubprocessError, IndexError) as e:
        logger.warning(f"license: ioreg machine-id failed: {e}")
    if not mid:
        try:
            mid = open("/etc/machine-id", encoding="utf-8").read().strip()
        except OSError:
            pass
    if not mid:
        mid = hashlib.sha256(f"hotspot-machine-{time.monotonic()}".encode()).hexdigest()[:32]
        logger.warning("license: no stable machine id available, using weak fallback")
    mid = f"m-{mid[:40]}"
    _repo().set(_MACHINE_CACHE_KEY, mid)
    return mid


def verify_blob(blob: str, *, public_key_b64: str | None = None) -> dict[str, Any]:
    """校验激活码 ``base64url(payload_json).base64url(sig)``。

    Returns 解析后的 payload; 任何不符抛 ValueError (调用方转 4xx)。
    """
    key_b64 = public_key_b64 or PUBLIC_KEY_B64
    if not key_b64:
        raise ValueError(_DEV_KEYPAIR_NOTICE)
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    try:
        body, sig = blob.split(".", 1)
        payload_bytes = base64.urlsafe_b64decode(body + "==")
        signature = base64.urlsafe_b64decode(sig + "==")
        pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(key_b64))
        pub.verify(signature, payload_bytes)
    except (InvalidSignature, ValueError, IndexError) as e:
        raise ValueError(f"license signature invalid: {e}") from e
    try:
        payload = json.loads(payload_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(f"license payload unparseable: {e}") from e
    if payload.get("product") != LICENSE_PRODUCT:
        raise ValueError("license product mismatch")
    if not isinstance(payload.get("machine_id"), str) or not payload["machine_id"]:
        raise ValueError("license missing machine_id binding")
    return payload


def _license_state(payload: dict[str, Any], now: datetime) -> tuple[str, str | None]:
    """payload → ('active'|'expired', reason|None): 机器绑定 + 有效期。"""
    if payload.get("machine_id") != machine_id():
        return "expired", "machine_mismatch"
    expires = payload.get("expires_at")
    if expires is not None:
        exp_dt = _parse_iso(expires)
        if exp_dt is None:
            return "expired", "bad_expiry"
        if now >= exp_dt:
            return "expired", "license_expired"
    return "active", None


def get_status() -> dict[str, Any]:
    """三态 + 可审计细节 (纯本地, P95 远低于 100ms 验收线)。

    副作用: 首次调用懒起算 trial 并持久化; 每次调用推进 max_seen
    (仅当 now 更大 — 不回退)。
    """
    rec = _read()
    now = _now()
    now_s = _iso(now)

    rollback = False
    max_seen = _parse_iso(rec.get("max_seen", "")) if rec.get("max_seen") else None
    if max_seen is not None and now - max_seen < -timedelta(seconds=ROLLBACK_GRACE_SEC):
        rollback = True

    dirty = False
    if not rec.get("trial_started_at"):
        rec["trial_started_at"] = now_s
        dirty = True
    if not rec.get("machine_id"):
        rec["machine_id"] = machine_id()
        dirty = True
    if max_seen is None or now > max_seen:
        rec["max_seen"] = now_s
        dirty = True
    if dirty:
        _write(rec)

    state = "trial"
    reason: str | None = None
    started = _parse_iso(rec.get("trial_started_at", now_s)) or now
    trial_days_left = max(0, TRIAL_DAYS - (now - started).days)

    if rec.get("license"):
        try:
            payload = verify_blob(rec["license"])
            state, reason = _license_state(payload, now)
        except ValueError as e:
            state, reason = "expired", f"license_invalid: {e}"
    elif (now - started) >= timedelta(days=TRIAL_DAYS):
        state, reason = "expired", "trial_over"
    if rollback and state != "active":
        # 回拨且非持有效 license: 时钟不可信, 付费面按过期处理 (license
        # 有效时以签发时间链为准, 不因回拨误伤已购用户)
        state, reason = "expired", "clock_rollback"

    return {
        "state": state,
        "reason": reason,
        "trial_days_left": trial_days_left,
        "trial_started_at": rec.get("trial_started_at"),
        "machine_id": rec.get("machine_id"),
        "activated": bool(rec.get("license")) and state == "active",
        "enforced": enforce_enabled(),
    }


def activate(blob: str) -> dict[str, Any]:
    """离线激活: 验签 + 机器绑定 + 有效期 → 持久化。失败抛 ValueError。"""
    now = _now()
    payload = verify_blob(blob)
    state, reason = _license_state(payload, now)
    if state != "active":
        raise ValueError(reason or "license not active")
    rec = _read()
    rec["license"] = blob
    rec["activated_at"] = _iso(now)
    if now > (_parse_iso(rec.get("max_seen", "")) or now):
        rec["max_seen"] = _iso(now)
    _write(rec)
    return get_status()


def enforce_enabled() -> bool:
    """env 逃生阀 (三态先例 token 门): HOTSPOT_LICENSE_ENFORCE=0 → 锁定直通。"""
    import os

    return os.environ.get("HOTSPOT_LICENSE_ENFORCE", "1") != "0"


def paid_locked() -> bool:
    """付费面是否锁定 (gate 中间件与 MCP 装配判定共用)。异常兜底: 判定
    自身失败按 trial 放行 (单机可用性优先, 不让许可 bug 打死主链)。"""
    try:
        return get_status()["state"] == "expired"
    except Exception as e:  # pragma: no cover
        logger.warning(f"license gate check failed (treated as trial): {e}")
        return False
