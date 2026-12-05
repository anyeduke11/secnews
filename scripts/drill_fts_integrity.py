#!/usr/bin/env python3
"""R0-1 FTS5 integrity soak on an isolated copy of the real database.

The source database is opened read-only and copied with SQLite's backup API.
All concurrent writes happen on the copy. The probe uses the production
``probe_schema(..., mode="full")`` implementation, so a regression in the
health-check path fails this drill.

Usage:
    .venv/bin/python scripts/drill_fts_integrity.py --minutes 30 --checks 100
    .venv/bin/python scripts/drill_fts_integrity.py --db-copy /tmp/fts-copy.db

Exit codes: 0 = all checks pass, 1 = validation failure, 2 = invalid input.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sqlite3
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.services.maintenance_service import probe_schema  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "backend/hotspot.db")
    parser.add_argument("--db-copy", type=Path, help="copy path; default is a temp directory")
    parser.add_argument("--force", action="store_true", help="overwrite an existing --db-copy")
    parser.add_argument("--minutes", type=float, default=30.0)
    parser.add_argument("--checks", type=int, default=100)
    parser.add_argument("--search-samples", type=int, default=100)
    return parser.parse_args()


def copy_database(source: Path, target: Path, force: bool) -> None:
    if not source.is_file():
        raise FileNotFoundError(source)
    if target.exists() and not force:
        raise FileExistsError(f"{target} exists; pass --force to overwrite")
    target.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def rowid_parity(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        "main_missing_fts": conn.execute(
            "SELECT COUNT(*) FROM hotspots h "
            "LEFT JOIN hotspots_fts f ON f.rowid=h.rowid WHERE f.rowid IS NULL"
        ).fetchone()[0],
        "fts_missing_main": conn.execute(
            "SELECT COUNT(*) FROM hotspots_fts f "
            "LEFT JOIN hotspots h ON h.rowid=f.rowid WHERE h.rowid IS NULL"
        ).fetchone()[0],
    }


def search_parity(conn: sqlite3.Connection, sample_count: int) -> dict:
    """Compare production FTS results with a freshly built reference index.

    Building the reference with the same SQLite FTS5 tokenizer avoids Python
    regex/tokenizer boundary differences (for example ``HTTPS仅`` is one
    unicode61 token, not the ASCII token ``https``).
    """
    rows = conn.execute("SELECT rowid, title, summary FROM hotspots").fetchall()
    token_re = re.compile(r"[A-Za-z][A-Za-z0-9]{2,}|[\u4e00-\u9fff]{2,}")
    freq: collections.Counter[str] = collections.Counter()
    for _, title, summary in rows:
        freq.update(set(token_re.findall(f"{title or ''} {summary or ''}")))
    terms = [term for term, _ in freq.most_common(sample_count)]

    conn.execute("DROP TABLE IF EXISTS hotspots_fts_ref")
    conn.execute(
        "CREATE VIRTUAL TABLE hotspots_fts_ref USING fts5("
        "id UNINDEXED, title, summary, content='', tokenize='unicode61')"
    )
    conn.execute(
        "INSERT INTO hotspots_fts_ref(rowid, title, summary) "
        "SELECT rowid, title, IFNULL(summary,'') FROM hotspots"
    )

    mismatches = []
    for term in terms:
        expected = {
            row[0] for row in conn.execute(
                "SELECT rowid FROM hotspots_fts_ref WHERE hotspots_fts_ref MATCH ?",
                (f'"{term}"',),
            ).fetchall()
        }
        actual = {
            row[0] for row in conn.execute(
                "SELECT rowid FROM hotspots_fts WHERE hotspots_fts MATCH ?",
                (f'"{term}"',),
            ).fetchall()
        }
        if actual != expected:
            mismatches.append({
                "term": term,
                "expected": len(expected),
                "actual": len(actual),
                "missing": len(expected - actual),
                "extra": len(actual - expected),
            })
    conn.execute("DROP TABLE hotspots_fts_ref")
    return {"samples": len(terms), "mismatches": mismatches}


def main() -> int:
    args = parse_args()
    if args.minutes <= 0 or args.checks <= 0 or args.search_samples <= 0:
        print("minutes/checks/search-samples must be positive", file=sys.stderr)
        return 2

    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    if args.db_copy:
        copy_path = args.db_copy
    else:
        temp_dir = tempfile.TemporaryDirectory(prefix="fts-integrity-")
        copy_path = Path(temp_dir.name) / "hotspot-copy.db"
    try:
        copy_database(args.source, copy_path, args.force)
    except (FileNotFoundError, FileExistsError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2

    print(f"source={args.source}")
    print(f"db_copy={copy_path}")
    conn = sqlite3.connect(copy_path, timeout=30, isolation_level=None)
    conn.execute("PRAGMA busy_timeout=30000")
    max_rowid = conn.execute("SELECT COALESCE(MAX(rowid), 0) FROM hotspots").fetchone()[0]
    if max_rowid <= 0:
        print("ERROR: source has no hotspots rows", file=sys.stderr)
        return 2

    stop = threading.Event()
    errors: list[dict] = []
    counts: collections.Counter[str] = collections.Counter()
    # reader() calls record_error() while holding this lock; use RLock to
    # avoid self-deadlock on the first failed probe.
    lock = threading.RLock()

    def record_error(kind: str, detail: object) -> None:
        with lock:
            errors.append({"kind": kind, "detail": detail})

    def writer(worker: int) -> None:
        c = sqlite3.connect(copy_path, timeout=30, isolation_level=None)
        c.execute("PRAGMA busy_timeout=30000")
        i = worker
        while not stop.is_set():
            try:
                c.execute("BEGIN IMMEDIATE")
                rowid = (i % max_rowid) + 1
                c.execute(
                    "UPDATE hotspots SET summary=COALESCE(summary,'') || ? WHERE rowid=?",
                    (f" soak-w{worker}-{i}", rowid),
                )
                c.execute("COMMIT")
                with lock:
                    counts["writes"] += 1
            except Exception as e:
                try:
                    c.execute("ROLLBACK")
                except Exception:
                    pass
                record_error("writer", f"{type(e).__name__}: {e}")
            i += 2
            time.sleep(0.002)
        c.close()

    def reader() -> None:
        c = sqlite3.connect(copy_path, timeout=30, isolation_level=None)
        c.execute("PRAGMA busy_timeout=30000")
        # Leave headroom for probe time so the requested number of checks
        # completes before the deadline (100 checks over 30 minutes).
        interval = max(0.1, args.minutes * 60 / (args.checks + 2))
        deadline = time.monotonic() + args.minutes * 60
        while time.monotonic() < deadline and not stop.is_set():
            result = probe_schema(c, "main", "full")
            with lock:
                counts["full_checks"] += 1
                if result["check"] == "ok":
                    counts["full_ok"] += 1
                else:
                    record_error("full", result)
                native = result.get("fts_checks", [])
                if native:
                    counts["native_checks"] += len(native)
                    counts["native_ok"] += sum(1 for item in native if item["ok"])
                    if not all(item["ok"] for item in native):
                        record_error("native", native)
            remaining = deadline - time.monotonic()
            if remaining > 0:
                stop.wait(min(interval, remaining))
        c.close()

    threads = [
        threading.Thread(target=writer, args=(0,), name="fts-writer-0"),
        threading.Thread(target=writer, args=(1,), name="fts-writer-1"),
        threading.Thread(target=reader, name="fts-reader"),
    ]
    started = time.monotonic()
    for thread in threads:
        thread.start()
    # The reader owns the soak duration. Stop writers only after it finishes,
    # otherwise joining the first writer would wait forever on `stop`.
    threads[2].join()
    stop.set()
    for thread in threads[:2]:
        thread.join()
    elapsed = time.monotonic() - started

    parity = rowid_parity(conn)
    search = search_parity(conn, args.search_samples)
    report = {
        "source": str(args.source),
        "db_copy": str(copy_path),
        "sqlite_version": sqlite3.sqlite_version,
        "elapsed_seconds": round(elapsed, 3),
        "counts": dict(counts),
        "rowid_parity": parity,
        "search_parity": search,
        "errors": errors[:20],
        "error_count": len(errors),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    conn.close()
    if temp_dir:
        temp_dir.cleanup()

    ok = (
        counts["full_checks"] >= args.checks
        and counts["full_ok"] == counts["full_checks"]
        and counts["native_checks"] >= counts["full_checks"]
        and counts["native_ok"] == counts["native_checks"]
        and parity["main_missing_fts"] == 0
        and parity["fts_missing_main"] == 0
        and search["samples"] == args.search_samples
        and not search["mismatches"]
        and not errors
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
