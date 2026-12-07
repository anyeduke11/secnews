"""v1.7 Phase 6 Task 6.2 — Feature flag service 测试。

D-6 (DEV-0516) 配置单轨后重写: Settings 仅剩 ``feature_mcp`` 一个
``feature_*`` 字段 (8 个路由开关转无条件注册 + 3 个零消费死字段删除),
本文件同时充当单轨守卫 —— 已删字段不得复活。

覆盖:
- ``is_enabled`` 对唯一存活字段 (mcp) 的基础读取
- 已删 flag / 未知 flag → ``False`` (hasattr 守卫 fail-safe)
- ``enabled_names`` 默认枚举
- ``enable`` / ``disable`` 运行时切换 (in-memory)
- 单轨守卫: feature_* 字段只剩 mcp + 4 个预留死字段不得复活
"""
import pytest

import backend.config as config_mod
from backend.services.feature_flag_service import (
    disable,
    enable,
    enabled_names,
    is_enabled,
)

# D-6 删除的全部 flag 名 (8 路由开关 + 3 死字段)
DELETED_FLAGS = (
    "tag", "auto_extract", "annotation", "unified_search", "tech_stack",
    "review", "recommendation", "digest",
    "alert", "personalization", "source_health",
)


@pytest.fixture(autouse=True)
def _restore_flags():
    """每个测试结束后恢复 Settings, 防止单例污染."""
    original = {
        k: getattr(config_mod.config, k)
        for k in dir(config_mod.config)
        if k.startswith("feature_") and not k.startswith("feature__")
    }
    yield
    for k, v in original.items():
        setattr(config_mod.config, k, v)


def test_is_enabled_true():
    """feature_mcp 默认 True (单轨后唯一存活的 feature_* 字段)."""
    assert is_enabled("mcp") is True


def test_is_enabled_unknown_returns_false():
    """未知 flag 应返回 False 而非抛 AttributeError."""
    assert is_enabled("nonexistent_feature") is False


def test_is_enabled_deleted_single_track_flags():
    """D-6 已删的 11 个 flag: is_enabled 恒 False (hasattr 守卫 fail-safe)."""
    for flag in DELETED_FLAGS:
        assert is_enabled(flag) is False, f"{flag} 应随 D-6 单轨删除"


def test_is_enabled_logs_warning_for_unknown(monkeypatch):
    """未知 flag 触发 warning 日志 (可观测性)."""
    from backend.services.feature_flag_service import logger
    warnings: list = []
    # loguru lazy 格式化: msg 是模板串, flag 名在 *args — 两者都要收集
    monkeypatch.setattr(logger, "warning", lambda msg, *a: warnings.append(f"{msg} {a}"))
    is_enabled("totally_made_up")
    assert any("totally_made_up" in w for w in warnings)


def test_disable_changes_flag():
    """disable 把 mcp flag 切到 False (运行时内存状态)."""
    disable("mcp")
    assert is_enabled("mcp") is False


def test_enable_changes_flag():
    """enable 把 mcp flag 切到 True (运行时内存状态)."""
    disable("mcp")
    enable("mcp")
    assert is_enabled("mcp") is True


def test_disable_unknown_returns_false():
    """disable 对已删/未知 flag fail-soft, 返回 False 不抛异常."""
    assert disable("tag") is False
    assert disable("totally_made_up") is False


def test_enable_unknown_returns_false():
    """enable 对已删/未知 flag fail-soft, 返回 False 不抛异常."""
    assert enable("review") is False
    assert enable("totally_made_up") is False


def test_disable_then_enable_round_trip():
    """disable → enable 应恢复原值 (True for mcp)."""
    disable("mcp")
    assert is_enabled("mcp") is False
    enable("mcp")
    assert is_enabled("mcp") is True


def test_enabled_names_default():
    """默认 enabled_names = ["mcp"]; 已删字段不得出现在列表."""
    names = enabled_names()
    assert "mcp" in names
    for flag in DELETED_FLAGS:
        assert flag not in names, f"{flag} 应随 D-6 单轨删除"
    assert "agent" not in names  # v1.7 Phase 5 已删除


def test_enabled_names_with_explicit_list():
    """候选列表只保留启用且存在的 flag (已删 flag 自动过滤)."""
    assert enabled_names(["mcp", "tag", "nonexistent"]) == ["mcp"]
    disable("mcp")
    assert enabled_names(["mcp", "tag"]) == []


def test_config_single_track_guard():
    """D-6 守卫: Settings 的 feature_* 字段只剩 feature_mcp, 死字段不得复活."""
    config = config_mod.config
    survivors = [k for k in dir(config) if k.startswith("feature_")]
    assert survivors == ["feature_mcp"]
    for dead in (
        "collect_timeout_seconds", "collect_single_source_timeout",
        "quality_url_check_enabled", "quality_url_check_interval_seconds",
    ):
        assert not hasattr(config, dead), f"{dead} 是 D-6 已删预留死字段"


def test_mcp_double_switch_contract():
    """feature_mcp 双开关契约 (AGENTS.md「开关源」): server 本体受本字段,
    /api/mcp/* 调试路由受 extensions gate — 两者独立, 勿并入 TOML."""
    assert is_enabled("mcp") is True
    from backend.api.mcp_config import is_mcp_enabled  # noqa: F401 可导入即契约在
