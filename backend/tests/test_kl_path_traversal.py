"""P0-F 路径穿越回归测试 — WikiFs 路径拼装白名单 (+ R1 退役 410 守卫)。

背景 (docs/FIRST_PRINCIPLES_ANALYSIS_2026-09-11.md P0-F):
  原 GET/PUT /api/kl/items/{item_id} 直传 wiki_fs.read_item/write_item,
  ``self._items_dir / f"{item_id}.md"`` 无过滤, URL 编码 ``%2e%2e%2f``
  可任意读/覆写 .md。修复: store.py `_safe_md_path` 白名单 + resolve
  前缀双校验, API 层 ValueError → 400。

v0.11.0 R1 剃刀批次 (决策卡 1=A): GET/PUT /api/kl/items/{item_id} handler 已删除,
路径转 410 五键信封 —— 该攻击面从 HTTP 面消失 (退役可区分)。**存储层白名单防御
仍保留并继续回归** (`_safe_md_path` / WikiFs.read_item/write_item 被其它存活
端点如 /api/knowledge/items 复用), 本文件保留其单元层回归。
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.wiki_fs.store import WikiFs, _safe_md_path


# ---------------------------------------------------------------------------
# 单元层: _safe_md_path / WikiFs 直调 (存活防御, 继续回归)
# ---------------------------------------------------------------------------
class TestSafeMdPath:
    def test_rejects_traversal_segments(self, tmp_path):
        for bad in ("../evil", "a/../b", "..", ".", "a/b", "a\\b", "", "a\x00b", "%2e%2e"):
            with pytest.raises(ValueError):
                _safe_md_path(tmp_path, bad)

    def test_accepts_normal_ids(self, tmp_path):
        for good in ("abc", "item-1234", "A.b_c-d9", "0start"):
            p = _safe_md_path(tmp_path, good)
            assert p.parent == tmp_path.resolve()
            assert p.name == f"{good}.md"


class TestWikiFsItemGuards:
    def test_read_item_rejects_traversal(self, tmp_path):
        fs = WikiFs(str(tmp_path))
        with pytest.raises(ValueError):
            fs.read_item("../../etc/passwd")

    def test_write_item_rejects_traversal(self, tmp_path):
        fs = WikiFs(str(tmp_path))
        with pytest.raises(ValueError):
            fs.write_item("../escape", {"fm": {}, "body": "x"})
        # 确认没有把文件写到 items/ 之外
        assert not (tmp_path / "escape.md").exists()

    def test_normal_roundtrip_unaffected(self, tmp_path):
        fs = WikiFs(str(tmp_path))
        fs.write_item("hello-1", {"fm": {"title": "T"}, "body": "b"})
        doc = fs.read_item("hello-1")
        assert doc is not None
        assert doc["fm"]["title"] == "T"
        assert doc["body"] == "b"


# ---------------------------------------------------------------------------
# API 层 (R1): 旧 items 直读写端点已退役为 410 — 攻击面从 HTTP 面消失
# ---------------------------------------------------------------------------
class TestKlItemsApiRetired:
    def test_get_items_returns_410(self):
        r = TestClient(app).get("/api/kl/items/normal-item")
        assert r.status_code == 410

    def test_put_items_returns_410(self):
        r = TestClient(app).put("/api/kl/items/normal-item", json={"body": "pwned"})
        assert r.status_code == 410

    def test_traversal_id_returns_410_not_200(self):
        """穿越 id 不再能到达 handler; 前缀垫片统一 410 (非 200 读取)。"""
        r = TestClient(app).get("/api/kl/items/%2e%2e")
        assert r.status_code == 410
