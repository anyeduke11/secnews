"""6 个 collector 单元测试 (Phase 13 更新)

每个 collector 覆盖两个用例:
  1. ``test_<name>_returns_hotspot_items`` — mock fetch_source 模拟成功抓取,
     验证返回的 items 全部是 HotspotItem、category 与 collector 自身一致。
  2. ``test_<name>_returns_empty_when_sources_fail`` — sources=[] 强制走空,
     验证 items 为空 (Phase 13 硬约束,不再有 fallback)。

外加 ``test_bid_collector_has_30_plus_sources`` 验证招标采集器配置 30+ 源。
``test_github_collector_returns_hotspot_items`` 单独覆盖 GitHub collector。

Phase 13 硬约束 (SPEC §3):
* BaseCollector._fallback() 默认返回 []。
* 6 个 collector 子类均不实现 _fallback()。
* collect() 在 sources=[] / 全部源失败 / items 不足时,**直接**返回 [],
  **不**调任何 fallback,**不**生成合成数据,**不**打 is_fallback=True。
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from backend.collectors.ai_collector import AI_SOURCES, AICollector
from backend.collectors.base import BaseCollector

# DEV-0178: BidCollector 已随标讯剔除移除, 相关用例一并删除
from backend.collectors.finance_collector import (
    FINANCE_SOURCES,
    FinanceCollector,
)
from backend.collectors.github_collector import GitHubCollector
from backend.collectors.security_collector import (
    SECURITY_SOURCES,
    SecurityCollector,
    _filter_blacklist,
)
from backend.collectors.startup_collector import (
    STARTUP_SOURCES,
    StartupCollector,
)
from backend.domain.collection import SourceResult
from backend.domain.enums import Category
from backend.domain.models import HotspotItem


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _make_item(
    id_: str,
    *,
    category: Category = Category.AI,
    title: str = "title",
    source: str = "src",
) -> HotspotItem:
    now = datetime.now(timezone.utc)
    return HotspotItem(
        id=id_,
        title=title,
        source=source,
        url=f"https://real-source.com/{id_}",  # Phase 13: 真实 URL,非 example.com
        category=category,
        published_at=now,
        fetched_at=now,
    )


def _make_fake_fetch(items_per_source: int, category: Category = Category.AI):
    """构造一个 fetch_source 替身:返回固定 items + 成功 SourceResult。

    ``category`` 是 mock 出来的 items 的分类(与调用方 collector 的
    category 一致)——这样 collect() 透传下来的 items 才能匹配该分类。
    """
    async def fake_fetch(source: dict):
        items = [
            _make_item(
                f"{source['name']}_{i}",
                category=category,
                title=f"{source['name']} item {i}",
                source=source["name"],
            )
            for i in range(items_per_source)
        ]
        return items, SourceResult(
            source_name=source["name"],
            source_url=source["url"],
            item_count=items_per_source,
            duration_ms=10,
        )
    return fake_fetch


# ===========================================================================
# AICollector
# ===========================================================================
@pytest.mark.asyncio
async def test_ai_collector_returns_hotspot_items(monkeypatch):
    c = AICollector()
    # mock fetch_source,模拟成功抓取
    monkeypatch.setattr(c, "fetch_source", _make_fake_fetch(items_per_source=3))

    items = await c.collect()
    assert len(items) > 0
    assert all(isinstance(it, HotspotItem) for it in items)
    assert all(it.category is Category.AI for it in items)
    # 成功抓取路径下不应是 fallback
    assert not any(it.is_fallback for it in items)


@pytest.mark.asyncio
async def test_ai_collector_returns_empty_when_sources_fail(monkeypatch):
    """Phase 13: sources=[] → collect() 返回 [],不调 _fallback()。"""
    c = AICollector()
    # 强制 sources=[] 走空
    monkeypatch.setattr(c, "sources", [])
    # P1 切流: 禁用源注册表驱动 (本测试只测常量路径)
    monkeypatch.setattr(c, "_load_sources_from_registry", lambda **_: None)

    items = await c.collect()
    assert items == [], (
        "Phase 13 硬约束 (SPEC §3): sources=[] 时 collect() 必须返回 [],"
        f"但 {c.__class__.__name__}.collect() 返回 {len(items)} 条合成数据"
    )


# ===========================================================================
# SecurityCollector
# ===========================================================================
@pytest.mark.asyncio
async def test_security_collector_returns_hotspot_items(monkeypatch):
    c = SecurityCollector()
    monkeypatch.setattr(
        c, "fetch_source",
        _make_fake_fetch(items_per_source=3, category=Category.SECURITY),
    )

    items = await c.collect()
    assert len(items) > 0
    assert all(isinstance(it, HotspotItem) for it in items)
    assert all(it.category is Category.SECURITY for it in items)
    assert not any(it.is_fallback for it in items)


def test_security_collector_disabled_only_registry_falls_back_to_constants():
    """仅 disabled 待激活源的分类不构成注册表接管 — 仍回退类常量。

    回归锚定 (数据源治理 T4 收口, 2026-09-26): migration 121 落库 YouTube
    ×2 (category=security, enabled=0, status='disabled') 后, 新装库 has_cat
    命中而 enabled 行为 0, _load_sources_from_registry 返回 [] 阻断常量
    回退 → security/gdelt 采集死 (全量回归 2 failed 实锤)。修复 = has_cat
    排除 status='disabled'。本测试锚定: 待激活源存在时回退常量 (None),
    激活后注册表接管语义照常 (非 None 且含该源); 用户全禁用 → [] 契约
    不受影响 (PATCH toggle 只改 enabled 不改 status, 行仍非 disabled)。
    """
    from backend.repository.db import get_connection

    conn = get_connection()
    conn.execute(
        "INSERT OR IGNORE INTO crawler_sources"
        " (id, category, name, kind, url, feed_url, enabled, status)"
        " VALUES ('security:Anchor (YouTube)', 'security', 'Anchor (YouTube)',"
        " 'rss', 'https://example.com/a', 'https://example.com/a', 0, 'disabled')"
    )
    conn.execute(
        "INSERT OR IGNORE INTO crawler_sources"
        " (id, category, name, kind, url, feed_url, enabled, status)"
        " VALUES ('security:Beta (YouTube)', 'security', 'Beta (YouTube)',"
        " 'rss', 'https://example.com/b', 'https://example.com/b', 0, 'disabled')"
    )

    c = SecurityCollector()
    # 仅 disabled 待激活源 → 未接管, 回退类常量 (此前此处置返回 [] 即 bug)
    assert c._load_sources_from_registry() is None

    # 激活其一 → 注册表接管照常 (last_fetch_at 为空 = cadence 到期, 必进列表)
    conn.execute(
        "UPDATE crawler_sources SET enabled = 1, status = 'active'"
        " WHERE id = 'security:Anchor (YouTube)'"
    )
    registry = c._load_sources_from_registry()
    assert registry is not None
    assert any(s["name"] == "Anchor (YouTube)" for s in registry)


@pytest.mark.asyncio
async def test_security_collector_returns_empty_when_sources_fail(monkeypatch):
    """Phase 13: sources=[] → collect() 返回 [],不调 _fallback()。"""
    c = SecurityCollector()
    monkeypatch.setattr(c, "sources", [])
    # P1 切流: 禁用源注册表驱动 (本测试只测常量路径)
    monkeypatch.setattr(c, "_load_sources_from_registry", lambda **_: None)

    items = await c.collect()
    assert items == [], (
        "Phase 13 硬约束 (SPEC §3): sources=[] 时 collect() 必须返回 []"
    )


# ===========================================================================
# FinanceCollector
# ===========================================================================
@pytest.mark.asyncio
async def test_finance_collector_returns_hotspot_items(monkeypatch):
    c = FinanceCollector()
    monkeypatch.setattr(
        c, "fetch_source",
        _make_fake_fetch(items_per_source=3, category=Category.FINANCE),
    )

    items = await c.collect()
    assert len(items) > 0
    assert all(isinstance(it, HotspotItem) for it in items)
    assert all(it.category is Category.FINANCE for it in items)
    assert not any(it.is_fallback for it in items)


@pytest.mark.asyncio
async def test_finance_collector_returns_empty_when_sources_fail(monkeypatch):
    """Phase 13: sources=[] → collect() 返回 [],不调 _fallback()。"""
    c = FinanceCollector()
    monkeypatch.setattr(c, "sources", [])
    # P1 切流: 禁用源注册表驱动 (本测试只测常量路径)
    monkeypatch.setattr(c, "_load_sources_from_registry", lambda **_: None)

    items = await c.collect()
    assert items == [], (
        "Phase 13 硬约束 (SPEC §3): sources=[] 时 collect() 必须返回 []"
    )


# ===========================================================================
# StartupCollector
# ===========================================================================
@pytest.mark.asyncio
async def test_startup_collector_returns_hotspot_items(monkeypatch):
    c = StartupCollector()
    monkeypatch.setattr(
        c, "fetch_source",
        _make_fake_fetch(items_per_source=3, category=Category.STARTUP),
    )

    items = await c.collect()
    assert len(items) > 0
    assert all(isinstance(it, HotspotItem) for it in items)
    assert all(it.category is Category.STARTUP for it in items)
    assert not any(it.is_fallback for it in items)


@pytest.mark.asyncio
async def test_startup_collector_returns_empty_when_sources_fail(monkeypatch):
    """Phase 13: sources=[] → collect() 返回 [],不调 _fallback()。"""
    c = StartupCollector()
    monkeypatch.setattr(c, "sources", [])
    # P1 切流: 禁用源注册表驱动 (本测试只测常量路径)
    monkeypatch.setattr(c, "_load_sources_from_registry", lambda **_: None)

    items = await c.collect()
    assert items == [], (
        "Phase 13 硬约束 (SPEC §3): sources=[] 时 collect() 必须返回 []"
    )


# ===========================================================================
# BidCollector — DEV-0178: 已随标讯剔除移除 (用例一并删除)
# ===========================================================================
# ===========================================================================
# GitHubCollector
# ===========================================================================
@pytest.mark.asyncio
async def test_github_collector_returns_hotspot_items(monkeypatch):
    c = GitHubCollector()
    monkeypatch.setattr(
        c, "fetch_source",
        _make_fake_fetch(items_per_source=3, category=Category.GITHUB),
    )

    items = await c.collect()
    assert len(items) > 0
    assert all(isinstance(it, HotspotItem) for it in items)
    assert all(it.category is Category.GITHUB for it in items)
    assert not any(it.is_fallback for it in items)


@pytest.mark.asyncio
async def test_github_collector_returns_empty_when_sources_fail(monkeypatch):
    """Phase 13: sources=[] → collect() 返回 [],不调 _fallback()。"""
    c = GitHubCollector()
    monkeypatch.setattr(c, "sources", [])
    # P1 切流: 禁用源注册表驱动 (本测试只测常量路径)
    monkeypatch.setattr(c, "_load_sources_from_registry", lambda **_: None)

    items = await c.collect()
    assert items == [], (
        "Phase 13 硬约束 (SPEC §3): sources=[] 时 collect() 必须返回 []"
    )


# ---------------------------------------------------------------------------
# 招标采集器检查 — DEV-0178: 已随标讯剔除移除
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 其它 collector 的 sources 数量 sanity check
# ---------------------------------------------------------------------------
def test_other_collectors_have_sources():
    """AI / Security / Finance / Startup / GitHub 各自至少 4 个源。"""
    assert len(AICollector().sources) >= 4
    assert len(SecurityCollector().sources) >= 4
    assert len(FinanceCollector().sources) >= 4
    assert len(StartupCollector().sources) >= 4
    # sanity: AI_SOURCES / SECURITY_SOURCES / FINANCE_SOURCES / STARTUP_SOURCES
    # 与 instance.sources 数量一致
    # 注: SecurityCollector 应用了 SOURCE_BLACKLIST 过滤,
    # 所以 instance.sources 可能 < SECURITY_SOURCES(临时黑名单)
    assert len(AICollector().sources) == len(AI_SOURCES)
    assert len(SecurityCollector().sources) == len(_filter_blacklist(SECURITY_SOURCES))
    assert len(FinanceCollector().sources) == len(FINANCE_SOURCES)
    assert len(StartupCollector().sources) == len(STARTUP_SOURCES)


# ---------------------------------------------------------------------------
# Phase 26: 小互AI RSS 源 sanity (rss_url 路由 + domain 注册)
# ---------------------------------------------------------------------------
def test_phase26_xiaohu_rss_source_in_ai():
    """Phase 26: 小互AI 走 RSS 路由 (rss_url 字段),自动触发 _fetch_rss。"""
    src = next(
        (s for s in AI_SOURCES if s.get("name") == "小互AI"),
        None,
    )
    assert src is not None, "小互AI 不在 AI_SOURCES"
    assert src.get("rss_url") == "https://best.xiaohu.ai/rss.xml"
    # 不应使用 html renderer (走 RSS 路径)
    assert src.get("renderer") in (None, "aiohttp")


def test_phase26_xiaohu_in_publisher_registry():
    """Phase 26: best.xiaohu.ai 域名必须在 PUBLISHER_REGISTRY,避免 author_unknown。"""
    from backend.quality.publisher_registry import PUBLISHER_REGISTRY, resolve_publisher
    registry_map = dict(PUBLISHER_REGISTRY)
    assert "best.xiaohu.ai" in registry_map
    assert registry_map["best.xiaohu.ai"] == "小互AI"

    # resolve_publisher 应能识别
    canonical, is_match, _ = resolve_publisher(
        "https://best.xiaohu.ai/article/cloudflare-workers-cache/",
        "小互AI",
    )
    assert is_match is True
    assert canonical == "小互AI"


# ---------------------------------------------------------------------------
# Phase 27 (2026-07-28): AGI Hunt RSS 源 sanity (rss_url 路由 + domain 注册)
# ---------------------------------------------------------------------------
def test_phase27_agihunt_rss_source_in_ai():
    """Phase 27: AGI Hunt 走 RSS 路由 (rss_url 字段),自动触发 _fetch_rss。

    站点首页是 SPA 壳, HTML 抓取只能拿到 SSR 副本; RSS /feed.xml
    提供完整 <item> 列表, 走 Phase 22 RSS 路径避开 React 渲染依赖。
    """
    src = next(
        (s for s in AI_SOURCES if s.get("name") == "AGI Hunt"),
        None,
    )
    assert src is not None, "AGI Hunt 不在 AI_SOURCES"
    assert src.get("url") == "https://agihunt.info/"
    assert src.get("rss_url") == "https://agihunt.info/feed.xml"
    # 不应使用 json / crawl4ai renderer (走 RSS 路径)
    assert src.get("renderer") in (None, "aiohttp")
    # score 字段
    assert isinstance(src.get("score"), int)
    assert 70 <= src["score"] <= 90


def test_phase27_agihunt_in_publisher_registry():
    """Phase 27: agihunt.info 域名必须在 PUBLISHER_REGISTRY,避免 author_unknown。"""
    from backend.quality.publisher_registry import (
        ALIASES,
        PUBLISHER_REGISTRY,
        resolve_publisher,
    )
    registry_map = dict(PUBLISHER_REGISTRY)
    assert "agihunt.info" in registry_map
    assert registry_map["agihunt.info"] == "AGI Hunt"

    # resolve_publisher 应能识别 agihunt.info 的 URL
    canonical, is_match, _ = resolve_publisher(
        "https://agihunt.info/p/19fa858b200748e65e39b5c1273",
        "AGI Hunt",
    )
    assert is_match is True
    assert canonical == "AGI Hunt"

    # 别名 (agihunt / agi hunt / agi_hunt) 也应能匹配
    for alias in ("agihunt", "agi hunt", "agi_hunt", "AGI Hunt"):
        canonical2, is_match2, _ = resolve_publisher(
            "https://agihunt.info/p/some-id",
            alias,
        )
        assert is_match2 is True, f"alias={alias!r} should match"
        assert canonical2 == "AGI Hunt"

    # 也应在 ALIASES 中有映射
    assert ALIASES.get("agihunt") == "AGI Hunt"
    assert ALIASES.get("agi hunt") == "AGI Hunt"


def test_phase27_agihunt_ai_sources_count():
    """AI_SOURCES 现为 7 个 (DEV-0534: 6 个微信源摘除后的真实可用源)。

    沿革: v0.3.0 曾从 7 扩到 13 (含 6 个 renderer=wechat 公众号源);
    搜狗微信通道放弃后这 6 个源整体摘出 —— 13 → 7。断言改为
    「数量 == 常量去重数」+「微信源为 0」, 避免再被硬编码数字卡住。
    """
    names = {s["name"] for s in AI_SOURCES}
    assert "AGI Hunt" in names
    assert not [s for s in AI_SOURCES if s.get("renderer") == "wechat"]
    assert len(AICollector().sources) == len(AI_SOURCES) == 7


# ---------------------------------------------------------------------------
# 所有 6 个 collector 都继承自 BaseCollector
# ---------------------------------------------------------------------------
def test_all_collectors_inherit_base():
    """6 个 collector 都应继承 BaseCollector。"""
    assert issubclass(AICollector, BaseCollector)
    assert issubclass(SecurityCollector, BaseCollector)
    assert issubclass(FinanceCollector, BaseCollector)
    assert issubclass(StartupCollector, BaseCollector)
    # DEV-0178: BidCollector 已移除
    assert issubclass(GitHubCollector, BaseCollector)


# ---------------------------------------------------------------------------
# Phase 13 硬约束: 6 个 collector 均不实现 _fallback
# ---------------------------------------------------------------------------
def test_collectors_do_not_implement_fallback():
    """Phase 13 硬约束 (SPEC §3.3.1): 6 个 collector 的 _fallback 必须继承
    BaseCollector 的默认实现 (返回 [])。子类不得重写。

    验证方法: 检查 cls.__dict__ 中**没有** '_fallback'。
    """
    for cls in (AICollector, SecurityCollector, FinanceCollector,
                StartupCollector, GitHubCollector):
        assert "_fallback" not in cls.__dict__, (
            f"{cls.__name__} 重写了 _fallback(),违反 Phase 13 硬约束。"
            f"删除该方法,BaseCollector 默认 _fallback() 已返回 []。"
        )
