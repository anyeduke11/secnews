"""网络安全热点数据采集器（Phase 3 重构）。

继承 :class:`BaseCollector`：

- ``category``  : ``Category.SECURITY``
- ``sources``   : 4 个权威安全资讯站（THN / 安全客 / FreeBuf / 嘶吼）
- ``timeout``   : 25s
- ``max_items`` : 60

外网抓取走 ``BaseCollector.fetch_source`` 默认实现。
Phase 13 硬约束: 不再生成合成 fallback 数据,源全部失败时直接返回空列表。
"""
from __future__ import annotations

import re
from typing import Any

from backend.collectors.base import BaseCollector
from backend.domain.enums import Category

# 临时黑名单（2026-07-06 用户反馈）
# - krebsonsecurity.com: 抓到的资讯标题噪声太多（评论数 / 导航被误当标题）,
#   短期内不值得继续投入解析成本
# - infosec.exchange: 用户列入黑名单（即使未来重新加入 SECURITY_SOURCES
#   也会被过滤掉,防止误回填）
# - easyaq.com (E安全): Phase 24 用户反馈内容偏离网络安全主题,移除抓取
# - 启明星辰 (gm7.org): Phase 34 (2026-07-08) 用户反馈,内容质量差
#   (UI 显示大量噪声/短讯),停止抓取。域名 → 启明星辰 的映射仍保留在
#   PUBLISHER_REGISTRY 中,用于历史条目 author 解析
SOURCE_BLACKLIST: set[str] = {
    "KrebsOnSecurity",  # url=https://krebsonsecurity.com/
    "infosec.exchange",  # mastodon 实例
    "E安全",  # url=https://www.easyaq.com/
    "启明星辰",  # url=https://www.gm7.org/
}


def _filter_blacklist(sources: list[dict]) -> list[dict]:
    """按 ``name`` 字段过滤临时黑名单。

    不改原 list,返回新 list — 便于测试和热重载。
    """
    return [s for s in sources if s.get("name") not in SOURCE_BLACKLIST]


# ---------------------------------------------------------------------------
# Phase 33 (2026-07-08): 安全客 (anquanke.com) 标题黑名单
# ---------------------------------------------------------------------------
# 适用场景: 安全客首页 JSON 块中除了 ``list`` (真实文章) 还混入 4 类非资讯条目
#   1) 岗位招聘 (title=职位名, url=/job/<id>)       → 已被 URL 路径黑名单拦
#   2) 公司介绍 (title=公司名, url=/company/<id>)   → 已被 URL 路径黑名单拦
#   3) 专题聚合 (url=/subject/id/<id>)             → 已被 URL 路径黑名单拦
#   4) 周报页   (title="360网络安全周报", url=/week-list) → 标题+URL 双重拦
# 边缘情况: 偶有企业发布的"加入我们"/"公司介绍"软文走 ``/post/id/<n>`` 路径
# (URL 合法, 但标题纯粹是公司名/岗位名),此处通过标题正则兜底拦截。
# 仅对 url 含 ``anquanke.com`` 的源生效,不影响其他安全源。
# ---------------------------------------------------------------------------
_ANQUANKE_COMPANY_NAME_RE = re.compile(
    r"^[\u4e00-\u9fa5A-Za-z0-9·\-\s]+"  # 开头: 中文/英文/数字/·/连字符/空格
    r"(有限公司|股份有限公司|服务中心|分公司|子公司|办事处|事务所|研究院|实验室)$"
)
_ANQUANKE_JOB_TITLE_RE = re.compile(
    r"^[\u4e00-\u9fa5A-Za-z0-9·\-\s]+"  # 开头: 中文/英文/数字/·/连字符/空格
    r"(工程师|分析师|专家|顾问|架构师|研究员|总监|主管|经理|总裁|实习生|实习)$"
)


