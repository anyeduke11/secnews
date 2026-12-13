"""质量门禁钩子 Mixin（v1.8 R3 从 base.py 拆出）。

``QualityGatesMixin`` 承载 BaseCollector 的 Phase 3.5 质量门禁集成：

- ``_skip_quality``      — ClassVar 开关，测试置 True 跳过门禁
- ``_run_quality_gates`` — 跑 :class:`QualityGatePipeline`

依赖宿主类的 ``logger`` 属性；quality 相关依赖全部惰性导入，
保持与原 base.py 行为一致（DB 不可用时兜底跳过）。
"""
from __future__ import annotations

from backend.collectors.parsing import _now_utc
from backend.domain.models import HotspotItem


class QualityGatesMixin:
    """BaseCollector 的质量门禁集成（依赖宿主类的 ``logger``）。"""

    # ------------------------------------------------------------------
    # Phase 3.5 — 质量门禁集成
    # ------------------------------------------------------------------
    # ``True`` 时 collect() 跳过同步门禁（fallback 路径也跳过）。
    # 测试可在 setUp() 里置 True 避免构造 QualityConfig 依赖。
    _skip_quality: bool = False

    # v4.4 (P0-2): 命中以下 flag 的 item 视为重复，直接不入库。
    # 覆盖 DuplicateGate 全部 6 种重复判定（URL 规范化 / URL 原样 /
    # simhash 标题 / jaccard 标题 / 正文 hash / 同 URL 歧义 loser）。
    DUPLICATE_FLAGS: frozenset[str] = frozenset({
        "url_duplicate",
        "url_duplicate_canonical",
        "similar_title_duplicate",
        "simhash_title_duplicate",
        "content_hash_duplicate",
        "title_replaced",
    })

    async def _run_quality_gates(
        self, items: list[HotspotItem]
    ) -> list[HotspotItem]:
        """跑 :class:`QualityGatePipeline`；fallback 数据原样保留。

        Phase 9.2: 改为 async，每个 item 用 :func:`asyncio.to_thread` 包到
        thread pool 跑，避免 FinalUrlGate 内部 sync urllib 阻塞 event loop。
        """
        import asyncio

        from backend.exceptions import QualityGateFailed
        from backend.quality.config import QualityConfig
        from backend.quality.pipeline import (
            QualityGatePipeline,
            build_context,
        )

        try:
            cfg = QualityConfig()
        except Exception as e:  # pragma: no cover — DB 不可用时兜底
            self.logger.warning(
                f"QualityConfig init failed, skip gates: {e}"
            )
            return items

        # 预拉取 URL / title 集合
        existing_urls: set[str] = set()
        existing_titles: list[str] = []
        try:
            from backend.repository.hotspot_repo import HotspotRepository

            hrepo = HotspotRepository()
            # P2-2: 去重窗口用「滚动 7 天」而非 TimeRange.D7 (本周一 00:00 起) —
            # D7 的日历周语义是 UI 展示约定, 用于去重会让上周入库的条目
            # 本周被重复抓取时不在去重视野内 → 系统性跨周重复入库。
            from datetime import datetime, timedelta, timezone
            now_utc = datetime.now(timezone.utc)
            roll_start = now_utc - timedelta(days=7)
            # 2026-09-27 校对室刷屏根治: 原走 query_in_range(limit=2000),
            # 被 repo 层 _MAX_LIMIT=200 钳制 → known_urls 只覆盖最近几小时,
            # 7d 滚动窗口名存实亡 → RSS 旧文每轮漏过预去重 → 全量门禁 →
            # duplicate/strict 拒 → quality_rejection_log 每轮刷上千条
            # (实测 24h 1595 条, FreeBuf/安全客占大头)。改用 url-only 轻量
            # 查询, 真覆盖 7d; title 集合仍走原 200 行查询 (供 DuplicateGate
            # 相似标题检测, 该场景本就只关心最近条目)。
            # D-3: async 内同步 sqlite → to_thread
            existing_urls = await asyncio.to_thread(
                hrepo.list_urls_fetched_since, roll_start.isoformat()
            )
            db_items, _ = await asyncio.to_thread(
                hrepo.query_in_range,
                start=roll_start,
                end=now_utc,
                limit=2000,
            )
            existing_titles = [it.title for it in db_items]
        except Exception:  # noqa: S110  # 窗口标题查询失败按无历史处理, 不误判重复
            pass

        # v085-review F4 (P0-1): 门禁前 URL 预去重 — RSS 每轮返回全量 feed,
        # 重复条目以前要付完全量门禁 (每条 2 次 to_thread 线程跳转) 才被
        # DuplicateGate/service dedup 判死, 实测每轮数千条。这里用与
        # DuplicateGate 同源的 canonicalize_url (quality 版, 非 simhash 版)
        # 对 existing_urls 预筛, 命中直接跳过。不写 rejection 行 — 避免
        # v4.4 已根治的「每轮重复写 quality_rejection_log」膨胀回潮。
        canonicalize_url = None
        known_urls: set[str] = set()
        if existing_urls:
            try:
                from backend.quality.url_canonicalize import (
                    canonicalize_url as _canon,
                )
                known_urls = {c for c in (_canon(u) for u in existing_urls) if c}
                canonicalize_url = _canon
            except Exception:
                known_urls = set()

        # Phase 8 Addendum: 构造本批次 url/title/source 三元组，注入到
        # context.url_title_pairs，供 DuplicateGate 做"同 URL 不同 title"
        # 歧义识别。失败/字段缺失时退化为空列表（DuplicateGate 会跳过该检测）。
        url_title_pairs: list[dict] = []
        try:
            url_title_pairs = [
                {
                    "url": str(it.url),
                    "title": it.title,
                    "source": it.source,
                    "id": it.id,
                    "is_fallback": it.is_fallback,
                    "fetched_at": it.fetched_at,
                }
                for it in items
            ]
        except Exception:
            url_title_pairs = []

        try:
            ctx = build_context(
                cfg,
                existing_urls=existing_urls,
                existing_titles=existing_titles,
                url_title_pairs=url_title_pairs,
            )
            pipeline = QualityGatePipeline(cfg)
        except Exception as e:
            self.logger.warning(
                f"pipeline init failed, skip gates: {e}"
            )
            return items

        out: list[HotspotItem] = []
        for item in items:
            if item.is_fallback:
                out.append(item)
                continue
            # F4: URL 已在近 7 天库内 (canonical 同判 = DuplicateGate 的
            # url_duplicate* 语义) → 跳过全量门禁
            if known_urls and canonicalize_url is not None:
                try:
                    if canonicalize_url(str(item.url)) in known_urls:
                        self.logger.debug(
                            f"pre-gate url-dup skip: id={item.id} "
                            f"url={str(item.url)[:120]}"
                        )
                        continue
                except Exception:  # noqa: S110  # 单条 URL 规范化失败跳过该条 url-dup 检查, 不阻塞其余
                    pass
            try:
                # Phase 9.2: 放到 thread pool 跑，避免 FinalUrlGate 内
                # 同步 urllib 阻塞 event loop
                presult = await asyncio.to_thread(pipeline.run_all, item, ctx)
            except QualityGateFailed as e:
                # 严格模式拒绝：丢弃该 item
                self.logger.warning(
                    f"strict-mode reject: id={item.id} score={e.score} flags={e.flags}"
                )
                # Phase 0.5 (Crawler v2): 旁路写入 quality_rejection_log
                await asyncio.to_thread(
                    self._write_quality_rejection, item, "strict_mode", str(e.flags)
                )
                continue
            except Exception as e:
                # 门禁本身崩了：保留原 item
                self.logger.error(f"gate pipeline error: {e}")
                out.append(item)
                continue

            # v4.4 (P0-2): 命中重复 flag → 直接不入库（斩断重复 item 写入
            # hotspots + 后续每轮重复跑门禁写 quality_check_logs 的膨胀）。
            # 纯确定性检查：DuplicateGate 已将重复场景统一映射为这些 flag。
            dup_flags = [f for f in presult.final_flags if f in self.DUPLICATE_FLAGS]
            if dup_flags:
                # 降噪 (v085-review F3): 重复 item 每轮重跑门禁, info 级每轮
                # 刷上千条 → DEBUG; 根治 (门禁前预去重) 见同批 F4
                self.logger.debug(
                    f"duplicate skip: id={item.id} title={item.title[:40]!r} "
                    f"flags={dup_flags} score={presult.final_score}"
                )
                await asyncio.to_thread(
                    self._write_quality_rejection,
                    item, "duplicate", f"flags={dup_flags}",
                )
                continue

            # v4.4 (P0-1): 显式消费 accepted —— 即使 loose 模式下不抛异常，
            # 只要 final_score < min_score (accepted=False) 就拦截不入库，
            # 让质量门禁真正具备拦截力，而非仅打标。
            if not presult.accepted:
                self.logger.warning(
                    f"score-below-min reject: id={item.id} "
                    f"score={presult.final_score} < min_score "
                    f"flags={presult.final_flags}"
                )
                await asyncio.to_thread(
                    self._write_quality_rejection,
                    item, "score_below_min",
                    f"final_score={presult.final_score} "
                    f"flags={presult.final_flags}",
                )
                continue

            # 写回 quality_score / quality_flags / quality_checked_at
            out.append(
                item.model_copy(
                    update={
                        "quality_score": presult.final_score,
                        "quality_flags": presult.final_flags,
                        "quality_checked_at": _now_utc(),
                    }
                )
            )
        return out

    # ------------------------------------------------------------------
    # Phase 0.5 (Crawler v2): 旁路写入 quality_rejection_log
    # ------------------------------------------------------------------
    def _write_quality_rejection(
        self,
        item: HotspotItem,
        rejected_by: str,
        reason: str,
    ) -> None:
        """旁路写入 quality_rejection_log 表。

        记录被质量门禁拒绝的条目，用于审计视图。
        不阻塞主流程，失败只打 warning。

        Args:
            item: 被拒绝的 HotspotItem。
            rejected_by: gate 名称。
            reason: 拒绝原因描述。
        """
        try:
            from backend.repository.db import get_connection

            conn = get_connection()
            conn.execute(
                """
                INSERT INTO quality_rejection_log
                    (source_id, item_title, item_url, rejected_by, reason, created_at)
                VALUES (?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    item.source or "",
                    item.title[:500] if item.title else "",
                    str(item.url) if item.url else "",
                    rejected_by,
                    reason[:500],
                ),
            )
        except Exception as e:
            self.logger.warning(f"quality_rejection_log write skipped: {e}")


__all__ = ["QualityGatesMixin"]
