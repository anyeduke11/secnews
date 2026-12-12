"""v0.8.10 P4 组织画像服务 — 人工 CRUD (owner 裁决 Q2=A: 本批不做 AI 补项)。

职责:
  - 字段规范化与校验 (name 必填 ≤200; 列表字段去空去重 ≤50 项, 单项 ≤200 字);
  - status 仅 active / archived (归档后不再参与建议匹配);
  - 输出统一 model_dump(mode="json") 形态, 供 API 透传。
异常契约与 P2/P3 一致: InvalidParamException(400) / NotFoundException(404)。
"""
from __future__ import annotations

import json
import string
import uuid
from typing import Any

from backend.domain.v1_0_models import OrgProfile, OrgProfileStatus
from backend.exceptions import InvalidParamException, NotFoundException
from backend.repository.org_profile_repo import OrgProfileRepository

_ULID_ALPHABET = string.ascii_uppercase + "234567"


def _new_ulid() -> str:
    raw = uuid.uuid4().hex.upper()
    return "".join(
        _ULID_ALPHABET[(ord(c) + i) % 32] for i, c in enumerate(raw[:26])
    ).ljust(26, "A")[:26]


def _clean_list(value: Any, label: str, *, max_items: int = 50) -> list[str]:
    """列表字段: 允许 list[str], 去空白 / 去空项 / 保序去重。"""
    if value is None:
        return []
    if not isinstance(value, list):
        raise InvalidParamException(f"{label} must be a list of strings")
    seen: set[str] = set()
    out: list[str] = []
    for raw in value:
        if not isinstance(raw, str):
            raise InvalidParamException(f"{label} items must be strings")
        item = raw.strip()
        if not item:
            continue
        if len(item) > 200:
            raise InvalidParamException(f"{label} item exceeds 200 chars")
        if item in seen:
            continue
        seen.add(item)
        out.append(item)
    if len(out) > max_items:
        raise InvalidParamException(f"{label} exceeds {max_items} items")
    return out


def _clean_optional_str(value: Any, label: str, *, max_len: int = 200) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidParamException(f"{label} must be a string")
    text = value.strip()
    if not text:
        return None
    if len(text) > max_len:
        raise InvalidParamException(f"{label} exceeds {max_len} chars")
    return text


def _validate_status(value: Any) -> str:
    if value is None:
        return OrgProfileStatus.active.value
    try:
        return OrgProfileStatus(str(value).strip().lower()).value
    except ValueError:
        raise InvalidParamException(
            f"unknown status {value!r}; valid values: 'active', 'archived'"
        ) from None


def row_to_model(row: Any) -> OrgProfile:
    payload = dict(row)
    return OrgProfile(
        id=payload["id"],
        name=payload["name"],
        industry=payload.get("industry"),
        tech_stack=json.loads(payload.get("tech_stack_json") or "[]"),
        compliance_obligations=json.loads(
            payload.get("compliance_obligations_json") or "[]"
        ),
        environment=payload.get("environment"),
        tlp_preference=payload.get("tlp_preference"),
        status=payload.get("status") or "active",
        created_at=payload["created_at"],
        updated_at=payload["updated_at"],
    )


def create_profile(
    *,
    name: Any,
    industry: Any = None,
    tech_stack: Any = None,
    compliance_obligations: Any = None,
    environment: Any = None,
    tlp_preference: Any = None,
    repo: OrgProfileRepository | None = None,
) -> dict[str, Any]:
    """新建画像。name 必填; 其余字段可选。"""
    clean_name = _clean_optional_str(name, "name", max_len=200)
    if not clean_name:
        raise InvalidParamException("name is required")
    profile = {
        "id": _new_ulid(),
        "name": clean_name,
        "industry": _clean_optional_str(industry, "industry"),
        "tech_stack": _clean_list(tech_stack, "tech_stack"),
        "compliance_obligations": _clean_list(
            compliance_obligations, "compliance_obligations"
        ),
        "environment": _clean_optional_str(environment, "environment", max_len=500),
        "tlp_preference": _clean_optional_str(tlp_preference, "tlp_preference"),
        "status": OrgProfileStatus.active.value,
    }
    r = repo or OrgProfileRepository()
    r.insert(profile)
    row = r.get(profile["id"])
    return row_to_model(row).model_dump(mode="json")


