"""DEV-0535 守卫 — 声明池自噬 / 手工源唯一归属 / paper 窗口 / PATCH 复活.

四条不变量, 全部来自 B-0534 复核报告的新增发现, 每条都可复跑:

A. 声明池自噬 (P1-N3) — ``collect()`` 每轮用表装载结果覆盖 ``self.sources``;
   若归属白名单/常量回填锚在 ``self.sources`` 上, 某一轮装载返回 ``[]``
   (paper 行全 cadence 未到期) 就会清空白名单, 之后永久 0 源。
   修复: 白名单与常量回填锚定 ``_declared_sources()`` (声明池), 抓取集单独写。

B. 手工源唯一归属 (P2-N4) — 不在任何 collector 常量里的源 (custom_sources
   注入 / 手写表行) 由该分类主 collector 独家抓取, 否则 SECURITY(2) /
   FINANCE(2) / TECH(5) 会把同一 URL 各抓一遍。

C. paper 窗口不吞手工源 (P2-N5) — arXiv 的轮转窗口只作用于自身领域源,
   其余 paper 表行原样透传。

D. PATCH 复活 (P2-N6) — 迁移 157 把 wechat 行置 ``disabled`` + ``enabled=0``
   后, 只改 enabled 会得到「开关开、永远不抓」的假开状态; PATCH 必须同步 status。
   端点级用例在 ``test_source_system_api.py``, 这里锚定采集器侧语义。

执行:
    python -m pytest backend/tests/test_dev0535_declared_pool_and_primary_owner.py -v
"""
from __future__ import annotations

import asyncio
import sqlite3

import pytest

from backend.domain.collection import SourceResult
from backend.domain.enums import Category


@pytest.fixture()
def registry_db(tmp_path, monkeypatch):
    """临时 crawler_sources + custom_sources (与生产 schema 相关列一致)。"""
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
        CREATE TABLE IF NOT EXISTS custom_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            name TEXT,
            category TEXT NOT NULL,
            enabled INTEGER DEFAULT 1,
            created_at TEXT,
            last_check_at TEXT,
            last_check_status TEXT,
            last_check_latency_ms REAL,
            last_check_title TEXT,
            notes TEXT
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


def _fake_fetch():
    async def _fetch(source):
        return [], SourceResult(
            source_name=source["name"],
            source_url=source.get("url", ""),
            item_count=0,
            duration_ms=0,
        )

    return _fetch


def _set_last_fetch(conn, name: str, value: str) -> None:
    conn.execute(
        "UPDATE crawler_sources SET last_fetch_at=? WHERE name=?", (value, name)
    )
    conn.commit()


_PAST = "2020-01-01T00:00:00+00:00"      # cadence 到期
_FUTURE = "2099-01-01T00:00:00+00:00"    # cadence 未到期


# ===========================================================================
# A. 声明池自噬 (P1-N3)
# ===========================================================================
def test_paper_provider_recovers_after_empty_tick(registry_db):
    """paper provider: 到期抓 → 未到期空转 → 再到期必须恢复 (不得永久 0 源)。"""
    from backend.collectors.paper_sources import OpenAlexCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, feed_url, "
        "                              api_url, priority, enabled, status, "
        "                              last_fetch_at) "
        "VALUES ('paper:OpenAlex', 'paper', 'OpenAlex', 'html', "
        "        'https://openalex.org/', '', 'https://api.openalex.org/works', "
        "        75, 1, 'active', ?)",
        (_PAST,),
    )
    registry_db.commit()

    _set_last_fetch(registry_db, "OpenAlex", _PAST)
    c = OpenAlexCollector()
    c.fetch_source = _fake_fetch()

    asyncio.run(c.collect())
    assert [s["name"] for s in c.sources] == ["OpenAlex"], "tick1 应抓到自身源"

    _set_last_fetch(registry_db, "OpenAlex", _FUTURE)
    asyncio.run(c.collect())
    assert c.sources == [], "tick2 未到期 → 本轮 0 源 (设计内)"

    _set_last_fetch(registry_db, "OpenAlex", _PAST)
    asyncio.run(c.collect())
    assert [s["name"] for s in c.sources] == ["OpenAlex"], (
        "tick3 到期后必须恢复 —— 否则白名单被上一轮清空 (自噬)"
    )


