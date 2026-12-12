#!/usr/bin/env python3
"""v0.11.0 FR-16 — 许可签发 CLI (D11=a, 私钥永不进仓库).

用法:
  python3 scripts/license_issue.py keygen                      # 生成密钥对
      → 私钥写 <home>/.hotspot-license/ed25519.pem (0600), 公钥 base64 打印
        (粘贴到 backend/license/license_service.PUBLIC_KEY_B64)
  python3 scripts/license_issue.py issue --machine m-xxxx [--days 365]
      → 打印激活码 blob (交付用户, 设置→许可卡粘贴激活)

blob = base64url(canonical_json_payload) + "." + base64url(ed25519_sig)
payload 字段与 license_service.verify_blob 契约一致。
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

KEY_DIR = Path.home() / ".hotspot-license"
PRIV_PATH = KEY_DIR / "ed25519.pem"
PRODUCT = "hotspot"


def _canonical(payload: dict) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def cmd_keygen(args: argparse.Namespace) -> int:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import (
        Encoding, PrivateFormat, NoEncryption, PublicFormat,
    )

    if PRIV_PATH.exists() and not args.force:
        print(f"私钥已存在: {PRIV_PATH} (--force 覆盖, 覆盖后旧激活码全部失效)", file=sys.stderr)
        return 1
    KEY_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    priv = Ed25519PrivateKey.generate()
    PRIV_PATH.write_bytes(priv.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()))
    os.chmod(PRIV_PATH, 0o600)
    pub_b64 = base64.b64encode(
        priv.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    ).decode()
    print(f"# 私钥: {PRIV_PATH} (0600, 离线保管, 永不入库)")
    print(f"# 公钥 → 粘贴到 backend/license/license_service.PUBLIC_KEY_B64:\n{pub_b64}")
    return 0


def cmd_issue(args: argparse.Namespace) -> int:
    from cryptography.hazmat.primitives.serialization import load_pem_private_key

    key_path = Path(args.key_file) if args.key_file else PRIV_PATH
    if not key_path.exists():
        print(f"私钥不存在: {key_path}", file=sys.stderr)
        return 1
    priv = load_pem_private_key(key_path.read_bytes(), password=None)
    now = datetime.now(timezone.utc)
    expires = None
    if args.days is not None:
        expires = (now + timedelta(days=args.days)).isoformat()
    elif args.expires:
        datetime.fromisoformat(args.expires)  # 校验格式
        expires = args.expires
    payload = {
        "product": PRODUCT, "tier": args.tier, "v": 1,
        "machine_id": args.machine,
        "issued_at": now.isoformat(), "expires_at": expires,
    }
    body = _canonical(payload)
    sig = priv.sign(body)
    blob = (
        base64.urlsafe_b64encode(body).decode().rstrip("=")
        + "." + base64.urlsafe_b64encode(sig).decode().rstrip("=")
    )
    print(blob)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("keygen")
    g.add_argument("--force", action="store_true")
    g.set_defaults(fn=cmd_keygen)
    i = sub.add_parser("issue")
    i.add_argument("--machine", required=True, help="用户 /api/license 返回的 machine_id")
    i.add_argument("--days", type=int, default=None, help="有效天数; 缺省永久")
    i.add_argument("--expires", default=None, help="ISO 到期时间 (与 --days 二选一)")
    i.add_argument("--tier", default="pro")
    i.add_argument("--key-file", default=None, help="私钥路径 (默认 ~/.hotspot-license/ed25519.pem)")
    i.set_defaults(fn=cmd_issue)
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
