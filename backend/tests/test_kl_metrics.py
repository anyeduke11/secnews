"""Tests for :class:`backend.metrics.kl_metrics.KLMetrics`.

Covers
------
- Default counter / gauge / histogram state is zero
- :meth:`KLMetrics.inc` increments known counters and ignores unknown ones
- :meth:`KLMetrics.set_stage_counts` populates the gauge with all 5 stages
- :meth:`KLMetrics.observe` appends samples to a bounded ring buffer
- :meth:`KLMetrics.snapshot` returns a JSON-serialisable dict with the
  expected shape (counters / gauges / histograms)

C-5 第二批 (v0.9.0): ``/api/kl/metrics`` / ``/api/kl/health`` HTTP 面零消费
退役 (内部采集直接用 kl_metrics 单例), 端点测试移除; 410 垫片由
test_retired_endpoints_410.py 统一守卫。
"""
from __future__ import annotations

import pytest

from backend.metrics.kl_metrics import (
    COUNTER_KEYS,
    HISTOGRAM_KEYS,
    KLMetrics,
    kl_metrics,
)

# ---------------------------------------------------------------------------
# Counter / gauge / histogram unit tests
# ---------------------------------------------------------------------------

class TestCounters:
    def test_defaults_all_zero(self):
        m = KLMetrics()
        snap = m.snapshot()
        for key in COUNTER_KEYS:
            assert snap["counters"][key] == 0

    def test_inc_increments_known_counter(self):
        m = KLMetrics()
        m.inc("t1_succeeded")
        m.inc("t1_succeeded", n=4)
        assert m.counter_value("t1_succeeded") == 5

    def test_inc_unknown_is_noop(self):
        m = KLMetrics()
        m.inc("not_a_counter")  # no exception
        snap = m.snapshot()
        assert "not_a_counter" not in snap["counters"]

    def test_reset_counters(self):
        m = KLMetrics()
        m.inc("t1_succeeded", n=10)
        m.reset_counters()
        assert m.counter_value("t1_succeeded") == 0


class TestStageGauge:
    def test_set_stage_counts_populates_all_stages(self):
        m = KLMetrics()
        m.set_stage_counts({
            "kl:raw": 7,
            "kl:refine": 3,
            "kl:link": 1,
            # kl:structure and kl:publish intentionally missing
        })
        snap = m.snapshot()
        counts = snap["gauges"]["by_stage_count"]
        assert counts["kl:raw"] == 7
        assert counts["kl:refine"] == 3
        assert counts["kl:link"] == 1
        assert counts["kl:structure"] == 0
        assert counts["kl:publish"] == 0

    def test_set_stage_counts_replaces_previous(self):
        m = KLMetrics()
        m.set_stage_counts({"kl:raw": 5})
        m.set_stage_counts({"kl:refine": 2})
        assert m.stage_count("kl:raw") == 0
        assert m.stage_count("kl:refine") == 2

    def test_set_stage_counts_ignores_unknown_stages(self):
        m = KLMetrics()
        m.set_stage_counts({"kl:raw": 1, "kl:bogus": 99})
        assert m.stage_count("kl:raw") == 1
        assert m.stage_count("kl:bogus") == 0  # not added to gauge


class TestHistograms:
    def test_default_empty(self):
        m = KLMetrics()
        snap = m.snapshot()
        for key in HISTOGRAM_KEYS:
            assert snap["histograms"][key]["count"] == 0
            assert snap["histograms"][key]["avg"] == 0.0

    def test_observe_appends(self):
        m = KLMetrics()
        m.observe("t1_latency_ms", 10.0)
        m.observe("t1_latency_ms", 20.0)
        m.observe("t1_latency_ms", 30.0)
        snap = m.snapshot()
        h = snap["histograms"]["t1_latency_ms"]
        assert h["count"] == 3
        assert h["avg"] == pytest.approx(20.0)
        assert h["p50"] == 20.0
        assert h["p99"] == 30.0  # only 3 samples → 3rd (last)

    def test_observe_unknown_noop(self):
        m = KLMetrics()
        m.observe("not_a_histogram", 1.0)  # no exception
        snap = m.snapshot()
        assert "not_a_histogram" not in snap["histograms"]

    def test_histogram_ring_buffer_bounded(self):
        m = KLMetrics()
        # Bounded at 100; the 101st value should evict the oldest.
        for i in range(150):
            m.observe("t1_latency_ms", float(i))
        snap = m.snapshot()
        # Only the most recent 100 samples are kept.
        assert snap["histograms"]["t1_latency_ms"]["count"] == 100


# ---------------------------------------------------------------------------
# Singleton — keep the shared instance usable.
# ---------------------------------------------------------------------------

class TestSingleton:
    def test_module_singleton_is_usable(self):
        # Reset before checking
        kl_metrics.reset_counters()
        kl_metrics.inc("t1_succeeded", n=2)
        assert kl_metrics.counter_value("t1_succeeded") >= 2
