"""WikiFs — wiki filesystem store for knowledge/ directory.

Handles items/, concepts/, inbox/, quarantine/ directories with
YAML frontmatter contracts and atomic file operations.
"""
from __future__ import annotations

import hashlib
import html.parser
import re
from datetime import datetime, timezone
from pathlib import Path

from backend.logging_config import logger
from backend.wiki_fs.contract import parse_frontmatter, serialize_frontmatter

# P0-F (2026-09-12): id 白名单 — 对齐 wiki_tools.py _PATH_RE 字符集语义
# (字母开头, 仅 [A-Za-z0-9._-])。URL 编码 %2e%2e%2f 类穿越在路径拼装处统一拒绝。
_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _safe_md_path(base_dir: Path, name: str) -> Path:
    """拼装 ``base_dir/{name}.md``, 白名单 + resolve 前缀双校验。

    非法 id (含 ``/`` ``\\`` ``..`` 穿越或空字节) 抛 ValueError,
    不产生任何文件系统访问。read_item / write_item / import_bookmarks /
    create_concept 共用, 单点堵住所有路径拼装入口。
    """
    if not name or not _SLUG_RE.fullmatch(name):
        raise ValueError(f"invalid id (charset whitelist): {name!r}")
    path = (base_dir / f"{name}.md").resolve()
    root = base_dir.resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"path traversal rejected: {name!r}")
    return path