def list_profiles(
    *, status: str | None = None, repo: OrgProfileRepository | None = None
) -> dict[str, Any]:
    r = repo or OrgProfileRepository()
    if status:
        status = _validate_status(status)
    rows = r.list_profiles(status=status)
    items = [row_to_model(row).model_dump(mode="json") for row in rows]
    return {"items": items, "total": len(items)}


def get_profile(
    profile_id: str, *, repo: OrgProfileRepository | None = None
) -> dict[str, Any]:
    r = repo or OrgProfileRepository()
    row = r.get(profile_id)
    if row is None:
        raise NotFoundException(f"org profile {profile_id} not found")
    return row_to_model(row).model_dump(mode="json")


def update_profile(
    profile_id: str,
    fields: dict[str, Any],
    *,
    repo: OrgProfileRepository | None = None,
) -> dict[str, Any]:
    """局部更新; 未提供的字段保持不变。"""
    r = repo or OrgProfileRepository()
    if r.get(profile_id) is None:
        raise NotFoundException(f"org profile {profile_id} not found")

    patch: dict[str, Any] = {}
    if "name" in fields:
        name = _clean_optional_str(fields.get("name"), "name", max_len=200)
        if not name:
            raise InvalidParamException("name cannot be empty")
        patch["name"] = name
    if "industry" in fields:
        patch["industry"] = _clean_optional_str(fields.get("industry"), "industry")
    if "environment" in fields:
        patch["environment"] = _clean_optional_str(
            fields.get("environment"), "environment", max_len=500
        )
    if "tlp_preference" in fields:
        patch["tlp_preference"] = _clean_optional_str(
            fields.get("tlp_preference"), "tlp_preference"
        )
    if "tech_stack" in fields:
        patch["tech_stack"] = _clean_list(fields.get("tech_stack"), "tech_stack")
    if "compliance_obligations" in fields:
        patch["compliance_obligations"] = _clean_list(
            fields.get("compliance_obligations"), "compliance_obligations"
        )
    if "status" in fields:
        patch["status"] = _validate_status(fields.get("status"))
    if not patch:
        raise InvalidParamException("no updatable fields provided")

    r.update(profile_id, patch)
    return get_profile(profile_id, repo=r)


def delete_profile(
    profile_id: str, *, repo: OrgProfileRepository | None = None
) -> dict[str, Any]:
    r = repo or OrgProfileRepository()
    if r.delete(profile_id) == 0:
        raise NotFoundException(f"org profile {profile_id} not found")
    return {"deleted": True, "id": profile_id}


# ---------------------------------------------------------------------------
# v0.11.0 FR-3 预置画像包（D14=d）— 应用启动幂等种子（先例: mcp_tool_registry_seed）
# id 为固定 ULID 哨兵值（满足 OrgProfile ^[A-Z2-7]{26}$），便于测试与回转定位。
# 行业范围 owner 2026-12-12 拍板: 互联网/云服务、离散制造（金融为既有活画像）。
# ---------------------------------------------------------------------------
PRESET_PROFILES: tuple[dict[str, Any], ...] = (
    {
        "id": "PRESETCLOUDINTERNETPROF222",
        "name": "互联网 / 云服务企业（预置包）",
        "industry": "互联网",
        "tech_stack": ["Kubernetes", "AWS", "CDN", "Web 应用", "API 网关"],
        "compliance_obligations": ["等保2.0", "数据安全法", "个人信息保护法"],
        "environment": "公有云 + 自建机房混合",
        "tlp_preference": "AMBER",
        "status": "active",
    },
    {
        "id": "PRESETMANUFACTURINGPRF2222",
        "name": "离散制造企业（预置包）",
        "industry": "制造业",
        "tech_stack": ["工业控制系统", "SCADA", "PLC", "工控网络"],
        "compliance_obligations": ["等保2.0", "关基保护条例"],
        "environment": "生产网隔离 + 办公网",
        "tlp_preference": "AMBER",
        "status": "active",
    },
)


def ensure_preset_pack(
    *, repo: OrgProfileRepository | None = None
) -> dict[str, int]:
    """幂等植入预置画像包; 已存在（含用户归档后）不重复插入。返回 {seeded, total}。"""
    r = repo or OrgProfileRepository()
    seeded = 0
    for profile in PRESET_PROFILES:
        try:
            if r.get(profile["id"]) is None:
                r.insert(dict(profile))
                seeded += 1
        except Exception:  # 启动种子失败不得阻断应用 (fail-soft, 与 mcp seed 同策略)
            continue
    return {"seeded": seeded, "total": len(PRESET_PROFILES)}
