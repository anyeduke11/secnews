"""Collector 源索引 — name→renderer / name→owner 类 查表 (DEV-0534 拆出)。

原本内联在 ``base.py`` (BaseCollector 类级方法), 批次加入源归属隔离后
``base.py`` 越过 800 行治理阈值。这里按职责拆出「跨 collector 的源索引」,
``BaseCollector`` 保留同名薄委托 (类属性 cache 仍挂在那里), 外部调用与
测试 patch 点不变。

两个索引都由 SOURCES 常量静态反推, 与运行时抓取无关:

- ``owners_by_name``   — 名字 → 一组认领它的 collector 类 (同 category 多
  collector 的归属隔离用; 同名跨分类是常态, 如 AI/TECH 都有 "HackerNews",
  故必须用集合)。
- ``renderer_by_name`` — 名字 → renderer ("json"/"rss"/"crawl4ai"…), 供
  表行装载时补 renderer, 避免静默降级成 aiohttp 空 URL 抓取。
"""
from __future__ import annotations

import importlib
from typing import Any

# 全部 collector 类 (module, class)。不全靠 ``backend.collectors.__init__``
# 的 re-export: Security/AI/Finance/Tech/Startup/GitHub 不在那里导出。
COLLECTOR_CLASSES: tuple[tuple[str, str], ...] = (
    ("ai_collector", "AICollector"),
    ("ai_security_collector", "AISecurityCollector"),
    ("security_collector", "SecurityCollector"),
    ("finance_collector", "FinanceCollector"),
    ("tech_collector", "TechCollector"),
    ("startup_collector", "StartupCollector"),
    ("github_collector", "GitHubCollector"),
    ("hn_collector", "HNCollector"),
    ("reddit_collector", "RedditCollector"),
    ("telegram_collector", "TelegramCollector"),
    ("ossinsight_collector", "OSSInsightCollector"),
    ("openbb_collector", "OpenBBCollector"),
    ("gdelt_collector", "GDELTCollector"),
    ("arxiv_paper_collector", "ArxivPaperCollector"),
    ("paper_sources", "OpenAlexCollector"),
    ("paper_sources", "SemanticScholarCollector"),
    ("paper_sources", "IACRCollector"),
    ("paper_sources", "CrossrefCollector"),
    ("paper_sources", "HFDailyPapersCollector"),
)


def iter_collector_classes():
    """惰性产出 (module_name, class_name, class_obj) — 导入失败静默跳过。"""
    for mod_name, cls_name in COLLECTOR_CLASSES:
        try:
            mod = importlib.import_module(f"backend.collectors.{mod_name}")
            obj: Any = getattr(mod, cls_name)
        except (ImportError, AttributeError):
            continue
        yield mod_name, cls_name, obj


def build_owners_by_name() -> dict[str, set[type]]:
    """名字 → 认领它的 collector 类集合 (同名跨分类来自多个类)。"""
    out: dict[str, set[type]] = {}
    for _mod, _cls, obj in iter_collector_classes():
        for s in getattr(obj, "sources", None) or []:
            sname = s.get("name") if isinstance(s, dict) else None
            if sname:
                out.setdefault(sname, set()).add(obj)
    return out


def build_renderer_by_name() -> dict[str, str]:
    """名字 → renderer (排除 disabled: 其语义由 enabled=0 表达)。"""
    out: dict[str, str] = {}
    for _mod, _cls, obj in iter_collector_classes():
        srcs = getattr(obj, "sources", None)
        if not isinstance(srcs, list):
            continue
        for s in srcs:
            if (
                isinstance(s, dict)
                and s.get("name")
                and s.get("renderer")
                and s.get("renderer") != "disabled"
            ):
                out[s["name"]] = s["renderer"]
    return out


def build_primary_by_category() -> dict[Any, type]:
    """category → 「主」collector 类 (按 :data:`COLLECTOR_CLASSES` 声明顺序取首个)。

    DEV-0535: 表驱动/手工源 (不在任何 collector 常量里) 需要一个**唯一**归属,
    否则同分类的每个兄弟 collector 都会抓它 —— 抓取流量翻倍、``crawler_runs``
    写双份、健康度互相污染。这里把「谁认领手工源」定成确定性规则: 同 category
    下声明顺序第一个 collector。顺序源即 ``COLLECTOR_CLASSES``, 与
    ``CollectionService`` 的注册顺序一致 (Security/Tech/Finance/Paper 主
    collector 均排首位)。
    """
    out: dict[Any, type] = {}
    for _mod, _cls, obj in iter_collector_classes():
        cat = getattr(obj, "category", None)
        if cat is None:
            continue
        out.setdefault(cat, obj)
    return out


def claimed_by_sibling(cls: type, name: str) -> bool:
    """``name`` 是否被**同 category 的另一个** collector 的常量认领。

    ``cls`` 是调用方 collector 类; 同名跨分类 (AI/TECH 都有 "HackerNews")
    不算兄弟认领。
    """
    own_cat = getattr(cls, "category", None)
    for owner in build_owners_by_name().get(name or "", ()):
        if owner is not cls and getattr(owner, "category", None) == own_cat:
            return True
    return False


def is_primary_for_category(cls: type) -> bool:
    """``cls`` 是否为其 category 的「主」collector (未声明源的唯一归属)。

    判定边界: 主归属规则只对**登记在** :data:`COLLECTOR_CLASSES` 的 collector
    生效。测试替身 / 第三方自定义子类不参与 (否则会被当成"次 collector" 而
    丢掉表行)。索引不可用时一律**退回 True** —— 宁可多抓也不静默丢源。
    """
    try:
        primary_by_cat = build_primary_by_category()
        known = {obj for _m, _c, obj in iter_collector_classes()}
    except Exception:  # pragma: no cover - 索引构建失败不阻断采集
        return True
    if cls not in known:
        return True
    primary = primary_by_cat.get(getattr(cls, "category", None))
    return True if primary is None else primary is cls


__all__ = [
    "COLLECTOR_CLASSES",
    "build_owners_by_name",
    "build_primary_by_category",
    "build_renderer_by_name",
    "claimed_by_sibling",
    "is_primary_for_category",
    "iter_collector_classes",
]
