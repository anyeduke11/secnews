"""v0.11.0 FR-9 — Pi 受控写回白名单 (C5, D12 付费「行」域同源).

与 builtin_fetch (tools_registry.py) 的 **GET-only 红线完全隔离**: 本模块是
平行的第二注册面, 不修改 ``add_endpoint`` 的任何断言。设计不变量:

- **显式注册**: 逐操作白名单 (当前 3 条: alerts.ack / intel.confirm /
  artifact.register), 每条固定 method=POST、路径为「单一 id 模板」或「静态」
  两形态之一, body 参数逐条允许列。
- **默认关**: ``AGENT_ENGINE_WRITEBACK`` 未显式 =1 时不物化、不下发 env、
  引擎零写回工具 (fail-closed 与 AGENT_ENGINE_TOOLS 同纪律)。
- **防注入**: id 值必须匹配 ``^[A-Za-z0-9_-]{1,64}$`` 才允许拼路径 —
  Python 侧 ``render_path`` 与引擎侧装载时各校验一次 (双保险先例:
  registry GET 过滤两侧都做)。
- **逐操作审计**: 引擎 toolguard 写操作前后快照 + gateway-audit.jsonl
  ``kind:"writeback"`` 同源通道 (B4 引擎侧已具备, 见 toolguard.ts)。
"""
from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

WRITE_TOOL_NAME = "builtin_act"
WRITE_OPS_FILENAME = "write-ops.json"
WRITEBACK_ENV = "AGENT_ENGINE_WRITEBACK"
WRITE_OPS_ENV = "AGENT_ENGINE_WRITE_OPS"

# id 路径段值域: ULID/数字/短 slug 全覆盖, 拒 `/ ? # 空白 等一切结构字符
_ID_VALUE_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class WriteOpError(ValueError):
    """写回操作声明非法。"""


@dataclass(frozen=True)
class WriteOp:
    id: str                    # 操作名 (alerts.ack …)
    path_template: str         # 恰含一个 {id_param} 的静态模板
    id_param: str              # 模板占位名
    description: str
    body_params: tuple[str, ...] = field(default=())

    def to_dict(self) -> dict[str, object]:
        return {
            "id": self.id, "method": "POST",
            "path_template": self.path_template, "id_param": self.id_param,
            "description": self.description, "body_params": list(self.body_params),
        }


_REGISTRY: dict[str, WriteOp] = {}


def add_write_op(
    *, id: str, path_template: str, id_param: str, description: str,
    body_params: tuple[str, ...] = (),
) -> WriteOp:
    """登记写回操作 (同 id 覆盖)。非法声明直接抛错, 不进白名单。"""
    if not id.strip():
        raise WriteOpError("write op id 不能为空")
    if id_param:
        expect = "{" + id_param + "}"
        if path_template.count(expect) != 1 or path_template.count("{") != 1:
            raise WriteOpError(f"模板必须恰含一个 {{{id_param}}} 占位 ({id})")
    elif "{" in path_template or "}" in path_template:
        raise WriteOpError(f"无 id 参数则模板不得含占位 ({id})")
    else:
        expect = ""
    if not path_template.startswith("/") or re.search(r"[?#]", path_template):
        raise WriteOpError(f"模板须为无查询串的绝对路径 ({id})")
    for p in ((id_param,) if id_param else ()) + tuple(body_params):
        if not re.fullmatch(r"[a-z_][a-z0-9_]{0,31}", p):
            raise WriteOpError(f"参数名非法: {p!r} ({id})")
    op = WriteOp(id=id.strip(), path_template=path_template, id_param=id_param,
                 description=description, body_params=tuple(body_params))
    _REGISTRY[op.id] = op
    return op


def reset() -> None:
    _REGISTRY.clear()


def write_ops() -> tuple[WriteOp, ...]:
    return tuple(_REGISTRY[k] for k in sorted(_REGISTRY))


def write_ops_enabled() -> bool:
    """默认关: 仅显式 =1 开启 (fail-closed)。"""
    return os.environ.get(WRITEBACK_ENV, "").strip() == "1"


def render_path(op: WriteOp, id_value: str = "") -> str:
    """严格校验 id 值后拼路径; 非法值抛错 (引擎侧同规则双保险)。

    无 id_param 的静态 op (artifact.register) 不接受任何路径值 — 参数
    全走 body, 由 pydantic 契约校验。
    """
    if not op.id_param:
        if id_value:
            raise WriteOpError(f"{op.id} 无路径参数, 不得传 id")
        return op.path_template
    if not _ID_VALUE_RE.fullmatch(id_value or ""):
        raise WriteOpError(f"id 值含非法字符, 拒绝拼路径: {id_value!r}")
    return op.path_template.replace("{" + op.id_param + "}", id_value)


def write_ops_payload() -> dict[str, object]:
    return {"tool": WRITE_TOOL_NAME, "ops": [o.to_dict() for o in write_ops()]}


def write_ops_file(target: Path) -> Path:
    """原子物化 (0600, 与 tools-registry.json 同纪律); target 是文件路径。"""
    target = Path(target)
    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(parent), prefix=".write-ops.", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(write_ops_payload(), fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.chmod(tmp, 0o600)
        os.replace(tmp, target)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return target


def read_write_ops(path: Path) -> list[dict[str, object]]:
    """读回物化文件 (仅 POST + 合法模板条目; 损坏/缺失 → 空表 fail-closed)。"""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    items = raw.get("ops") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return []
    out: list[dict[str, object]] = []
    for i in items:
        if not isinstance(i, dict) or str(i.get("method", "")).upper() != "POST":
            continue
        tpl = str(i.get("path_template", ""))
        idp = str(i.get("id_param", ""))
        if not tpl.startswith("/") or re.search(r"[?#]", tpl):
            continue
        if idp:
            if tpl.count("{" + idp + "}") != 1 or tpl.count("{") != 1:
                continue
        elif "{" in tpl or "}" in tpl:
            continue
        out.append(i)
    return out


# --- 内置写回操作 (PRD FR-9 白名单 ≥3, 全部映射既有已鉴权端点) ----------------
add_write_op(
    id="alerts.ack",
    path_template="/api/observability/alerts/{alert_id}/ack",
    id_param="alert_id",
    description="确认一条告警 (闭环, 幂等)",
    body_params=("note",),
)
add_write_op(
    id="intel.confirm",
    path_template="/api/intel/items/{item_id}/confirm",
    id_param="item_id",
    description="情报 draft→confirmed 单向确认 (研判链, 自动留痕 source=agent)",
)
add_write_op(
    id="artifact.register",
    path_template="/api/v1/artifacts",
    id_param="",
    description="产物登记回执链 (POST 创建, 字段契约见 CreateArtifactRequest)",
    body_params=("run_id", "kind", "title", "content", "format", "content_ref"),
)


__all__ = [
    "WRITEBACK_ENV",
    "WRITE_OPS_ENV",
    "WRITE_OPS_FILENAME",
    "WRITE_TOOL_NAME",
    "WriteOp",
    "WriteOpError",
    "add_write_op",
    "read_write_ops",
    "render_path",
    "reset",
    "write_ops",
    "write_ops_enabled",
    "write_ops_payload",
]