SECURITY_SOURCES: list[dict] = [
    # ===== 原有 5 源 (Phase 9/14) =====
    {"name": "KrebsOnSecurity", "url": "https://krebsonsecurity.com/", "score": 85},  # 黑名单
    {"name": "TheHackerNews", "url": "https://thehackernews.com/", "rss_url": "https://thehackernews.com/feeds/posts/default", "score": 82},
    {"name": "安全客", "url": "https://www.anquanke.com/", "rss_url": "https://api.anquanke.com/data/v1/rss", "score": 75},
    # Phase 22: 走 RSS 抓取,避免首页误抓 beian.miit.gov.cn 等页脚链接
    {
        "name": "FreeBuf",
        "url": "https://www.freebuf.com/",
        "rss_url": "https://www.freebuf.com/feed",
        "score": 75,
    },
    {"name": "嘶吼", "url": "https://www.4hou.com/", "rss_url": "https://www.4hou.com/feed", "score": 70},
    # ===== Phase 22 新增 — secnews §三 RSS 5 源 补齐 =====
    # V1.9: url 改为 index.php (与用户指定的首页路径一致), RSS 保持不变
    {
        "name": "SecWiki",
        "url": "https://www.sec-wiki.com/index.php",
        "rss_url": "https://www.sec-wiki.com/news/rss",
        "score": 70,
    },
    # ===== Phase 17 新增 — 监管机构 (信源总览 §二, 5 源) =====
    {
        "name": "国家金融监督管理总局",  # 监管处罚/行业动态 — 2026-08-02: JS SPA 空壳(215 bytes), 不可抓取
        "url": "https://www.nfra.gov.cn/",
        "score": 90,
        "max_items": 15,
        "renderer": "disabled",
    },
    # NOTE: 中国证监会于 Phase 48 移到 finance_collector.py (实际内容是金融监管公告/行政处罚/警示函, 不是 security)
    # V1.9: 中国人民银行 (pbc.gov.cn) 已移除 — 用户反馈内容非安全资讯
    # ===== Phase 17 新增 — 标准/漏洞库 (信源总览 §四, 3 源) =====
    {
        "name": "等级保护网",  # 等保标准 — 2026-08-02: 无文章内容(2.4KB, 0 links), 不可抓取
        "url": "https://www.djbh.net/",
        "score": 82,
        "renderer": "disabled",
    },
    {
        "name": "TC260 信安标委",  # 信息安全国标 — 2026-08-02: 无解析内容(30KB, 5 导航 links), 不可抓取
        "url": "https://www.tc260.org.cn/",
        "score": 82,
        "renderer": "disabled",
    },
    {
        "name": "CNNVD 国家漏洞库",  # 漏洞信息 — 2026-08-02: JS SPA 空壳(903 bytes), 不可抓取
        "url": "https://www.cnnvd.org.cn/",
        "score": 80,
        "renderer": "disabled",
    },
    # ===== Phase 17 新增 — 安全媒体 (信源总览 §三 §八 RSS, 4 源) =====
    {
        "name": "安全内参",  # secrss.com 6 类全覆盖
        "url": "https://www.secrss.com/",
        "api_url": "https://www.secrss.com/api/articles",
        "score": 80,
        "renderer": "json",  # V1.9: 走 JSON API 获取 published_at
    },
    # Phase 24: E安全 (easyaq.com) 已移除 — 用户反馈内容偏离网络安全主题
    # 旧条目保留在 quality_flags / publisher_registry 但 SECURITY_SOURCES 不再抓取
    {
        "name": "HackRead",  # 国际安全媒体 — 直连 CF 封禁但代理可用(74 links)
        "url": "https://www.hackread.com/",
        "score": 72,
    },
    {
        "name": "Schneier on Security",  # 密码学专家; 直连 CF 封禁但代理可用(135 links)
        "url": "https://www.schneier.com/",
        "score": 78,
    },
    # ===== DEV-0533 新增 — 附件《安全资讯日报》实证信源 (2026-12-08) =====
    # 两个 Check Point 通道此前完全缺失, 但它们是该日报第 5/6 条的来源,
    # 且 RSS 实测可解析 (blog 10 条 / research 15 条, 2026-12-08 直连 200)。
    # 分开注册而不合并: 企业博客(产品/观点) 与研究博客(威胁情报报告) 的
    # 内容定位和更新节奏不同, 合并会让源级健康度互相污染。
    {
        "name": "Check Point Blog",
        "url": "https://blog.checkpoint.com/",
        "rss_url": "https://blog.checkpoint.com/feed/",
        "score": 82,
    },
    {
        "name": "Check Point Research",
        "url": "https://research.checkpoint.com/",
        "rss_url": "https://research.checkpoint.com/feed/",
        "score": 84,
    },
    # ===== Phase 17 新增 — 安全厂商 (信源总览 §八 选 5) =====
    # 2026-08-02 实测: 以下厂商站点均为 JS SPA 企业站/空壳，无可解析文章内容
    # 奇安信威胁情报(1.3KB), 深信服(520KB 全导航), 绿盟科技(466B), 知道创宇(2.3KB)
    {
        "name": "奇安信威胁情报",
        "url": "https://ti.qianxin.com/",
        "score": 85,
        "renderer": "disabled",
    },
    {
        "name": "深信服科技",
        "url": "https://www.sangfor.com.cn/",
        "score": 78,
        "renderer": "disabled",
    },
    {
        "name": "绿盟科技",
        "url": "https://www.nsfocus.com/",
        "score": 78,
        "renderer": "disabled",
    },
    # DEV-0533 新增 — 附件《安全资讯日报》第 1 条来自「绿盟科技CERT」。
    # www.nsfocus.com 是 JS 空壳 (466B) 不可抓, 但官方技术博客
    # blog.nsfocus.net 暴露 WordPress REST API, 实测 200 / 10 条,
    # 含 GeoServer、vCenter 等漏洞通告 —— 与附件 CERT 口径同源。
    # 走 renderer=json 而非 HTML: 列表页正文被导航/标签淹没, API 直出
    # id/date/link/title/excerpt, 发布时间可信 (无需页面级时间抽取)。
    {
        "name": "绿盟科技博客",
        "url": "https://blog.nsfocus.net/",
        "api_url": "https://blog.nsfocus.net/wp-json/wp/v2/posts?per_page=20",
        "score": 80,
        "renderer": "json",
    },
    {
        # Phase 23: venustech.com.cn 报 403, 改用 secnews §三同款 RSS (gm7.org/feed)
        "name": "启明星辰",  # 信息安全知识库 (gm7.org = 启明星辰安全简讯)
        "url": "https://www.gm7.org/",
        "rss_url": "https://www.gm7.org/feed",
        "score": 76,
    },
    {
        "name": "知道创宇",
        "url": "https://www.knownsec.com/",
        "score": 76,
        "renderer": "disabled",
    },
    # DEV-0534: 安全公众号 (10 个 renderer="wechat" 源) 已随微信通道放弃
    # 整体摘出注册列表 —— 搜狗微信镜像实测一律返回 0 字节, 通道不可用。
    # 常量里保留名单/账号名无意义 (再无任何抓取路径消费 account_name),
    # 故删除而非留空注释; 复活候选与检索键见迁移 155/157 的 notes。
]