def test_declared_pool_survives_fetch_set_overwrite(registry_db):
    """声明池与抓取集是两份状态: 抓取集被覆盖不影响声明池。"""
    from backend.collectors.security_collector import SecurityCollector

    c = SecurityCollector()
    declared_before = [s["name"] for s in c._declared_sources()]
    assert declared_before, "SecurityCollector 应有非空声明池"
    c._set_fetch_sources([])
    assert [s["name"] for s in c._declared_sources()] == declared_before
    assert c.sources == []


# ===========================================================================
# B. 手工源唯一归属 (P2-N4)
# ===========================================================================
class _Logger:
    def info(self, *a, **k):
        pass

    def warning(self, *a, **k):
        pass


def test_custom_source_claimed_only_by_primary_security_collector(registry_db):
    """SECURITY 的手工源只归 SecurityCollector (主), GDELT 不得重复抓。"""
    from backend.collectors.gdelt_collector import GDELTCollector
    from backend.collectors.security_collector import SecurityCollector
    from backend.services.collection_pipeline import inject_custom_sources

    registry_db.execute(
        "INSERT INTO custom_sources (url, name, category, enabled, created_at) "
        "VALUES ('https://manual.example/feed', '手工源-sec', 'security', 1, "
        "        datetime('now'))"
    )
    registry_db.commit()

    cols = {Category.SECURITY: [SecurityCollector(), GDELTCollector()]}
    inject_custom_sources(cols, _Logger())

    for c in cols[Category.SECURITY]:
        c.fetch_source = _fake_fetch()
        asyncio.run(c.collect())
        names = [s.get("name") for s in c.sources]
        if isinstance(c, SecurityCollector):
            assert "手工源-sec" in names, "主 collector 必须抓手工源"
        else:
            assert "手工源-sec" not in names, (
                "兄弟 collector 不得重复抓同一手工源 (crawler_runs 双份)"
            )


def test_inject_custom_sources_does_not_mutate_class_constant(registry_db):
    """注入必须写实例副本, 不得污染类常量池 (否则兄弟共享同一池)。"""
    from backend.collectors.security_collector import SecurityCollector
    from backend.services.collection_pipeline import inject_custom_sources

    registry_db.execute(
        "INSERT INTO custom_sources (url, name, category, enabled, created_at) "
        "VALUES ('https://manual.example/2', '手工源-2', 'security', 1, "
        "        datetime('now'))"
    )
    registry_db.commit()
    before = len(SecurityCollector.sources)

    inject_custom_sources({Category.SECURITY: [SecurityCollector()]}, _Logger())
    assert len(SecurityCollector.sources) == before, "类常量池被污染"


def test_disabled_custom_source_stops_being_fetched(registry_db):
    """B-0535 复核 P1: 用户禁用/删除手工源后必须立刻停止抓取 (不得 sticky)。

    回归: ``inject_custom_sources`` 曾以 ``c.sources`` (上一轮抓取集) 为基准,
    且 ``extra`` 为空时直接 continue 不撤销 —— 手工源一旦注入就永久留在
    声明池里, 即使已在 ``custom_sources`` 里禁用。
    """
    from backend.collectors.security_collector import SecurityCollector
    from backend.services.collection_pipeline import inject_custom_sources

    registry_db.execute(
        "INSERT INTO custom_sources (url, name, category, enabled, created_at) "
        "VALUES ('https://manual.example/sticky', '手工sticky', 'security', 1, "
        "        datetime('now'))"
    )
    registry_db.commit()

    c = SecurityCollector()
    c.fetch_source = _fake_fetch()
    cols = {Category.SECURITY: [c]}

    inject_custom_sources(cols, _Logger())
    asyncio.run(c.collect())
    assert "手工sticky" in {s.get("name") for s in c.sources}, "首轮应抓手工源"

    registry_db.execute(
        "UPDATE custom_sources SET enabled=0 WHERE name='手工sticky'"
    )
    registry_db.commit()

    inject_custom_sources(cols, _Logger())
    asyncio.run(c.collect())
    assert "手工sticky" not in {s.get("name") for s in c.sources}, (
        "已禁用的手工源仍被注入并抓取 (sticky 污染)"
    )


