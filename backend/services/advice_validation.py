"""advice 写/查接口入参校验 — 独立小模块, 避免 advice_service.py 越过 800 行守卫。

统一把类型/枚举错误转成 InvalidParamException(400), 不再让非字符串入参在
`.strip()` / `int()` 上抛 500, 也不让非法过滤值静默返回空列表冒充「没有数据」。
"""
from __future__ import annotations

from typing import Any

from backend.domain.v1_0_models import AdviceStatus, AdviceType
from backend.exceptions import InvalidParamException


def normalize_generate_refs(
    intel_ref: Any, profile_ref: Any
) -> tuple[str, str | None]:
    """生成建议入参: intel_ref 必填字符串; profile_ref 可选字符串; 非法 → 400。"""
    if not isinstance(intel_ref, str) or not intel_ref.strip():
        raise InvalidParamException("intel_ref is required")
    return intel_ref.strip(), normalize_profile_ref(profile_ref)


def normalize_profile_ref(raw: Any) -> str | None:
    """可选画像引用: None/空 → None; 非字符串 → 400。"""
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise InvalidParamException("profile_ref must be a string")
    return raw.strip() or None


def parse_batch_limit(raw: Any) -> int:
    """批量生成条数: 缺省 10, 夹在 [1, 10]; 非整数 → 400。"""
    if raw is None or raw == "":
        return 10
    if isinstance(raw, (bool, float)):
        raise InvalidParamException("limit must be an integer")
    try:
        return max(1, min(int(raw), 10))
    except (TypeError, ValueError, OverflowError):
        raise InvalidParamException("limit must be an integer") from None


def validate_list_filters(status: Any, advice_type: Any) -> None:
    """列表过滤枚举白名单: 非法值 → 400 (不静默返回空列表)。"""
    if status and status not in {s.value for s in AdviceStatus}:
        raise InvalidParamException(f"invalid status: {status}")
    if advice_type and advice_type not in {t.value for t in AdviceType}:
        raise InvalidParamException(f"invalid advice_type: {advice_type}")
