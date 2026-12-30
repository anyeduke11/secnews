"""Item 27 — 路径模板垫片边界守卫 (2026-12-30).

「路径模板垫片」= 把写回白名单里的 ``path_template`` 校验并填成具体请求路径的
薄层: Python 侧 ``write_ops_registry.render_path`` (+ ``add_write_op`` /
``read_write_ops`` 的模板校验), TS 镜像 ``agent-engine/src/writeback.ts::renderPath``。
本次只补边界测试, 不新增功能 (原行为已符合 Item 描述)。
"""
from __future__ import annotations

import json

import pytest

from backend.agent_engine.write_ops_registry import (
    WRITEBACK_ENV,
    WriteOpError,
    add_write_op,
    read_write_ops,
    render_path,
    write_ops,
    write_ops_enabled,
)

ACK_TEMPLATE = "/api/observability/alerts/{alert_id}/ack"
INTEL_TEMPLATE = "/api/intel/items/{item_id}/confirm"


def _op(op_id: str):
    return next(o for o in write_ops() if o.id == op_id)


# --------------------------------------------------------------- 启用 / 禁用
def test_writeback_enabled_only_on_explicit_one(monkeypatch):
    """启用/禁用: 仅 AGENT_ENGINE_WRITEBACK 显式 =1 开启 (fail-closed)."""
    monkeypatch.delenv(WRITEBACK_ENV, raising=False)
    assert write_ops_enabled() is False
    for off in ("", "0", "false", "true", "yes", "10"):
        monkeypatch.setenv(WRITEBACK_ENV, off)
        assert write_ops_enabled() is False, off
    monkeypatch.setenv(WRITEBACK_ENV, "1")
    assert write_ops_enabled() is True


# --------------------------------------------------------------- 模板替换成功
def test_render_path_substitutes_placeholder():
    """模板替换成功: {alert_id} / {item_id} 被合法 id 段替换."""
    assert render_path(_op("alerts.ack"), "01ABC_9-x") == "/api/observability/alerts/01ABC_9-x/ack"
    assert render_path(_op("intel.confirm"), "item-42") == "/api/intel/items/item-42/confirm"
    # 静态 op (无占位) 原样返回
    assert render_path(_op("artifact.register")) == "/api/v1/artifacts"


def test_render_path_uses_declared_template_only():
    """模板本体来自声明, 不由调用方传入 (防调用方自带模板绕过)."""
    op = _op("alerts.ack")
    assert op.path_template == ACK_TEMPLATE
    assert render_path(op, "abc") == ACK_TEMPLATE.replace("{alert_id}", "abc")


# --------------------------------------------------------------- 缺变量
def test_render_path_missing_variable_rejected():
    """缺变量: 模板 op 未给 id (空串/缺省) 一律拒, 不产出带 {占位} 的路径."""
    op = _op("alerts.ack")
    with pytest.raises(WriteOpError):
        render_path(op)
    with pytest.raises(WriteOpError):
        render_path(op, "")
    with pytest.raises(WriteOpError):
        render_path(op, "   ")


def test_render_path_static_op_rejects_id():
    """静态 op 不接受路径值 (参数全走 body)."""
    with pytest.raises(WriteOpError):
        render_path(_op("artifact.register"), "anything")


def test_render_path_injection_values_rejected():
    """注入值 (含 / ? # 空白 超长) 在拼路径前被拒."""
    op = _op("alerts.ack")
    for bad in ("../../etc/passwd", "a/b", "a?x=1", "a#b", "a b", "x" * 65, "a%2Fb", "1' OR '1'=1"):
        with pytest.raises(WriteOpError):
            render_path(op, bad)


# --------------------------------------------------------------- 非法模板
def test_add_write_op_rejects_illegal_templates():
    """非法模板声明在登记源头被拒 (抛错即不入白名单)."""
    with pytest.raises(WriteOpError):  # 声明了 id_param 但模板里没有占位
        add_write_op(id="bad.missing", path_template="/api/x", id_param="x_id", description="d")
    with pytest.raises(WriteOpError):  # 占位名与 id_param 不一致
        add_write_op(id="bad.name", path_template="/api/{other}", id_param="x_id", description="d")
    with pytest.raises(WriteOpError):  # 两个占位
        add_write_op(id="bad.two", path_template="/api/{a}/{b}", id_param="a", description="d")
    with pytest.raises(WriteOpError):  # 静态模板不得带占位
        add_write_op(id="bad.ghost", path_template="/api/{ghost}", id_param="", description="d")
    with pytest.raises(WriteOpError):  # 带查询串
        add_write_op(id="bad.query", path_template="/api/x?a=1", id_param="", description="d")
    with pytest.raises(WriteOpError):  # 非绝对路径
        add_write_op(id="bad.rel", path_template="api/x", id_param="", description="d")
    with pytest.raises(WriteOpError):  # 空 id
        add_write_op(id="  ", path_template="/api/x", id_param="", description="d")
    # 以上全部被拒 → 不污染全局白名单
    assert {o.id for o in write_ops()} >= {"alerts.ack", "intel.confirm", "artifact.register"}
    assert not any(o.id.startswith("bad.") for o in write_ops())


# --------------------------------------------------------------- 读回侧模板过滤
def test_read_write_ops_filters_bad_templates(tmp_path):
    """物化文件读回: 非法模板条目被丢弃 (fail-closed)."""
    good_ack = {
        "id": "alerts.ack", "method": "POST",
        "path_template": ACK_TEMPLATE, "id_param": "alert_id",
    }
    good_static = {
        "id": "artifact.register", "method": "POST",
        "path_template": "/api/v1/artifacts", "id_param": "",
    }
    bad_entries = [
        {"id": "bad.get", "method": "GET", "path_template": "/api/x", "id_param": ""},
        {"id": "bad.query", "method": "POST", "path_template": "/api/x?a=1", "id_param": ""},
        {"id": "bad.rel", "method": "POST", "path_template": "api/x", "id_param": ""},
        {"id": "bad.noplaceholder", "method": "POST", "path_template": "/api/x", "id_param": "x_id"},
        {"id": "bad.mismatch", "method": "POST", "path_template": "/api/{other}", "id_param": "x_id"},
        {"id": "bad.two", "method": "POST", "path_template": "/api/{a}/{b}", "id_param": "a"},
        {"id": "bad.ghost", "method": "POST", "path_template": "/api/{ghost}", "id_param": ""},
        "not-a-dict",
    ]
    target = tmp_path / "write-ops.json"
    target.write_text(
        json.dumps({"ops": [good_ack, *bad_entries, good_static]}), encoding="utf-8"
    )
    out = read_write_ops(target)
    assert [o["id"] for o in out] == ["alerts.ack", "artifact.register"]


def test_read_write_ops_missing_or_broken_file_is_empty(tmp_path):
    assert read_write_ops(tmp_path / "missing.json") == []
    broken = tmp_path / "broken.json"
    broken.write_text("not json", encoding="utf-8")
    assert read_write_ops(broken) == []
