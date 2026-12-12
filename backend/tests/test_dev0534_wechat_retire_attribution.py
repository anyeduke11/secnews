"""DEV-0534 守卫测试 — 微信通道退役 / has_cat 矛盾态 / 源归属隔离 / HN 归属裁决.

四类不变量:

A. 微信通道放弃 — 常量无 wechat 源 / 抓取入口已删 / 退役桩不发请求 / 迁移 157
B. has_cat 矛盾态 — disabled+enabled=1 不再回退常量复活
C. 源归属隔离 — 同 category 多 collector 各抓各的, 手工源不误删
D. 跨 collector 归属裁决 — HN 三链路确定性归属, 与抓取顺序无关
"""
from __future__ import annotations

import asyncio
import sqlite3

import pytest

from backend.collectors.attribution import (
    CATEGORY_PRIORITY,
    resolve_attribution,
)
from backend.domain.enums import Category
from backend.domain.models import HotspotItem


# ===========================================================================
# A. 微信通道放弃
# ===========================================================================
def test_no_wechat_sources_in_any_collector_constant():
    """所有 collector 的 sources 常量都不应再出现 renderer=wechat。"""
    from backend.collectors.source_index import iter_collector_classes

    offenders: dict[str, list[str]] = {}
    for mod_name, cls_name, obj in iter_collector_classes():
        wechat = [
            s.get("name") for s in (getattr(obj, "sources", None) or [])
            if s.get("renderer") == "wechat"
        ]
        if wechat:
            offenders[f"{mod_name}.{cls_name}"] = wechat
    assert not offenders, f"仍有 wechat 源未摘除: {offenders}"


def test_wechat_fetch_entrypoints_removed():
    """抓取入口必须整体删除 (不是留桩) —— 防止残留代码被误接回。"""
    from backend.collectors.base import BaseCollector

    assert not hasattr(BaseCollector, "_fetch_wechat_source")
    assert not hasattr(BaseCollector, "_fetch_sogou_source")


def test_sogou_search_retired_stubs_make_no_request():
    """退役桩: 调用只返回 None/[] 且不发网络请求, 不抛异常。"""
    from backend.collectors import sogou_search

    assert asyncio.run(sogou_search.fetch_weixin_html("微步在线")) is None
    assert asyncio.run(sogou_search.fetch_sogou_html("site:qihoo.com 漏洞")) is None
    assert asyncio.run(sogou_search.search_sogou("微步在线")) == []


def test_sogou_parser_still_available_for_revival():
    """解析器保留 (复活通道时复用), 且仍可调用。"""
    from backend.collectors.sogou_search import (
        parse_sogou_weixin_html,
        parse_wechat_articles_html,
    )

    assert callable(parse_sogou_weixin_html)
    assert callable(parse_wechat_articles_html)


_MIGRATION_157 = (
    __file__.rsplit("backend/tests/", 1)[0]
    + "backend/repository/migrations/157_retire_wechat_channel_residuals.sql"
)