class SecurityCollector(BaseCollector):
    """采集网络安全领域热点数据。"""

    category = Category.SECURITY
    # 应用临时黑名单 — 重新加回只需在 SOURCE_BLACKLIST 移除对应 name
    sources: list[dict] = _filter_blacklist(SECURITY_SOURCES)
    timeout = 25
    # Phase 24: max_items 提到 400。19 源实测可达 12 源 (嘶吼 40+安全客 37+Schneier 52+
    # HackRead 38+安全内参 30+深信服 25+FreeBuf 20+启明星辰 20+证监会 15+央行 15
    # +TC260 11+SecWiki 10 = 313) + per-source cap 留余量;E安全已移除
    # V1.9: +7 搜狗微信公众号源 → 上调到 500 容纳新增量
    # 旧值 200 仍会导致末位 RSS 源(启明星辰)被截断不入库
    max_items = 500

    # Phase 13 硬约束: 不再实现 _fallback()。所有源失败时 collect()
    # 直接返回 [],UI 显示"该分类暂无可用资讯"。
    # 真实链接优先于"假装有数据" — 详细约束见 SPEC §3。

    def _title_relevant(
        self, title: str, url: str, source: dict
    ) -> bool:
        """Phase 33 (2026-07-08) override: 安全客标题黑名单。

        在 BaseCollector 默认实现基础上,叠加安全客特定的标题正则:
        - 公司名结尾 (有限公司 / 服务中心 / 研究院 等)
        - 岗位名结尾 (工程师 / 分析师 / 实习生 等)
        仅对源 url 含 ``anquanke.com`` 的条目生效,其他源走默认实现。
        """
        from backend.collectors.keywords import _is_title_relevant_to_category

        if not _is_title_relevant_to_category(title, self.category.value):
            return False
        src_url = source.get("url", "") if isinstance(source, dict) else ""
        if "anquanke.com" in src_url:
            t = (title or "").strip()
            if _ANQUANKE_COMPANY_NAME_RE.match(t) or _ANQUANKE_JOB_TITLE_RE.match(t):
                return False
        return True

    def _parse_json(
        self, data: Any, source: dict
    ) -> list[dict[str, Any]]:
        """安全类 JSON 源解析 —— 按响应结构分发到两个通道。

        - 安全内参 (``secrss.com/api/articles``): ``{"code":..,"data":[...]}``,
          ``published_at`` 是 Shanghai naive 字符串 (V1.9)。
        - 绿盟科技博客 (WordPress REST): 顶层是数组, 每条含
          ``id/date/link/title.rendered/excerpt.rendered`` (DEV-0533)。

        两者结构差异明显 (dict vs list), 用类型判别而非 name 硬编码,
        后续接同类 WordPress 源可直接复用。

        DEV-0533 复核修正: 类型分支必须**严格**, 且未知结构要抛错而不是
        返回 []。此前 `list → WP / 其余 → secrss` 的两分支会把「secrss
        改返回 list」解析成 WP 结构 (条目缺 link → 全丢)、把「WP 改返回
        错误 dict」解析成 secrss 结构 (无 data → 全丢), 两种都是 0 产出
        却不报错 —— 健康机只能看到「无产出」, 排障时无从判断是源没了还是
        解析器崩了。现在: list 必须像 WP 条目 (有 link), dict 必须像 secrss
        (有 data 字段), 否则抛 ValueError, 由 _fetch_json_source 记
        parse_error (可见错误), 而不是静默 0。
        """
        if isinstance(data, list):
            if data and not any(isinstance(x, dict) and x.get("link") for x in data):
                raise ValueError(
                    f"{source.get('name', '?')}: JSON 顶层是 list 但不像 "
                    "WordPress posts (无 link 字段); 结构可能已改版"
                )
            return self._parse_wordpress_posts(data)
        if isinstance(data, dict):
            if "data" not in data:
                raise ValueError(
                    f"{source.get('name', '?')}: JSON 是 dict 但缺少 'data' "
                    f"字段 (keys={sorted(data)[:6]}); 结构可能已改版"
                )
            return self._parse_secrss(data)
        raise ValueError(
            f"{source.get('name', '?')}: 未识别的 JSON 顶层类型 "
            f"{type(data).__name__}"
        )

    def _parse_secrss(self, data: Any) -> list[dict[str, Any]]:
        """安全内参 JSON API 解析 (V1.9)。

        响应格式:
          {"code": 10000, "msg": "操作成功", "data": [
              {"id": 92698, "title": "...", "summary": "...",
               "published_at": "2026-07-31 18:32:00", ...}
          ]}

        DEV-0533: 上游 2026-12 起把 ``published_at`` 从 Shanghai naive
        (``2026-07-31 18:32:00``) 改成了 ISO-8601 UTC
        (``2026-12-08T09:41:21.000000Z``)。旧解析只认前者, 结果 20 条全部
        published_at=None → 被 item_builder 的「无发布时间即拒收」整批丢弃。
        现在带时区后缀的直接走通用 ISO 解析, 只有 naive 才按 +08:00 解释。
        """
        from datetime import datetime, timedelta, timezone

        from backend.collectors.parsing import _parse_iso_datetime

        records = ((data or {}).get("data") or [])
        out: list[dict[str, Any]] = []
        for entry in records:
            if not isinstance(entry, dict):
                continue
            title = (entry.get("title") or "").strip()
            article_id = entry.get("id")
            if not title or not article_id:
                continue
            url = f"https://www.secrss.com/articles/{article_id}"
            # 解析 published_at: "2026-07-31 18:32:00" (Shanghai, naive)
            published_at: datetime | None = None
            pub_str = entry.get("published_at")
            if pub_str:
                text = str(pub_str)
                # 带 Z / ±HH:MM 的已是绝对时刻, 直接解析; naive 才假设北京时区
                if text.endswith("Z") or "+" in text[10:] or text.count("-") > 2:
                    published_at = _parse_iso_datetime(text)
                else:
                    try:
                        naive = datetime.strptime(text[:19], "%Y-%m-%d %H:%M:%S")
                        published_at = (
                            naive.replace(tzinfo=timezone.utc) - timedelta(hours=8)
                        )
                    except (ValueError, TypeError):
                        published_at = None
            out.append(
                {
                    "title": title,
                    "url": url,
                    "summary": (entry.get("summary") or "").strip(),
                    "published_at": published_at,
                    # naive 分支才做了时区假设; 带时区的已是精确时刻
                    "published_at_tz_assumed": bool(
                        pub_str and not str(pub_str).endswith("Z")
                    ),
                }
            )
        return out

    def _parse_wordpress_posts(
        self, posts: list[Any]
    ) -> list[dict[str, Any]]:
        """WordPress REST ``/wp-json/wp/v2/posts`` 解析 (DEV-0533)。

        字段是嵌套对象 (``title.rendered`` / ``excerpt.rendered``), 且
        ``date`` 是站点本地时区 naive ISO (绿盟配置为 Asia/Shanghai),
        按 +08:00 解释后转 UTC —— 与 secrss 通道同一时区假设。
        """
        import html as _html
        from datetime import datetime, timedelta, timezone

        out: list[dict[str, Any]] = []
        for entry in posts:
            if not isinstance(entry, dict):
                continue
            title_obj = entry.get("title")
            title = (
                title_obj.get("rendered", "") if isinstance(title_obj, dict)
                else (title_obj or "")
            )
            title = _html.unescape(str(title)).strip()
            url = (entry.get("link") or "").strip()
            if not title or not url:
                continue
            published_at: datetime | None = None
            date_str = entry.get("date")
            if date_str:
                try:
                    naive = datetime.strptime(str(date_str)[:19], "%Y-%m-%dT%H:%M:%S")
                    published_at = (
                        naive.replace(tzinfo=timezone.utc) - timedelta(hours=8)
                    )
                except (ValueError, TypeError):
                    published_at = None
            excerpt_obj = entry.get("excerpt")
            excerpt = (
                excerpt_obj.get("rendered", "") if isinstance(excerpt_obj, dict)
                else (excerpt_obj or "")
            )
            summary = _html.unescape(
                __import__("re").sub(r"<[^>]+>", " ", str(excerpt))
            )
            out.append(
                {
                    "title": title,
                    "url": url,
                    "summary": " ".join(summary.split())[:300],
                    "published_at": published_at,
                    "published_at_tz_assumed": True,
                }
            )
        return out


__all__ = ["SECURITY_SOURCES", "SecurityCollector"]
