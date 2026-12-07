"""C-3 (v0.9.0 R2): 知识条目内容完整性三级 (full/summary/stub) 守卫。

口径 (与 FULLSITE_AUDIT §PRD-3 K-1 同源): llm-wiki-2.0/items/*.md 文件字节数,
full ≥1024 / summary 200–1023 / stub <200 (仅元数据, 不进深读)。
验收要求「首页占比与独立复算一致」— 本测试同时用 os.stat 独立复算对照。
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.api.knowledge_api import router as knowledge_router
from backend.services.content_tier_service import (
    FULL_MIN_BYTES,
    SUMMARY_MIN_BYTES,
    classify_size,
    item_tier,
    item_tiers,
    tier_counts,
)
from backend.services.deep_read_service import DeepReadError, _fetch_source


@pytest.fixture(autouse=True)
def _isolate_wiki_runtime():
    """隔离: hub-stats 空库会回退 md 漏斗 (缓存 30s + 生产 wiki 单例可能被
    HOTSPOT_WIKI_ROOT 临时根实例化), 测试后清缓存并重置 runtime,
    否则会污染后续 test_hub_stats 的空库断言 (跨文件串味)。"""
    yield
    from backend.kl_pipeline.runtime import reset_runtime
    from backend.services import wiki_stats_service

    wiki_stats_service._md_funnel_cache.clear()
    reset_runtime()


@pytest.fixture
def client(temp_db) -> TestClient:
    app = FastAPI()
    app.include_router(knowledge_router)
    return TestClient(app)


@pytest.fixture
def wiki_root(tmp_path, monkeypatch: pytest.MonkeyPatch):
    """独立 wiki 根: full / summary / stub 三档各 1 条 + 1 条嵌套。"""
    wiki = tmp_path / "wiki"
    items = wiki / "items"
    (items / "sub").mkdir(parents=True)
    (items / "k_full.md").write_bytes(b"x" * (FULL_MIN_BYTES + 100))
    (items / "k_summary.md").write_bytes(b"x" * 500)
    (items / "k_stub.md").write_bytes(b"x" * 100)
    monkeypatch.setenv("HOTSPOT_WIKI_ROOT", str(wiki))
    return wiki


def test_classify_thresholds() -> None:
    assert classify_size(FULL_MIN_BYTES) == "full"
    assert classify_size(FULL_MIN_BYTES - 1) == "summary"
    assert classify_size(SUMMARY_MIN_BYTES) == "summary"
    assert classify_size(SUMMARY_MIN_BYTES - 1) == "stub"
    assert classify_size(0) == "stub"


def test_tier_counts_matches_independent_recompute(wiki_root) -> None:
    counts = tier_counts()
    assert counts == {"full": 1, "summary": 1, "stub": 1, "total": 3, "full_ratio": round(1 / 3, 4)}
    # 独立复算 (os.stat 逐文件, 不经 service 内部逻辑)
    items = wiki_root / "items"
    recomputed = {"full": 0, "summary": 0, "stub": 0}
    for p in items.rglob("*.md"):
        size = p.stat().st_size
        recomputed["full" if size >= 1024 else "summary" if size >= 200 else "stub"] += 1
    assert {k: counts[k] for k in recomputed} == recomputed


def test_item_tier_and_missing(wiki_root) -> None:
    assert item_tier("k_full") == "full"
    assert item_tier("k_stub") == "stub"
    assert item_tier("nope") is None
    assert item_tier("../escape") is None
    assert item_tiers(["k_full", "nope"]) == {"k_full": "full", "nope": None}


def test_hub_stats_exposes_content_tiers(client, wiki_root) -> None:
    body = client.get("/api/knowledge/hub-stats").json()
    assert body["content_tiers"] == tier_counts()
    assert body["content_tiers"]["total"] == 3


def test_deep_read_rejects_stub_item(wiki_root) -> None:
    """「仅元数据」不进深读: wiki 分支对 stub (<200B) 显式拒绝。"""
    with pytest.raises(DeepReadError, match="仅元数据"):
        _fetch_source("wiki", "k_stub")

    # 反证: full 条目正常返回正文
    body, meta = _fetch_source("wiki", "k_full")
    assert body.strip()
    assert meta["entity_type"] == "wiki"