def test_inject_custom_sources_idempotent_across_rounds(registry_db):
    """连续多轮注入不得重复堆积同一手工源。"""
    from backend.collectors.security_collector import SecurityCollector
    from backend.services.collection_pipeline import inject_custom_sources

    registry_db.execute(
        "INSERT INTO custom_sources (url, name, category, enabled, created_at) "
        "VALUES ('https://manual.example/once', '手工once', 'security', 1, "
        "        datetime('now'))"
    )
    registry_db.commit()
    c = SecurityCollector()
    cols = {Category.SECURITY: [c]}
    for _ in range(4):
        inject_custom_sources(cols, _Logger())
    names = [s.get("name") for s in c._declared_sources()]
    assert names.count("手工once") == 1, f"手工源被重复注入 {names.count('手工once')} 次"


def test_same_url_custom_source_does_not_delete_existing_source(registry_db):
    """B-0536 复核 P1-A: 手工源与既有源同 URL 时, 禁用后既有源必须仍在池里。

    回归: 旧实现记录 extra 的全部 URL, 下一轮按裸 URL 剔除, 会把与手工源
    同 URL 的**既有源**一并删掉 (实测纯常量源 GDELT/OpenBB 直接 0 源)。
    """
    from backend.collectors.gdelt_collector import GDELTCollector
    from backend.services.collection_pipeline import inject_custom_sources

    gd = GDELTCollector()
    existing_url = next(s["url"] for s in GDELTCollector.sources if s.get("url"))
    registry_db.execute(
        "INSERT INTO custom_sources (url, name, category, enabled, created_at) "
        "VALUES (?, '我的GDELT', 'security', 1, datetime('now'))",
        (existing_url,),
    )
    registry_db.commit()

    cols = {Category.SECURITY: [gd]}
    inject_custom_sources(cols, _Logger())
    assert any(s.get("url") == existing_url for s in gd._declared_sources())

    registry_db.execute("UPDATE custom_sources SET enabled=0")
    registry_db.commit()
    inject_custom_sources(cols, _Logger())
    names = [s.get("name") for s in gd._declared_sources()]
    assert "GDELT" in names, f"禁用同 URL 手工源后既有 GDELT 被误删: {names}"


def test_same_url_custom_and_registry_row_fetched_once(registry_db):
    """B-0536 复核 P1-B: 表行与手工源同 URL 时不得各抓一遍 (双写 crawler_runs)。"""
    """B-0537 复核 P1 补充: 表行**不在常量里**时同样只能抓一次。

    旧实现的去重落在声明池、且只与基线池比对, 表行不在常量时与手工源各留
    一条 → 同一 URL 被抓两遍。
    """
    from backend.collectors.security_collector import SecurityCollector
    from backend.services.collection_pipeline import inject_custom_sources

    url = "https://not-in-constants.example/feed"
    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, feed_url, "
        "                              priority, enabled, status, last_fetch_at) "
        "VALUES ('security:新表源', 'security', '新表源', 'html', ?, '', "
        "        80, 1, 'active', ?)",
        (url, _PAST),
    )
    registry_db.execute(
        "INSERT INTO custom_sources (url, name, category, enabled, created_at) "
        "VALUES (?, '手工同URL', 'security', 1, datetime('now'))",
        (url,),
    )
    registry_db.commit()

    c = SecurityCollector()
    c.fetch_source = _fake_fetch()
    cols = {Category.SECURITY: [c]}
    for _ in range(3):
        inject_custom_sources(cols, _Logger())
        asyncio.run(c.collect())
        same_url = [s.get("name") for s in c.sources if s.get("url") == url]
        assert len(same_url) == 1, f"同 URL 被重复抓取: {same_url}"


def test_legal_shared_url_both_sources_kept_in_declared_pool(registry_db):
    """B-0537 复核 P1: 两个不同名源共用同一入口 URL 是合法的, 声明池必须都留。

    反向错误: 旧实现把「同 URL 不同名」当作重复直接丢弃, 会删掉合法源。
    """
    from backend.collectors.declared_pool import DeclaredPoolMixin

    class _Bare(DeclaredPoolMixin):
        sources = []

    c = _Bare()
    c._sync_custom_sources([
        {"name": "A", "url": "https://shared.example/"},
        {"name": "B", "url": "https://shared.example/"},
    ])
    names = [s.get("name") for s in c._declared_sources()]
    assert names == ["A", "B"], f"合法共用入口被误删: {names}"