class WikiFs:
    """Filesystem-backed wiki store rooted at ``knowledge/``."""

    def __init__(self, root: str) -> None:
        self.root = root
        self._items_dir = Path(root) / "items"
        self._concepts_dir = Path(root) / "concepts"
        self._inbox_dir = Path(root) / "inbox"
        self._quarantine_dir = Path(root) / "quarantine"
        # v0.6.3 P2-2a: read_item mtime 缓存 — 4149 条全量读一遍 491ms,
        # liveness/funnel 等统计是 O(N) 读放大点。键 = item_id, 值 =
        # (st_mtime_ns, st_size, 解析结果); write_item 写后更新, mtime/size
        # 不匹配即失效 (外部进程改写也能感知)。内存上界 ≈ 条目 md 总字节。
        self._item_cache: dict[str, tuple[int, int, dict | None]] = {}

    def _ensure_dirs(self) -> None:
        for d in (self._items_dir, self._concepts_dir, self._inbox_dir, self._quarantine_dir):
            d.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Items
    # ------------------------------------------------------------------
    def list_ids(self) -> list[str]:
        """List all item IDs (without .md extension)."""
        if not self._items_dir.exists():
            return []
        return sorted(
            f.stem for f in self._items_dir.glob("*.md") if f.stem != "_MAP"
        )

    def read_item(self, item_id: str) -> dict | None:
        """Return {"fm": dict, "body": str} or None if not found.

        v0.6.3 P2-2a: mtime+size 校验缓存。stat 一次 (~10µs) 命中即免
        read_text+YAML 解析 (~130µs); 外部改写因 mtime/size 变化自动失效。
        """
        path = _safe_md_path(self._items_dir, item_id)
        try:
            stat = path.stat()
        except OSError:
            self._item_cache.pop(item_id, None)
            return None
        sig = (stat.st_mtime_ns, stat.st_size)
        cached = self._item_cache.get(item_id)
        if cached and (cached[0], cached[1]) == sig:
            return cached[2]
        try:
            text = path.read_text(encoding="utf-8")
            fm, body = parse_frontmatter(text)
            result = {"fm": fm, "body": body}
        except Exception as exc:
            logger.warning(f"read_item failed: {item_id}: {exc}")
            self._item_cache.pop(item_id, None)
            return None
        self._item_cache[item_id] = (sig[0], sig[1], result)
        return result

    def write_item(self, item_id: str, doc: dict) -> None:
        """Atomic write (.tmp → rename) with stable frontmatter ordering.

        P0-3 (v0.6.2): 写后立即同步 FTS 索引 (wiki_items_fts), 避免新条目
        等待 scheduler 兜底 (wiki_items_fts_sync_job 5min 周期).
        v0.6.3 P2-2a: 写后以写入内容刷新读缓存 (rename 后 mtime 已变,
        直接覆盖缓存条目, 后续 read_item 免 stat 后重解析)。
        """
        self._ensure_dirs()
        path = _safe_md_path(self._items_dir, item_id)
        fm = doc.get("fm", {})
        body = doc.get("body", "")

        fm_str = serialize_frontmatter(fm)
        content = f"{fm_str}\n\n{body}\n" if body else f"{fm_str}\n"

        tmp = path.with_suffix(".tmp")
        tmp.write_text(content, encoding="utf-8")
        tmp.rename(path)

        # P2-2a: 以新 stat 刷新缓存 (write-through)
        try:
            stat = path.stat()
            self._item_cache[item_id] = (
                stat.st_mtime_ns, stat.st_size, {"fm": fm, "body": body},
            )
        except OSError:
            self._item_cache.pop(item_id, None)

        # P2-3: md 生命周期写入后失效统计缓存 (liveness 30s 陈旧窗口收敛)
        try:
            from backend.services.wiki_stats_service import invalidate_stats_cache
            invalidate_stats_cache()
        except Exception:  # noqa: S110  # 统计缓存失效失败由 30s liveness 窗口自然过期
            pass

        # P0-3: 写后即时 upsert FTS 索引 (失败不影响主流程)
        try:
            self._sync_fts_upsert(item_id, fm)
        except Exception as exc:
            logger.warning(f"write_item: fts upsert failed for {item_id}: {exc}")

    def _sync_fts_upsert(self, item_id: str, fm: dict) -> None:
        """upsert 单条到 wiki_items_fts (P0-3, 073 迁移 4 列 schema).

        rowid 用 item_id 的稳定 hash: 跨进程/跨重启一致, FTS 索引可幂等 upsert.
        search_service 通过 LEFT JOIN warm.knowledge_items ON k.rowid=f.rowid
        回查实体字段 (rowid 不一致时回查字段为 NULL, 但 f.id UNINDEXED
        已携带字符串 ID 足够独立显示).
        """
        # item_id 是字符串 TEXT PRIMARY KEY, FTS5 rowid 必须 INTEGER;
        # 用 32-bit hash 截断 (撞库 1/4B, 实际 4K 容量足够, SQLite INTEGER 兼容)
        import hashlib

        from backend.repository.db import get_connection
        rowid = int(hashlib.md5(item_id.encode("utf-8")).hexdigest()[:8], 16)
        conn = get_connection()
        conn.execute(
            "INSERT OR REPLACE INTO wiki_items_fts(rowid, id, title, topic, tags, type) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                rowid, item_id,
                str(fm.get("title", "") or ""),
                str(fm.get("topic", "") or ""),
                str(fm.get("tags", "") or ""),
                str(fm.get("type", "") or ""),
            ),
        )

    def ingest_url(self, url: str, title: str, text: str) -> dict:
        """Import a URL as a new item. Returns {"id": str, "title": str}."""
        item_id = _slug_from_url(url)
        now = datetime.now(timezone.utc).isoformat()
        fm = {
            "id": item_id,
            "title": title,
            "url": url,
            "source": "url-import",
            "lifecycle": "kl:raw",
            "ingested_at": now,
            "tags": [],
        }
        self.write_item(item_id, {"fm": fm, "body": text})
        logger.info(f"ingest_url: {item_id} <- {url}")
        return {"id": item_id, "title": title}

    def import_bookmarks(self, html_content: str) -> dict:
        """Parse Netscape bookmark HTML and import each link. Returns {added, dup}."""
        self._ensure_dirs()
        parser = _BookmarkParser()
        parser.feed(html_content)
        added = 0
        dup = 0
        for bm in parser.bookmarks:
            url = bm.get("href", "")
            title = bm.get("title", url)
            if not url:
                continue
            item_id = _slug_from_url(url)
            if _safe_md_path(self._items_dir, item_id).exists():
                dup += 1
                continue
            now = datetime.now(timezone.utc).isoformat()
            fm = {
                "id": item_id,
                "title": title,
                "url": url,
                "source": "bookmark-import",
                "lifecycle": "kl:raw",
                "alive": "unknown",  # S1-3 三态: alive/dead/unknown, 周批扫收敛
                "ingested_at": now,
                "tags": bm.get("tags", []),
            }
            self.write_item(item_id, {"fm": fm, "body": ""})
            added += 1
        return {"added": added, "dup": dup}

    def scan_inbox(self) -> dict:
        """Scan inbox/ — move valid items to items/, bad ones to quarantine/."""
        self._ensure_dirs()
        moved = 0
        quarantined = 0
        for f in self._inbox_dir.glob("*.md"):
            try:
                text = f.read_text(encoding="utf-8")
                fm, body = parse_frontmatter(text)
                if not fm.get("title") and not body.strip():
                    # Empty file → quarantine.
                    dest = self._quarantine_dir / f.name
                    f.rename(dest)
                    quarantined += 1
                else:
                    item_id = fm.get("id", f.stem)
                    fm.setdefault("id", item_id)
                    fm.setdefault("lifecycle", "kl:raw")
                    self.write_item(item_id, {"fm": fm, "body": body})
                    f.unlink()
                    moved += 1
            except Exception as exc:
                logger.warning(f"scan_inbox: {f.name} error: {exc}")
                dest = self._quarantine_dir / f.name
                f.rename(dest)
                quarantined += 1
        return {"moved": moved, "quarantined": quarantined}

    def list_inbox(self) -> list[dict]:
        """S1-5: 列出 inbox/ 待处理文件 (文件名 + 大小 + 首行预览)。"""
        self._ensure_dirs()
        out: list[dict] = []
        for f in sorted(self._inbox_dir.glob("*.md")):
            try:
                stat = f.stat()
                first_line = ""
                try:
                    first_line = f.read_text(encoding="utf-8").splitlines()[0][:80]
                except Exception:  # noqa: S110  # 单文件首行读取失败按空预览处理, 不阻塞列表
                    pass
                out.append({"name": f.name, "size": stat.st_size, "preview": first_line})
            except OSError:
                continue
        return out

    def list_quarantine(self) -> list[dict]:
        """S1-5: 列出 quarantine/ 隔离区文件 (供前端展示与人工处置)。"""
        self._ensure_dirs()
        out: list[dict] = []
        for f in sorted(self._quarantine_dir.glob("*.md")):
            try:
                stat = f.stat()
                out.append({"name": f.name, "size": stat.st_size,
                            "quarantined_at": datetime.fromtimestamp(
                                stat.st_mtime, tz=timezone.utc).isoformat()})
            except OSError:
                continue
        return out

    # ------------------------------------------------------------------
    # Concepts
    # ------------------------------------------------------------------
    def list_concepts(self) -> list[dict]:
        """List all concept cards."""
        if not self._concepts_dir.exists():
            return []
        results = []
        for f in sorted(self._concepts_dir.glob("*.md")):
            try:
                text = f.read_text(encoding="utf-8")
                fm, body = parse_frontmatter(text)
                fm["_body"] = body
                results.append(fm)
            except Exception:  # noqa: S110  # 单个概念文件解析失败跳过该文件, 不阻塞概念列表
                pass
        return results

    def create_concept(self, concept_id: str, name: str, tags: list[str]) -> None:
        """Create a concept card."""
        self._ensure_dirs()
        fm = {"id": concept_id, "name": name, "tags": tags}
        path = _safe_md_path(self._concepts_dir, concept_id)
        content = f"{serialize_frontmatter(fm)}\n"
        path.write_text(content, encoding="utf-8")

    # ------------------------------------------------------------------
    # Search / Related
    # ------------------------------------------------------------------
    def find_related(self, item_id: str, top_k: int = 10) -> list[dict]:
        """FTS co-occurrence query — returns [{id, weight}]."""
        doc = self.read_item(item_id)
        if doc is None:
            return []
        tags = doc["fm"].get("tags", [])
        title = doc["fm"].get("title", "")
        query_terms = list(tags[:5])
        if title:
            query_terms.append(title)
        if not query_terms:
            return []

        # Simple keyword-based matching against all items.
        scores: dict[str, float] = {}
        for other_id in self.list_ids():
            if other_id == item_id:
                continue
            other = self.read_item(other_id)
            if other is None:
                continue
            other_tags = {t.lower() for t in other["fm"].get("tags", [])}
            other_title = other["fm"].get("title", "").lower()
            weight = 0.0
            for term in query_terms:
                term_lower = term.lower()
                if term_lower in other_tags:
                    weight += 1.0
                if term_lower in other_title:
                    weight += 0.5
            if weight > 0:
                scores[other_id] = weight

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [{"id": k, "weight": v} for k, v in ranked[:top_k]]


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------
def _slug_from_url(url: str) -> str:
    """Generate a stable item ID from a URL."""
    clean = re.sub(r'https?://', '', url).strip('/')
    clean = re.sub(r'[^a-zA-Z0-9]+', '-', clean)[:80].strip('-')
    h = hashlib.md5(url.encode()).hexdigest()[:8]
    return f"{clean}-{h}" if clean else f"item-{h}"


class _BookmarkParser(html.parser.HTMLParser):
    """Parse Netscape bookmark HTML to extract links."""

    def __init__(self) -> None:
        super().__init__()
        self.bookmarks: list[dict] = []
        self._current: dict | None = None
        self._in_a = False

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag.lower() == "a":
            self._in_a = True
            self._current = {}
            for k, v in attrs:
                if k.lower() == "href":
                    self._current["href"] = v
                elif k.lower() == "tags":
                    self._current["tags"] = [t.strip() for t in v.split(",")]

    def handle_data(self, data: str) -> None:
        if self._in_a and self._current is not None:
            self._current["title"] = data.strip()

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._in_a:
            self._in_a = False
            if self._current and self._current.get("href"):
                self.bookmarks.append(self._current)
            self._current = None
