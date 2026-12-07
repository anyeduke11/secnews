"""Phase 22: BaseCollector._fetch_rss RSS 抓取路径测试。

cadence 修正批 T2.2+T5: 取字节与解析分离 — ``_fetch_rss_bytes`` (代理感知 HTTP 层)
+ ``feedparser.parse(bytes)`` (线程内解析)。测试统一把 ``_fetch_rss_bytes`` 桩掉以
隔离网络; feedparser.parse 的 patch 保持原有 status/bozo/entries 语义。
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from backend.collectors.security_collector import SecurityCollector
from backend.utils.business_days import current_week_start

# P0-1: RSS 抓取路径仍走 url_safety 预解析, 用离线假解析器替代真实 DNS。
pytestmark = pytest.mark.usefixtures("offline_dns")


def _make_feedparser_mock(entries: list[dict[str, Any]], status: int = 200, bozo: bool = False):
    """构造 feedparser 返回值 stub"""
    d: dict[str, Any] = {
        "status": status,
        "bozo": bozo,
        "entries": entries,
    }
    return d


def _stub_fetch_bytes(collector: SecurityCollector, status: int = 200):
    """隔离 HTTP 层: _fetch_rss_bytes 桩为返回 (status, {}, 字节占位)。"""
    collector._fetch_rss_bytes = AsyncMock(return_value=(status, {}, b"<rss>stub</rss>"))  # type: ignore[method-assign]
    return collector


def _run(coro):
    return asyncio.run(coro)


def _recent_dt(hour: int = 12) -> datetime:
    """「今天 UTC 的 hour 点」钳制进本周窗口 (周一 00:00 Shanghai +1min 起)。

    Phase 47 起 ``_build_items`` 拒收早于本周一 00:00 (Shanghai) 的条目。
    周一边界根治 (2026-08-31): 每逢周一 00:00-08:00 (本地), 「今天 UTC 的
    hour 点」仍在上周日历里 → 被门禁正确拒收 → 用例腐坏; 钳制后用例在
    任意时刻都表达其本意 ("当周条目")。
    """
    now = datetime.now(timezone.utc)
    ts = datetime(now.year, now.month, now.day, hour, 0, 0, tzinfo=timezone.utc)
    floor = current_week_start().astimezone(timezone.utc) + timedelta(minutes=1)
    return max(ts, floor)


def _recent_parsed(hour: int = 12) -> tuple:
    """本周内的 ``published_parsed`` 元组 (与 :func:`_recent_dt` 同源钳制)。"""
    dt = _recent_dt(hour)
    return (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second, 0, 0, 0)


def test_rss_path_in_security_collector_sources():
    """SecWiki 必须以 rss_url 形式出现在 security 源清单里。"""
    src_names = {s["name"]: s for s in SecurityCollector.sources}
    assert "SecWiki" in src_names
    assert src_names["SecWiki"].get("rss_url") == "https://www.sec-wiki.com/news/rss"
    # FreeBuf 也必须走 RSS
    assert "FreeBuf" in src_names
    assert src_names["FreeBuf"].get("rss_url") == "https://www.freebuf.com/feed"


def test_rss_path_http_error_returns_error_result():
    """RSS 源 HTTP 4xx/5xx → 返回 ([], SourceResult(rss_http_*))"""
    src = {
        "name": "MockRSS",
        "url": "https://example.com/",
        "rss_url": "https://example.com/feed",
    }
    collector = _stub_fetch_bytes(SecurityCollector())
    with patch("feedparser.parse", return_value=_make_feedparser_mock([], status=404, bozo=True)):
        items, sr = _run(collector._fetch_rss(src))
    assert items == []
    assert sr.error_msg.startswith("rss_http_404")
    assert sr.item_count == 0


def test_rss_path_real_bytes_http_status_injected():
    """字节解析时 feedparser 无 status → 注入 HTTP 层状态码 (≥400 判定仍生效)。"""
    src = {
        "name": "MockRSS",
        "url": "https://example.com/",
        "rss_url": "https://example.com/feed",
    }
    collector = _stub_fetch_bytes(SecurityCollector(), status=500)
    # 不 patch feedparser.parse — 真 feedparser 解析 stub 字节 (非 feed → 0 entries)
    items, sr = _run(collector._fetch_rss(src))
    assert items == []
    assert sr.error_msg.startswith("rss_http_500"), sr.error_msg


def test_rss_path_empty_entries_returns_error():
    """RSS 源无 entry → 返回 rss_empty"""
    src = {
        "name": "MockEmpty",
        "url": "https://example.com/",
        "rss_url": "https://example.com/feed",
    }
    collector = _stub_fetch_bytes(SecurityCollector())
    with patch("feedparser.parse", return_value=_make_feedparser_mock([], status=200, bozo=False)):
        items, sr = _run(collector._fetch_rss(src))
    assert items == []
    assert sr.error_msg.startswith("rss_empty")


def test_rss_path_happy_path():
    """RSS 源正常返回 → 输出 HotspotItem 列表。"""
    src = {
        "name": "MockGood",
        "url": "https://example.com/",
        "rss_url": "https://example.com/feed",
    }
    entries = [
        {
            "title": "First Article",
            "link": "https://example.com/a/1",
            "summary": "first summary",
            "published_parsed": _recent_parsed(12),
        },
        {
            "title": "Second Article",
            "link": "https://example.com/a/2",
            "summary": "second summary",
            "published_parsed": _recent_parsed(11),
        },
        # 缺 title → 跳过
        {"title": "", "link": "https://example.com/a/3", "summary": "x"},
        # 缺 link → 跳过
        {"title": "X", "link": "", "summary": "x"},
    ]
    collector = _stub_fetch_bytes(SecurityCollector())
    with patch("feedparser.parse", return_value=_make_feedparser_mock(entries)):
        items, sr = _run(collector._fetch_rss(src))
    assert len(items) == 2
    assert items[0].title == "First Article"
    assert str(items[0].url) == "https://example.com/a/1"
    assert items[0].source == "MockGood"
    assert items[0].published_at == _recent_dt(12)
    assert sr.item_count == 2


def test_rss_path_routes_before_html():
    """fetch_source 看到 rss_url 字段时直接走 _fetch_rss,不走 _parse_html。"""
    src = {
        "name": "SecWiki",
        "url": "https://www.sec-wiki.com/",
        "rss_url": "https://www.sec-wiki.com/news/rss",
    }
    collector = _stub_fetch_bytes(SecurityCollector())
    entries = [
        {
            "title": "SecWiki News 2026-07-06",
            "link": "http://www.sec-wiki.com/?2026-07-06",
            "summary": "",
            "published_parsed": _recent_parsed(0),
        }
    ]
    with patch("feedparser.parse", return_value=_make_feedparser_mock(entries)):
        items, sr = _run(collector.fetch_source(src))
    assert sr.error_msg is None or sr.error_msg == ""
    assert sr.item_count == 1
    assert items[0].title == "SecWiki News 2026-07-06"
    assert items[0].source == "SecWiki"


def test_rss_path_crash_handled():
    """feedparser 抛异常 → 返回 rss_crash。"""
    src = {
        "name": "MockCrash",
        "url": "https://example.com/",
        "rss_url": "https://example.com/feed",
    }
    collector = _stub_fetch_bytes(SecurityCollector())
    with patch("feedparser.parse", side_effect=RuntimeError("boom")):
        items, sr = _run(collector._fetch_rss(src))
    assert items == []
    assert sr.error_msg.startswith("rss_crash:")
    assert "boom" in sr.error_msg
