"""FR-1 P95 page performance baseline collector (v0.11.0 B6).

Caliber (see reviews/v0.11.0-observation/p95-baseline-2026-12-13.md §1):
vite dev + temp backend copy; nav=PerformanceNavigationTiming.duration, fcp=first-
contentful-paint, lcp=last buffered LCP entry; per-route fresh pages, load+settle,
no networkidle (SSE keeps it busy). P95 = nearest-rank over N samples.

Usage:
  HOTSPOT_P95_BASE=http://127.0.0.1:8899 .venv/bin/python3 -I scripts/p95_collect.py
Env:
  HOTSPOT_P95_BASE   frontend base URL (default http://127.0.0.1:8899)
  HOTSPOT_P95_CHROME chromium executable path (optional; omit if matching
                     playwright revision is installed via `playwright install chromium`)
  HOTSPOT_P95_ROUNDS rounds per route (default 11)
"""
import json
import math
import os
import statistics

from playwright.sync_api import sync_playwright

BASE = os.environ.get("HOTSPOT_P95_BASE", "http://127.0.0.1:8899")
CHROME = os.environ.get("HOTSPOT_P95_CHROME") or None
ROUNDS = int(os.environ.get("HOTSPOT_P95_ROUNDS", "11"))
ROUTES = ["/", "/work", "/knowledge"]

INIT = """
window.__lcp = 0;
new PerformanceObserver((l) => {
  const es = l.getEntries();
  window.__lcp = es[es.length - 1].startTime;
}).observe({type: 'largest-contentful-paint', buffered: true});
"""


def nearest_rank_p95(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return xs[max(0, math.ceil(0.95 * len(xs)) - 1)]


def main():
    samples = {r: [] for r in ROUTES}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME)
        ctx = b.new_context(viewport={"width": 1440, "height": 900})
        for r in ROUTES:
            for _ in range(ROUNDS):
                pg = ctx.new_page()
                pg.add_init_script(INIT)
                pg.goto(BASE + r, wait_until="load", timeout=30000)
                pg.wait_for_timeout(1500)
                nav = pg.evaluate(
                    "performance.getEntriesByType('navigation')[0].duration")
                fcp = pg.evaluate(
                    "[...performance.getEntriesByType('paint')]"
                    ".find(e => e.name === 'first-contentful-paint')"
                    "?.startTime ?? null")
                lcp = pg.evaluate("window.__lcp || null")
                samples[r].append({
                    "nav": round(nav, 1),
                    "fcp": round(fcp, 1) if fcp is not None else None,
                    "lcp": round(lcp, 1) if lcp is not None else None,
                })
                pg.close()
        b.close()
    out = {}
    for r, rows in samples.items():
        def med(key):
            vals = [x[key] for x in rows if x[key] is not None]
            return round(statistics.median(vals), 1) if vals else None
        out[r] = {
            "n": len(rows),
            "raw": rows,
            "nav": {"p95": nearest_rank_p95([x["nav"] for x in rows]),
                    "median": med("nav")},
            "fcp": {"p95": nearest_rank_p95([x["fcp"] for x in rows]),
                    "median": med("fcp")},
            "lcp": {"p95": nearest_rank_p95([x["lcp"] for x in rows]),
                    "median": med("lcp")},
        }
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
