"""IT / 科技 资讯采集器 (Phase 25 P1)。

继承 :class:`BaseCollector`：

- ``category``  : ``Category.TECH``  (Phase 25 新增分类)
- ``sources``   : IT之家 (ithome.com)
- ``max_items`` : 120 (同其他新闻类)
- ``min_items_threshold`` : 5

IT之家 是国内主流 IT/科技资讯站,内容覆盖:
- 手机/数码/PC 硬件 (iPhone/Android/小米/华为/... 已在 base._CAT_KEYWORDS tech 列表中)
- 软件/系统更新 (Windows/iOS/HarmonyOS)
- 互联网/创业公司动态
- 部分 AI/科技跨界内容 (机器人/无人机/算法)

技术细节
--------
IT之家列表页 (https://www.ithome.com/list/) HTML 结构:
  <ul>
    <li>
      <a class="t" href="..."> 标题 </a>
      <i>2026-07-07 14:30</i>     <!-- 发布时间 -->
    </li>
  </ul>

广告过滤: URL 含 'lapin' 推广前缀 + 标题含 '神券/优惠/补贴/京东' 的丢弃。
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from backend.collectors.base import BaseCollector
from backend.domain.enums import Category

# IT之家列表页 DOM 解析 (Phase 25 P1)
# 标题选择器: a.t
# 时间选择器: li > i
_TITLE_RE = re.compile(
    r'<a[^>]+class=["\']t["\'][^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
_DATE_RE = re.compile(
    r'<i[^>]*>(20\d{2}-\d{2}-\d{2}\s+\d{2}:\d{2})</i>',
)
# 广告/推广关键词 (参考 newsnow 实现)
_AD_KEYWORDS = ("神券", "优惠", "补贴", "京东", "lapin")

TECH_SOURCES: list[dict] = [
    {
        "name": "IT之家",
        "url": "https://www.ithome.com/list/",
        "rss_url": "https://www.ithome.com/rss/",
        "score": 80,
        "renderer": "html",
    },
    # DEV-0533 新增 — 附件《安全资讯日报 2026-12-08》第 7~13 条来源是
    # 「Hacker News: Front Page」。既有 HN 接线有两条: HNCollector 抓
    # Firebase topstories (TECH, 只取 story 详情), AI 分类的 HackerNews
    # 抓 hnrss.org/newest (按新近度)。二者都不产出「首页榜」口径, 附件
    # 那批来自 hnrss.org/frontpage。单列一个源, 避免改动既有两条线的语义。
    {
        "name": "Hacker News: Front Page",
        "url": "https://news.ycombinator.com/",
        "rss_url": "https://hnrss.org/frontpage",
        "score": 72,
    },
    # DEV-0534: 科技公众号 (renderer="wechat") 已随微信通道放弃整体摘出
    # —— 搜狗微信镜像实测一律 0 字节, 通道不可用。复活候选见迁移 155/157 notes。
]


class TechCollector(BaseCollector):
    """IT/科技 资讯采集器 (Phase 25 P1)。"""

    category = Category.TECH

    def _rss_native_id(self, source: dict, guid: str) -> str | None:
        """HN Front Page 复用 HNCollector 的 ``hn:item:{id}`` 原生 ID。

        DEV-0533: 同一篇 HN 文章既可能被 HNCollector 的 topstories 抓到,
        也会出现在 hnrss 首页榜; 两者 URL 相同但 id 形态不同 (原生 story
        id vs URL 指纹)。``upsert_many`` 只在批次开始前按 url 查一次快照,
        批内两条都会按各自 id 插入 → 同 URL 两行。这里从 <guid>
        (``https://news.ycombinator.com/item?id=<sid>``) 取出 story id,
        直接复用上游 id, 批内 ON CONFLICT 自然合并。
        """
        if "hacker news" not in (source.get("name") or "").lower():
            return None
        m = re.search(r"[?&]id=(\d+)", guid or "")
        if not m:
            return None
        from backend.collectors.id_factory import make_readable_id

        try:
            return make_readable_id("hn", "item", m.group(1))
        except ValueError:
            return None
    sources = TECH_SOURCES
    max_items = 120
    min_items_threshold = 5

    def _parse_html(
        self, html: str, source: dict
    ) -> list[dict[str, Any]]:
        """IT之家专用 HTML 解析。

        返回 ``[{"title": ..., "url": ..., "published_at": ...}, ...]``。
        """
        raw_items: list[dict[str, Any]] = []
        for m in _TITLE_RE.finditer(html):
            url, title_html = m.group(1), m.group(2)
            # 清理 HTML tags
            title = re.sub(r"<[^>]+>", "", title_html).strip()
            if not title or not url:
                continue
            # 找同一 li 块内的 <i> 时间
            # m.start() 是 a.t 的开始位置; 找下一个 i 块
            pos = m.end()
            date_match = _DATE_RE.search(html, pos)
            published_at: str | None = None
            if date_match:
                try:
                    dt = datetime.strptime(
                        date_match.group(1), "%Y-%m-%d %H:%M"
                    ).replace(tzinfo=timezone.utc)
                    published_at = dt.isoformat()
                except ValueError:
                    published_at = None

            # 过滤广告/推广
            if "lapin" in url.lower() or any(
                k in title for k in _AD_KEYWORDS
            ):
                continue

            raw_items.append(
                {
                    "title": title,
                    "url": url,
                    "published_at": published_at,
                    # P1.6: IT之家 "YYYY-MM-DD HH:MM" 无 tz, 默认源
                    # 本地(中国), 假定 UTC (实际是源时区, 审计标记)
                    "published_at_tz_assumed": True,
                }
            )
        return raw_items