def test_fetch_dedup_uses_real_endpoint_not_display_url(registry_db):
    """同展示 URL、不同 rss_url 的源必须都抓 (arXiv 14 领域实测回归)。

    2026-12-09 全量实测: 去重按展示 ``url`` 做, 把 arXiv 共用的
    ``https://arxiv.org/`` 当成重复, 一轮只剩 1 个领域源,
    ``test_rotation_two_rounds_pick_different_domains`` 变红。
    真实端点应取 rss_url > api_url > url。
    """
    from backend.collectors.declared_pool import DeclaredPoolMixin

    class _Bare(DeclaredPoolMixin):
        sources = []

    c = _Bare()
    c._set_fetch_sources([
        {"name": "AI", "url": "https://arxiv.org/",
         "rss_url": "https://export.arxiv.org/api/query?search_query=cat:cs.AI"},
        {"name": "网络安全", "url": "https://arxiv.org/",
         "rss_url": "https://export.arxiv.org/api/query?search_query=cat:cs.CR"},
    ])
    c._finalize_fetch_sources()
    assert [s["name"] for s in c.sources] == ["AI", "网络安全"], (
        f"同展示 URL 不同端点被误去重: {[s['name'] for s in c.sources]}"
    )

    # 端点完全相同 → 仍然只抓一次
    c._set_fetch_sources([
        {"name": "A", "url": "https://a.example/", "rss_url": "https://a.example/feed"},
        {"name": "B", "url": "https://b.example/", "rss_url": "https://a.example/feed"},
    ])
    c._finalize_fetch_sources()
    assert [s["name"] for s in c.sources] == ["A"], (
        f"同端点未去重: {[s['name'] for s in c.sources]}"
    )


def test_exclusion_set_blocks_dead_rows_under_registry_mode(registry_db):
    """B-0536 复核 P2-1: catchup 的 dead 过滤必须真正生效。

    回归: 从声明池删名字时, 出口规则「未被常量认领的源归主 collector」会把
    表行重新纳入, 过滤等于没做。必须用显式排除集。
    """
    from backend.collectors.security_collector import SecurityCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, feed_url, "
        "                              priority, enabled, status, last_fetch_at) "
        "VALUES ('security:FreeBuf2', 'security', 'FreeBuf2', 'html', "
        "        'https://freebuf2.example/', '', 80, 1, 'active', ?)",
        (_PAST,),
    )
    registry_db.commit()

    c = SecurityCollector()
    c.fetch_source = _fake_fetch()
    c._set_exclusions({"FreeBuf2"})
    asyncio.run(c.collect())
    assert "FreeBuf2" not in {s.get("name") for s in c.sources}, "排除集未生效"

    c._set_exclusions(())
    asyncio.run(c.collect())
    assert "FreeBuf2" in {s.get("name") for s in c.sources}, "清空排除集后应恢复"


def test_exclusion_set_works_on_constant_fallback_path(registry_db):
    """B-0537 复核 P1: 分类无表行 (回退常量) 时排除集也必须生效。

    回归: 排除集原先只在 registry 出口过滤, 常量回退路径完全不经过它 ——
    生产 `ai_security` 正是 0 表行 + 有 dead 源, 死源仍每轮被采。
    """
    from backend.collectors.ai_security_collector import AISecurityCollector

    target = AISecurityCollector.sources[0]["name"]

    c = AISecurityCollector()
    c.fetch_source = _fake_fetch()
    c._set_exclusions({target})
    asyncio.run(c.collect())
    assert target not in {s.get("name") for s in c.sources}, (
        "常量回退路径下排除集失效 (dead 源仍被采)"
    )

    # 新实例 + 空排除集 → 必须恢复 (证明不是把源永久删掉)
    c2 = AISecurityCollector()
    c2.fetch_source = _fake_fetch()
    c2._set_exclusions(set())
    asyncio.run(c2.collect())
    assert target in {s.get("name") for s in c2.sources}, "清空排除集后未恢复"


