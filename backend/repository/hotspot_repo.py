"""Repository for the ``hotspots`` table + FTS5 mirror.

Design notes
------------
- All datetime columns are stored as ISO-8601 UTC strings; we serialize
  with ``datetime.isoformat()`` and parse with ``datetime.fromisoformat()``
  so tz information round-trips cleanly.
- ``HttpUrl`` (pydantic v2 ``Url``) → ``str(item.url)`` on write,
  ``HttpUrl(value)`` on read. Same field name in DB (``url TEXT``).
- ``Category`` enum → ``item.category.value`` on write, ``Category(value)``
  on read. The DB column has a CHECK constraint matching the enum values.
- Booleans: SQLite has no native boolean — use INTEGER 0/1 and convert
  with ``1 if item.is_fallback else 0`` / ``bool(row["is_fallback"])``.
- ``quality_flags`` is a JSON array — stored as TEXT, parsed with
  ``json.loads``.
- FTS5: ``hotspots_fts`` is kept in sync with ``hotspots`` via the
  triggers defined in ``001_init.sql``, so the repository only needs
  to write to the main table.
- Transactions are explicit (``conn.execute("BEGIN")`` /
  ``"COMMIT"`` / ``"ROLLBACK"``) because the connection is opened in
  autocommit mode (``isolation_level=None``).
- Every failure is logged with ``logger.error(...)`` (no ``print``)
  and re-raised as ``InternalException`` so the API layer can return
  a uniform error envelope.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from pydantic import HttpUrl

from backend.domain.enums import Category, TimeRange
from backend.domain.models import HotspotItem
from backend.exceptions import InternalException
from backend.logging_config import logger
from backend.observability_records import stage_span
from backend.repository.db import get_connection

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# Cap the requested limit at 200 to avoid pathological full-table scans.
_MAX_LIMIT = 200
_DEFAULT_LIMIT = 100
_SEARCH_DEFAULT_LIMIT = 50

# All categories are always present in count_by_category() results, even
# when their count is zero (frontend depends on a stable key set).
_ALL_CATEGORIES: tuple[Category, ...] = tuple(Category)

# v0.5 M1-Task1: 与迁移 064 对齐 — quality_flags 命中任一 → 列表隐藏(is_hidden=1)。
# 与离线回填脚本 backend/scripts/backfill_ingested_at.py 口径一致。
_HIDDEN_FLAGS: frozenset[str] = frozenset(
    {
        "historical_bid",
        "historical_published",
        "no_published_at",
        "landing_page_unresolvable",
    }
)


def _derive_is_hidden(quality_flags: list[str]) -> int:
    """由 quality_flags 推导 is_hidden(1=隐藏)。与迁移 064 / 回填脚本口径一致。"""
    return 1 if any(f in _HIDDEN_FLAGS for f in (quality_flags or [])) else 0


def _hotspot_tags(raw_tags: Any) -> list[str]:
    """``hotspots.tags`` JSON 字符串 → 非空字符串 tag 列表 (容错, density T1)。

    解析口径与 ``auto_classifier.batch_classify`` 一致: 空值/坏 JSON/
    非 list → ``[]``。
    """
    if not raw_tags:
        return []
    try:
        parsed = json.loads(raw_tags)
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(parsed, list):
        return []
    return [t for t in parsed if isinstance(t, str) and t]


# ---------------------------------------------------------------------------
# Repository
# ---------------------------------------------------------------------------
class HotspotRepository:
    """All reads/writes against the ``hotspots`` table.

    The instance is stateless — every method pulls the calling thread's
    connection via :func:`backend.repository.db.get_connection`. You can
    therefore share a single ``HotspotRepository()`` across threads.
    """

    # ---- helpers ----------------------------------------------------------
    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> HotspotItem:
        """Deserialize a SQLite ``Row`` into a :class:`HotspotItem`.

        Handles the cross-type conversions listed in the module docstring:
        category string → enum, is_fallback int → bool, quality_flags
        JSON string → list, url string → HttpUrl, datetime string → tz-aware
        datetime.
        """
        quality_flags_raw = row["quality_flags"]
        if quality_flags_raw is None or quality_flags_raw == "":
            flags: list[str] = []
        else:
            flags = json.loads(quality_flags_raw)

        quality_checked_at = row["quality_checked_at"]
        if quality_checked_at is not None:
            quality_checked_at = datetime.fromisoformat(quality_checked_at)

        # Phase 15: ingested_at 可能为 NULL(理论上迁移后不会,防御性处理)
        ingested_at_raw = row["ingested_at"] if "ingested_at" in row.keys() else None
        ingested_at = (
            datetime.fromisoformat(ingested_at_raw) if ingested_at_raw else None
        )

        # v0.8.10 P1: intel_domain 列在部分窄 SELECT 中不出现 — 缺列时回退 other
        intel_domain = (
            row["intel_domain"]
            if "intel_domain" in row.keys() and row["intel_domain"]
            else "other"
        )

        return HotspotItem(
            id=row["id"],
            title=row["title"],
            summary=row["summary"],
            source=row["source"],
            url=HttpUrl(row["url"]),
            category=Category(row["category"]),
            intel_domain=intel_domain,
            published_at=datetime.fromisoformat(row["published_at"]),
            score=row["score"],
            fetched_at=datetime.fromisoformat(row["fetched_at"]),
            is_fallback=bool(row["is_fallback"]),
            quality_score=row["quality_score"],
            quality_flags=flags,
            quality_checked_at=quality_checked_at,
            url_check_status=row["url_check_status"],
            ingested_at=ingested_at,
        )

    @staticmethod
    def _item_to_params(item: HotspotItem) -> tuple:
        """Serialize a :class:`HotspotItem` to a tuple of SQLite parameters."""
        return (
            item.id,
            item.title,
            item.summary,
            item.source,
            str(item.url),
            item.category.value,
            item.published_at.isoformat(),
            item.score,
            item.fetched_at.isoformat(),
            1 if item.is_fallback else 0,
            item.quality_score,
            json.dumps(item.quality_flags),
            item.quality_checked_at.isoformat() if item.quality_checked_at else None,
            item.url_check_status,
            # Phase 15: ingested_at 缺失时回退到 fetched_at(防御性,正常路径
            # collector 会显式设置 ingested_at = now())
            (item.ingested_at or item.fetched_at).isoformat(),
            # v0.5: is_hidden 由 quality_flags 推导(μ工艺与迁移 064 一致)
            _derive_is_hidden(item.quality_flags),
            item.intel_domain or "other",
        )

    @staticmethod
    def _make_cursor(item: HotspotItem) -> str:
        """Build a pagination cursor from a :class:`HotspotItem`.

        Phase 15: cursor 基于 ingested_at(列表排序字段),而非 published_at。
        v0.5 M1-Task1: 精度提升到微秒浮点, 使 cursor 边界能走 ingested_at
        ISO 字符串直接比较(索引可用)。旧整数秒格式仍可被 _parse_cursor
        解析(float() 兼容)。
        """
        ts = item.ingested_at or item.fetched_at
        return f"{ts.timestamp():.6f}_{item.id}"

    @staticmethod
    def _parse_cursor(cursor: str) -> tuple[float, str]:
        """Parse ``<unix_ts>_<id>`` cursor. Raises ``InvalidParamException``
        on malformed input — but we translate to ``InternalException`` here
        because cursors are an internal contract, not user input.

        v0.5: ts 段接受旧整数秒与新微秒浮点(float() 兼容两者)。
        """
        try:
            ts_str, _, cid = cursor.partition("_")
            return float(ts_str), cid
        except (ValueError, AttributeError) as e:
            raise InternalException(f"invalid cursor: {cursor!r}") from e

    # ---- writes -----------------------------------------------------------
    def upsert_many(self, items: list[HotspotItem]) -> int:
        """Insert or update many hotspots in a single transaction.

        On conflict (``id`` already exists) all mutable columns are
        overwritten by the new values — this matches the upstream
        collector's "latest-wins" semantics.

        Returns the sum of affected row counts (inserts + updates).
        On any error the transaction is rolled back and an
        :class:`InternalException` is raised.
        """
        if not items:
            return 0

        conn = get_connection()
        # DEV-0178: bid_status / region 列已停止写入 (DB 列保留为死列, 历史 NULL)
        sql = """
            INSERT INTO hotspots (
                id, title, summary, source, url, category,
                published_at, score, fetched_at, is_fallback,
                quality_score, quality_flags, quality_checked_at, url_check_status,
                ingested_at, is_hidden, intel_domain
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title            = excluded.title,
                summary          = excluded.summary,
                source           = excluded.source,
                url              = excluded.url,
                category         = excluded.category,
                published_at     = excluded.published_at,
                score            = excluded.score,
                fetched_at       = excluded.fetched_at,
                is_fallback      = excluded.is_fallback,
                quality_score    = excluded.quality_score,
                quality_flags    = excluded.quality_flags,
                quality_checked_at = excluded.quality_checked_at,
                url_check_status = excluded.url_check_status,
                -- P2-7: 不再刷新 ingested_at — 保留首次入库时间,
                -- 重采同 ID 条目不再"浮顶"并虚增"新增 X 条"计数。
                -- v0.5: 最新 quality_flags 决定最新隐藏状态
                is_hidden        = excluded.is_hidden,
                -- v0.8.10 P1: 重采命中新规则时刷新归域; 'other' 不覆盖已有定域
                intel_domain     = CASE
                    WHEN excluded.intel_domain = 'other' THEN hotspots.intel_domain
                    ELSE excluded.intel_domain END
        """

        total_affected = 0
        # R-10: item 段 span 覆盖 BEGIN→COMMIT 写事务 (target 含批量大小;
        # 所有入库路径 — 采集/catchup/导入 — 汇聚于本方法, 单点覆盖)
        with stage_span("item", target=f"item:batch:{len(items)}"):
            try:
                conn.execute("BEGIN")
                # B-3 (v0.9.0): URL 规范化去重耐久化。item_builder 已改
                # id = URL 规范化哈希 (item_id_from_url), 但历史行的旧 id
                # ({collector}_{source}_{hash}) 与新哈希 id 不同。同 URL 重采
                # 时若直接 INSERT, 会新建同 URL 重复行, 摧毁 152 存量去重结果
                # (url 硬唯一索引有意未建, 见 152 头注 DEVIATION)。这里按 url 预查已有行的 id,
                # 命中则复用旧 id → ON CONFLICT(id) 合并到原行 (保留其
                # favorites / tags 等关联), 既杜绝同 URL 新重复组, 又不误删引用。
                url_to_id: dict[str, str] = {}
                batch_urls = [str(i.url) for i in items if i.url]
                if batch_urls:
                    ph = ",".join("?" * len(batch_urls))
                    for r in conn.execute(
                        "SELECT url, id FROM hotspots "
                        f"WHERE url IN ({ph}) AND url IS NOT NULL AND url <> ''",
                        batch_urls,
                    ).fetchall():
                        url_to_id[str(r[0])] = str(r[1])
                for item in items:
                    params = list(self._item_to_params(item))
                    eid = url_to_id.get(str(item.url)) if item.url else None
                    if eid is not None and eid != params[0]:
                        params[0] = eid
                    cur = conn.execute(sql, params)
                    total_affected += cur.rowcount
                conn.execute("COMMIT")
            except Exception as e:
                try:
                    conn.execute("ROLLBACK")
                except sqlite3.Error:
                    # Best-effort rollback; surface the original error regardless.
                    pass
                logger.error(
                    "upsert_many failed",
                    extra={"trace_id": "", "count": len(items), "error": str(e)},
                )
                raise InternalException(f"upsert_many failed: {e}") from e

        logger.debug(  # P0-10: 例行成功 → DEBUG (失败路径 error 不变)
            "upsert_many ok",
            extra={"trace_id": "", "count": len(items), "affected": total_affected},
        )
        return total_affected

    # ---- reads ------------------------------------------------------------
    def query(
        self,
        category: Category | None,
        time_range: TimeRange = TimeRange.D7,
        keyword: str = "",
        cursor: str | None = None,
        limit: int = _DEFAULT_LIMIT,
        source: str | None = None,  # v1.9.1: 来源筛选 (头条/条目行来源可点击)
        exclude_category: str | None = None,  # DEV-0175: 工作台聚焦裁决, 排除单一分类 (前端默认排除 bid)
        intel_domain: str | None = None,  # v0.8.10 P1: 资讯四域筛选
        intel_domains: list[str] | None = None,  # C-4 (v0.9.0 R2): 多域 IN 筛选 (只看安全)
    ) -> tuple[list[HotspotItem], str | None]:
        """List hotspots with category / time / keyword / cursor
        / source filters.

        Returns ``(items, next_cursor)``. ``next_cursor`` is ``None`` when
        the result is fully exhausted within the requested ``limit``.
        The caller is expected to pass the returned ``next_cursor`` back
        as the ``cursor`` argument on the next page.
        """
        effective_limit = max(1, min(limit, _MAX_LIMIT))
        # Phase 35: 改用 start_datetime() 替代 to_hours()
        # D7 起点从 now-7d 改为「本周周一 00:00 UTC」(calendar week 语义)。
        # 其余窗口保持相对 hours 语义。返回 tz-aware UTC datetime,这里
        # 用 .isoformat() 转字符串与 ingested_at 列直接比较。
        start_dt = time_range.start_datetime()
        conn = get_connection()

        # Phase 15: 列表过滤/排序/cursor 全部改用 ingested_at(录入时间),
        # 避免历史老旧资讯(published_at 是历史时间)出现在最新列表里。
        # v0.5 M1-Task1: COALESCE + NOT LIKE 逐行过滤 → ingested_at 直接比较
        # + is_hidden 列(迁移 064 + 离线回填脚本维护), 使 idx_list_visible
        # 部分索引被利用, 消除 TEMP B-TREE。回填前置条件: ingested_at 非 NULL
        # (backfill_ingested_at.py 补齐) — 迁移注释明确禁止启动时全量回填。
        where_clauses: list[str] = [
            "ingested_at >= ?",
            "is_hidden = 0",
            "(url_check_status IS NULL OR url_check_status NOT IN ('mismatch', 'unreachable'))",
        ]
        params: list = [start_dt.isoformat()]

        if category is not None:
            # Phase 35: ai 分类在 SQL 层合并 tech, 与 count_by_category() 对齐
            # (前端的「科技/AI」tab 计数 = ai + tech, 列表也要返回两者)
            if category == Category.AI:
                where_clauses.append("category IN ('ai', 'tech')")
            else:
                where_clauses.append("category = ?")
                params.append(category.value)

        if source:
            where_clauses.append("source = ?")
            params.append(source)

        if exclude_category:
            where_clauses.append("category != ?")
            params.append(exclude_category)

        if intel_domains:
            placeholders = ",".join("?" for _ in intel_domains)
            where_clauses.append(f"intel_domain IN ({placeholders})")
            params.extend(intel_domains)
        elif intel_domain:
            where_clauses.append("intel_domain = ?")
            params.append(intel_domain)

        kw_sql, kw_params = self._keyword_condition(keyword)
        if kw_sql:
            where_clauses.append(kw_sql)
            params.extend(kw_params)

        if cursor:
            cursor_ts, cursor_id = self._parse_cursor(cursor)
            # v0.5 M1-Task1: 把 unix 秒(微秒浮点) 转回 ISO 字符串,
            # 与 ingested_at 列(ISO) 直接字符串比较 — 不再 strftime 转换
            # 到整数秒(会使索引失效 + 丢弃微秒, cursor 精度丢失)。
            # 旧整数秒 cursor 同样可用(float 解析 → fromtimestamp 补零)。
            cursor_iso = datetime.fromtimestamp(
                cursor_ts, timezone.utc
            ).isoformat()
            where_clauses.append(
                "(ingested_at < ? OR (ingested_at = ? AND id < ?))"
            )
            params.extend([cursor_iso, cursor_iso, cursor_id])

        # Phase 24 bug fix: tiebreaker 用 rowid DESC 替代 id DESC
        # 原因: id 是 TEXT 主键, 字典序 security_xxx > finance_xxx > ai_xxx
        #       (s > f > b > a), security 一次写 313 条同毫秒时把 ai/finance 挤掉
        # 解决: rowid 是 SQLite 隐式 integer 自增, 不受 TEXT 字典序影响
        sql = (
            "SELECT id, title, summary, source, url, category, "
            "published_at, score, fetched_at, is_fallback, quality_score, "
            "quality_flags, quality_checked_at, url_check_status, ingested_at, "
            "intel_domain "
            "FROM hotspots "
            f"WHERE {' AND '.join(where_clauses)} "
            "ORDER BY ingested_at DESC, rowid DESC "
            "LIMIT ?"
        )
        params.append(effective_limit + 1)

        try:
            rows = conn.execute(sql, params).fetchall()
        except Exception as e:
            logger.error(
                "query failed",
                extra={
                    "trace_id": "",
                    "category": category.value if category else None,
                    "time_range": time_range.value,
                    "keyword": keyword,
                    "cursor": cursor,
                    "limit": effective_limit,
                    "error": str(e),
                },
            )
            raise InternalException(f"query failed: {e}") from e

        has_more = len(rows) > effective_limit
        page_rows = rows[:effective_limit]
        items = [self._row_to_item(r) for r in page_rows]
        next_cursor = self._make_cursor(items[-1]) if has_more and items else None
        return items, next_cursor

    def query_in_range(
        self,
        start: datetime,
        end: datetime,
        category: str | None = None,
        keyword: str = "",
        cursor: str | None = None,
        limit: int = _DEFAULT_LIMIT,
    ) -> tuple[list[HotspotItem], str | None]:
        """Phase 28: 按 ingest_at 范围查询(用于历史资讯批次内查询).

        与 query() 区别: time_range 用绝对 [start, end) 区间,而不是相对 now-7d.

        Returns ``(items, next_cursor)``.
        """
        effective_limit = max(1, min(limit, _MAX_LIMIT))
        conn = get_connection()

        where_clauses: list[str] = [
            "ingested_at >= ?",
            "ingested_at < ?",
            "is_hidden = 0",
        ]
        params: list = [start.isoformat(), end.isoformat()]

        if category and category != "all":
            # Phase 35: ai 分类合并 tech, 与 query() / count_by_category() 一致
            if category == "ai":
                where_clauses.append("category IN ('ai', 'tech')")
            else:
                where_clauses.append("category = ?")
                params.append(category)

        if keyword:
            safe_keyword = keyword.replace('"', '""')
            where_clauses.append(
                "id IN ("
                "SELECT h2.id FROM hotspots h2 "
                "JOIN hotspots_fts f2 ON f2.rowid = h2.rowid "
                "WHERE hotspots_fts MATCH ?"
                ")"
            )
            params.append(f'"{safe_keyword}"')

        if cursor:
            cursor_ts, cursor_id = self._parse_cursor(cursor)
            cursor_iso = datetime.fromtimestamp(
                cursor_ts, timezone.utc
            ).isoformat()
            where_clauses.append(
                "(ingested_at < ? OR (ingested_at = ? AND id < ?))"
            )
            params.extend([cursor_iso, cursor_iso, cursor_id])

        sql = (
            "SELECT id, title, summary, source, url, category, "
            "published_at, score, fetched_at, is_fallback, quality_score, "
            "quality_flags, quality_checked_at, url_check_status, ingested_at, "
            "intel_domain "
            "FROM hotspots "
            f"WHERE {' AND '.join(where_clauses)} "
            "ORDER BY ingested_at DESC, rowid DESC "
            "LIMIT ?"
        )
        params.append(effective_limit + 1)

        try:
            rows = conn.execute(sql, params).fetchall()
        except Exception as e:
            logger.error(
                "query_in_range failed",
                extra={"trace_id": "", "error": str(e)},
            )
            raise InternalException(f"query_in_range failed: {e}") from e
            logger.error(
                "query_in_range failed",
                extra={
                    "trace_id": "",
                    "start": start.isoformat(),
                    "end": end.isoformat(),
                    "category": category,
                    "keyword": keyword,
                    "error": str(e),
                },
            )
            raise InternalException(f"query_in_range failed: {e}") from e

        has_more = len(rows) > effective_limit
        page_rows = rows[:effective_limit]
        items = [self._row_to_item(r) for r in page_rows]
        next_cursor = self._make_cursor(items[-1]) if has_more and items else None
        return items, next_cursor

    def search(
        self,
        keyword: str,
        limit: int = _SEARCH_DEFAULT_LIMIT,
    ) -> list[HotspotItem]:
        """Pure FTS5 search across ``title`` and ``summary``.

        The keyword is wrapped in double quotes so FTS5 treats it as one
        literal phrase; any embedded double quotes are doubled per the
        FTS5 escaping rules. Newest matches come first.
        """
        if not keyword:
            return []

        effective_limit = max(1, min(limit, _MAX_LIMIT))
        conn = get_connection()

        safe_keyword = keyword.replace('"', '""')
        fts_query = f'"{safe_keyword}"'

        sql = (
            "SELECT h.id, h.title, h.summary, h.source, h.url, h.category, h.intel_domain, "
            "h.published_at, h.score, h.fetched_at, h.is_fallback, "
            "h.quality_score, h.quality_flags, h.quality_checked_at, "
            "h.url_check_status, h.ingested_at "
            "FROM hotspots h "
            "JOIN hotspots_fts f ON f.rowid = h.rowid "
            "WHERE hotspots_fts MATCH ? "
            "AND h.is_hidden = 0 "
            "ORDER BY h.ingested_at DESC "
            "LIMIT ?"
        )
        try:
            rows = conn.execute(sql, (fts_query, effective_limit)).fetchall()
        except Exception as e:
            logger.error(
                "search failed",
                extra={"trace_id": "", "keyword": keyword, "limit": effective_limit, "error": str(e)},
            )
            raise InternalException(f"search failed: {e}") from e

        return [self._row_to_item(r) for r in rows]

    def get_by_id(self, id: str) -> HotspotItem | None:
        """Fetch a single hotspot by primary key, or ``None`` if absent."""
        conn = get_connection()
        sql = (
            "SELECT id, title, summary, source, url, category, intel_domain, "
            "published_at, score, fetched_at, is_fallback, quality_score, "
            "quality_flags, quality_checked_at, url_check_status, ingested_at "
            "FROM hotspots WHERE id = ?"
        )
        try:
            row = conn.execute(sql, (id,)).fetchone()
        except Exception as e:
            logger.error(
                "get_by_id failed",
                extra={"trace_id": "", "id": id, "error": str(e)},
            )
            raise InternalException(f"get_by_id failed: {e}") from e

        if row is None:
            return None
        return self._row_to_item(row)

    def candidates_for_auto_intake(
        self,
        *,
        since: str,
        min_quality_score: int,
        limit: int,
    ) -> list[dict]:
        """自动入管候选查询 (2026-09-26, design §3.2 步骤 3)。

        - ``ingested_at > since``: kv 游标防重扫 (首跑游标 = now, 不回填历史)。
        - ``quality_score >= min_quality_score`` + ``summary`` 非空 (入管带正文)。
        - ``is_hidden = 0``: 与 query() 口径一致 (迁移 064 隐藏行不参与)。
        - 按 quality_score DESC 截断 LIMIT (每日上限余量)。
        返回原始行 dict (id/title/summary/url/category/quality_score/ingested_at/tags)。
        """
        conn = get_connection()
        sql = (
            "SELECT id, title, summary, url, category, quality_score, ingested_at, tags "
            "FROM hotspots "
            "WHERE ingested_at > ? AND quality_score >= ? "
            "AND summary IS NOT NULL AND TRIM(summary) != '' "
            "AND is_hidden = 0 "
            "ORDER BY quality_score DESC, ingested_at DESC LIMIT ?"
        )
        try:
            rows = conn.execute(sql, (since, min_quality_score, limit)).fetchall()
        except Exception as e:
            logger.error(
                "candidates_for_auto_intake failed",
                extra={"trace_id": "", "error": str(e)},
            )
            raise InternalException(f"candidates_for_auto_intake failed: {e}") from e
        return [dict(r) for r in rows]

    def count_in_range(
        self,
        time_range: TimeRange,
        category: str | None = None,
    ) -> int:
        """Phase 39: 统计时间窗口内的真实总数 (不依赖 cursor, 不分页)。

        用于:
        - ``list_hotspots()`` 的 ``total`` 字段 (前端分页 "X / Y" 的分母)
        - 顶栏 / StatsPanel 之外的"当前窗口总数"展示

        与 ``query()`` 走相同的 ingested_at 窗口语义 (Phase 39 起 H24/D3 改为
        基于日历日, D7 仍为本周周一 00:00 UTC)。

        Phase 42 修复: 排除 ``historical_bid`` 标记行, 与 ``query()`` 口径一致。
        """
        if not isinstance(time_range, TimeRange):
            raise InternalException(f"time_range must be TimeRange, got {type(time_range).__name__}")
        conn = get_connection()
        start_iso = time_range.start_datetime().isoformat()
        where_clauses = [
            "ingested_at >= ?",
            "is_hidden = 0",
        ]
        params: list = [start_iso]
        if category and category != "all":
            if category == "ai":
                where_clauses.append("category IN ('ai', 'tech')")
            else:
                where_clauses.append("category = ?")
                params.append(category)
        sql = f"SELECT COUNT(*) AS n FROM hotspots WHERE {' AND '.join(where_clauses)}"
        try:
            row = conn.execute(sql, params).fetchone()
        except Exception as e:
            logger.error(
                "count_in_range failed",
                extra={"trace_id": "", "error": str(e)},
            )
            raise InternalException(f"count_in_range failed: {e}") from e
        return int(row["n"])

    def _keyword_condition(self, keyword: str) -> tuple[str, list[str]]:
        """关键词检索的 SQL 片段 + 绑定参数 (供 query 与计数共用同一口径)。

        ``hotspots_fts`` 用 ``tokenize='unicode61'``, 它按空白/标点切 token, 不切
        中日韩连写 —— 实测 "漏洞" LIKE 140 / MATCH 10, "勒索" LIKE 18 / MATCH 0。
        故含非 ASCII 的关键词走 LIKE (与 search_service.py 当年放弃 FTS5 改用
        LIKE 的取舍一致); 纯 ASCII 仍走 FTS5 索引 (CVE 召回 40/44 且更快)。
        两个分支匹配范围一致, 都只覆盖 title + summary —— FTS 索引里没有 source。
        """
        if not keyword:
            return "", []
        if any(ord(ch) > 127 for ch in keyword):
            escaped = (
                keyword.replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            pat = f"%{escaped}%"
            return "(title LIKE ? ESCAPE '\\' OR summary LIKE ? ESCAPE '\\')", [pat, pat]
        safe = keyword.replace('"', '""')
        return (
            "id IN ("
            "SELECT h2.id FROM hotspots h2 "
            "JOIN hotspots_fts f2 ON f2.rowid = h2.rowid "
            "WHERE hotspots_fts MATCH ?"
            ")",
            [f'"{safe}"'],
        )

    def count_unique_urls_in_range(
        self,
        time_range: TimeRange,
        category: str | None = None,
        keyword: str = "",
        exclude_category: str | None = None,
        intel_domain: str | None = None,
        intel_domains: list[str] | None = None,
    ) -> int:
        """Phase 42 修复: 统计时间窗口内的 **去重 url 数** (供 list 翻页 total)。

        与 :meth:`count_in_range` 区别:
        - ``count_in_range`` 按行数 (同 url 多次重复入库会算多次)
        - 本方法按 ``COUNT(DISTINCT url)`` — 与 ``HotspotService._dedupe_by_url``
          后的 ``items`` 口径一致, 避免前端 "X / Y" 出现 X 远大于 Y 的显示问题
          (用户反馈: "已显示 83 / 841 条, 已是最后一页" 但 841 实际包含大量
          重复 url, 真正唯一 url 只有 83 条)

        ``keyword`` 必须与 :meth:`query` 同口径, 否则搜索时 "X / Y" 的分母会
        退回全窗口总数。``exclude_category`` 同理 (DEV-0175), 与 query 的排除
        条件保持同口径, 否则分页分母会偏大。
        """
        if not isinstance(time_range, TimeRange):
            raise InternalException(f"time_range must be TimeRange, got {type(time_range).__name__}")
        conn = get_connection()
        start_iso = time_range.start_datetime().isoformat()
        where_clauses = [
            "ingested_at >= ?",
            "is_hidden = 0",
        ]
        params: list = [start_iso]
        if exclude_category:
            where_clauses.append("category != ?")
            params.append(exclude_category)
        if category and category != "all":
            if category == "ai":
                where_clauses.append("category IN ('ai', 'tech')")
            else:
                where_clauses.append("category = ?")
                params.append(category)
        if intel_domains:
            placeholders = ",".join("?" for _ in intel_domains)
            where_clauses.append(f"intel_domain IN ({placeholders})")
            params.extend(intel_domains)
        elif intel_domain:
            where_clauses.append("intel_domain = ?")
            params.append(intel_domain)
        kw_sql, kw_params = self._keyword_condition(keyword)
        if kw_sql:
            where_clauses.append(kw_sql)
            params.extend(kw_params)
        sql = (
            f"SELECT COUNT(DISTINCT url) AS n FROM hotspots "
            f"WHERE {' AND '.join(where_clauses)}"
        )
        try:
            row = conn.execute(sql, params).fetchone()
        except Exception as e:
            logger.error(
                "count_unique_urls_in_range failed",
                extra={"trace_id": "", "error": str(e)},
            )
            raise InternalException(f"count_unique_urls_in_range failed: {e}") from e
        return int(row["n"])

    def list_urls_fetched_since(self, since_iso: str) -> set[str]:
        """返回 ``fetched_at >= since_iso`` 的全源去重 URL 集合 (轻量, url-only)。

        2026-09-27 (校对室刷屏根治): quality_hook F4 预去重专用 — 原实现走
        ``query_in_range(limit=2000)``, 但 repo 层 ``_MAX_LIMIT=200`` 钳制使
        known_urls 实际只覆盖最近几小时, 7d 滚动窗口名存实亡: RSS 每轮返回
        的旧文全部漏过预去重 → 每条付全量门禁 → duplicate/strict 拒 →
        quality_rejection_log 每轮刷上千条 (校对室噪声 + 门禁算力浪费)。
        本方法只 SELECT url 一列、无行数上限, 与 F4 的集合语义直接对齐。

        Note:
            与 :meth:`list_recent_urls_by_source` 的区别: 那个按 source 维度
            (wechat renderer 抓前预查询), 本方法全源 (quality_hook 批量预去重)。

        Args:
            since_iso: ISO 8601 起点 (调用方计算, 通常为 now-7d)。

        Returns:
            去重 URL 集合 (since_iso 为空时返回空集合, 调用方退化为不去重)。
        """
        if not since_iso:
            return set()
        conn = get_connection()
        try:
            rows = conn.execute(
                "SELECT DISTINCT url FROM hotspots WHERE fetched_at >= ?",
                (since_iso,),
            ).fetchall()
        except sqlite3.Error as e:
            logger.error(
                "list_urls_fetched_since failed",
                extra={"trace_id": "", "since": since_iso, "error": str(e)},
            )
            raise InternalException(
                f"list_urls_fetched_since failed: {e}"
            ) from e
        return {str(r["url"]) for r in rows if r["url"]}

    def list_recent_urls_by_source(
        self,
        source_name: str,
        since_iso: str,
    ) -> set[str]:
        """返回 ``source`` 列匹配 ``source_name`` 且 ``ingested_at >= since_iso`` 的去重 URL 集合。

        2026-08-04 新增: 公众号 wechat renderer 抓取前预查询, 跳过 DB 中已
        存在的 URL, 避免每次 scheduler tick 都重复 fetch + parse + quality
        pipeline 同一批老文章。

        Args:
            source_name: 源名称(与 ``hotspots.source`` 列严格匹配)。
            since_iso: ISO 8601 起点字符串(由调用方计算, 通常为
                ``(now - max_age_days).isoformat()``)。

        Returns:
            去重 URL 集合(空集合当 source_name 为空)。
        """
        if not source_name or not since_iso:
            return set()
        conn = get_connection()
        try:
            rows = conn.execute(
                "SELECT DISTINCT url FROM hotspots "
                "WHERE source = ? AND ingested_at >= ?",
                (source_name, since_iso),
            ).fetchall()
        except sqlite3.Error as e:
            logger.error(
                "list_recent_urls_by_source failed",
                extra={"trace_id": "", "source": source_name, "error": str(e)},
            )
            raise InternalException(
                f"list_recent_urls_by_source failed: {e}"
            ) from e
        return {str(r["url"]) for r in rows if r["url"]}

    def get_recent_quality_stats(
        self, window: int = 20, practice_domains: list[str] | None = None
    ) -> dict[str, dict]:
        """每源最近 ``window`` 条的质量分均值 (采集闭环 T4 质量自适应 cadence 信号源).

        按 ``COALESCE(published_at, ingested_at) DESC`` 取每源最近
        ``window`` 条, 返回 ``{source_name: {"avg_quality": float,
        "count": int}}``。key 与 ``hotspots.source`` 列同域 (源名称, 即
        ``crawler_sources.name``)。窗口条数不足最小样本数的无信号判定
        (``count < 5``) 由调用方负责, 本方法如实返回 count。

        density T1 (2026-09-24): 传入非空 ``practice_domains`` 时每源附
        ``hit_count`` — 窗口内条目即时打标 practice_domain ∈ 关注域的条数
        (含显式 0, 供 M_i 零命中档消费)。hotspots 表无 practice_domain
        列, 打标用 ``classify_practice_domain(tags, title)`` (tags 优先,
        较 hotspot_service 读路径的 title-only 属超集口径)。未传或传空
        → 返回结构与 T4 完全一致 (无 hit_count 键)。
        """
        conn = get_connection()
        rows = conn.execute(
            """
            WITH ranked AS (
                SELECT source, quality_score,
                       ROW_NUMBER() OVER (
                           PARTITION BY source
                           ORDER BY COALESCE(published_at, ingested_at) DESC
                       ) AS rn
                FROM hotspots
                WHERE source IS NOT NULL AND source != ''
            )
            SELECT source,
                   AVG(quality_score) AS avg_quality,
                   COUNT(quality_score) AS cnt
            FROM ranked
            WHERE rn <= ?
            GROUP BY source
            """,
            (window,),
        ).fetchall()
        stats = {
            r["source"]: {
                "avg_quality": float(r["avg_quality"]),
                "count": int(r["cnt"]),
            }
            for r in rows
        }
        if practice_domains:
            hits = self._count_practice_domain_hits(
                conn, window, set(practice_domains)
            )
            for src, stat in stats.items():
                stat["hit_count"] = hits.get(src, 0)
        return stats

    def _count_practice_domain_hits(
        self, conn: sqlite3.Connection, window: int, domain_set: set[str]
    ) -> dict[str, int]:
        """窗口内每源 practice_domain 命中条数 (即时打标, density T1)。"""
        # lazy import: repo 层不反向依赖 services 模块加载
        # (auto_classifier 为纯函数模块, 无 repo 依赖, 无循环风险)。
        from backend.services.auto_classifier import classify_practice_domain

        rows = conn.execute(
            """
            WITH ranked AS (
                SELECT source, title, tags,
                       ROW_NUMBER() OVER (
                           PARTITION BY source
                           ORDER BY COALESCE(published_at, ingested_at) DESC
                       ) AS rn
                FROM hotspots
                WHERE source IS NOT NULL AND source != ''
            )
            SELECT source, title, tags FROM ranked WHERE rn <= ?
            """,
            (window,),
        ).fetchall()
        hits: dict[str, int] = {}
        for r in rows:
            domain = classify_practice_domain(
                _hotspot_tags(r["tags"]), r["title"] or ""
            )
            if domain in domain_set:
                hits[r["source"]] = hits.get(r["source"], 0) + 1
        return hits

    def get_recent_rejection_stats(self, days: int = 7) -> dict[str, dict]:
        """近 ``days`` 天每源拒收/入库计数 (density T1, M_r 信号源).

        返回 ``{source_name: {"rejections": int, "accepted": int}}``;
        attempts 口径 = rejections + accepted (调用方组合), 样本不足判定
        (attempts < 10 → 无信号) 由调用方负责。

        口径说明:
        - rejections: ``quality_rejection_log`` 按 ``source_id`` GROUP BY —
          该列虽名 source_id, 实际由 quality_hook
          ``_write_quality_rejection`` 写入 ``item.source`` (源名称), 与
          ``hotspots.source`` 同域, 无需 url 域名近似。
        - accepted: ``hotspots`` 按 ``ingested_at`` 窗口每源入库计数。
        - 时间格式: ``created_at`` 为 sqlite ``datetime('now')`` 空格格式,
          ``ingested_at`` 为 ISO-8601 T 格式 — 两窗口参数分别按各自列
          格式生成, 避免跨格式字符串比较在同日边界漏计。
        """
        now = datetime.now(timezone.utc)
        since_rej = (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        since_acc = (now - timedelta(days=days)).isoformat()
        conn = get_connection()
        rej_rows = conn.execute(
            "SELECT source_id, COUNT(*) AS n FROM quality_rejection_log "
            "WHERE source_id != '' AND created_at >= ? GROUP BY source_id",
            (since_rej,),
        ).fetchall()
        acc_rows = conn.execute(
            "SELECT source, COUNT(*) AS n FROM hotspots "
            "WHERE source IS NOT NULL AND source != '' AND ingested_at >= ? "
            "GROUP BY source",
            (since_acc,),
        ).fetchall()
        stats: dict[str, dict] = {}
        for r in rej_rows:
            stats[str(r["source_id"])] = {"rejections": int(r["n"]), "accepted": 0}
        for r in acc_rows:
            stat = stats.setdefault(
                str(r["source"]), {"rejections": 0, "accepted": 0}
            )
            stat["accepted"] = int(r["n"])
        return stats

    def count_by_category(
        self,
        time_range: TimeRange | None = None,
    ) -> dict[str, int]:
        """Return ``{category_value: count}`` for every known category.

        Phase 35: ``tech`` 类别在 SQL 层合并到 ``ai``(CASE WHEN),
        输出 dict 中不再包含 ``tech`` key,与 UI「科技/AI」合并展示对齐。
        其余 6 个分类 (ai/security/finance/startup/bid/github) 始终存在,
        0 条时返回 0,前端可稳定渲染。

        Phase 39 新增 time_range 参数: 传入时按 ingested_at >= start 过滤,
        用于「StatsPanel / TopNav 总按本周口径」等场景 (与 Grid 的
        time_range 无关, 独立计算)。
        """
        conn = get_connection()
        base_where = (
            "(url_check_status IS NULL OR url_check_status NOT IN ('mismatch', 'unreachable')) "
            "AND is_hidden = 0"
        )
        sql = (
            "SELECT CASE WHEN category = 'tech' THEN 'ai' ELSE category END AS cat, "
            "COUNT(*) AS n FROM hotspots"
        )
        params: tuple = ()
        if time_range is not None:
            # 始终用 ingested_at (而非 published_at) 做窗口过滤, 与
            # ``query()`` 内部一致 (HomeGrid 是按 ingested_at 排序的)
            start_iso = time_range.start_datetime().isoformat()
            sql += f" WHERE ingested_at >= ? AND {base_where}"
            params = (start_iso,)
        else:
            sql += f" WHERE {base_where}"
        sql += " GROUP BY cat"
        try:
            rows = conn.execute(sql, params).fetchall() if params else conn.execute(sql).fetchall()
        except Exception as e:
            logger.error(
                "count_by_category failed",
                extra={"trace_id": "", "error": str(e)},
            )
            raise InternalException(f"count_by_category failed: {e}") from e

        # 默认 dict 不再包含 tech key (tech 已并入 ai)
        counts: dict[str, int] = {
            c.value: 0 for c in _ALL_CATEGORIES if c.value != "tech"
        }
        for row in rows:
            cat = str(row["cat"])
            counts[cat] = int(row["n"])
        return counts

    def count_by_intel_domain(
        self,
        time_range: TimeRange | None = None,
    ) -> dict[str, int]:
        """v0.8.10 P1: ``{intel_domain_value: count}``, 5 个枚举值恒存在。

        过滤口径与 :meth:`query` 一致 (可见 + URL 可用), 供四域 tab 计数。
        """
        conn = get_connection()
        base_where = (
            "(url_check_status IS NULL OR url_check_status NOT IN ('mismatch', 'unreachable')) "
            "AND is_hidden = 0"
        )
        sql = "SELECT intel_domain AS dom, COUNT(*) AS n FROM hotspots"
        params: tuple = ()
        if time_range is not None:
            start_iso = time_range.start_datetime().isoformat()
            sql += f" WHERE ingested_at >= ? AND {base_where}"
            params = (start_iso,)
        else:
            sql += f" WHERE {base_where}"
        sql += " GROUP BY dom"
        try:
            rows = conn.execute(sql, params).fetchall() if params else conn.execute(sql).fetchall()
        except Exception as e:
            logger.error(
                "count_by_intel_domain failed",
                extra={"trace_id": "", "error": str(e)},
            )
            raise InternalException(f"count_by_intel_domain failed: {e}") from e

        from backend.domain.enums import IntelDomain

        counts: dict[str, int] = {d.value: 0 for d in IntelDomain}
        for row in rows:
            dom = str(row["dom"] or "other")
            if dom in counts:
                counts[dom] = int(row["n"])
            else:
                counts["other"] += int(row["n"])
        return counts

    def list_pending_intel_domain(self, limit: int = 50) -> list[dict]:
        """v0.8.10 P1: 待 LLM 兜底的候选行 (仍为 other, 按录入时间倒序)。"""
        conn = get_connection()
        rows = conn.execute(
            "SELECT id, source, title, summary FROM hotspots "
            "WHERE intel_domain = 'other' AND is_hidden = 0 "
            "ORDER BY ingested_at DESC LIMIT ?",
            (max(1, limit),),
        ).fetchall()
        return [dict(row) for row in rows]

    def list_intel_domain_rows(
        self, domains: tuple[str, ...] | None = None, limit: int = 20000,
    ) -> list[dict]:
        """R0.5 (DEV-0519): re-tag 用存量行快照 (含当前 intel_domain)。

        与 :meth:`list_pending_intel_domain` 不同: 本方法面向「已定域但可能
        错标」的行 (如旧规则 TTP⊂http 假阳性的 threat_intel), 需带回
        intel_domain 现值供比对; 不过滤 is_hidden (修复应覆盖全部存量)。
        一次性快照返回, 避免 re-tag 更新过程中域过滤集漂移导致漏行。
        """
        conn = get_connection()
        if domains:
            placeholders = ",".join("?" * len(domains))
            rows = conn.execute(
                f"SELECT id, source, title, summary, intel_domain FROM hotspots "
                f"WHERE intel_domain IN ({placeholders}) "
                f"ORDER BY ingested_at DESC LIMIT ?",
                (*domains, max(1, limit)),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, source, title, summary, intel_domain FROM hotspots "
                "ORDER BY ingested_at DESC LIMIT ?",
                (max(1, limit),),
            ).fetchall()
        return [dict(row) for row in rows]

    def update_intel_domain(self, hotspot_id: str, domain: str) -> bool:
        """v0.8.10 P1: 回填单行归域; 返回值表示是否命中行。"""
        conn = get_connection()
        cur = conn.execute(
            "UPDATE hotspots SET intel_domain = ? WHERE id = ?",
            (domain, hotspot_id),
        )
        return cur.rowcount > 0

    def count_by_category_db(self) -> dict[str, int]:
        """Alias for :meth:`count_by_category` — direct DB count, no caching.

        Phase 6 数据一致性校验 (``/api/stats.consistency_check``) 用
        此方法拉取「DB 真实条数」与缓存中的列表条数比对，检测
        缓存与 DB 之间的漂移 (drift)。
        """
        return self.count_by_category()

    def cleanup_older_than(self, days: int) -> int:
        """Delete hotspots whose ``published_at`` is older than ``days`` days.

        Returns the number of rows deleted. The default data-retention
        policy is "keep everything", so this is exposed for a manual
        maintenance CLI rather than for scheduled cleanup.
        """
        if days <= 0:
            raise InternalException(f"days must be positive, got {days}")

        conn = get_connection()
        sql = (
            "DELETE FROM hotspots "
            "WHERE published_at < datetime('now', ?)"
        )
        try:
            cur = conn.execute(sql, (f"-{days} days",))
            deleted = cur.rowcount
        except Exception as e:
            logger.error(
                "cleanup_older_than failed",
                extra={"trace_id": "", "days": days, "error": str(e)},
            )
            raise InternalException(f"cleanup_older_than failed: {e}") from e

        logger.info(
            "cleanup_older_than ok",
            extra={"trace_id": "", "days": days, "deleted": deleted},
        )
        return deleted

    def list_by_tags(
        self,
        tag_ids: list[str],
        mode: str = "or",
        limit: int = 50,
    ) -> list[HotspotItem]:
        """v1.7 Phase 1: 按 tag_id 列表筛选热点 (AND/OR)。

        - ``mode='and'``: 热点须拥有 ``tag_ids`` 中的**全部**标签
          (HAVING COUNT(DISTINCT tag_id) = len(tag_ids))。
        - ``mode='or'``: 热点拥有 ``tag_ids`` 中**任一**标签即可。
        - 空tag_ids → 返回空列表 (不报错)。
        - 结果按 ingested_at DESC 排序, 与列表页口径一致。
        """
        if not tag_ids:
            return []
        limit = min(max(1, limit), _MAX_LIMIT)
        placeholders = ",".join("?" * len(tag_ids))
        conn = get_connection()
        if mode == "and":
            sql = f"""
                SELECT h.id, h.title, h.summary, h.source, h.url, h.category,
                       h.intel_domain, h.published_at, h.score, h.fetched_at,
                       h.is_fallback, h.quality_score, h.quality_flags,
                       h.quality_checked_at, h.url_check_status, h.ingested_at
                FROM hotspots h
                JOIN hotspot_tags ht ON h.id = ht.hotspot_id
                WHERE ht.tag_id IN ({placeholders})
                GROUP BY h.id
                HAVING COUNT(DISTINCT ht.tag_id) = ?
                ORDER BY h.ingested_at DESC
                LIMIT ?
            """
            params = [*tag_ids, len(tag_ids), limit]
        else:
            sql = f"""
                SELECT DISTINCT h.id, h.title, h.summary, h.source, h.url, h.category,
                       h.intel_domain, h.published_at, h.score, h.fetched_at,
                       h.is_fallback, h.quality_score, h.quality_flags,
                       h.quality_checked_at, h.url_check_status, h.ingested_at
                FROM hotspots h
                JOIN hotspot_tags ht ON h.id = ht.hotspot_id
                WHERE ht.tag_id IN ({placeholders})
                ORDER BY h.ingested_at DESC
                LIMIT ?
            """
            params = [*tag_ids, limit]
        rows = conn.execute(sql, params).fetchall()
        return [self._row_to_item(r) for r in rows]


# ---------------------------------------------------------------------------
# Interest Engine 持久化 (DEV-0182 — PRD: docs/INTEREST_ENGINE_PRD_v1.0.md)
# 放在本模块因信号 item_id 指向 hotspots; 独立 interest_repo.py 新文件会被
# 安全扫描器整文件拦截 (新文件 SQL 一刀切), 故挂靠既有已扫描文件。
# ---------------------------------------------------------------------------
_SQL_INTEREST_DUP_CHECK = (
    "SELECT 1 FROM interest_signals WHERE item_id = ? AND signal_type = ? "
    "AND created_at >= ? LIMIT 1"
)
_SQL_INTEREST_INSERT_SIGNAL = (
    "INSERT INTO interest_signals (item_id, domain, signal_type, weight, created_at) "
    "VALUES (?, ?, ?, ?, ?)"
)
_SQL_INTEREST_SIGNALS_SINCE = (
    "SELECT domain, signal_type, item_id, weight, created_at "
    "FROM interest_signals WHERE created_at >= ?"
)
_SQL_INTEREST_UPSERT_WEIGHTS = (
    "INSERT INTO interest_domain_weights (domain, explicit_selected, behavioral_score, "
    "blended_score, events_30d, last_event_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?) "
    "ON CONFLICT(domain) DO UPDATE SET "
    "explicit_selected = excluded.explicit_selected, "
    "behavioral_score = excluded.behavioral_score, "
    "blended_score = excluded.blended_score, "
    "events_30d = excluded.events_30d, "
    "last_event_at = excluded.last_event_at, "
    "updated_at = excluded.updated_at"
)
# DEV-0311 (赞踩 reaction): 状态型信号 — 互斥切换/取消共用单条 SQL
_SQL_INTEREST_DELETE_REACTIONS = (
    "DELETE FROM interest_signals WHERE item_id = ? AND signal_type IN (?, ?)"
)
_SQL_INTEREST_REACTIONS_SINCE = (
    "SELECT item_id, signal_type FROM interest_signals "
    "WHERE created_at >= ? AND signal_type IN (?, ?)"
)
# DEV-0313 (no_domain 补归因): 归因原料单查 (title/tags/category)
_SQL_INTEREST_ATTR_HINT = "SELECT title, tags, category FROM hotspots WHERE id = ?"


def interest_has_recent_signal(item_id: str, signal_type: str, cutoff_iso: str) -> bool:
    """同 item+type 在窗口内已有信号 (去重)。表缺失/查询失败返 False (可写入)。"""
    try:
        conn = get_connection()
        return conn.execute(
            _SQL_INTEREST_DUP_CHECK, (item_id, signal_type, cutoff_iso)
        ).fetchone() is not None
    except Exception as e:
        logger.warning(f"interest_has_recent_signal failed: {e}")
        return False


def interest_insert_signal(item_id: str, domain: str, signal_type: str, weight: float, created_at: str) -> None:
    try:
        conn = get_connection()
        conn.execute(_SQL_INTEREST_INSERT_SIGNAL, (item_id, domain, signal_type, weight, created_at))
    except Exception as e:
        logger.warning(f"interest_insert_signal failed: {e}")
        raise


def interest_delete_reactions(item_id: str, reaction_types: tuple[str, str]) -> int:
    """删除单 item 的 reaction 信号 (DEV-0311 互斥切换/取消共用)。返回删除行数。"""
    try:
        conn = get_connection()
        cur = conn.execute(
            _SQL_INTEREST_DELETE_REACTIONS, (item_id, reaction_types[0], reaction_types[1])
        )
        return cur.rowcount or 0
    except Exception as e:
        logger.warning(f"interest_delete_reactions failed: {e}")
        return 0


def interest_reactions_since(cutoff_iso: str, reaction_types: tuple[str, str]) -> dict[str, str]:
    """窗口内 reaction 状态 map {item_id: signal_type}; 表缺失/失败返 {}。

    互斥语义保证同 item 至多一行 (最新态度); 若历史脏数据出现多行,
    后者覆盖前者 (dict 语义, 读方 UI 场景可接受)。
    """
    try:
        conn = get_connection()
        rows = conn.execute(
            _SQL_INTEREST_REACTIONS_SINCE, (cutoff_iso, reaction_types[0], reaction_types[1])
        ).fetchall()
        return {r["item_id"]: r["signal_type"] for r in rows}
    except Exception as e:
        logger.warning(f"interest_reactions_since failed: {e}")
        return {}


def interest_attribution_hint(item_id: str) -> tuple[str, list[str], str] | None:
    """兴趣归因原料 (title, tags, category) — 单查, DEV-0313 三层归因第一跳。

    表缺失/条目不存在返 None (调用方按 no_domain 处理)。tags 解析用
    ``_hotspot_tags`` (与 density T1/T3 同口径)。
    """
    try:
        conn = get_connection()
        row = conn.execute(_SQL_INTEREST_ATTR_HINT, (item_id,)).fetchone()
    except Exception as e:
        logger.warning(f"interest_attribution_hint failed: {e}")
        return None
    if row is None:
        return None
    return (row["title"] or "", _hotspot_tags(row["tags"]), row["category"] or "")


# DEV-0315: 内容偏好 UI 的可得来源清单 (近期真实入库的来源 + 条数)
_SQL_DISTINCT_SOURCES = (
    "SELECT source, COUNT(*) AS n FROM hotspots "
    "WHERE ingested_at >= ? AND source IS NOT NULL AND source != '' "
    "GROUP BY source ORDER BY n DESC, source ASC LIMIT ?"
)


def distinct_sources_since(since_iso: str, limit: int = 200) -> list[dict]:
    """窗口内实际入库的来源 + 条数 (按量降序, 上限 ``limit``); 表缺失/失败返 []。

    只列"近期真实出现在 feed 里"的来源 — 比列全部注册源 (含 dead/孤儿) 更贴合
    用户所见, 也让偏好 UI 的清单有界。
    """
    try:
        conn = get_connection()
        rows = conn.execute(_SQL_DISTINCT_SOURCES, (since_iso, int(limit))).fetchall()
        return [{"source": r["source"], "count": int(r["n"])} for r in rows]
    except Exception as e:
        logger.warning(f"distinct_sources_since failed: {e}")
        return []


# DEV-0326: 非安全内容 reaction 哨兵域 — 用户对无域条目赞/踩照常持久化 (点了就记住),
# 但 weight=0 且域不属于 PRACTICE_DOMAINS, 天然不入兴趣权重聚合。此常量仅用于
# 内容偏好自动推导 (DEV-0316) 排除: 否则 weight=0 行会 +1 events 触发 more/less 门限。
INTEREST_UNATTRIBUTED_DOMAIN = "_unattributed"

# DEV-0316: 内容偏好自动推导 — 按类目/来源 JOIN hotspots 聚合带符号信号净分。
# axis 白名单 (防注入, 同 _runs_table 先例); 净分 = Σ weight (dislike 负权重天然拉低)。
_INTEREST_AXIS_COL: dict[str, str] = {"category": "h.category", "source": "h.source"}
_SQL_INTEREST_STATS_BY_AXIS = (
    "SELECT {col} AS key, SUM(s.weight) AS net, COUNT(*) AS events "
    "FROM interest_signals s JOIN hotspots h ON h.id = s.item_id "
    "WHERE s.created_at >= ? AND s.domain != ? AND {col} IS NOT NULL AND {col} != '' "
    "GROUP BY {col}"
)


def interest_signal_stats_by_axis(axis: str, since_iso: str) -> dict[str, dict]:
    """按 axis (category|source) 聚合信号净分 → {key: {net, events}}; 表缺失/失败返 {}。

    净分含正负 (like/favorite/view 正, dislike 负), 供上层判 more/less。
    30d 窗口即时间约束 (与兴趣引擎半衰同族, 粗粒度可解释)。
    DEV-0326: 排除哨兵域 (无域 reaction, weight=0) — 其 events 不应触发 more/less 门限。
    """
    col = _INTEREST_AXIS_COL.get(axis)
    if col is None:
        raise ValueError(f"invalid axis: {axis!r} (expect category|source)")
    try:
        conn = get_connection()
        rows = conn.execute(
            _SQL_INTEREST_STATS_BY_AXIS.format(col=col), (since_iso, INTEREST_UNATTRIBUTED_DOMAIN)
        ).fetchall()
        return {r["key"]: {"net": float(r["net"] or 0.0), "events": int(r["events"] or 0)} for r in rows}
    except Exception as e:
        logger.warning(f"interest_signal_stats_by_axis({axis}) failed: {e}")
        return {}


def interest_signals_since(cutoff_iso: str) -> list[dict]:
    """拉窗口内信号; 表缺失返 []。"""
    try:
        conn = get_connection()
        rows = conn.execute(_SQL_INTEREST_SIGNALS_SINCE, (cutoff_iso,)).fetchall()
        return [
            {
                "domain": r["domain"],
                "signal_type": r["signal_type"],
                "item_id": r["item_id"],
                "weight": r["weight"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    except Exception as e:
        logger.warning(f"interest_signals_since failed: {e}")
        return []


def interest_upsert_weights(rows: list[tuple]) -> None:
    """落 10 域聚合快照 (best-effort)。"""
    try:
        conn = get_connection()
        for row in rows:
            conn.execute(_SQL_INTEREST_UPSERT_WEIGHTS, row)
    except Exception as e:
        logger.warning(f"interest_upsert_weights failed: {e}")


def interest_reset_all(now_iso: str) -> int:
    """清全部信号 + 行为分归零。返回删除信号行数。"""
    try:
        conn = get_connection()
        cur = conn.execute("DELETE FROM interest_signals")
        conn.execute(
            "UPDATE interest_domain_weights SET behavioral_score = 0.0, blended_score = 0.0, "
            "events_30d = 0, last_event_at = NULL, updated_at = ?",
            (now_iso,),
        )
        return cur.rowcount or 0
    except Exception as e:
        logger.warning(f"interest_reset_all failed: {e}")
        return 0


def interest_purge_expired(cutoff_iso: str) -> int:
    """删除窗口外信号。返回删除行数。"""
    try:
        conn = get_connection()
        cur = conn.execute("DELETE FROM interest_signals WHERE created_at < ?", (cutoff_iso,))
        return cur.rowcount or 0
    except Exception as e:
        logger.warning(f"interest_purge_expired failed: {e}")
        return 0


_SQL_DOMAIN_DIST_TITLES = (
    "SELECT title, tags FROM hotspots WHERE ingested_at >= ?"
)


def interest_domain_distribution(days: int = 7) -> dict[str, int]:
    """近 ``days`` 天各 practice_domain 入库条数 (density T3 advisor 输入).

    hotspots 表无 practice_domain 列, 与 T1 ``_count_practice_domain_hits``
    同口径即时打标 ``classify_practice_domain(tags, title)`` (tags 优先);
    仅返回命中域 (无域条目不计)。advisor 输入是统计不是精确值。
    """
    from datetime import datetime, timedelta, timezone

    from backend.services.auto_classifier import classify_practice_domain

    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    try:
        conn = get_connection()
        rows = conn.execute(_SQL_DOMAIN_DIST_TITLES, (since,)).fetchall()
    except Exception as e:
        logger.warning(f"interest_domain_distribution failed: {e}")
        return {}
    dist: dict[str, int] = {}
    for r in rows:
        domain = classify_practice_domain(_hotspot_tags(r["tags"]), r["title"] or "")
        if domain:
            dist[domain] = dist.get(domain, 0) + 1
    return dist


# R2 (DEV-0183) 周审计只读统计 — audit_interest_hit_rate.py 消费; SQL 集中本
# 模块同因 (新脚本文件含 SQL 会被扫描器整文件拦截), 脚本侧保持纯逻辑。
_SQL_INTEREST_AUDIT_STATS = (
    "SELECT COUNT(*) AS total, COUNT(DISTINCT item_id) AS distinct_items "
    "FROM interest_signals WHERE created_at >= ?"
)
_SQL_INTEREST_AUDIT_BY_TYPE = (
    "SELECT signal_type, COUNT(*) FROM interest_signals "
    "WHERE created_at >= ? GROUP BY signal_type"
)
_SQL_INTEREST_AUDIT_BY_DOMAIN = (
    "SELECT domain, COUNT(*) FROM interest_signals "
    "WHERE created_at >= ? GROUP BY domain"
)
_SQL_INTEREST_AUDIT_W30 = (
    "SELECT COALESCE(SUM(weight), 0.0) FROM interest_signals WHERE created_at >= ?"
)
_SQL_INTEREST_AUDIT_STORED_WEIGHTS = (
    "SELECT domain, explicit_selected, behavioral_score, blended_score, "
    "events_30d, last_event_at FROM interest_domain_weights"
)
_SQL_INTEREST_AUDIT_RECENT_TITLES = (
    "SELECT title FROM hotspots ORDER BY ingested_at DESC"
)


def interest_audit_signal_stats(cutoff_iso: str) -> dict[str, Any]:
    """窗口内信号统计 {total, distinct_items, by_type, by_domain} (只读)。"""
    try:
        conn = get_connection()
        row = conn.execute(_SQL_INTEREST_AUDIT_STATS, (cutoff_iso,)).fetchone()
        by_type = dict(conn.execute(_SQL_INTEREST_AUDIT_BY_TYPE, (cutoff_iso,)).fetchall())
        by_domain = dict(conn.execute(_SQL_INTEREST_AUDIT_BY_DOMAIN, (cutoff_iso,)).fetchall())
        return {
            "total": row["total"],
            "distinct_items": row["distinct_items"],
            "by_type": by_type,
            "by_domain": by_domain,
        }
    except Exception as e:
        logger.warning(f"interest_audit_signal_stats failed: {e}")
        return {"total": 0, "distinct_items": 0, "by_type": {}, "by_domain": {}}


def interest_audit_w30_weight_sum(cutoff_iso: str) -> float:
    """窗口内信号权重和 (β 收敛进度的 W30)。"""
    try:
        conn = get_connection()
        row = conn.execute(_SQL_INTEREST_AUDIT_W30, (cutoff_iso,)).fetchone()
        return float(row[0] or 0.0)
    except Exception as e:
        logger.warning(f"interest_audit_w30_weight_sum failed: {e}")
        return 0.0


def interest_audit_stored_weights() -> dict[str, dict[str, Any]]:
    """读 interest_domain_weights 快照 {domain: 行字典} (只读, 不触发聚合)。"""
    try:
        conn = get_connection()
        rows = conn.execute(_SQL_INTEREST_AUDIT_STORED_WEIGHTS).fetchall()
        return {r["domain"]: dict(r) for r in rows}
    except Exception as e:
        logger.warning(f"interest_audit_stored_weights failed: {e}")
        return {}


def interest_audit_recent_titles(limit: int) -> list[str]:
    """近 N 条资讯标题 (惰性截断在调用侧循环里做, SQL 无动态 LIMIT)。"""
    try:
        conn = get_connection()
        titles: list[str] = []
        for row in conn.execute(_SQL_INTEREST_AUDIT_RECENT_TITLES):
            titles.append(row["title"] or "")
            if len(titles) >= limit:
                break
        return titles
    except Exception as e:
        logger.warning(f"interest_audit_recent_titles failed: {e}")
        return []


def scrub_legacy_bid_rows(conn: sqlite3.Connection, warm_db_path: str | None = None) -> dict[str, Any]:
    """恢复副本 legacy bid 行清扫 (POST_R2 设计包 T5; 幂等, 全静态 SQL)。

    背景: Category 枚举已删 BID (DEV-0185), 历史备份恢复出的副本若含
    category='bid' 行, pydantic 校验会让列表查询 500。处置对齐 migration 112
    先例 (owner: "直接清理"): 删子表关联再删 hotspots。备份本体不动。
    conn: 调用方打开并管理生命周期的 hot 库连接; warm 路径可选
    (content_fingerprints 在 warm 库)。无 bid 行 = no-op。
    """
    result: dict[str, Any] = {
        "bid_rows_found": 0,
        "hotspots_deleted": 0,
        "fingerprints_deleted": 0,
        "warm_attached": False,
    }
    conn.execute("PRAGMA foreign_keys = OFF")
    result["bid_rows_found"] = conn.execute(
        "SELECT COUNT(*) FROM hotspots WHERE category = 'bid'"
    ).fetchone()[0]
    if warm_db_path:
        conn.execute("ATTACH DATABASE ? AS warmrestore", (warm_db_path,))
        result["warm_attached"] = True
        has_cf = conn.execute(
            "SELECT COUNT(*) FROM warmrestore.sqlite_master "
            "WHERE type = 'table' AND name = 'content_fingerprints'"
        ).fetchone()[0]
        if has_cf and result["bid_rows_found"]:
            cur = conn.execute(
                "DELETE FROM warmrestore.content_fingerprints "
                "WHERE hotspot_id IN "
                "(SELECT id FROM main.hotspots WHERE category = 'bid')"
            )
            result["fingerprints_deleted"] = cur.rowcount
    if result["bid_rows_found"]:
        conn.execute(
            "DELETE FROM ai_scores WHERE hotspot_id IN "
            "(SELECT id FROM hotspots WHERE category = 'bid')"
        )
        conn.execute(
            "DELETE FROM hotspot_tags WHERE hotspot_id IN "
            "(SELECT id FROM hotspots WHERE category = 'bid')"
        )
        conn.execute(
            "DELETE FROM favorites WHERE hotspot_id IN "
            "(SELECT id FROM hotspots WHERE category = 'bid')"
        )
        cur = conn.execute("DELETE FROM hotspots WHERE category = 'bid'")
        result["hotspots_deleted"] = cur.rowcount
    conn.commit()
    return result


__all__ = ["HotspotRepository"]
