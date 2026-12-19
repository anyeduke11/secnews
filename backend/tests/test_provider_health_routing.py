"""v0.10.0 FR-6 守卫: degraded provider 不得进入默认路由。

两条口径（D3=b 遗产；2026-12-19 D18 起 pi 降为兜底通道，见快照 LLM_CHANNEL_SNAPSHOT_2026-12-19）:
- 实时抖动: 5m 失败率 ≥20%（样本 ≥ min_samples）→ 跳过；
- 历史可信: 外部 provider 7 日失败率 ≥20% → 跳过；pi 为兜底通道，保留 7 日豁免，
  但仍受 breaker 与 5m 门禁，且面板必须显示其 degraded 状态。

回归背景: 面板文案宣称「≥20% 或 open → 不参与默认路由」, 早期 `_provider_allowed`
只查 breaker（甚至只查 5m），20% / 7 日失败仍会被路由选中 → 文案与实现不一致。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from backend.repository.db import get_connection
from backend.services import observability_llm_health as obs
from backend.services.ai_hub import provider_health as ph
from backend.services.ai_hub.gateway import LLMService


@pytest.fixture(autouse=True)
def _clean_health(temp_db):
    ph.reset_provider_health()
    obs._clear_stats_cache()
    yield
    ph.reset_provider_health()
    obs._clear_stats_cache()


def _usage(provider: str, ok: bool, *, hours_ago: float = 1.0) -> None:
    at = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat()
    get_connection().execute(
        "INSERT INTO llm_usage_log (provider, model, task, tokens, cost_usd, "
        "latency_ms, ok, occurred_at) VALUES (?, 'm', 't', 1, 0, 100, ?, ?)",
        (provider, 1 if ok else 0, at),
    )


def test_blocks_provider_at_20pct_failure_rate(temp_db) -> None:
    health = ph.get_provider_health()
    for _ in range(4):
        health.record("p20", True)
    health.record("p20", False)  # 5m: 1/5 = 20%

    snap = health.snapshot("p20")
    assert snap["windows"]["5m"]["failure_rate"] == pytest.approx(0.2)
    assert snap["breaker"]["state"] == "closed", "20% 尚未触发 50% 熔断阈值"
    assert LLMService._provider_allowed("p20") is False


def test_allows_provider_below_20pct_failure_rate(temp_db) -> None:
    health = ph.get_provider_health()
    for _ in range(9):
        health.record("p10", True)
    health.record("p10", False)  # 5m: 1/10 = 10%
    assert LLMService._provider_allowed("p10") is True


def test_allows_provider_with_insufficient_samples(temp_db) -> None:
    health = ph.get_provider_health()
    health.record("p1", False)  # 1 sample < min_samples(4): 不因单发失败熔断/降级
    assert LLMService._provider_allowed("p1") is True


def test_blocks_external_provider_with_7d_failure(temp_db) -> None:
    """PRD FR-6: 外部 provider 7 日失败率 ≥20% → 不参与默认路由。"""
    for _ in range(7):
        _usage("p7bad", True)
    for _ in range(3):
        _usage("p7bad", False)
    get_connection().commit()
    obs._clear_stats_cache()

    assert LLMService._provider_allowed("p7bad") is False


def test_allows_external_provider_with_good_7d(temp_db) -> None:
    for _ in range(9):
        _usage("p7good", True)
    _usage("p7good", False)
    get_connection().commit()
    obs._clear_stats_cache()

    assert LLMService._provider_allowed("p7good") is True


def test_pi_exempt_from_7d_routing_but_visible_as_degraded(temp_db) -> None:
    """D18: pi 是兜底通道 — 保留 D3=b 的 7 日豁免, 7 日 degraded 仍可承接, 但面板必须可见。"""
    for _ in range(7):
        _usage("pi", True)
    for _ in range(3):
        _usage("pi", False)
    get_connection().commit()
    obs._clear_stats_cache()

    assert LLMService._provider_allowed("pi") is True
    snap = obs.llm_health_snapshot()["providers"]["pi"]
    assert snap["stats_7d"]["success_rate"] == pytest.approx(0.7)
    assert (1 - snap["stats_7d"]["success_rate"]) >= 0.2


def test_blocks_provider_with_24h_disaster_even_if_7d_ok(temp_db) -> None:
    """近 24h 失败率 ≥80%（样本 ≥4）必须排除，哪怕 7 日均值仍好看。"""
    # 20 次成功落在 3 天前（7 日内、24h 外）：7 日 4/24≈16.7% < 20% 不触发 7d；
    # 24h 只有 4 次失败（4/4=100%）→ 仅 "24h" 触发。
    for _ in range(20):
        _usage("p24bad", True, hours_ago=72)
    for _ in range(4):
        _usage("p24bad", False)
    get_connection().commit()
    obs._clear_stats_cache()

    from backend.services.ai_hub.route_gate import route_gate
    from backend.services.llm_usage_stats import provider_stats_7d

    agg = provider_stats_7d()["p24bad"]
    assert agg["total"] == 24 and agg["failures"] == 4
    assert agg["failures"] / agg["total"] < 0.2
    assert route_gate("p24bad", consume_probe=False)["reasons"] == ["24h"]
    assert LLMService._provider_allowed("p24bad") is False


def test_pi_not_exempt_from_24h_disaster(temp_db) -> None:
    """pi 只豁免 7 日滞后口径；近 24h 灾难性失败同样不放行。"""
    for _ in range(5):
        _usage("pi", False)
    get_connection().commit()
    obs._clear_stats_cache()

    from backend.services.ai_hub.route_gate import route_gate

    gate = route_gate("pi", consume_probe=False)
    assert gate["allowed"] is False
    assert "24h" in gate["reasons"]
    assert gate["recent_24h_degraded"] is True
    assert LLMService._provider_allowed("pi") is False
    snap = obs.llm_health_snapshot()["providers"]["pi"]
    assert snap["routing"]["recent_24h_degraded"] is True
    assert snap["stats_24h"]["failures"] == 5


def test_24h_thresholds_need_enough_samples_or_streak(temp_db) -> None:
    """3 次失败（<4 样本且 <5 连败）不触发 24h 排除；20 成功 + 5 连败触发。"""
    # 20 次成功压在 3 天前，保证 7 日失败率 3/23≈13% < 20% 不干扰 24h 判据。
    for _ in range(20):
        _usage("p24few", True, hours_ago=72)
    for _ in range(3):
        _usage("p24few", False)
    get_connection().commit()
    obs._clear_stats_cache()
    assert LLMService._provider_allowed("p24few") is True

    # 80 次老成功（3 天前）+ 20 次近期成功 + 5 连败：
    # 7 日 5/105≈4.8% 不触发 7d；24h 5/25=20% 未到 80% 但连败 5 次 → 仅 "24h"。
    for _ in range(80):
        _usage("p24streak", True, hours_ago=72)
    for _ in range(20):
        _usage("p24streak", True)
    for _ in range(5):
        _usage("p24streak", False)
    get_connection().commit()
    obs._clear_stats_cache()
    from backend.services.ai_hub.route_gate import route_gate

    gate = route_gate("p24streak", consume_probe=False)
    assert gate["allowed"] is False
    assert gate["reasons"] == ["24h"]


# ── R4 回合: 面板判定不再由前端复刻, 改为共享 `route_gate` 产物 ────────────────


def test_snapshot_routing_matches_route_gate_without_consuming_probe(temp_db) -> None:
    """快照里的 routing 必须等于真实路由判定, 且**不得占用** half-open 探针。

    R4 N-R4-1/2 的根因: 展示侧若调 `allow()`, open 到期时会转 half_open 并吞掉唯一
    探针, 于是「面板标 degraded、路由却放行」或反之。展示必须走 `would_allow()`。
    """
    health = ph.get_provider_health()
    clock = {"t": 1000.0}
    from backend.services.ai_hub.provider_health import ProviderHealth  # noqa: F401

    # 直接驱动全局单例的 breaker 时钟不可行 → 用裸 CircuitBreaker 验语义
    from backend.utils.circuit_breaker import CircuitBreaker

    cb = CircuitBreaker(recovery_timeout=30.0, clock=lambda: clock["t"])
    cb.trip()
    assert cb.allow() is False, "open 且未到恢复期 → 不放行"
    clock["t"] += 31.0
    assert cb.would_allow() is True, "只读预判: 已过恢复期 → 会放行"
    assert cb.state == "open", "只读预判不得改状态（否则偷走探针）"
    assert cb.allow() is True
    assert cb.state == "half_open", "真实 allow() 才授予探针"
    clock["t"] += 31.0  # 探针滞留超时 → 允许重新授予
    assert cb.would_allow() is True
    _ = health


def test_route_gate_result_is_single_source_for_panel(temp_db) -> None:
    """`llm_health_snapshot(route_gate)` 注入后, 每个 provider 的 routing 与门禁一致。"""
    from backend.services.ai_hub.route_gate import route_gate

    for _ in range(7):
        _usage("psnap", True)
    for _ in range(3):
        _usage("psnap", False)
    get_connection().commit()
    obs._clear_stats_cache()

    snap = obs.llm_health_snapshot(
        lambda name: route_gate(name, consume_probe=False)
    )["providers"]["psnap"]
    assert snap["routing"]["allowed"] is False
    assert snap["routing"]["reasons"] == ["7d"]
    assert snap["routing"]["seven_day_degraded"] is True
    # 未注入时用默认门禁（同一函数）, 结论必须与显式注入一致 —— 不允许两套口径
    default = obs.llm_health_snapshot()["providers"]["psnap"]["routing"]
    # 用字段集合 + 逐字段值比较，而非整字典字面量：routing 是展示投影，加字段
    # 属正常演进（本轮已加过两次，两次都让精确比较变红，见 DEV-0539）。
    assert set(default) == {
        "allowed", "reasons", "seven_day_degraded", "recent_24h_degraded",
        "degraded_unknown",
    }
    assert (default["allowed"], default["reasons"], default["seven_day_degraded"]) == (
        False, ["7d"], True
    )
    assert default["recent_24h_degraded"] is False
    # 每个字段都要比到值：只比集合会让「值错但键对」漏过（R10 变异 5b）
    assert default["degraded_unknown"] is False, "正常路径不得标「降级判定不可用」"


# ── 阈值边界: PRD 写「≥20%」, 恰好 20% 必须判 degraded（R4 N-R4-6） ────────


def test_exactly_20pct_7d_counts_as_degraded(temp_db) -> None:
    """10 次里失败 2 次 = 恰好 20% → 外部 provider 必须被排除。

    回归背景: `success_rate` 四位小数舍入后 `1 - 0.8 = 0.19999999999999996`,
    早期用浮点比较会判「未达阈值」, 使 PRD 字面的 ≥20% 实际变成 >20%。
    """
    for _ in range(8):
        _usage("p20exact", True)
    for _ in range(2):
        _usage("p20exact", False)
    get_connection().commit()
    obs._clear_stats_cache()

    from backend.services.ai_hub.route_gate import route_gate
    from backend.services.llm_usage_stats import provider_stats_7d

    agg = provider_stats_7d()["p20exact"]
    assert agg["total"] == 10 and agg["failures"] == 2
    assert agg["success_rate"] == pytest.approx(0.8)
    assert route_gate("p20exact", consume_probe=False)["reasons"] == ["7d"]


def test_7d_below_threshold_uses_integer_counts_not_rounded_rate() -> None:
    """19.995%（4001 次 800 失败）不得因舍入成 20.0% 被判 degraded。

    R8 指出现有 `test_exactly_20pct_7d_counts_as_degraded` 只锁「恰好 20% 判
    degraded」这半边，对「只走浮点回退」的实现仍能通过（恰好 20% 下 `1-0.8`
    的浮点恰好不漂移，属数值巧合）。本测试用**只有整数分支才能判对**的样本，
    直接锁住 `is_degraded` 必须读 `failures/total` 而非 `round` 后的 `success_rate`。
    """
    from backend.services.llm_usage_stats import is_degraded

    # 真实 19.995001% → 未达 20%；但 success_rate 被舍成 0.8，浮点回退会判 True
    agg = {"total": 4001, "failures": 800, "success_rate": 0.8}
    assert 800 / 4001 < 0.2
    assert is_degraded(agg) is False, "整数计数应为 False；为 True 说明走了浮点回退"

    # 对照组：恰好 20% 必须为 True（两分支都 True，确保不是把阈值调宽了）
    assert is_degraded({"total": 4000, "failures": 800, "success_rate": 0.8}) is True


def test_exactly_20pct_5m_counts_as_degraded(temp_db) -> None:
    """5m 窗口同样按整数计数判 ≥20%，不读四舍五入后的 `failure_rate`（R5 6.2）。

    回归背景: `snapshot` 里 `failure_rate=round(rate,4)`，`total=4001/failures=800`
    真实为 19.995%，被舍成 0.2 后判成「达阈值」而误排除。方向是误排除（更严），
    但偏离 PRD 字面，也与 7 日的整数口径不一致。
    """
    health = ph.get_provider_health()
    # 800 失败 / 4001 总数 = 19.995% < 20% → 必须放行
    for _ in range(3201):
        health.record("p5under", True)
    for _ in range(800):
        health.record("p5under", False)

    snap = health.snapshot("p5under")
    assert snap["windows"]["5m"]["total"] == 4001
    assert snap["windows"]["5m"]["failure_rate"] >= 0.2, "四舍五入后确实 ≥0.2（旧口径会误判）"

    from backend.services.ai_hub.route_gate import route_gate

    assert route_gate("p5under", consume_probe=False)["reasons"] == [], (
        "19.995% 未达 20%，不得被排除"
    )

    # 恰好 20%（5 次 1 失败）→ 必须排除
    health2 = ph.get_provider_health()
    for _ in range(4):
        health2.record("p5exact", True)
    health2.record("p5exact", False)
    assert route_gate("p5exact", consume_probe=False)["reasons"] == ["5m"]


def test_excluded_provider_does_not_consume_breaker_probe(temp_db, monkeypatch) -> None:
    """被 7d/5m 排除的 provider 不得占用 half-open 探针（R5 1.3）。

    回归背景: 旧 `route_gate` 先 `allow()` 再判 7d/5m，一个被 7 日排除、
    根本不会被调用的 provider 会因此把 breaker 从 `open` 推进到 `half_open`，
    探针一直悬在途，直到 timeout 才释放。
    """
    from backend.services.ai_hub.route_gate import route_gate
    from backend.utils.circuit_breaker import CircuitBreaker

    for _ in range(7):
        _usage("p7probe", True)
    for _ in range(3):
        _usage("p7probe", False)  # 7 日 30% → 必被排除
    get_connection().commit()
    obs._clear_stats_cache()

    # 用可注入时钟造「open 且恢复期已过」：下一次 allow() 本会授予探针。
    t = {"v": 0.0}
    breaker = CircuitBreaker(recovery_timeout=30.0, clock=lambda: t["v"])
    breaker.trip()
    t["v"] = 31.0  # 已过恢复期 → allow() 会转 half_open 并占探针
    assert breaker.would_allow() is True, "前置条件: 单看 breaker 是允许的"

    monkeypatch.setattr(
        ph.ProviderHealth, "get_breaker", lambda self, name: breaker
    )

    result = route_gate("p7probe", consume_probe=True)
    assert result["allowed"] is False and "7d" in result["reasons"]
    assert breaker.state == "open", (
        f"被 7d 排除的 provider 仍被取了探针（state={breaker.state}）"
    )


def test_7d_query_uses_index_not_full_scan(temp_db, monkeypatch) -> None:
    """7 日聚合必须走索引（R4 N-R4-7）。

    回归背景: 原查询写成 ``WHERE datetime(occurred_at) >= datetime(?)``，
    函数包裹使 ``idx_llm_usage_cost(occurred_at)`` 失效，退化为全表 SCAN。
    表已 3 万行且持续增长，全表扫描会让健康面板与每次路由判定都吃满 IO。

    注意: 断言必须针对**服务实际发出的 SQL**。早前版本在测试里另写一条
    「裸列」查询去跑 EXPLAIN，结果无论服务代码怎么写都通过 —— 是假守卫。
    这里改为包装 `llm_usage_stats.get_connection`，截获服务真实发出的 SQL
    再取执行计划。
    """
    from backend.services import llm_usage_stats

    for _ in range(3):
        _usage("pidx", True)
    get_connection().commit()

    conn = get_connection()
    captured: list[str] = []

    class _SpyConn:
        """只代理 ``execute`` 并记录 SQL；其余属性透传。"""

        def __getattr__(self, name):
            return getattr(conn, name)

        def execute(self, sql, params=()):
            captured.append(" ".join(str(sql).split()))
            return conn.execute(sql, params)

    monkeypatch.setattr("backend.repository.db.get_connection", lambda: _SpyConn())
    llm_usage_stats.clear_stats_cache()
    assert llm_usage_stats.provider_stats_7d()["pidx"]["total"] >= 1, "聚合未跑通"
    monkeypatch.undo()

    sql = next((s for s in captured if "llm_usage_log" in s), None)
    assert sql is not None, f"未截获 7 日聚合 SQL: {captured}"
    assert "datetime(occurred_at)" not in sql, (
        f"7 日查询又用函数包裹 occurred_at, 索引必然失效: {sql}"
    )

    plan = conn.execute("EXPLAIN QUERY PLAN " + sql, (
        (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(),
    )).fetchall()
    detail = " | ".join(str(r["detail"]) for r in plan)
    assert "occurred_at>?" in detail, f"7 日查询未命中 occurred_at 索引: {detail}"
    assert "SCAN llm_usage_log" not in detail, f"7 日查询退化为全表扫描: {detail}"


def test_would_allow_mirrors_allow_in_all_breaker_states() -> None:
    """展示侧只读预判必须与真实放行结论一致，且不得改状态（R4 N-R4-1/2）。"""
    from backend.utils.circuit_breaker import CircuitBreaker

    # closed：都放行
    cb = CircuitBreaker(recovery_timeout=10.0, clock=lambda: 0.0)
    assert cb.would_allow() is True and cb.allow() is True

    # open 且未到恢复期：都不放行
    t = {"v": 0.0}
    cb = CircuitBreaker(recovery_timeout=10.0, clock=lambda: t["v"])
    cb.trip()
    assert cb.would_allow() is False
    assert cb.allow() is False
    assert cb.state == "open"

    # open 且已过恢复期：预判放行但不改状态；真实 allow 才转 half_open
    t["v"] = 11.0
    assert cb.would_allow() is True
    assert cb.state == "open", "预判不得推进状态"
    assert cb.allow() is True
    assert cb.state == "half_open"

    # half_open 探针刚授予：两者的下一次调用都不放行
    t["v"] += 1.0
    assert cb.would_allow() is False
    assert cb.allow() is False

    # half_open 探针滞留超时：视为可重新授予
    t["v"] += 11.0
    assert cb.would_allow() is True
    assert cb.state == "half_open"


def test_route_gate_grants_probe_when_nothing_else_excludes(temp_db, monkeypatch) -> None:
    """无 7d / 5m 排除时，`consume_probe=True` 必须真的取探针（R8 正向守卫）。

    回归背景: R5 的修法是「先判 7d/5m 再判 breaker」，但当时只有「不消费探针」
    的守卫。把 `breaker.allow()` 整个删掉，全部测试仍然通过 —— 那就意味着
    「该放行时授予探针」这半边没有被锁住，探针会永远授不出去、breaker 卡在
    `open` 无法经探针恢复。本测试补这个方向。
    """
    from backend.services.ai_hub.route_gate import route_gate
    from backend.utils.circuit_breaker import CircuitBreaker

    t = {"v": 1000.0}
    cb = CircuitBreaker(recovery_timeout=30.0, clock=lambda: t["v"])
    cb.trip()                      # open
    t["v"] += 31                   # 恢复期已过 → allow() 会授予探针并转 half_open
    monkeypatch.setattr(
        ph.ProviderHealth, "get_breaker", lambda self, name: cb
    )

    result = route_gate("pfresh", consume_probe=True)
    assert result["allowed"] is True, "无排除项必须放行"
    assert cb.state == "half_open", "放行时必须真的取走探针（allow() 被调用过）"

    # 反向: consume_probe=False（展示侧）不得改状态
    t2 = {"v": 1000.0}
    cb2 = CircuitBreaker(recovery_timeout=30.0, clock=lambda: t2["v"])
    cb2.trip()
    t2["v"] += 31
    monkeypatch.setattr(
        ph.ProviderHealth, "get_breaker", lambda self, name: cb2
    )
    r2 = route_gate("pfresh2", consume_probe=False)
    assert r2["allowed"] is True
    assert cb2.state == "open", "展示侧只读预判不得偷探针"


class _SplitReadBreaker:
    """模拟「state 与预判各读一次」的 breaker：两次读之间状态被人推进。

    `would_allow()` 之外，`CIRCUIT_BREAKER_STATE` 分两次读就会拿到互相矛盾的值。
    动态探测是被禁止的 —— 本条只验证门禁**只读一次**：调用 `would_allow_with_state()`
    就拿到自洽的一对，调用方不需要、也不允许再读一次 `state` 去拼标签。
    """

    def __init__(self) -> None:
        self._pairs = [("open", False), ("closed", True)]
        self._i = 0
        self.reads = 0

    def would_allow(self) -> bool:          # 旧实现走这里 → 两次读，必然矛盾
        self.reads += 1
        state, ok = self._pairs[min(self._i, len(self._pairs) - 1)]
        self._i += 1
        return ok

    def would_allow_with_state(self):
        # 每对整体取出，不递增 —— 模拟同一临界区
        return self._pairs[0]

    @property
    def state(self) -> str:
        # 若门禁再单独读 state，拿到的是「变了之后」的第二态
        self.reads += 1
        return self._pairs[min(self._i + 1, len(self._pairs) - 1)][0]


def test_route_gate_reads_breaker_once(monkeypatch) -> None:
    """`breaker_verdict` 不得由第二次读 `state` 拼出（R8 第六态守卫）。

    回归背景: 原实现 `state = breaker.state` 与 `breaker.would_allow()` 是两次
    加锁读取，中间一次 `trip()` 可造出 `reasons=['breaker']` + `verdict='closed'`。
    用「两次读必给出互相矛盾的组合」的假 breaker，只有走原子接口才不会自相矛盾。
    """
    from backend.services.ai_hub.route_gate import route_gate

    fake = _SplitReadBreaker()
    monkeypatch.setattr(ph.ProviderHealth, "get_breaker", lambda self, name: fake)

    result = route_gate("psplit", consume_probe=False)
    assert fake.reads == 0, "门禁不得在原子读之外再读 state / would_allow"
    assert result["breaker_verdict"] == "open"
    assert "breaker" in result["reasons"]
    # 不变量：排除 ⟺ 标签属拒绝语气
    assert result["allowed"] is (result["breaker_verdict"] not in ("open", "half_open"))


def test_degraded_threshold_constant_has_one_value() -> None:
    """阈值常量不得分叉（R8 非阻塞 2）。

    `route_gate.DEGRADED_FAILURE_RATE` 与 `llm_usage_stats.is_degraded` 的默认参数
    因循环依赖无法共享同一符号（`route_gate` → `llm_usage_stats`，反向会成环），
    于是两处各写了一个字面量。值一旦分叉，「7 日判降级」与「路由排除」就会用
    不同阈值，且在正常用例下不一定暴露。本守卫只锁数值一致，不改依赖方向。
    """
    import inspect

    from backend.services.ai_hub.route_gate import DEGRADED_FAILURE_RATE
    from backend.services.llm_usage_stats import is_degraded

    default = inspect.signature(is_degraded).parameters["threshold"].default
    assert default == DEGRADED_FAILURE_RATE, (
        f"阈值分叉: route_gate={DEGRADED_FAILURE_RATE} vs is_degraded 默认={default}"
    )


class _TripOnLockExit:
    """假 Lock：第一次释放锁后把状态推进为 open-未到期。

    用于判别「状态与预判是否在同一次临界区内取出」：
    - 原子读（一次进出）→ 两个值必来自同一时点，不矛盾；
    - 两次读（两次进出）→ 第二次读到被推进后的 open，可造出
      ``('closed', False)`` 这一矛盾组合（R8 第六态）。
    """

    def __init__(self, cb) -> None:
        self._cb = cb
        self.entries = 0

    def __enter__(self):
        self.entries += 1
        return self

    def __exit__(self, *exc) -> None:
        if self.entries == 1:
            # 在第一次临界区之后推进状态：模拟并发的 record()/trip()
            self._cb._state = "open"
            self._cb._opened_at = self._cb._clock()
        return None


def test_would_allow_with_state_is_atomic() -> None:
    """`would_allow_with_state()` 必须在**同一次**加锁内取出 state 与预判（R9）。

    回归背景: 上一轮把 `route_gate` 改成调这个新原语，但原语自身没有测试 ——
    R9 把它内部改成「先读 self.state 再读 self.would_allow()」，全部 38 条仍
    全绿，第六态可被重新引入（实测 `('closed', False)`）。本测试直接锁原语：
    若它两次进锁，假 Lock 会在两次之间推进状态，得到矛盾组合。
    """
    from backend.utils.circuit_breaker import CircuitBreaker

    cb = CircuitBreaker(recovery_timeout=10.0, clock=lambda: 0.0)
    fake = _TripOnLockExit(cb)
    cb._lock = fake                         # __slots__ 允许替换

    state, allowable = cb.would_allow_with_state()
    assert fake.entries == 1, "状态与预判必须在同一次临界区内取出，不得两次进锁"
    assert (state, allowable) == ("closed", True), (
        f"原子读不得跨时点: 得到 {(state, allowable)!r}"
    )
    # 不变量：拒绝语气 ⟺ 不放行
    assert (state in ("open", "half_open")) is (not allowable)


def test_exception_branch_still_reports_seven_day_degraded(monkeypatch) -> None:
    """门禁异常时 7 日降级仍必须可判定（R9 阻塞 3）。

    回归背景: R9 指出异常分支硬编码 `seven_day_degraded=False` —— pi 真实 7 日
    已降级而 7 日聚合抛异常时，面板的「7 日降级 · 仍承接」徽标会静默消失。
    路由 fail-open 是刻意容错，但「降级可见」是 PRD FR-6 硬要求，不能同一次吞掉。
    修法：异常分支单独重试 7 日判定，并带 `degraded_unknown` 标记降低置信度。
    """
    import backend.services.llm_usage_stats as lus
    from backend.services.ai_hub.route_gate import route_gate

    # 情形一：快照取数抛错（进入 except），7 日聚合正常 → 重试可得真值。
    # 注意进入 except 的直接原因是 snapshot 抛错，不是 7 日聚合；
    # 7 日聚合在此路径下是**正常返回**，用于验证「重试能拿到真值」。
    monkeypatch.setattr(
        lus, "provider_stats_7d",
        lambda: {"pi": {"total": 10, "failures": 3, "success_rate": 0.7}},
    )
    monkeypatch.setattr(
        ph.ProviderHealth, "snapshot",
        lambda self, name: (_ for _ in ()).throw(RuntimeError("breaker snapshot down")),
    )

    r = route_gate("pi", consume_probe=False)
    assert r["allowed"] is True, "异常路径 fail-open"
    assert r["seven_day_degraded"] is True, "pi 真实降级不得因异常而丢失可见性"
    assert r["degraded_unknown"] is True, "异常路径应标记置信度下降"
    assert r["breaker_verdict"] == "unknown"

    # 情形二：聚合也挂 → 只能是 False（无数据不宣称降级），且仍带 unknown 标记
    def _always_down():
        raise RuntimeError("stats db down")

    monkeypatch.setattr(lus, "provider_stats_7d", _always_down)
    r2 = route_gate("pi", consume_probe=False)
    assert r2["seven_day_degraded"] is False
    assert r2["degraded_unknown"] is True


def test_snapshot_passes_through_degraded_unknown(monkeypatch) -> None:
    """异常路径的 `degraded_unknown=True` 必须透传到快照（R10 变异 5b）。

    R10 实测：把快照改成常量 `degraded_unknown: False`（丢弃门禁透传）后
    41 条仍全绿 —— 因为没有任何测试比较该字段的**值**。这条直接锁透传。
    """
    from backend.services import observability_llm_health as obs2
    from backend.services.ai_hub import provider_health as ph2

    monkeypatch.setattr(
        ph2.ProviderHealth,
        "snapshot_all",
        lambda self: {"px": {
            "provider": "px",
            "windows": {"5m": {"total": 0, "failures": 0, "failure_rate": 0.0}},
            "unhealthy": False,
            "breaker": {"state": "closed"},
            "thresholds": {"min_samples": 4},
        }},
    )

    def _exc_gate(name):
        # 模拟门禁走异常分支的返回
        return {"allowed": True, "reasons": [], "breaker_verdict": "unknown",
                "seven_day_degraded": False, "degraded_unknown": True}

    snap = obs2.llm_health_snapshot(_exc_gate)["providers"]["px"]
    assert snap["routing"]["degraded_unknown"] is True, (
        "快照丢弃了门禁的 degraded_unknown 透传"
    )
