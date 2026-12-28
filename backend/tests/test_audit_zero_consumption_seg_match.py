"""零消费审计 `_seg_match` 段对齐守卫 (v0.11.0 R1 口径 / 2026-12-28 缺测补上).

锁定的契约 (`scripts/audit_zero_consumption_endpoints.py` docstring):
1. `_template_segments`: `${...}` 整块视作单段 (内斜杠不切分), 查询串/锚点丢弃;
2. `_seg_match`: 段数相等才比; 端点 `{param}` 可由模板动态段填充, 或由模板字面段
   填充**仅当该 param 之后全为 param** (中段动态值, recommend 情形);
3. 端点字面段不可被模板动态段冒充 (过松会把未消费端点判成有消费);
4. 模板带字面前缀 + 动态后缀时按前缀对齐; 段数不等 → False。
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "audit_zero_consumption_endpoints.py"


def _load_mod():
    spec = importlib.util.spec_from_file_location("audit_zero_consumption_endpoints", _SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tmpl(path: str) -> list[str]:
    return _load_mod()._template_segments(path)


class TestTemplateSegments:
    def test_dynamic_block_is_one_segment(self):
        segs = _tmpl("/api/hotspots/${id}/detail")
        assert len(segs) == 4
        assert segs[0] == "api" and segs[1] == "hotspots"
        assert segs[2].startswith("${") and "id" in segs[2]
        assert segs[3] == "detail"

    def test_query_and_fragment_dropped(self):
        assert _tmpl("/api/hotspots?limit=20#list") == ["api", "hotspots"]

    def test_slash_inside_dynamic_block_does_not_split_segment(self):
        segs = _tmpl("/api/x/${a ? b : c}/y")
        assert len(segs) == 4 and segs[0] == "api" and segs[1] == "x" and segs[3] == "y"
        assert segs[2].startswith("${")

    def test_empty_segments_dropped(self):
        assert _tmpl("/api//hotspots/") == ["api", "hotspots"]


class TestSegMatch:
    def _m(self, tmpl: str, endpoint: str) -> bool:
        mod = _load_mod()
        return mod._seg_match(_tmpl(tmpl), mod._path_segments(endpoint))

    def test_exact_literal_match(self):
        assert self._m("/api/hotspots", "/api/hotspots") is True

    def test_template_dynamic_fills_endpoint_param(self):
        assert self._m("/api/hotspots/${id}", "/api/hotspots/{hotspot_id}") is True

    def test_mid_path_literal_fills_trailing_param(self):
        """中段动态值 (recommend 先例): 字面段可填 param, 因其后全为 param。"""
        mod = _load_mod()
        tmpl = _tmpl("/api/recommend/knowledge/${id}")
        ep = mod._path_segments("/api/recommend/{entity_type}/{entity_id}")
        assert mod._seg_match(tmpl, ep) is True

    def test_mid_literal_rejected_when_param_followed_by_literal(self):
        """param 后仍有字面段 → 字面段不可冒充 (防过松假阳性)。"""
        assert self._m("/api/hotspots/news/${id}", "/api/hotspots/{id}/related") is False

    def test_endpoint_literal_cannot_be_filled_by_dynamic_template(self):
        """端点字面段必须字面命中 — 模板动态段不可冒充。"""
        assert self._m("/api/hotspots/${id}", "/api/hotspots/items") is False

    def test_template_literal_prefix_with_dynamic_suffix(self):
        assert self._m("/api/knowledge/items${suf}", "/api/knowledge/items") is True
        assert self._m("/api/knowledge/itemz${suf}", "/api/knowledge/items") is False

    def test_length_mismatch_is_false(self):
        assert self._m("/api/hotspots/${id}", "/api/hotspots") is False
        assert self._m("/api/hotspots", "/api/hotspots/{id}") is False

    def test_is_consumed_v2_uses_template_seg_match(self):
        """is_consumed_v2: 旧口径未命中时, 模板段对齐命中即算消费。"""
        mod = _load_mod()
        tmpls = [_tmpl("/api/recommend/knowledge/${id}")]
        ep = "/api/recommend/{entity_type}/{entity_id}"
        assert mod.is_consumed_v2(ep, [], tmpls) is True
        assert mod.is_consumed_v2("/api/elsewhere", [], tmpls) is False
