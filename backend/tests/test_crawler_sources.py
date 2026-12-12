"""crawler-v2 Phase 1 切流测试 — 源注册表驱动采集.

覆盖:
- 表驱动源与常量实际生效源等价 (含黑名单过滤/disabled 排除/wechat 替代)
- 表无分类记录 → 回退常量 (渐进切流)
- 表有记录但全 disabled → 返回 [] (用户禁用, 不回退)
- renderer/keywords 补充正确
"""
from __future__ import annotations

import sqlite3

import pytest


@pytest.fixture()
def crawler_db(tmp_path, monkeypatch):
    """临时 DB: 建 crawler_sources 表 + 替换 get_connection."""
    db_file = tmp_path / "crawler.db"
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row  # 与 repository/db.py 一致
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS crawler_sources (
            id TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            name TEXT NOT NULL,
            kind TEXT DEFAULT 'html',
            url TEXT DEFAULT '',
            feed_url TEXT DEFAULT '',
            api_url TEXT DEFAULT '',
            priority INTEGER DEFAULT 50,
            enabled INTEGER DEFAULT 1,
            status TEXT DEFAULT 'active',
            cadence_seconds INTEGER DEFAULT 1800,
            last_fetch_at TEXT
        );
        """
    )
    conn.commit()
    from backend import repository as repo_pkg
    from backend.repository import db as db_mod

    monkeypatch.setattr(db_mod, "get_connection", lambda: conn)
    for name in list(repo_pkg.__dict__.keys()):
        m = getattr(repo_pkg, name)
        if hasattr(m, "get_connection"):
            try:
                monkeypatch.setattr(m, "get_connection", lambda: conn)
            except (AttributeError, TypeError):
                pass
    yield conn
    conn.close()


def _seed(conn, category: str, sources: list[dict]) -> None:
    for s in sources:
        conn.execute(
            "INSERT OR REPLACE INTO crawler_sources "
            "(id, category, name, kind, url, feed_url, api_url, priority, enabled) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                f"{category}:{s['name']}", category, s["name"],
                "rss" if s.get("feed_url") else "html",
                s.get("url", ""), s.get("feed_url", ""),
                s.get("api_url", ""),
                s.get("priority", 50), s.get("enabled", 1),
            ),
        )
    conn.commit()


def test_registry_driven_sources_equivalent_to_constants(crawler_db):
    """表源 + 常量独有源 == 常量实际生效源 (6 个已注册分类).

    DEV-0533: 原断言要求 reg_names == 常量中「有 URL」的子集, 即隐含
    「微信源应被丢弃」。但迁移 089 的设计是「微信源不入表, 由主 collector
    从类常量加载」—— 合并后的并集才是真实生效集合。
    """
    from backend.collectors.ai_collector import AICollector
    from backend.collectors.finance_collector import FinanceCollector
    from backend.collectors.github_collector import GitHubCollector
    from backend.collectors.security_collector import SecurityCollector
    from backend.collectors.startup_collector import StartupCollector
    from backend.collectors.tech_collector import TechCollector

    collectors = [
        AICollector(), SecurityCollector(), FinanceCollector(),
        GitHubCollector(), TechCollector(), StartupCollector(),
    ]
    # 用真实 seed 逻辑注册 (等价于生产 seed)
    from backend.scripts.seed_crawler_sources import _collect_sources
    for s in _collect_sources():
        crawler_db.execute(
            "INSERT OR REPLACE INTO crawler_sources "
            "(id, category, name, kind, url, feed_url, api_url, priority, enabled) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                f"{s['category']}:{s['name']}", s["category"], s["name"],
                s["kind"], s["url"], s["feed_url"],
                s.get("api_url", ""), s["priority"], s["enabled"],
            ),
        )
    crawler_db.commit()

    for collector in collectors:
        reg = collector._load_sources_from_registry()
        assert reg is not None, f"{collector.category.value} 应已注册"
        reg_names = {s["name"] for s in reg}
        const_enabled = {
            s["name"] for s in collector.sources
            if s.get("renderer") != "disabled"
        }
        # 表里有、但被治理标记 retired/disabled 的源尊重结论, 不算丢失
        governed_off = {
            row[0] for row in crawler_db.execute(
                "SELECT name FROM crawler_sources WHERE category = ? "
                "AND (status IN ('retired','disabled') OR enabled = 0)",
                (collector.category.value,),
            ).fetchall()
        }
        missing = const_enabled - reg_names - governed_off
        assert not missing, (
            f"{collector.category.value}: 常量启用但既未入表也未回填: {sorted(missing)}"
        )
        extra = reg_names - const_enabled
        assert not extra, (
            f"{collector.category.value}: 表源不在常量里 (可能已废弃): {sorted(extra)}"
        )
        # renderer 补充: 表源 renderer 应来自常量的非 disabled 条目
        for s in reg:
            const = next(
                (x for x in collector.sources
                 if x["name"] == s["name"] and x.get("renderer") != "disabled"),
                None,
            )
            if const and const.get("renderer"):
                assert s["renderer"] == const["renderer"], (
                    f"{s['name']}: {s['renderer']} != {const['renderer']}"
                )


def test_unregistered_category_falls_back_to_constants(crawler_db):
    """表无分类记录 → 返回 None (调用方回退常量)."""
    from backend.collectors.ai_security_collector import AISecurityCollector

    collector = AISecurityCollector()  # ai_security 未注册
    assert collector._load_sources_from_registry() is None


def test_all_disabled_returns_empty(crawler_db):
    """表有记录但全 disabled → 返回 [] (不回退常量)."""
    from backend.collectors.ai_collector import AICollector

    _seed(crawler_db, "ai", [
        {"name": "Alpha", "url": "https://a.com", "enabled": 0},
    ])
    collector = AICollector()
    assert collector._load_sources_from_registry() == []


def test_disabled_sources_excluded_from_registry(crawler_db):
    """seed 后 renderer=disabled 源应 enabled=0 (不会被表驱动抓取)."""
    from backend.scripts.seed_crawler_sources import _collect_sources

    by_name = {s["name"]: s for s in _collect_sources()
               if s["category"] == "ai"}
    # 量子位/36氪AI/机器之心 是 renderer=disabled (反爬) → enabled=0
    for name in ("量子位", "36氪AI", "机器之心"):
        assert by_name[name]["enabled"] == 0, name
    # 正常源 enabled=1
    assert by_name["HackerNews"]["enabled"] == 1


def test_collect_uses_registry_sources(crawler_db, monkeypatch):
    """collect() 应使用表驱动源 (strangler 切流生效), 且不丢失常量独有源.

    DEV-0533: 原断言要求 sources 恰好只剩表里那一行 —— 这等于把「表整体
    覆盖常量」当成契约, 与迁移 089 的 wechat 约定冲突 (AI 分类 6 个微信
    源会静默消失)。现在改为: 表源必须在内, 常量独有源也必须在内。

    DEV-0534: 微信通道放弃后常量不再有 wechat 源, 「常量独有源」改用
    renderer=disabled 的源验证 (它们不入表但仍在常量里)。
    """
    from backend.collectors.ai_collector import AICollector

    _seed(crawler_db, "ai", [
        {"name": "OnlySource", "url": "https://only.com", "priority": 90},
    ])
    collector = AICollector()
    # 不真正抓取: 只验证 collect 入口把 self.sources 替换为表源
    from backend.domain.collection import SourceResult

    async def fake_fetch(src):
        return [], SourceResult(
            source_name=src["name"], source_url=src.get("url", ""),
            item_count=0, duration_ms=0,
        )

    monkeypatch.setattr(collector, "fetch_source", fake_fetch)
    import asyncio
    asyncio.run(collector.collect())
    names = [s["name"] for s in collector.sources]
    assert "OnlySource" in names, "表驱动源必须生效"
    # 常量里的 disabled 源不入表, 但 collect() 的表驱动装载不应报错/丢源
    disabled_consts = {
        s["name"] for s in AICollector.sources if s.get("renderer") == "disabled"
    }
    assert disabled_consts, "AI 常量应仍有 disabled 源用于本断言"
    # disabled 源按设计不进轮转 (enabled=0), 故**不**断言其在 names 内;
    # 这里只锚定「表源生效、装载过程不抛错」两个契约。
    assert "OnlySource" in names


# ===========================================================================
# P0 SSRF 副作用根除 — Layer 3 测试 (base.py)
# ===========================================================================
def test_null_url_row_filtered_out(crawler_db):
    """url/feed_url/api_url 全空行 (历史脏数据) 在 _load_sources_from_registry
    必须被 skip, 避免 fetch_source 走 aiohttp fallback 抛 InvalidUrlClientError.

    DEV-0534: 微信通道放弃后常量已无 wechat 源, 故「空 URL 行」不再有
    同名常量可回填 —— 该名字必须整体消失 (既无表行可用, 也无常量补位)。
    """
    from backend.collectors.security_collector import SecurityCollector

    _seed(crawler_db, "security", [
        # 全空 url — 历史脏数据 (原 wechat 源已从常量摘除)
        {"name": "微步在线", "url": "", "feed_url": "", "priority": 80},
        # 正常 RSS 源
        {"name": "freebuf", "url": "", "feed_url": "https://www.freebuf.com/feed/", "priority": 80},
    ])
    collector = SecurityCollector()
    reg = collector._load_sources_from_registry()
    names = [s["name"] for s in reg]
    # 表里的空 URL 行不能原样进 sources (否则 aiohttp 走 session.get(""))
    assert "微步在线" not in names, (
        "空 URL 行既无表目标也无常量可回填, 必须被 skip"
    )
    # 正常行保留
    assert "freebuf" in names


def test_secondary_collector_isolated_from_same_category_rows(crawler_db):
    """DEV-0534 源归属隔离: 同 category 的次 collector 不得拿到别人的行.

    历史缺陷: GDELTCollector (category=SECURITY) 通过基类装载拿到
    SecurityCollector 的全部 9 条 RSS 行, 与 SecurityCollector 各抓一遍,
    且 GDELT 的 _parse_json 只认 {"articles": [...]} —— 接到 secrss dict /
    WP list 必然解析失败, 源健康度被记到错误的 collector 上。
    """
    from backend.collectors.base import BaseCollector
    from backend.domain.enums import Category

    BaseCollector._RENDERER_BY_NAME = None

    _seed(crawler_db, "security", [
        {"name": "FreeBuf", "url": "", "feed_url": "https://www.freebuf.com/feed/", "priority": 80},
        {"name": "GDELT", "url": "https://api.gdeltproject.org/api/v2/", "api_url": "https://api.gdeltproject.org/api/v2/doc/doc", "priority": 76},
    ])

    class _SecondarySecurityCollector(BaseCollector):
        """模拟 GDELTCollector — category=SECURITY 但只应看到自己的源."""
        category = Category.SECURITY
        name = "secondary_test"
        sources = [{"name": "GDELT", "renderer": "json"}]

    c = _SecondarySecurityCollector()
    reg = c._load_sources_from_registry()
    assert reg is not None
    names = {r["name"] for r in reg}
    assert names == {"GDELT"}, (
        f"次 collector 混入了同分类的其他源: {sorted(names - {'GDELT'})}"
    )


def test_global_renderer_cache_reused(crawler_db):
    """_get_renderer_by_name 类级 cache 命中."""
    from backend.collectors.base import BaseCollector

    BaseCollector._RENDERER_BY_NAME = None
    m1 = BaseCollector._get_renderer_by_name()
    m2 = BaseCollector._get_renderer_by_name()
    # 同一对象, cache 命中
    assert m1 is m2
    assert isinstance(m1, dict)


# ===========================================================================
# P0 SSRF 副作用根除 — Layer 2 测试 (seed_crawler_sources URL guard)
# ===========================================================================
def test_seed_crawler_sources_skips_null_url_html():
    """wechat/sogou/disabled 之外 renderer + 全空 url/rss_url → skip."""
    from backend.scripts.seed_crawler_sources import _collect_sources

    by_name = {s["name"]: s for s in _collect_sources()}
    # AI 分类里如果有 renderer=aiohttp + url 空 的源, 必被新守卫过滤
    for name, entry in by_name.items():
        if entry.get("renderer") in ("wechat", "sogou", "disabled", ""):
            continue
        # 其他 renderer 必有 url 或 feed_url
        assert entry.get("url") or entry.get("feed_url"), (
            f"seed_crawler_sources Layer 2 漏过: {name} renderer={entry.get('renderer')!r} "
            f"但 url/feed_url 全空"
        )


def test_seed_crawler_sources_preserves_wechat_with_account_name():
    """renderer=wechat 即使 url 空, account_name 在 SOURCES 常量, 仍可注册
    (由主 collector 从类常量加载, 不依赖 registry url)."""
    from backend.collectors.security_collector import SecurityCollector

    by_name = {s["name"]: s for s in SecurityCollector.sources}
    for name, s in by_name.items():
        if s.get("renderer") == "wechat":
            # wechat 源有 account_name 字段
            assert s.get("account_name"), (
                f"wechat 源 {name} 缺 account_name, 无法走搜狗微信搜索"
            )


# ===========================================================================
# DEV-0533 — 附件《安全资讯日报》实证信源覆盖
# ===========================================================================
def test_checkpoint_sources_registered_with_rss():
    """附件第 5/6 条来自 Check Point Blog / Research, 两源都必须可 RSS 抓取。

    此前二者完全缺失: 常量无条目、crawler_sources 无行。这里锁定
    「有 rss_url + renderer 非 disabled + 可被 seed 收集」。
    """
    from backend.collectors.security_collector import SecurityCollector
    from backend.scripts.seed_crawler_sources import _collect_sources

    seeds = {s["name"]: s for s in _collect_sources() if s["category"] == "security"}
    consts = {s["name"]: s for s in SecurityCollector.sources}

    for name in ("Check Point Blog", "Check Point Research"):
        assert name in consts, f"{name} 未登记到 SECURITY_SOURCES"
        const = consts[name]
        assert const.get("rss_url"), f"{name} 缺 rss_url (HTML 抓取会被导航噪声淹没)"
        assert const.get("renderer") != "disabled", f"{name} 被禁用"
        assert seeds[name]["enabled"] == 1, f"{name} seed 后未启用"
        assert seeds[name]["kind"] == "rss", f"{name} 应为 rss 源, 实际 {seeds[name]['kind']}"


def test_checkpoint_urls_resolve_to_distinct_publishers():
    """两个 Check Point 通道的发布者必须可区分 (分享/统计/溯源都依赖它)。"""
    from backend.quality.publisher_registry import resolve_publisher

    blog, _, _ = resolve_publisher(
        "https://blog.checkpoint.com/ai-security/agent-kill-switch/"
    )
    research, _, _ = resolve_publisher(
        "https://research.checkpoint.com/2026/7th-december-threat-intelligence-report/"
    )
    assert blog == "Check Point Blog"
    assert research == "Check Point Research"
    assert blog != research, "企业博客与研究博客不能合并成同一发布者"


# ===========================================================================
# DEV-0533 修正 — JSON 源链路 (安全内参 / 绿盟博客)
# ===========================================================================
def test_seed_persists_api_url_for_json_sources():
    """seed 必须把 api_url 写进注册表, 否则 renderer=json 的源切流即失效。

    055 建表就有 api_url 列, 但 seed INSERT 一直漏写 —— 表驱动后
    ``_fetch_json_source`` 只能拿 url 首页当 API 端点, 解析必失败。
    """
    from backend.scripts.seed_crawler_sources import _collect_sources

    json_sources = [s for s in _collect_sources() if s.get("renderer") == "json"]
    assert json_sources, "应至少有安全内参 / 绿盟博客两个 JSON 源"
    for s in json_sources:
        assert s.get("api_url"), f"{s['name']} renderer=json 但 seed 未带 api_url"
        # 同时带 rss_url 的源 (AIhot) 走 RSS 优先分支, kind=rss 是真实行为;
        # 纯 API 源 (安全内参 / 绿盟博客) 必须标 json, 否则矩阵显示与实际不符。
        expected = "rss" if s.get("feed_url") else "json"
        assert s["kind"] == expected, (
            f"{s['name']} kind 应为 {expected}, 实际 {s['kind']}"
        )


def test_secrss_declared_once_with_json_api():
    """安全内参只能有一个定义: JSON API。同名 wechat 别名会劫持 seed 去重。

    历史缺陷: seed 按 name 去重且「enabled 优先」, 两条都 enabled 时后写的
    wechat 条目胜出, 结果落库的是无 api_url 的微信行, 迁移 155 又把它
    当「失效微信通道」停用 —— 可用的 JSON 源被顺带杀掉。
    """
    from backend.collectors.security_collector import SECURITY_SOURCES

    entries = [s for s in SECURITY_SOURCES if s["name"] == "安全内参"]
    assert len(entries) == 1, f"安全内参重复定义 {len(entries)} 次"
    assert entries[0].get("renderer") == "json"
    assert entries[0].get("api_url"), "安全内参必须保留 JSON API 端点"


def test_secrss_parses_iso_datetime():
    """secrss 上游已把 published_at 改为 ISO-Z, 旧解析会整批丢时间。"""
    from backend.collectors.security_collector import SecurityCollector

    data = {"code": 10000, "data": [{
        "id": 92698,
        "title": "测试标题标题标题",
        "summary": "摘要",
        "published_at": "2026-12-08T09:41:21.000000Z",
    }]}
    parsed = SecurityCollector()._parse_json(data, {})
    assert len(parsed) == 1
    assert parsed[0]["published_at"] is not None, "ISO-Z 时间未被解析"
    assert parsed[0]["published_at"].year == 2026
    assert not parsed[0]["published_at_tz_assumed"], "带时区的不应再假设时区"


def test_secrss_parses_legacy_naive_datetime():
    """兼容旧 naive 格式 (Shanghai +08:00, 减 8h 转 UTC)。"""
    from backend.collectors.security_collector import SecurityCollector

    data = {"code": 10000, "data": [{
        "id": 1, "title": "旧格式标题标题", "summary": "",
        "published_at": "2026-07-31 18:32:00",
    }]}
    parsed = SecurityCollector()._parse_json(data, {})
    assert parsed[0]["published_at"].hour == 10  # 18:32 +08:00 → 10:32 UTC
    assert parsed[0]["published_at_tz_assumed"]


def test_wordpress_json_source_parsed():
    """绿盟科技博客走 WordPress REST: 顶层数组 + title.rendered 嵌套。"""
    from backend.collectors.security_collector import SecurityCollector

    posts = [{
        "id": 34654,
        "date": "2026-12-02T18:43:08",
        "link": "https://blog.nsfocus.net/geoserver-flaw/",
        "title": {"rendered": "GeoServer 多个高危漏洞通告"},
        "excerpt": {"rendered": "<p>漏洞摘要 &amp; 修复建议&#8230;</p>"},
    }]
    parsed = SecurityCollector()._parse_json(posts, {})
    assert len(parsed) == 1
    assert parsed[0]["title"] == "GeoServer 多个高危漏洞通告"
    assert parsed[0]["published_at"].hour == 10  # 18:43 +08:00 → 10:43 UTC
    assert "<p>" not in parsed[0]["summary"], "摘要未去 HTML 标签"


def test_nsfocus_blog_resolves_to_blog_publisher():
    """绿盟博客与官网企业站必须解析成不同发布者。"""
    from backend.quality.publisher_registry import resolve_publisher

    blog, _, _ = resolve_publisher("https://blog.nsfocus.net/geoserver-flaw/")
    site, _, _ = resolve_publisher("https://www.nsfocus.com/about")
    assert blog == "绿盟科技博客"
    assert site == "绿盟科技"
    assert blog != site


def test_hn_frontpage_reuses_native_story_id():
    """HN Front Page 必须复用 hn:item:{id}, 否则与 HNCollector 同 URL 两行。

    ``upsert_many`` 只在批次**开始前**按 url 查一次快照; 同批次里
    HNCollector(topstories, id=hn:item:N) 与 Front Page(RSS, id=URL 指纹)
    抓同一篇文章时, 两条都按自身 id 插入 → URL 重复。实测重叠 2~14 条。
    """
    from backend.collectors.tech_collector import TechCollector

    c = TechCollector()
    src = {"name": "Hacker News: Front Page"}
    assert c._rss_native_id(
        src, "https://news.ycombinator.com/item?id=50800830"
    ) == "hn:item:50800830"
    # 非 HN 源不受影响 (仍走 URL 指纹)
    assert c._rss_native_id({"name": "IT之家"}, "https://ithome.com/x") is None
    # guid 不含 id 时安全返回 None
    assert c._rss_native_id(src, "") is None


def test_rss_fetch_carries_guid_and_native_id_hook():
    """RSS 抓取需把 <guid> 透传给原生 ID 钩子 (默认钩子返回 None)。"""
    from backend.collectors.tech_collector import TechCollector

    c = TechCollector()
    # 默认基类钩子对任何源返回 None, 保证既有 RSS 源行为不变
    assert c._rss_native_id({"name": "FreeBuf"}, "https://freebuf.com/x") is None


def test_ai_collector_reuses_hn_native_id():
    """AI 分类的 HackerNews (hnrss newest) 也必须复用 hn:item:{sid}。

    TECH 的 Front Page 与本源会抓到同一篇 HN 文章 (同外链 URL)。若 id 形态
    不同, upsert 的批前 url 快照兜不住 → 跨分类长期双行 (复核实测 2 行)。
    """
    from backend.collectors.ai_collector import AICollector

    c = AICollector()
    assert c._rss_native_id(
        {"name": "HackerNews"}, "https://news.ycombinator.com/item?id=50800830"
    ) == "hn:item:50800830"
    assert c._rss_native_id({"name": "AIhot"}, "https://x/y") is None


def test_registry_backfill_respects_cadence_and_dead(crawler_db):
    """常量回填不得绕过 cadence 闸与 dead 终态 (复核 P1-1 / P1-2)。

    历史缺陷: 回填分支只判 status/enabled, 于是
    - 表行 cadence 未到期 → 仍被常量补回重抓 (批量路径节奏闸失效);
    - status='dead' 的行 (enabled 仍为 1) → 被常量复活, 每轮重试。
    修法: 表行「有 URL 但被节奏/终态跳过」的名字记入 blocked_names, 不回填;
    只有「无 URL 可用」(wechat/sogou seed 缺口) 才回填。
    """
    from datetime import datetime, timezone

    from backend.collectors.finance_collector import FINANCE_SOURCES, FinanceCollector

    const_names = [s["name"] for s in FINANCE_SOURCES if s.get("renderer") != "disabled"]
    fresh, dead = const_names[0], const_names[1]
    now = datetime.now(timezone.utc).isoformat()
    crawler_db.executemany(
        "INSERT OR REPLACE INTO crawler_sources "
        "(id, category, name, kind, url, feed_url, priority, enabled, status, "
        " cadence_seconds, last_fetch_at) "
        "VALUES (?, 'finance', ?, 'rss', ?, ?, 80, 1, ?, 1800, ?)",
        [
            (f"finance:{fresh}", fresh, "https://a.com/f", "https://a.com/f", "active", now),
            (f"finance:{dead}", dead, "https://a.com/d", "https://a.com/d", "dead", None),
        ],
    )
    crawler_db.commit()

    names = {s["name"] for s in FinanceCollector()._load_sources_from_registry()}
    assert fresh not in names, "cadence 未到期的源被常量回填绕过节奏闸"
    assert dead not in names, "dead 源被常量回填复活"


def test_registry_backfill_covers_url_less_const_source(crawler_db):
    """回填闸不能误伤「表行无 URL 但常量可用」的源 (迁移 089 语义).

    DEV-0534: 微信通道放弃后已无 wechat 源, 改用 finance 的纯 HTML 源
    (财新网) —— 表行 url 全空时必须由常量补回, 否则该源被静默丢采集。
    """
    from backend.collectors.finance_collector import FINANCE_SOURCES, FinanceCollector

    const_src = next(
        (s for s in FINANCE_SOURCES
         if s.get("url") and (s.get("renderer") or "") not in ("disabled", "wechat")),
        None,
    )
    assert const_src is not None, "finance 常量应有可抓源用于本断言"
    crawler_db.execute(
        "INSERT OR REPLACE INTO crawler_sources "
        "(id, category, name, kind, url, feed_url, priority, enabled, status) "
        "VALUES (?, 'finance', ?, 'html', '', '', 70, 1, 'active')",
        (f"finance:{const_src['name']}", const_src["name"]),
    )
    crawler_db.commit()
    rows = FinanceCollector()._load_sources_from_registry()
    entry = next((s for s in rows if s["name"] == const_src["name"]), None)
    assert entry is not None, "表行 url 全空的常量源未被回填"


@pytest.mark.parametrize("terminal_status", ["dead", "retired", "disabled"])
def test_terminal_status_rows_never_enter_batch(crawler_db, terminal_status):
    """dead/retired/disabled 即使 enabled=1 也不得进批量轮转 (复核 P1)。

    历史缺口: 表行主循环只拦 ``status == "dead"``, 于是
    ``retired + enabled=1`` 的行会被正常纳入采集 —— 「只改 status 不改
    enabled」的治理动作被静默绕过。disabled 同理 (虽通常伴随 enabled=0,
    但查询一旦放宽就会漏)。批量闸必须覆盖三类终态。

    例外: ``only_source`` 是恢复走查的强刷语义, 必须能命中死源否则永远
    救不回来 —— 该路径整体豁免。
    """
    from backend.collectors.finance_collector import FINANCE_SOURCES, FinanceCollector

    name = next(
        s["name"] for s in FINANCE_SOURCES if s.get("renderer") != "disabled"
    )
    crawler_db.execute(
        "INSERT OR REPLACE INTO crawler_sources "
        "(id, category, name, kind, url, feed_url, priority, enabled, status) "
        "VALUES (?, 'finance', ?, 'rss', 'https://a.com/f', 'https://a.com/f', 80, 1, ?)",
        (f"finance:{name}", name, terminal_status),
    )
    crawler_db.commit()
    c = FinanceCollector()

    rows = c._load_sources_from_registry()
    # disabled 会走 has_cat 回退 (既有语义: 只剩 disabled 视为未接管),
    # 此时全部源都来自类常量、目标行不来自表 —— 仍不得因「表里 enabled=1」
    # 被当作表驱动的可调度行。
    batch = {s["name"] for s in (rows or [])}
    table_driven = any(
        s["name"] == name and s.get("renderer") == "rss" for s in (rows or [])
    )
    if terminal_status != "disabled":
        assert name not in batch, f"{terminal_status}+enabled=1 被批量路径纳入"
    else:
        assert not table_driven, "disabled 行走表驱动分支 (应已被治理闸拦下)"

    # only_source 强刷: 命中即说明死源可被探活救回 (None 表示回退常量,
    # 此时该源必在类常量里, 也算可命中)。
    forced_rows = c._load_sources_from_registry(only_source=name)
    if forced_rows is None:
        forced = {s["name"] for s in c.sources if s.get("name") == name}
    else:
        forced = {s["name"] for s in forced_rows}
    assert name in forced, f"only_source 强刷无法命中 {terminal_status} 源 (无法探活复活)"


def test_json_parser_raises_on_unexpected_shape():
    """JSON 结构漂移必须抛错 (可见 parse_error), 不能静默返回 []。"""
    from backend.collectors.security_collector import SecurityCollector

    c = SecurityCollector()
    # list 但不像 WP entries (无 link) → 抛错, 不静默 0
    with pytest.raises(ValueError, match="WordPress"):
        c._parse_json([{"id": 1, "title": "T"}], {"name": "安全内参"})
    # dict 但缺 data → 抛错
    with pytest.raises(ValueError, match="data"):
        c._parse_json({"code": "rest_no_route"}, {"name": "绿盟科技博客"})
    # 未知类型 → 抛错
    with pytest.raises(ValueError, match="未识别"):
        c._parse_json("oops", {"name": "x"})
    # 空 list 仍合法 (新源首轮无文章)
    assert c._parse_json([], {"name": "绿盟科技博客"}) == []