def test_only_source_bypasses_exclusion_set(registry_db):
    """B-0537 复核 P1: ``only_source`` 强刷必须豁免排除集 (健康机要能探活死源)。"""
    from backend.collectors.ai_security_collector import AISecurityCollector

    target = AISecurityCollector.sources[0]["name"]
    c = AISecurityCollector()
    c.fetch_source = _fake_fetch()
    c._set_exclusions({target})
    asyncio.run(c.collect(only_source=target))
    assert target in {s.get("name") for s in c.sources}, (
        "only_source 强刷被排除集误挡, 死源将永远无法探活"
    )


# ===========================================================================
# C. paper 窗口不吞手工源 (P2-N5)
# ===========================================================================
def test_arxiv_window_passes_through_non_domain_paper_rows(registry_db):
    """arXiv 轮转窗口只过滤自身领域源; 其余 paper 表行必须原样透传。"""
    from backend.collectors.arxiv_paper_collector import ArxivPaperCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, feed_url, "
        "                              priority, enabled, status) "
        "VALUES ('paper:手工源', 'paper', '手工源-paper', 'rss', "
        "        '', 'https://manual.example/paper/feed', 50, 1, 'active')"
    )
    registry_db.commit()

    loaded = ArxivPaperCollector()._load_sources_from_registry(only_source=None)
    assert loaded is not None
    assert "手工源-paper" in {s["name"] for s in loaded}, (
        "paper 手工源被 arXiv 窗口白名单吞掉"
    )


# ===========================================================================
# D. PATCH 复活 (P2-N6) — 采集器侧语义
# ===========================================================================
def test_grace_revived_source_enters_rotation(registry_db):
    """PATCH 复活写 status=grace 后, 该源必须重新进入轮转 (不再被终态闸跳过)。"""
    from backend.collectors.finance_collector import FinanceCollector

    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, feed_url, "
        "                              priority, enabled, status) "
        "VALUES ('finance:华尔街见闻', 'finance', '华尔街见闻', 'rss', '', "
        "        'https://wallstreetcn.com/feed', 72, 1, 'grace')"
    )
    registry_db.commit()

    c = FinanceCollector()
    c.fetch_source = _fake_fetch()
    asyncio.run(c.collect())
    assert "华尔街见闻" in {s["name"] for s in c.sources}, (
        "grace 态源被终态闸误挡 (PATCH 复活后仍不抓)"
    )


# ===========================================================================
# E. catchup 保存/恢复必须走声明池 (B-0535 复核 P1)
# ===========================================================================
def test_catchup_restore_does_not_write_empty_fetch_set_into_declared_pool(registry_db):
    """catchup 备份/恢复若用 ``c.sources`` (抓取集), 全源 cadence 未到期那轮
    会把 ``[]`` 写回声明池 → 该分类此后永久 0 源。

    这里直接用 ``_declared_sources`` 备份/恢复 (与 catchup_service 同款), 验证
    未到期空转之后, 到期轮仍能正常装载。
    """
    from backend.collectors.ai_collector import AICollector

    # 让 AI 分类已注册 (否则装载回退常量)
    registry_db.execute(
        "INSERT INTO crawler_sources (id, category, name, kind, url, feed_url, "
        "                              priority, enabled, status, last_fetch_at) "
        "VALUES ('ai:One', 'ai', 'One', 'rss', '', 'https://one.example/feed', "
        "        80, 1, 'active', ?)",
        (_FUTURE,),
    )
    registry_db.commit()

    c = AICollector()
    c.fetch_source = _fake_fetch()

    asyncio.run(c.collect())          # 表行全未到期 → 只剩常量回填的源
    # 关键: 声明池不得塌成空 (AI 常量里还有无 URL / disabled 的常量独有源,
    # 它们不受 cadence 闸约束, 所以抓取集也只应缩到这批回填源)
    declared_now = list(c._declared_sources())
    assert declared_now, "声明池不得因未到期轮次变空"
    assert "One" not in {s["name"] for s in c.sources}, (
        "未到期轮次不应抓到表行源"
    )

    # 模拟 catchup 的 save → (跑完) → restore
    c.sources = declared_now
    _set_last_fetch(registry_db, "One", _PAST)
    asyncio.run(c.collect())
    assert "One" in {s["name"] for s in c.sources}, (
        "恢复后到期轮仍 0 源 —— 备份/恢复路径把抓取集写回了声明池"
    )