@pytest.fixture()
def crawler_src_db(tmp_path):
    """最小 crawler_sources 表 (含迁移 157 用到的 media_kind/notes/updated_at)."""
    conn = sqlite3.connect(str(tmp_path / "src.db"))
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE crawler_sources (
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
            media_kind TEXT DEFAULT 'web',
            notes TEXT,
            updated_at TEXT
        );
        """
    )
    conn.commit()
    yield conn
    conn.close()


def _run_migration(conn, path=_MIGRATION_157) -> None:
    conn.executescript(open(path, encoding="utf-8").read())
    conn.commit()


def test_migration_157_stops_finance_wechat_rows(crawler_src_db):
    """财务分类残留的 5 个 wechat 行 (迁移 155 未覆盖) 必须被停用。"""
    for name in ("华尔街见闻", "券商中国", "中国基金报", "第一财经", "雪球"):
        crawler_src_db.execute(
            "INSERT INTO crawler_sources (id, category, name, enabled, status) "
            "VALUES (?, 'finance', ?, 1, 'active')",
            (f"finance:wechat:{name}", name),
        )
    crawler_src_db.commit()

    _run_migration(crawler_src_db)

    rows = crawler_src_db.execute(
        "SELECT name, enabled, status, media_kind FROM crawler_sources "
        "WHERE category='finance'"
    ).fetchall()
    assert len(rows) == 5
    for r in rows:
        assert r["enabled"] == 0, f"{r['name']} 仍启用"
        assert r["status"] == "disabled", f"{r['name']} status={r['status']}"
        assert r["media_kind"] == "wechat"


def test_migration_157_is_idempotent(crawler_src_db):
    """重复执行: 目标状态不变, notes 不重复堆文案。"""
    crawler_src_db.execute(
        "INSERT INTO crawler_sources (id, category, name, enabled, status) "
        "VALUES ('finance:x', 'finance', '雪球', 1, 'active')"
    )
    crawler_src_db.execute(
        "INSERT INTO crawler_sources (id, category, name, enabled, status) "
        "VALUES ('x:sogou', 'security', '微步在线(搜狗)', 1, 'active')"
    )
    crawler_src_db.commit()
    _run_migration(crawler_src_db)
    first = {
        r["id"]: (r["notes"] or "")
        for r in crawler_src_db.execute("SELECT id, notes FROM crawler_sources")
    }
    _run_migration(crawler_src_db)
    _run_migration(crawler_src_db)
    second = {
        r["id"]: (r["notes"] or "")
        for r in crawler_src_db.execute("SELECT id, notes FROM crawler_sources")
    }
    assert first == second, "迁移 157 notes 不幂等"
    sogou = crawler_src_db.execute(
        "SELECT status, enabled, media_kind FROM crawler_sources WHERE id='x:sogou'"
    ).fetchone()
    assert (sogou["status"], sogou["enabled"], sogou["media_kind"]) == (
        "retired", 0, "wechat",
    )


def test_migration_157_leaves_unrelated_sources_untouched(crawler_src_db):
    """非名单源不得被误停 (按 name 批量时必须确认名单精确)。"""
    crawler_src_db.execute(
        "INSERT INTO crawler_sources (id, category, name, enabled, status) "
        "VALUES ('security:freebuf', 'security', 'FreeBuf', 1, 'active')"
    )
    crawler_src_db.commit()
    _run_migration(crawler_src_db)
    row = crawler_src_db.execute(
        "SELECT enabled, status, media_kind FROM crawler_sources WHERE id='security:freebuf'"
    ).fetchone()
    assert (row["enabled"], row["status"], row["media_kind"]) == (1, "active", "web")


# ===========================================================================
# B. has_cat 矛盾态
# ===========================================================================
@pytest.fixture()
def registry_db(tmp_path, monkeypatch):
    """临时 crawler_sources (与 test_crawler_sources 同款精简 schema)。"""
    conn = sqlite3.connect(str(tmp_path / "registry.db"))
    conn.row_factory = sqlite3.Row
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


def test_disabled_but_enabled_row_does_not_revive_constants(registry_db):
    """矛盾态 status=disabled + enabled=1 不得让类常量回填复活.

    历史缺陷: has_cat 用 ``status IS NULL OR status != 'disabled'`` 判定
    "分类已注册", 矛盾态会被判否 → 回退常量 → 常量同名源被重新采集。
    这里用**真实常量名** (TheHackerNews) 做矛盾态: 它被治理为 disabled,
    但 enabled 仍为 1。修复后必须既不回退常量整体, 也不把该名字采回来。
    """
    from backend.collectors.security_collector import SecurityCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, feed_url, "
        "                              priority, enabled, status) "
        "VALUES ('security:TheHackerNews', 'security', 'TheHackerNews', 'rss', "
        "        'https://thehackernews.com/', "
        "        'https://thehackernews.com/feeds/posts/default', 82, 1, 'disabled')"
    )
    registry_db.commit()
    reg = SecurityCollector()._load_sources_from_registry()

    assert reg is not None, "矛盾态不应触发「未注册 → 回退常量」"
    names = {s["name"] for s in reg}
    assert "TheHackerNews" not in names, (
        "已治理为 disabled 的源被常量回填复活 (潜伏缺陷复现)"
    )
    # 常量里剩下的健康源 (安全客/FreeBuf 等) 仍应在轮转中
    assert "安全客" in names


def test_only_disabled_zero_enabled_still_falls_back_to_constants(registry_db):
    """迁移 121 语义保持: 只剩 disabled+enabled=0 行 → 回退常量 (不整类死)。"""
    from backend.collectors.security_collector import SecurityCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, enabled, status) "
        "VALUES ('security:yt', 'security', 'Anchor (YouTube)', 'rss', "
        "        'https://example.com/a', 0, 'disabled')"
    )
    registry_db.commit()
    assert SecurityCollector()._load_sources_from_registry() is None


def test_user_disable_all_still_returns_empty(registry_db):
    """用户 PATCH 全禁用 (enabled=0 但 status=active) → [] 契约。"""
    from backend.collectors.security_collector import SecurityCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, enabled, status) "
        "VALUES ('security:u1', 'security', 'User1', 'html', 'https://a.com/', 0, 'active')"
    )
    registry_db.commit()
    assert SecurityCollector()._load_sources_from_registry() == []


# ===========================================================================
# C. 源归属隔离 (同 category 多 collector)
# ===========================================================================
def test_gdelt_does_not_fetch_security_collector_rows(registry_db):
    """GDELTCollector 只能拿到自己的 GDELT 行, 不得重抓 security 的 RSS。"""
    from backend.collectors.gdelt_collector import GDELTCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, feed_url, priority, enabled) "
        "VALUES ('security:FreeBuf', 'security', 'FreeBuf', 'rss', '', "
        "        'https://www.freebuf.com/feed/', 80, 1)"
    )
    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, api_url, priority, enabled) "
        "VALUES ('security:GDELT', 'security', 'GDELT', 'json', "
        "        'https://api.gdeltproject.org/api/v2/', "
        "        'https://api.gdeltproject.org/api/v2/doc/doc', 76, 1)"
    )
    registry_db.commit()

    reg = GDELTCollector()._load_sources_from_registry()
    names = {s["name"] for s in reg}
    assert names == {"GDELT"}, (
        f"GDELT 混入了兄弟 collector 的源: {sorted(names - {'GDELT'})}"
    )


def test_each_tech_collector_only_gets_its_own(registry_db):
    """TECH 5 个 collector (Tech/HN/Reddit/Telegram/OSSInsight) 各拿各的。"""
    from backend.collectors.hn_collector import HNCollector
    from backend.collectors.ossinsight_collector import OSSInsightCollector
    from backend.collectors.reddit_collector import RedditCollector
    from backend.collectors.tech_collector import TechCollector
    from backend.collectors.telegram_collector import TelegramCollector

    rows = [
        ("IT之家", "html", "https://www.ithome.com/list/"),
        ("HackerNews", "json", "https://hacker-news.firebaseio.com/v0/"),
        ("Reddit", "json", "https://www.reddit.com/r/security.json"),
        ("Telegram", "html", "https://t.me/s/somechannel"),
        ("OSSInsight", "json", "https://api.ossinsight.io/v1/"),
    ]
    for name, kind, url in rows:
        registry_db.execute(
            "INSERT INTO crawler_sources (id, category, name, kind, url, priority, enabled) "
            "VALUES (?, 'tech', ?, ?, ?, 70, 1)",
            (f"tech:{name}", name, kind, url),
        )
    registry_db.commit()

    # 每个 collector 自己的常量名 (可能不止一个: TechCollector 还有
    # "Hacker News: Front Page"); 断言 = 不能拿到**别的** collector 的表行。
    expected_own = {
        TechCollector: {"IT之家", "Hacker News: Front Page"},
        HNCollector: {"HackerNews"},
        RedditCollector: {"Reddit"},
        TelegramCollector: {"Telegram"},
        OSSInsightCollector: {"OSSInsight"},
    }
    all_rows = {name for name, _, _ in rows}
    for cls, own in expected_own.items():
        names = {s["name"] for s in cls()._load_sources_from_registry()}
        foreign = names & (all_rows - own)
        assert not foreign, f"{cls.__name__} 拿到了别的 collector 的源: {sorted(foreign)}"


def test_manual_source_owned_by_no_one_still_loaded(registry_db):
    """用户手工加的源 (不在任何常量) 必须继续被主 collector 采纳。"""
    from backend.collectors.tech_collector import TechCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, priority, enabled) "
        "VALUES ('tech:MyFeed', 'tech', 'MyFeed', 'html', 'https://myfeed.example/', 60, 1)"
    )
    registry_db.commit()
    names = {s["name"] for s in TechCollector()._load_sources_from_registry()}
    assert "MyFeed" in names, "手工源被归属隔离误删"


# ===========================================================================
# D. 跨 collector 归属裁决 (HN 三链路)
# ===========================================================================
def _hn_item(category: Category, source: str, score: int, *, iid: str = "hn:item:1") -> HotspotItem:
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    return HotspotItem(
        id=iid,
        title="A HN story",
        source=source,
        url="https://example.com/story",
        category=category,
        published_at=now,
        fetched_at=now,
        ingested_at=now,
        score=score,
    )


def test_tech_beats_ai_for_same_hn_item():
    """同一 HN 文章: TECH 归属优先于 AI (与抓取顺序无关)。"""
    ai = _hn_item(Category.AI, "HackerNews", 80)
    tech = _hn_item(Category.TECH, "HN Front Page", 72)
    for order in ([ai, tech], [tech, ai]):
        out = resolve_attribution(list(order))
        assert len(out) == 1
        assert out[0].category is Category.TECH


def test_resolution_is_order_independent():
    """穷举 3 条候选的 6 种排列, 必须得到同一个赢家 (确定性)。"""
    import itertools

    cands = [
        _hn_item(Category.AI, "HackerNews", 80),
        _hn_item(Category.TECH, "HN Front Page", 72),
        _hn_item(Category.TECH, "HackerNews", 85),
    ]
    winners = set()
    for perm in itertools.permutations(cands):
        out = resolve_attribution(list(perm))
        assert len(out) == 1
        winners.add((out[0].category.value, out[0].source))
    assert len(winners) == 1, f"归属随顺序漂移: {winners}"
    # 同分类 TECH 内 score 更高的 HackerNews(85) 胜出 Front Page(72)
    assert winners == {("tech", "HackerNews")}


def test_score_breaks_tie_within_same_category():
    lo = _hn_item(Category.TECH, "A", 60)
    hi = _hn_item(Category.TECH, "B", 90)
    out = resolve_attribution([lo, hi])
    assert out[0].source == "B"


def test_non_conflicting_items_preserved_in_order():
    """无冲突条目原样保留, 顺序不变; 赢家按首次出现位置排列。"""
    a = _hn_item(Category.SECURITY, "s1", 70, iid="id:a")
    b = _hn_item(Category.FINANCE, "s2", 70, iid="id:b")
    b_dup = _hn_item(Category.FINANCE, "s3", 71, iid="id:b")
    out = resolve_attribution([a, b, b_dup])
    assert [i.id for i in out] == ["id:a", "id:b"]
    assert out[1].source == "s3", "同 id 高 score 候选应替换"


def test_security_outranks_tech():
    """安全是主视角: 同 id 时 SECURITY 覆盖 TECH。"""
    sec = _hn_item(Category.SECURITY, "sec", 50)
    tech = _hn_item(Category.TECH, "tech", 99)
    assert resolve_attribution([sec, tech])[0].category is Category.SECURITY


def test_attribution_key_priority_table_is_total_order():
    """优先级表覆盖全部 8 个 category, 且数值互不相同 (避免并列歧义)。"""
    assert set(CATEGORY_PRIORITY) == set(Category)
    vals = list(CATEGORY_PRIORITY.values())
    assert len(vals) == len(set(vals))


# ---- P1-N2 守卫 (复核 rv0534_w.py): 非 BMP 源名不得让 run_once 崩溃 ----
def test_non_bmp_source_name_does_not_crash_attribution():
    """emoji / CJK 扩展源名 (码点 > 0xFFFF) 参与归属裁决时必须不抛异常。"""
    a = _hn_item(Category.AI, "🔥安全速报", 80)
    b = _hn_item(Category.TECH, "🚀TechDaily", 72)
    out = resolve_attribution([a, b])  # 旧实现此处 ValueError: chr() arg...
    assert len(out) == 1
    assert out[0].category is Category.TECH


def test_tie_break_prefers_lexicographically_smaller_source():
    """同 category 同 score 时, 选**字典序较小**的 source (与注释一致)。"""
    # 前缀关系: "A" < "AB"; 旧取反字符串实现错误地选了 "AB"。
    a = _hn_item(Category.TECH, "A", 70)
    ab = _hn_item(Category.TECH, "AB", 70)
    for order in ([a, ab], [ab, a]):
        out = resolve_attribution(list(order))
        assert out[0].source == "A", f"tie-break 选了 {out[0].source}"


# ---- P1-N1 守卫 (复核 rv0534_d.py ④⑤): 全终态不得回退常量复活 ----
@pytest.mark.parametrize("terminal", ["retired", "dead"])
def test_all_terminal_rows_do_not_fall_back_to_constants(registry_db, terminal):
    """某分类全部行都是 retired/dead + enabled=0 → [] (不回退常量复活终态源)。

    回归 (本批引入, 复核 P1-N1): 新 has_cat 用
    ``enabled=1 OR status NOT IN (disabled,retired,dead)`` 判定, 当分类
    全行都已终态且 enabled=0 时两条件皆假 → 误判「未注册」→ 回退常量 →
    把常量里同名终态源重新拖回轮转。HEAD 此时返回 ``[]``。
    """
    from backend.collectors.security_collector import SecurityCollector

    for name in ("TheHackerNews", "安全客", "FreeBuf"):
        registry_db.execute(
            "INSERT INTO crawler_sources (id, category, name, kind, url, "
            "                              priority, enabled, status) "
            "VALUES (?, 'security', ?, 'rss', ?, 80, 0, ?)",
            (f"security:{name}", name, f"https://{name}.example/", terminal),
        )
    registry_db.commit()

    reg = SecurityCollector()._load_sources_from_registry()
    assert reg == [], (
        f"全 {terminal} 分类被误判为未注册并回退常量: "
        f"{None if reg is None else [s['name'] for s in reg][:5]}"
    )


def test_mixed_terminal_and_disabled_zero_still_falls_back(registry_db):
    """121 语义边界: 只有 disabled+enabled=0 (无终态/激活行) → 仍回退常量。"""
    from backend.collectors.security_collector import SecurityCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, enabled, status) "
        "VALUES ('security:yt1', 'security', 'Anchor (YouTube)', 'rss', "
        "        'https://example.com/a', 0, 'disabled')"
    )
    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, enabled, status) "
        "VALUES ('security:yt2', 'security', 'Beta (YouTube)', 'rss', "
        "        'https://example.com/b', 0, 'disabled')"
    )
    registry_db.commit()
    assert SecurityCollector()._load_sources_from_registry() is None
