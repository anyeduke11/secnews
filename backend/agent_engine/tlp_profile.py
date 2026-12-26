"""FR-10 P1-5: profile.tlp_preference → 出站默认 TLP 偏好（单一读取点）。

读取组织画像（活跃优先，否则任一）的 ``tlp_preference``；无画像/字段空/
未知值一律返回 None（由 outbound 回退 AMBER），不因画像数据缺失阻塞调用。
"""
from __future__ import annotations

from backend.agent_engine import outbound


def _validate(raw: object) -> str | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return outbound.normalize_tlp(raw)
    except ValueError:
        return None


def profile_tlp_preference(profile_ref: str | None = None) -> str | None:
    """按 profile_ref 或当前活跃画像返回规范化 TLP 偏好；失败返回 None。"""
    try:
        from backend.repository.org_profile_repo import OrgProfileRepository

        repo = OrgProfileRepository()
        row = None
        if profile_ref:
            row = repo.get(profile_ref)
        else:
            # 仅 active 画像参与（归档画像不应影响出站默认分级）；按创建时间倒序取最新。
            rows = repo.list_profiles(status="active") or []
            if rows:
                row = rows[0]
        if row is None:
            return None
        try:
            raw = row["tlp_preference"]
        except (KeyError, IndexError, TypeError):
            raw = getattr(row, "tlp_preference", None)
        return _validate(raw)
    except Exception:
        return None


__all__ = ["profile_tlp_preference"]
