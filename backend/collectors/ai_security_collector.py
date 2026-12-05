"""AI 安全专题热点数据采集器（Phase 1b 新增）。

继承 :class:`BaseCollector`：

- ``category``  : ``Category.AI_SECURITY``
- ``sources``   : HN AI Security / 安全内参 / FreeBuf AI
  (SecurityWeek / BleepingComputer / Lil'Log 三源 2026-08-02 起 disabled,
   2026-12-05 DEV-0495 摘出常量 — 反爬受限, 待代理/crawl4ai 接管后回添)
- ``timeout``   : 25s
- ``max_items`` : 30（专题领域量级不大，精选即可）

覆盖 AI 安全交叉领域：prompt injection、jailbreak、AI safety、adversarial ML、
model poisoning、AI red team、AI incident、AI regulation、LLM vulnerability。

Phase 13 硬约束：不生成 fallback 数据，源全部失败时返回空列表。
"""
from __future__ import annotations

from backend.collectors.base import BaseCollector
from backend.domain.enums import Category

AI_SECURITY_SOURCES: list[dict] = [
    # ---- English RSS sources ----
    # DEV-0495 (2026-12-05) 空跑清理: 以下三源 renderer="disabled" 仍留在常量里,
    # 每轮采集各产生一条 crawler_runs 失败/partial 记录 (7 天 3×~92 次 ≈ 276 次空跑,
    # 并污染 source_health 24h 失败率信号) — 已摘出注册列表, 复现条件记录在案:
    #   SecurityWeek AI Security  (2026-08-02: RSS 直连 403, 代理 200 → feedparser 路径不支持 proxy)
    #   BleepingComputer AI       (2026-08-02: 直连/代理均 403 Cloudflare)
    #   Lil'Log                   (2026-08-02: 直连/代理均返回 CF 挑战页 80KB 非 RSS;
    #                              禁用前归档全量重放 4876 fetched / 0 accepted)
    # 恢复路径: 代理配置就绪或 crawl4ai 渲染接管 (见 docs/v0.9.0/V0.9.0_AI_CRAWL_设计.md) 后回添。
    {
        "name": "HN AI Security",
        "url": "https://news.ycombinator.com/",
        "rss_url": "https://hnrss.org/newest?q=AI+security+OR+LLM+vulnerability+OR+prompt+injection+OR+AI+safety",
        "score": 80,
        "keywords": ["AI security", "LLM", "safety", "vulnerability"],
    },
    # ---- Chinese HTML sources ----
    {
        "name": "安全内参",
        "url": "https://www.secrss.com/",
        "score": 78,
        "keywords": ["AI安全", "人工智能安全", "大模型安全", "LLM"],
    },
    {
        "name": "FreeBuf AI安全",
        "url": "https://www.freebuf.com/",
        "score": 78,
        "keywords": ["AI安全", "LLM安全", "大模型漏洞", "AI"],
    },
]


class AISecurityCollector(BaseCollector):
    """采集 AI 安全 / 大模型安全 / 对抗 ML 专题热点数据。"""

    category = Category.AI_SECURITY
    sources = AI_SECURITY_SOURCES
    timeout = 25
    max_items = 30
    # 专题领域量小，放宽保底阈值
    min_items_threshold = 1

    # Phase 13 硬约束: 不实现 _fallback()。所有源失败时 collect()
    # 直接返回 [], UI 显示"该分类暂无可用资讯"。
    # 真实链接优先于"假装有数据" — 详细约束见 SPEC §3。


__all__ = ["AI_SECURITY_SOURCES", "AISecurityCollector"]